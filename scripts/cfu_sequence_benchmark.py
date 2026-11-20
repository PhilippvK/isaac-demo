#!/usr/bin/env python3
"""Evaluate manually integrated 3/4-input CFUs on the full Embench SHA-256 program."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import pickle
import shutil
import subprocess
import sys

import yaml
from isaac_toolkit.generate.hardware.cfu_sequence import generate
from tool.gen.tree_utils import Assignment, Operation, Register, Ref, Statements, Constant

ROOT = Path(__file__).resolve().parents[1]


def inputs(output):
    def reg(name):
        return Register("X", "gpr", children=[Ref(name)], out_types=["unsigned<32>"])

    def const(value):
        return Constant(value, out_types=["unsigned<32>"])

    def op(name, *args):
        return Operation(name, children=args, out_types=["unsigned<32>"])

    def ch(a, b, c):
        return op("XOR", reg(c), op("AND", reg(a), op("XOR", reg(b), reg(c))))

    def rotate(name, amount):
        return op("OR", op("SRLI", reg(name), const(amount)), op("SLLI", reg(name), const(32 - amount)))

    sigma = op("XOR", op("XOR", rotate("b", 6), rotate("b", 11)), rotate("b", 25))
    examples = [
        ("SHA_CH3", ["a", "b", "c"], "X[c] ^ (X[a] & (X[b] ^ X[c]))", ch("a", "b", "c"), 3),
        (
            "SHA_MAJ3",
            ["a", "b", "c"],
            "(X[a] & X[b]) ^ (X[c] & (X[a] ^ X[b]))",
            op("XOR", op("AND", reg("a"), reg("b")), op("AND", reg("c"), op("XOR", reg("a"), reg("b")))),
            4,
        ),
        (
            "SHA_ROUND4",
            ["a", "b", "c", "d"],
            "X[a] + (((X[b] >> 6) | (X[b] << 26)) ^ ((X[b] >> 11) | (X[b] << 21)) ^ ((X[b] >> 25) | (X[b] << 7))) + (X[d] ^ (X[b] & (X[c] ^ X[d])))",
            op("ADD", op("ADD", reg("a"), sigma), ch("b", "c", "d")),
            16,
        ),
    ]
    directory = output / "inputs"
    directory.mkdir()
    records = []
    for name, args, behavior, tree, count in examples:
        source = directory / (name + ".core_desc")
        pickled = directory / (name + ".pkl")
        operands = "\n".join(
            f'unsigned<5> {arg} [[is_reg]] [[reg_class="GPR"]] [[reg_type="s32"]] [[{direction}]];'
            for arg, direction in [("rd", "out")] + [(arg, "in") for arg in args]
        )
        source.write_text(
            f'import "RVI.core_desc"\nInstructionSet XIsaac extends RV32I {{ instructions {{ {name} {{\n'
            f'operands: {{ {operands} }}\nencoding: auto;\nassembly: {{ "{name.lower()}", "{{name(rd)}}" }};\n'
            f"behavior: {{ if(rd != 0) X[rd] = {behavior}; }}\n}} }} }}\n"
        )
        pickled.write_bytes(pickle.dumps(Statements(children=[Assignment(children=[reg("rd"), tree])])))
        records.append(
            {
                "properties": {
                    "InstrName": name,
                    "EncodingPolicy": "cfu_sequence",
                    "#Instrs": count,
                    "OperandNames": ["rd"] + args,
                    "OperandDirs": ["OUT"] + ["IN"] * len(args),
                    "OperandTypes": ["REG"] * (len(args) + 1),
                    "OperandRegClasses": ["GPR"] * (len(args) + 1),
                    "OperandEncBits": [5] * (len(args) + 1),
                    **{field: 0 for field in ["#Loads", "#Stores", "#Mems", "#Branches", "#Terminators"]},
                },
                "artifacts": {"tree": str(pickled), "cdsl": str(source)},
            }
        )
    path = output / "index.yml"
    path.write_text(yaml.safe_dump({"candidates": records}))
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument(
        "--add-two-input-reference",
        action="store_true",
        help="Add the one-word control to an existing completed evaluation",
    )
    a = p.parse_args()
    out = a.output.resolve()
    if a.add_two_input_reference:
        two_input_reference(a.root, out, a.timeout)
        return
    out.mkdir(parents=True)
    index = inputs(out)
    manifest = out / "sequence_manifest.json"
    generate(index, manifest, out / "rtl", allow_new=True)
    cfg = out / "pipeline.yaml"
    cfg.write_text("pipeline:\n  stage_budget: 4\n")
    generate(index, manifest, out / "pipeline-rtl", pipeline_config=cfg)

    def run(script, *args):
        subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)], check=True)

    run("cfu_playground_sim.py", "--root", a.root, "--cfu", out / "rtl/cfu.sv", "--output", out / "soc")
    source = ROOT / "install/mlonmcu/deps/src/benchmarks/embench/src/nettle-sha256/nettle-sha256.c"
    original = source.read_text()
    rows = []
    for variant in ["baseline", "choice3", "majority3", "round4", "combined", "combined_pipeline"]:
        directory = out / variant
        directory.mkdir()
        bench = directory / "source"
        bench.mkdir()
        shutil.copy2(out / "rtl/cfu_sequences.h", bench / "cfu_sequences.h")
        text = original
        if variant != "baseline":
            text = '#include "cfu_sequences.h"\n' + text
        if variant == "choice3":
            text = text.replace(
                "#define Choice(x,y,z)   ( (z) ^ ( (x) & ( (y) ^ (z) ) ) )",
                "#define Choice(x,y,z) isaac_cfu_seq_SHA_CH3((x),(y),(z))",
            )
        if variant in ["majority3", "combined", "combined_pipeline"]:
            text = text.replace(
                "#define Majority(x,y,z) ( ((x) & (y)) ^ ((z) & ((x) ^ (y))) )",
                "#define Majority(x,y,z) isaac_cfu_seq_SHA_MAJ3((x),(y),(z))",
            )
        if variant in ["round4", "combined", "combined_pipeline"]:
            text = text.replace(
                "h += S1(e) + Choice(e,f,g) + k + data;", "h = isaac_cfu_seq_SHA_ROUND4((h),(e),(f),(g)) + k + data;"
            )
        if variant != "baseline" and text == '#include "cfu_sequences.h"\n' + original:
            raise ValueError("Patch failed")
        # Strengthen the upstream byte-array check from its first eight bytes
        # to the complete SHA-256 digest. This runs outside measured counters.
        if "i < _SHA256_DIGEST_LENGTH; i++" not in text:
            raise ValueError("Expected upstream digest verification loop")
        text = text.replace("i < _SHA256_DIGEST_LENGTH; i++", "i < SHA256_DIGEST_SIZE; i++")
        (bench / "nettle-sha256.c").write_text(text)
        (bench / "runtime.c").write_text(r"""#include <stddef.h>
#include <stdint.h>
#include "cfu_soc.h"
void *memset(void *p, int value, size_t n) {
  volatile unsigned char *dst=p; for(size_t i=0;i<n;i++) dst[i]=(unsigned char)value; return p;
}
void *memcpy(void *p, const void *q, size_t n) {
  volatile unsigned char *dst=p; const volatile unsigned char *src=q;
  for(size_t i=0;i<n;i++) dst[i]=src[i]; return p;
}
__attribute__((noreturn)) void exit(int status) {
  (void)status; const char *msg="ISAAC_CFU_BENCH_FAIL\n";
  while(*msg) { while(*(volatile uint32_t *)CFU_UART_TXFULL) {} *(volatile uint32_t *)CFU_UART_RXTX=*msg++; }
  while(!*(volatile uint32_t *)CFU_UART_TXEMPTY) {}
  *(volatile uint32_t *)CFU_SIM_FINISH=1; for(;;) {}
}
""")
        run(
            "cfu_build_embench.py",
            "--compiler",
            ROOT / "install/llvm/bin/clang",
            "--gnu",
            ROOT / "install/gnu_cfu",
            "--benchmark-dir",
            bench,
            "--support-dir",
            ROOT / "install/mlonmcu/deps/src/benchmarks/embench/support",
            "--soc-json",
            out / "soc/csr.json",
            "--output",
            directory / "firmware",
        )
        dump = directory / "firmware/firmware.dump"
        with dump.open("w") as f:
            subprocess.run(
                [
                    str(ROOT / "install/gnu_cfu/bin/riscv32-unknown-elf-objdump"),
                    "-d",
                    str(directory / "firmware/firmware.elf"),
                ],
                stdout=f,
                check=True,
            )
        audit = ["--baseline"] if variant == "baseline" else []
        run(
            "verify_cfu_disassembly.py",
            "--dump",
            dump,
            "--manifest",
            manifest,
            "--output",
            directory / "firmware/encoding_validation.json",
            *audit,
        )
        rtl = out / ("pipeline-rtl" if variant == "combined_pipeline" else "rtl") / "cfu.sv"
        trace = ["--instruction-trace"] if variant == "combined" else []
        run(
            "cfu_playground_sim.py",
            "--root",
            a.root,
            "--cfu",
            rtl,
            "--output",
            directory / "sim",
            "--run",
            "--rom-boot",
            "--firmware",
            directory / "firmware/firmware.bin",
            "--success-token",
            "ISAAC_CFU_BENCH_PASS",
            "--timeout",
            a.timeout,
            *trace,
        )
        m = json.loads((directory / "sim/benchmark_metrics.json").read_text())
        assert m["validation"]
        base = rows[0] if rows else m
        active = {
            "baseline": [],
            "choice3": ["SHA_CH3"],
            "majority3": ["SHA_MAJ3"],
            "round4": ["SHA_ROUND4"],
            "combined": ["SHA_MAJ3", "SHA_ROUND4"],
            "combined_pipeline": ["SHA_MAJ3", "SHA_ROUND4"],
        }[variant]
        row = {
            "variant": variant,
            "operations": active,
            "pipeline": variant == "combined_pipeline",
            **m,
            "runtime_reduction_rel": 1 - m["cycles"] / base["cycles"],
            "instruction_reduction_rel": 1 - m["instructions"] / base["instructions"],
        }
        rows.append(row)
        (out / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
        print(json.dumps(row), flush=True)
    with (out / "compare.csv").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    from isaac_toolkit.utils.annotate_sequence_measurements import annotate

    from isaac_toolkit.utils.sequence_trace_report import report

    annotated = report(
        index,
        out / "combined/sim/instruction_trace.csv",
        out / "combined/firmware/firmware.dump",
        manifest,
        out / "combined/firmware/firmware.elf",
        out / "accounting",
    )
    annotate(annotated, out / "results.json", out / "annotated_index.yml")
    two_input_reference(a.root, out, a.timeout)


def two_input_reference(root, output, timeout):
    """One-word control: h + Sigma1(e), leaving Choice and Majority native."""
    import copy
    from isaac_toolkit.generate.hardware.cfu import generate as generate_single
    from isaac_toolkit.utils.annotate_sequence_measurements import annotate

    directory = output / "two_input_reference"
    directory.mkdir()
    records = yaml.safe_load((output / "index.yml").read_text())["candidates"]
    partial = records[-1]
    with Path(partial["artifacts"]["tree"]).open("rb") as handle:
        full = pickle.load(handle)
    expression = copy.deepcopy(full.children[0].children[1].children[0])
    assert sum(isinstance(node, Operation) for node in [expression, *expression.descendants]) == 12
    tree = Statements(children=[Assignment(children=[Register("X", "gpr", children=[Ref("rd")]), expression])])
    source = directory / "SHA_HSIGMA2.core_desc"
    source.write_text(
        'import "RVI.core_desc"\nInstructionSet XIsaac extends RV32I { instructions { SHA_HSIGMA2 {\n'
        'operands: { unsigned<5> rd [[is_reg]] [[reg_class="GPR"]] [[reg_type="s32"]] [[out]]; '
        'unsigned<5> a [[is_reg]] [[reg_class="GPR"]] [[reg_type="s32"]] [[in]]; '
        'unsigned<5> b [[is_reg]] [[reg_class="GPR"]] [[reg_type="s32"]] [[in]]; }\n'
        'encoding: auto; assembly: { "sha_hsigma2", "{name(rd)}, {name(a)}, {name(b)}" };\n'
        "behavior: { if(rd != 0) X[rd] = X[a] + (((X[b] >> 6) | (X[b] << 26)) ^ "
        "((X[b] >> 11) | (X[b] << 21)) ^ ((X[b] >> 25) | (X[b] << 7))); } } } }\n"
    )
    pickled = directory / "tree.pkl"
    pickled.write_bytes(pickle.dumps(tree))
    props = {**partial["properties"], "InstrName": "SHA_HSIGMA2", "EncodingPolicy": "cfu", "#Instrs": 12}
    for field in ("OperandNames", "OperandDirs", "OperandTypes", "OperandRegClasses", "OperandEncBits"):
        props[field] = props[field][:3]
    index = directory / "index.yml"
    index.write_text(
        yaml.safe_dump(
            {"candidates": [{"properties": props, "artifacts": {"cdsl": str(source), "tree": str(pickled)}}]}
        )
    )
    manifest = directory / "manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "schema": 1,
                "policy": "cfu",
                "opcode": 11,
                "xlen": 32,
                "instructions": {
                    "XIsaac.SHA_HSIGMA2": {
                        "function_id": 0,
                        "code": 11,
                        "mask": 0xFE00707F,
                        "operands": {"rd": "rd", "rs1": "a", "rs2": "b"},
                        "source_sha256": hashlib.sha256(source.read_text().rstrip("\n").encode()).hexdigest(),
                    }
                },
            }
        )
    )
    generate_single(index, manifest, directory / "rtl")
    bench = directory / "source"
    bench.mkdir()
    original = (output / "baseline/source/nettle-sha256.c").read_text()
    wrapper = (
        "#include <stdint.h>\nstatic inline uint32_t h_sigma(uint32_t h,uint32_t e) { uint32_t r; "
        '__asm__ volatile(".insn r 0x0b, 0, 0, %0, %1, %2" : "=r"(r) : "r"(h), "r"(e) : "memory"); return r; }\n'
    )
    old = "h += S1(e) + Choice(e,f,g) + k + data;"
    if old not in original:
        raise ValueError("Expected SHA round source")
    (bench / "nettle-sha256.c").write_text(
        wrapper + original.replace(old, "h = h_sigma((h),(e)) + Choice(e,f,g) + k + data;")
    )
    shutil.copy2(output / "baseline/source/runtime.c", bench / "runtime.c")

    def run(script, *args):
        subprocess.run([sys.executable, str(ROOT / "scripts" / script), *map(str, args)], check=True)

    run(
        "cfu_build_embench.py",
        "--compiler",
        ROOT / "install/llvm/bin/clang",
        "--gnu",
        ROOT / "install/gnu_cfu",
        "--benchmark-dir",
        bench,
        "--support-dir",
        ROOT / "install/mlonmcu/deps/src/benchmarks/embench/support",
        "--soc-json",
        output / "soc/csr.json",
        "--output",
        directory / "firmware",
    )
    dump = directory / "firmware/firmware.dump"
    with dump.open("w") as handle:
        subprocess.run(
            [
                str(ROOT / "install/gnu_cfu/bin/riscv32-unknown-elf-objdump"),
                "-d",
                str(directory / "firmware/firmware.elf"),
            ],
            stdout=handle,
            check=True,
        )
    run(
        "verify_cfu_disassembly.py",
        "--dump",
        dump,
        "--manifest",
        manifest,
        "--output",
        directory / "firmware/encoding_validation.json",
    )
    run(
        "cfu_playground_sim.py",
        "--root",
        root,
        "--cfu",
        directory / "rtl/cfu.sv",
        "--output",
        directory / "sim",
        "--run",
        "--rom-boot",
        "--firmware",
        directory / "firmware/firmware.bin",
        "--success-token",
        "ISAAC_CFU_BENCH_PASS",
        "--timeout",
        timeout,
    )
    metrics = json.loads((directory / "sim/benchmark_metrics.json").read_text())
    assert metrics["validation"]
    rows = json.loads((output / "results.json").read_text())
    baseline = rows[0]
    rows.append(
        {
            "variant": "two_input_reference",
            "operations": ["SHA_HSIGMA2"],
            "pipeline": False,
            **metrics,
            "runtime_reduction_rel": 1 - metrics["cycles"] / baseline["cycles"],
            "instruction_reduction_rel": 1 - metrics["instructions"] / baseline["instructions"],
        }
    )
    (output / "results.json").write_text(json.dumps(rows, indent=2) + "\n")
    with (output / "compare.csv").open("w") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    annotate(output / "accounting/selection_index.yml", output / "results.json", output / "annotated_index.yml")
    print(json.dumps(rows[-1]), flush=True)


if __name__ == "__main__":
    main()

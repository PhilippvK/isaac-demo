#!/usr/bin/env python3
"""Build and simulate explicit 3/4-input CFU protocol examples on pinned VexRiscv.

This evaluates hardware sequences through inline assembly, not Seal5 selection.
Run in the ISAAC environment. Output must be a new directory.
"""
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
from tool.gen.tree_utils import Assignment, Operation, Register, Ref, Statements

ROOT = Path(__file__).resolve().parents[1]


def write_inputs(output):
    def reg(name):
        return Register('X', 'gpr', children=[Ref(name)], out_types=['unsigned<32>'])
    def op(name, *args):
        return Operation(name, children=args, out_types=['unsigned<32>'])
    examples = [
        ('ADD_XOR3', ['a', 'b', 'c'], '(X[a] + X[b]) ^ X[c]', op('XOR', op('ADD', reg('a'), reg('b')), reg('c'))),
        ('XOR_ADD_MUL4', ['a', 'b', 'c', 'd'], '((X[a] ^ X[b]) + X[c]) * X[d]',
         op('MUL', op('ADD', op('XOR', reg('a'), reg('b')), reg('c')), reg('d')))]
    inputs = output/'inputs'; inputs.mkdir()
    candidates = []
    for name, args, behavior, tree in examples:
        source, pickled = inputs/(name+'.core_desc'), inputs/(name+'.pkl')
        operands = '\n'.join(f'unsigned<5> {arg} [[is_reg]] [[reg_class="GPR"]] [[reg_type="s32"]] [[{direction}]];'
            for arg, direction in [('rd', 'out')] + [(arg, 'in') for arg in args])
        assembly = ', '.join('{name('+arg+')}' for arg in ['rd']+args)
        source.write_text(f'''import "RVI.core_desc"
InstructionSet XIsaac extends RV32I {{ instructions {{ {name} {{
operands: {{ {operands} }}
encoding: auto;
assembly: {{ "{name.lower()}", "{assembly}" }};
behavior: {{ if (rd != 0) X[rd] = {behavior}; }}
}} }} }}
''')
        pickled.write_bytes(pickle.dumps(Statements(children=[Assignment(children=[reg('rd'), tree])])))
        count = len(args)+1
        candidates.append({'properties': {'InstrName': name, 'EncodingPolicy': 'cfu_sequence',
            'OperandNames': ['rd']+args, 'OperandDirs': ['OUT']+['IN']*len(args),
            'OperandTypes': ['REG']*count, 'OperandRegClasses': ['GPR']*count, 'OperandEncBits': [5]*count,
            **{field: 0 for field in ['#Loads', '#Stores', '#Mems', '#Branches', '#Terminators']}},
            'artifacts': {'cdsl': str(source), 'tree': str(pickled)}})
    index = output/'index.yml'; index.write_text(yaml.safe_dump({'candidates': candidates}))
    return index


FIRMWARE = r'''
#include <stdint.h>
#include "cfu_sequences.h"
static volatile uint32_t failures, checks;
void initialise_benchmark(void) { failures=0; checks=0; }
void warm_caches(int heat) { (void)heat; }
static void check(uint32_t got, uint32_t expected) { checks++; if(got!=expected) failures++; }
int benchmark(void) {
  // Missing preparation and repeat execute must fail without hanging.
  check(isaac_cfu_seq_ADD_XOR3_execute(1), ISAAC_CFU_SEQUENCE_ERROR);
  isaac_cfu_seq_ADD_XOR3_prepare(1,2);
  check(isaac_cfu_seq_ADD_XOR3_execute(3),0);
  check(isaac_cfu_seq_ADD_XOR3_execute(3),ISAAC_CFU_SEQUENCE_ERROR);
  // An operation-tag mismatch consumes the overwritten slot.
  isaac_cfu_seq_ADD_XOR3_prepare(1,2);
  isaac_cfu_seq_XOR_ADD_MUL4_prepare(3,4);
  check(isaac_cfu_seq_ADD_XOR3_execute(5),ISAAC_CFU_SEQUENCE_ERROR);
  check(isaac_cfu_seq_XOR_ADD_MUL4_execute(5,6),ISAAC_CFU_SEQUENCE_ERROR);
  // Most recent preparation wins, including for the same operation.
  isaac_cfu_seq_ADD_XOR3_prepare(1,2);
  isaac_cfu_seq_ADD_XOR3_prepare(7,8);
  check(isaac_cfu_seq_ADD_XOR3_execute(9),6);
  uint32_t state=0x87654321u;
  for(uint32_t i=0;i<128;i++) {
    state=state*1664525u+1013904223u; uint32_t a=state;
    state=state*1664525u+1013904223u; uint32_t b=state;
    state=state*1664525u+1013904223u; uint32_t c=state;
    state=state*1664525u+1013904223u; uint32_t d=state;
    check(isaac_cfu_seq_ADD_XOR3(a,b,c),(a+b)^c);
    check(isaac_cfu_seq_XOR_ADD_MUL4(a,b,c,d),((a^b)+c)*d);
    // Separate prepare and execute with intervening ordinary instructions.
    isaac_cfu_seq_ADD_XOR3_prepare(a,b);
    __asm__ volatile("nop\n\tnop\n\tnop" ::: "memory");
    check(isaac_cfu_seq_ADD_XOR3_execute(c),(a+b)^c);
  }
  return (int)failures;
}
int verify_benchmark(int result) { return result==0 && failures==0 && checks==390; }
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True, help='Pinned CFU-Playground checkout')
    parser.add_argument('--output', type=Path, required=True, help='New output directory')
    parser.add_argument('--compiler', type=Path, default=ROOT/'install/llvm/bin/clang')
    parser.add_argument('--gnu', type=Path, default=ROOT/'install/gnu_cfu')
    parser.add_argument('--support-dir', type=Path, default=ROOT/'install/mlonmcu/deps/src/benchmarks/embench/support')
    parser.add_argument('--timeout', type=int, default=600)
    args = parser.parse_args()
    output = args.output.resolve(); output.mkdir(parents=True)
    index = write_inputs(output); manifest = output/'sequence_manifest.json'
    rows = []
    def run(script, *arguments):
        subprocess.run([sys.executable, str(ROOT/'scripts'/script), *map(str, arguments)], check=True)
    for mode, settings in [('single', None), ('depth', {'stage_budget': 1}),
                           ('weighted', {'stage_budget': 3, 'weights': {'MUL': 3}})]:
        directory = output/mode; directory.mkdir()
        cfg = None
        if settings:
            cfg = directory/'pipeline.yaml'; cfg.write_text(yaml.safe_dump({'pipeline': settings}))
        report = generate(index, manifest, directory/'rtl', pipeline_config=cfg, allow_new=mode == 'single')
        run('cfu_playground_sim.py', '--root', args.root, '--cfu', directory/'rtl/cfu.sv', '--output', directory/'soc')
        bench = directory/'source'; bench.mkdir()
        shutil.copy2(directory/'rtl/cfu_sequences.h', bench/'cfu_sequences.h')
        (bench/'sequence.c').write_text(FIRMWARE)
        run('cfu_build_embench.py', '--compiler', args.compiler, '--gnu', args.gnu,
            '--benchmark-dir', bench, '--support-dir', args.support_dir,
            '--soc-json', directory/'soc/csr.json', '--output', directory/'firmware')
        dump = directory/'firmware/firmware.dump'
        with dump.open('w') as handle:
            subprocess.run([str(args.gnu.resolve()/'bin/riscv32-unknown-elf-objdump'), '-d',
                            str(directory/'firmware/firmware.elf')], stdout=handle, check=True)
        run('verify_cfu_disassembly.py', '--dump', dump, '--manifest', manifest,
            '--output', directory/'firmware/encoding_validation.json')
        run('cfu_playground_sim.py', '--root', args.root, '--cfu', directory/'rtl/cfu.sv',
            '--output', directory/'sim', '--run', '--rom-boot', '--firmware', directory/'firmware/firmware.bin',
            '--instruction-trace', '--success-token', 'ISAAC_CFU_BENCH_PASS', '--timeout', args.timeout)
        metrics = json.loads((directory/'sim/benchmark_metrics.json').read_text())
        if not metrics['validation']:
            raise ValueError('Sequence firmware failed: '+mode)
        counts = {}
        with (directory/'sim/instruction_trace.csv').open() as handle:
            for row in csv.DictReader(handle):
                word = int(row['bytecode'], 16)
                if word & 127 == 11:
                    fid = ((word >> 25) << 3) | ((word >> 12) & 7)
                    counts[str(fid)] = counts.get(str(fid), 0)+1
        (directory/'retirement.json').write_text(json.dumps(counts, indent=2)+'\n')
        rows.append({'mode': mode, 'execute_latency_cycles': next(iter(report['operations'].values()))['execute_latency_cycles'],
                     'checks': 390, 'firmware_sha256': hashlib.sha256((directory/'firmware/firmware.bin').read_bytes()).hexdigest(),
                     'cfu_function_counts': counts, **metrics})
        (output/'results.json').write_text(json.dumps(rows, indent=2)+'\n')
    print(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()

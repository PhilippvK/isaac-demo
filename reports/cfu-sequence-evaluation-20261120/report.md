# Three/four-input CFU sequences — 2026-11-20

Explicit prepare/execute CFUs are implemented and pass RTL and full VexRiscv
CFU-Playground simulation. This is step 3: hardware, encoding and software
protocol validation. Automatic Seal5 sequence selection/lowering remains step 4.

## Implemented protocol

Each pure operation consumes two stable CUSTOM0 function IDs. Prepare stores
inputs a/b and an operation tag in one shared slot, returning zero in one cycle
with rd=x0. Execute supplies c/d (c/x0 for three inputs), consumes the slot, and
returns the complete fused-DAG result. A subsequent prepare replaces the slot.

Missing or mismatched preparation returns `0xBAD0CF00` in one cycle, consumes
any preparation and sets an internal sticky simulation-visible diagnostic.
Reset clears preparation/diagnostics and cancels execution. Unknown IDs acknowledge
zero without consuming the slot. Every accepted command gets exactly one response.
Backpressure holds the response; commands cannot overlap active computation.

The target emits canonical inline-assembly C wrappers, manifests and RTL metadata.
Separate `_prepare`/`_execute` wrappers support explicit protocol use; the combined
wrapper keeps both instructions in one volatile asm block. This does not protect
against interrupts: **other contexts and interrupt handlers must not use this CFU**.
The error bit pattern is not reserved from legitimate mathematical results and is
not an architectural exception. Ordinary two-input CFU ledgers remain separate.

## Validation

Two manually constructed, pure RISC-V operation DAGs exercise the protocol:

- ADD_XOR3: `result = (a + b) ^ c`.
- XOR_ADD_MUL4: `result = ((a ^ b) + c) * d`.

Their semantic CoreDSL descriptions parse successfully. The same freshly compiled
firmware binary runs in all three modes; it uses explicit wrappers and native C
reference calculations, without automatic Seal5 instruction selection.

| Mode | Prepare latency | Execute latency | Cycles | Retired instructions | Firmware checks |
|---|---:|---:|---:|---:|---|
| Single-stage | 1 | 1 | 7093 | 4688 | 390 PASS |
| Depth-based, budget 1 | 1 | 3 | 7859 | 4688 | 390 PASS |
| Weighted, budget 3, MUL weight 3 | 1 | 2 | 7476 | 4688 | 390 PASS |

Each mode performs 384 randomized three/four-input comparisons, plus six directed
checks covering missing preparation, repeated execution, mismatched tags and
replacement. Consecutive combined wrappers and preparation separated from execute
by ordinary CPU instructions both pass. Firmware disables interrupts at startup.

Retirement traces record identical counts in all modes: 260 ADD_XOR3 prepare,
261 ADD_XOR3 execute, 129 XOR_ADD_MUL4 prepare and 129 XOR_ADD_MUL4 execute.
Each disassembly audit validates 17 static instruction sites, including canonical
unused fields. Pipeline modes retain the same 4688 retired instructions; cycle
counts include the test harness and counter-read overhead. These are functional
protocol tests, not representative speedup measurements or timing/area results.

**44 focused tests pass**, covering sequence allocation/reuse, collision/policy
rejection, forbidden effects, register/operand alignment, response backpressure,
operand changes after acceptance, reset during preparation and execution, tag
mismatches, unknown functions, diagnostics, weighted scheduling and native Yosys
structural checks, plus existing CFU tests. Final metadata changes were checked
with an additional 18-test targeted run and exact regeneration of the SoC-tested
RTL. The previous two-input reference and pipelined RTL remain byte-for-byte
identical to their earlier preserved versions.

The SoC uses pinned `full+cfu+debug` VexRiscv and CFU-Playground revision
`7f8ec4147b39db98534f8a10f9ddb1c26aca5648`. Per-run invocation JSON records dependency
revisions and firmware/RTL hashes. Firmware is freshly compiled using the local
LLVM compiler and GNU runtime/linker, rather than the missing old Seal5 compiler.
No FPGA was programmed, and complete physical timing is not claimed.

## Reproduction and evidence

The implementation is toolkit commit `d097c62`. Parent commit `86b3b8b` supplies
the dedicated evaluation script, sequence-aware disassembly audit and guide.
Normal `demo_cfu` discovery, ETISS encoding and compiler generation still enforce
the existing two-input contract; sequence-aware discovery and compiler selection
have not been enabled implicitly.

```bash
source scripts/env.sh
python scripts/cfu_sequence_evaluate.py \
  --root /path/to/pinned/CFU-Playground --output /tmp/new-cfu-sequence-evaluation
```

This generates the examples, allocates IDs, emits three CFUs, compiles fresh
firmware, audits its encoding and runs all three full SoC simulations. It requires
local LLVM/GNU toolchains and the pinned CFU-Playground dependencies; overrides
are available via `--compiler`, `--gnu` and `--support-dir`.

[results.json](results.json) contains structured metrics. Each mode retains its
RTL, C wrappers/source, firmware ELF/binary/disassembly, build commands, simulation
logs, invocation/metrics and compressed retirement trace. [toolchain.json](toolchain.json)
records source/tool provenance. The portable candidate index uses paths relative
to this report; resolve its tree/CoreDSL paths before direct generator invocation.
Pickles are trusted local generation artifacts. [sha256.json](sha256.json) covers
all retained files except itself.

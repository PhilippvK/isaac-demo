# Full VexRiscv CFU pipeline evaluation — 2026-11-20

The generated two-stage CFU passes the complete CFU-Playground VexRiscv SoC
simulation with the selected Seal5 CRC32 instructions. All four benchmark runs
pass Embench's result validation. The same firmware binaries are used for the
one-cycle and two-stage comparisons.

| CFU | Firmware | Cycles | Retired instructions | Validation |
|---|---|---:|---:|---|
| One-cycle reference | Baseline | 5,574,216 | 4,179,652 | PASS |
| One-cycle reference | Seal5 extended | 5,400,136 | 3,657,412 | PASS |
| Two-stage pipeline | Baseline | 5,574,216 | 4,179,652 | PASS |
| Two-stage pipeline | Seal5 extended | 5,922,376 | 3,657,412 | PASS |

The reference extension reduces cycles by 3.123% versus baseline. The pipeline
adds exactly 522,240 cycles relative to that reference, making it 6.246% slower
than baseline at the same clock. Its retirement trace contains 174,080 executions
each of CUSTOM4, CUSTOM5 and CUSTOM6: 522,240 CFU instructions in total. The extra
stage therefore costs exactly one cycle per executed CFU instruction in this run.
The baseline control confirms that attaching the pipelined CFU does not change
execution when no CFU instructions are used.

This validates real CPU/CFU interaction and benchmark correctness. It does not
establish a clock-frequency, physical timing, area or power benefit. No FPGA was
programmed. Cycle measurements include benchmark-call/counter-read overhead.

## Configuration and provenance

- CPU: `full+cfu+debug`, CFU-Playground revision
  `7f8ec4147b39db98534f8a10f9ddb1c26aca5648`; pinned dependency revisions are in
  each `isaac_sim_invocation.json`.
- Generator: isaac-toolkit `c3ae122`; parent flow integration `e082cd0`.
- Selected set: CUSTOM4/5/6 from the existing CRC32 candidate run. These are
  two-input pure operations; no compiler sequences or 3+ input support is involved.
- Pipeline: `stage_budget: 1`, `default_weight: 1`, deliberately selected to
  exercise a real cut. All three instructions have two operation stages.
  This is a functional stress configuration, not a calibrated timing policy.
- Simulator: system Verilator; exact version and runtime provenance in
  [toolchain.json](toolchain.json).

The old Seal5 compiler installation for the source run is missing. The first
attempt through `cfu_evaluate.py` therefore stopped before firmware compilation.
The successful evaluation **reused preserved Seal5-produced ELF and binary
artifacts**, and regenerated both reference and pipelined CFU RTL from original
candidate trees. It did not rebuild Seal5 or recompile benchmark C. Firmware,
original build metadata, input trees/CoreDSL, encoding manifest, both generated
CFUs, raw simulation logs, metrics and the compressed retirement trace are retained.
The build metadata's original paths are historical provenance.

Independent disassembly audits find zero CFU instructions in baseline and three
allocated static sites in extended firmware. Evaluation exposed an audit bug:
GNU objdump emits hex/ASCII rows for data symbols inside `.text` even with `-d`.
A CRC table word was being misread as an unallocated instruction. The verifier
now requires the decoded-instruction field separator, with regressions for data
rows and genuinely invalid instruction IDs. Both firmware audits pass, and objcopy regeneration confirms that each executed
firmware binary matches its audited ELF.

The audit and pipeline regression suites pass **17 tests** using the pinned
F4PGA Yosys environment. An initial run with system `/usr/bin/yosys` failed
because that older frontend does not support the sized casts already used by
this generator; rerunning with the pinned frontend passes. Full SoC execution
uses Verilator and passes independently of that Yosys version limitation.

## Evidence and reproduction

[compare.csv](compare.csv), [retirement-summary.json](retirement-summary.json),
[pipeline metadata](pipeline-rtl/cfu_rtl.json), and each run's metrics/invocation
JSON describe the completed results. [sha256.json](sha256.json) covers all retained
files except itself. Candidate pickle files are trusted local generation artifacts.

With the normal ISAAC Python environment and pinned CFU-Playground dependencies:

```bash
source scripts/env.sh
python reports/cfu-pipeline-evaluation-20261120/reproduce.py \
  --root /path/to/pinned/CFU-Playground --output /tmp/new-cfu-pipeline-evaluation
```

This verifies retained checksums, regenerates both CFUs and checks their exact
RTL, then rebuilds/runs all four full SoC simulations with the preserved firmware.
It does not require the missing Seal5 compiler installation.

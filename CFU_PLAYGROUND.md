# CFU-Playground integration

The initial integration is an opt-in, CFU-constrained ETISS/LLVM flow. Generated
instructions use the CFU-Playground CUSTOM0 R-type interface: up to two RV32 GPR
inputs, one RV32 GPR output, and a 10-bit function ID. Instruction immediates,
tied INOUT operands, memory/control-flow operations, and non-GPR operands are
rejected. Constants can be embedded in instruction behavior. Register aliasing
at execution time remains legal.
Normal and fused CoreDSL emission guard architectural GPR writeback with
`if (rd != 0)` (using each destination's actual operand name). Computations
preceding writeback still execute, and floating-point register zero is writable.

VexRiscv RTL evaluation is available through the separate CFU flow below. Renode,
FPGA execution, and FPGA resource reporting remain subsequent milestones
described in [the integration plan](CFU_PLAYGROUND_PLAN.md). They are not enabled
by the ISS preset. Instruction-count improvements from this preset
are not measurements of CFU hardware speedup. The existing demo_iss flow uses
fake-HLS estimates during selection; those are not FPGA synthesis results.

## Prerequisites and first run

Use the existing ISAAC environment, including Memgraph, LLVM with CDFG support,
ETISS, and Seal5. The preset requires RV32IM soft-float runtime libraries with
the ilp32 ABI. A toolchain containing only ilp32d libraries cannot link it.
The optional `ISAAC_GNU_INSTALL_DIR` override is passed through benchmark,
tracing, comparison, selection, and retracing, without replacing the existing
MLonMCU toolchain cache.

```bash
source scripts/env.sh
export CONFIG="$PWD/cfg/flow/paper/cfu_iss_rv32.env"
source "$CONFIG"

# Run once if this separate toolchain is not installed.
mkdir -p "$ISAAC_GNU_INSTALL_DIR"
curl -fL --retry 2 "$GNU_URL" -o /tmp/isaac-cfu-toolchain.tar.xz
tar -xJf /tmp/isaac-cfu-toolchain.tar.xz -C "$ISAAC_GNU_INSTALL_DIR"

./scripts/full_flow.sh embench_iot/crc32 now demo_iss
```

Use a fresh shell or source `scripts/env.sh` and the intended configuration when
switching between presets; the presets export variables into the caller's shell.
Custom operations remain 32-bit even when compressed base instructions are used
by runtime libraries. The initial base ISA is RV32IM with C/Zicsr/Zifencei support
in the ISS and ilp32 firmware; this is not yet a claim of a pinned VexRiscv variant.

## Encoding artifacts

- `work/cfu_manifest.json` is the run's persistent function-ID allocation ledger.
  IDs must survive candidate filtering and selection. Do not delete it while
  reusing generated compiler, simulator, or firmware artifacts.
- `work/gen*/cfu_manifest.json` snapshots the ledger with each generated core.
- `work/gen*/cfu_encoding_validation.json` records an independent check of
  opcode, function ID, register fields, and agreement between combined ETISS and
  split LLVM input artifacts. It does not claim execution validation.
- Benchmark validation and instruction/code-size comparisons use the normal
  demo reports. Inspect `compare_filtered_selected.csv` and the run CSV reports.

The ledger binds each set/instruction name to a source hash with full comment
lines removed, operand mapping, function ID, opcode value, and mask. Reindexing
comments may change after filtering; changes to source behavior or operand
mapping are rejected. One operation consumes one of 1024 IDs even if it has an
unused source field. Unused source fields are encoded as zero.

## Focused verification

```bash
source scripts/env.sh
python3 -m pytest isaac-toolkit/tests/unit-tests/backend/test_cfu_encoding.py -q
```

The tests exercise actual CoreDSL parsing/writing, ID reuse, function-ID bit
mapping, invalid operand/namespace rejection, production core generation, and
detection of a corrupted split-set encoding. The flow invokes the independent
artifact verifier after CFU core generation. Existing configurations retain
their general encoding policy unless `ISAAC_ENCODING_POLICY=cfu` is selected.

Audit compiler output independently using an instruction disassembly exported
by the comparison flow:

```bash
python3 scripts/verify_cfu_disassembly.py \
  --dump "$RUN/run_compare_filtered_selected/1/generic_mlonmcu.dump" \
  --manifest "$RUN/work/gen_filtered_selected/cfu_manifest.json" \
  --output "$RUN/work/cfu_selected_compiler_words.validation.json"
```

Set `RUN` to the run directory. Use `--baseline` with the baseline disassembly
to require zero CUSTOM0 instructions. This checks static words against allocated
IDs and fixed fields, including unused source fields. It requires objdump `-d`
instruction output, and does not establish dynamic usage or functional behavior.

## VexRiscv Verilator evaluation

For a new end-to-end run, use the general CFU preset and named flow:

```bash
source scripts/env.sh
source cfg/flow/paper/cfu_rv32.env
export CFU_PLAYGROUND_DIR=/path/to/CFU-Playground
export CFU_RUNNER=verilator  # alternatively renode or fpga, configured below
./scripts/full_flow.sh embench_iot/crc32 now demo_cfu
```

By default, `demo_cfu` runs the existing ETISS baseline/tracing, candidate discovery,
compiler generation, and ISS-based filtering/selection, then evaluates the
selected set using `CFU_RUNNER` and generates the report. Runner choice currently
affects the final evaluation stage. The optional Verilator discovery path below
also replaces initial benchmarking/tracing. Fake-HLS selection costs
also remain in that selection stage; FPGA resource reports come from the later
actual Vivado builds.

`cfu_rv32.env` includes `cfu_iss_rv32.env` internally. Use the former for the
combined flow; the latter remains appropriate for `demo_iss` alone. These are
environment presets, while `demo_cfu` selects the ordered flow steps. Sourcing
an equivalent custom preset is supported if it sets the CFU encoding policy.

### Verilator-based initial discovery

```bash
source scripts/env.sh
source cfg/flow/paper/cfu_verilator_rv32.env
export CFU_PLAYGROUND_DIR=/path/to/CFU-Playground
./scripts/full_flow.sh embench_iot/crc32 now cfu_discover
```

This path runs baseline benchmarking and retirement tracing on the pinned
CFU-capable VexRiscv CPU, then loads ELF/DWARF, disassembly, linker map, and
compile commands into ISAAC. LLVM basic-block address labels connect the trace
to source-level blocks. Analysis, visualization, hot-block selection, Memgraph
CDFG extraction/querying, and CoreDSL candidate generation use the normal stages.
No ETISS executable or retargeted ETISS model is used in these discovery steps.

`CFU_DISCOVERY_RUNNER=verilator` controls the initial runner independently of
`CFU_RUNNER`, which controls final evaluation. The preset sets the former;
`CFU_DISCOVERY_COMPILER` optionally overrides the baseline LLVM compiler.
`run_cfu_bench/` holds baseline metrics, while `run/` holds the trace and discovery
artifacts. `sess/` and `work/` retain their normal roles.

The existing `demo_cfu` can also use this preset to replace its initial discovery
stages, but its later filtering/selection steps still use ETISS. `cfu_discover`
deliberately ends after candidate generation. A completely ETISS-free compiler
retargeting and candidate-selection flow is not yet implemented. Traces contain
retirement cycles/PCs/instruction words, not runtime register or memory values.

Verified CRC32 discovery run: `out/embench_iot/crc32/20261022T132649`.
Both benchmark and trace validate with 5,574,217 cycles and 4,179,652 retired
instructions. Analysis retains 4,179,658 in-window trace records, selects two
basic blocks, and generates ten CFU candidates. Evidence is recorded in
`work/cfu_discovery_validation.json`.

Use a CFU-Playground checkout at revision
`7f8ec4147b39db98534f8a10f9ddb1c26aca5648` with its pinned LiteX/Python submodules
initialized, plus Verilator and its native build dependencies. After a CFU ISS
run has produced its compiler, candidate index, and manifest:

```bash
export CFU_PLAYGROUND_DIR=/path/to/CFU-Playground
# Optional: export retirement traces and load them into ISAAC sessions.
export CFU_INSTRUCTION_TRACE=1
./scripts/full_flow.sh embench_iot/crc32 20261021T203031 cfu_0_filtered_selected
```

Use `cfu_0` for the combined candidate set. This initial runner supports Embench
and the local Seal5 compiler layout. It exports a CFU from typed candidate trees,
elaborates the pinned `full+cfu+debug` LiteX SoC, builds baseline and extended
firmware for ROM boot, audits static encodings, and validates both on Verilator.
Unsupported RTL operations fail export. No Nailgun/HLS synthesis is involved.

Results are under `work/cfu_evaluation_filtered_selected/` (or `_combined/`),
including `compare.csv`, per-build source/command provenance, simulator logs,
and cycle/instruction metrics. Counters measure the benchmark call plus counter
read overhead, excluding initialization and validation. Runtime and cache choices
differ from ETISS; compare baseline and extended within the same hardware run.

Optional traces record retirement cycle, PC, and instruction word using the
pinned CPU's writeback firing signal. The loader checks every word against the
firmware disassembly and resolves custom mnemonics using the manifest. Trace
sessions are saved under each build's `trace_session/`. This currently supports
uncompressed RV32IM firmware and does not capture runtime operand or memory
values. Further analysis integration and simulator runners remain in progress.

## Renode functional evaluation

Set `CFU_RUNNER=renode`, `CFU_RENODE_EXECUTABLE` to the portable Renode binary
pinned by CFU-Playground (`1.14.0+20231102git998250fe`), and `CFU_RENODE_VIL` to
the pinned integration sources prepared by CFU-Playground's setup script.
Disable `CFU_INSTRUCTION_TRACE` for this runner. The same `cfu_0` or
`cfu_0_filtered_selected` step then builds a shared Verilated CFU library and
executes the baseline/extended ELF files under Renode CPU emulation. Results go
to a separate `work/cfu_evaluation_*_renode/` directory.

The local UART extension supplies TX-empty consistently with Renode's
synchronous UART model, and a finish-register model verifies firmware reaches
its termination write. Both the benchmark pass marker and finish marker are
required. Execution uses bounded virtual time and a wall-clock timeout.
The pinned emulator lacks `instreth`; the runner supplies a zero high half and
limits virtual execution to less than 40 seconds at 100 MIPS, below 2^32 retired
instructions. Renode results label cycle counts as `model_cycles`; they are
not measurements of VexRiscv RTL timing or FPGA performance.

## Arty A7-100T synthesis and execution

```bash
export CFU_RUNNER=fpga
export CFU_VIVADO=/usr/local/tools/xilinx/Vivado/2024.1/bin/vivado
export CFU_BOARD_SERIAL=210319C0891F
export CFU_SERIAL_PORT=/dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210319C0891F-if01-port0
export CFU_INSTRUCTION_TRACE=0
# Set to 1 to build and report resources without programming the board.
export CFU_SYNTHESIZE_ONLY=1
./scripts/full_flow.sh embench_iot/crc32 20261021T203031 cfu_0_filtered_selected
```

The initial board configuration uses a 50 MHz system clock, 128 KiB on-chip RAM,
and ROM-boot firmware. Baseline uses the matching full CPU without its CFU plugin;
extended uses full+CFU. UART runs at 115200 baud. The hardware model is distinct
from the larger Verilator memory configuration, so compare counters within each
runner. Trace capture is currently Verilator-only.

FPGA results are under `work/cfu_evaluation_*_fpga/`, with placed resource use,
routed timing, hashes, and a whole-SoC baseline comparison. Hierarchical CFU
counts are reported as Vivado attribution; optimization can move logic across
module boundaries. A met clock constraint establishes operation at that clock,
not a measured maximum frequency. Successful builds cache checksummed bitstreams
and reports using tool versions, tracked source differences, RTL/firmware hashes,
CPU/device configuration, and the build driver as inputs.

With synthesis-only disabled, the runner locks the board, opens UART first,
programs volatile SRAM configuration, and requires benchmark validation plus
counter output. It performs no flash writes. The host account must have UART
read/write access. Both CRC32 board variants have now passed physical validation.
The baseline full+debug run reports 5,922,894 cycles and the extended
full+cfu+debug run 5,400,136 cycles. The baseline differs from the earlier
simulator's CFU-capable CPU configuration and memory map; further attribution
is needed before treating that whole difference as an isolated CFU speedup.
The programming runner clears UART output through a handshake immediately
before configuration, avoiding boot output from the previously loaded image
when the FTDI port opens.

## Optional weighted CFU pipelines

CFU RTL generation can partition each candidate's RISC-V operation DAG across
registered stages. The default remains the original one-cycle response. Enable
pipeline placement in `demo_cfu` with:

```bash
export CFU_PIPELINE_CONFIG="$PWD/cfg/cfu_playground/pipeline.yaml"
```

The same file can be passed directly to `scripts/cfu_evaluate.py` or
`python -m isaac_toolkit.generate.hardware.cfu` with `--pipeline-config`.
For example:

```yaml
pipeline:
  stage_budget: 4
  default_weight: 1
  weights:
    MUL: 3
```

Weights are positive integer estimates of **combinational delay**, not cycle
latencies. They use the candidate's operation names (`ADD`, `ADDI`, `MUL`, etc.);
unknown names are rejected. The example is illustrative and has not been
calibrated against FPGA or ASIC timing. Longnail resource-library files are a
separate schema and cannot be passed here. There is no resource sharing.

The scheduler follows dependencies, retaining parallel work within a stage.
It cuts before an operation when the accumulated weight would exceed the budget.
Casts and temporary aliases carry zero scheduling weight; typed assignments still
preserve their truncation and signedness. Values needed in later stages, including
original operands and shorter parallel paths, pass through matching registers.
An individual operation heavier than the budget is rejected: surrounding registers
cannot internally pipeline a multiplier or other indivisible operator.

All operations in a generated CFU are padded to the same response latency,
reported in `cfu_rtl.json`, alongside normalized configuration, per-operation
stage assignments and pipeline register-bit counts. Stage zero computes before
the accepting edge; a one-stage design has the original one-cycle response.
A three-stage design produces its response at the third edge counting the
accepting edge as the first. Reported latency excludes response backpressure.

The interface allows one operation in flight. Inputs and function ID may change
after acceptance without affecting that operation. Commands stall during
computation; responses remain stable until accepted. Reset cancels pending work.
At completion, a ready consumer permits another command at the following edge;
the minimum command initiation interval equals the reported response latency.
Internal datapath registers run freely; they are not reset or clock-gated, and
are ignored until an accepted operation reaches its result stage.

This option changes hardware timing, not instruction encoding or mathematical
semantics. It does not add compiler sequences, 3+ inputs, split-phase execution,
or automatic pipeline-aware selection costs. Existing fake-HLS/ISS selection
costs do not model the added latency. Pipelining at an unchanged system clock
usually increases cycles; any clock-frequency or execution-time benefit needs
actual synthesis and benchmark measurements. If all operations fit the budget,
no internal pipeline registers or multi-cycle controller are added.

Run the generated-RTL protocol and arithmetic regressions with Icarus Verilog:

```bash
source scripts/env.sh
python -m pytest isaac-toolkit/tests/unit-tests/backend/test_cfu_pipeline.py -q
```

## Experimental three/four-input instruction sequences

The separate `isaac_toolkit.generate.hardware.cfu_sequence` target emits pure
three/four-input operations using an explicit two-instruction protocol:

| Phase | rs1 | rs2 | rd | Effect |
|---|---|---|---|---|
| Prepare F | input 0 | input 1 | x0 | Store operands and tag; acknowledge zero |
| Execute F, three inputs | input 2 | x0 | result | Compute F and consume preparation |
| Execute F, four inputs | input 2 | input 3 | result | Compute F and consume preparation |

Each operation has distinct prepare/execute function IDs. One shared preparation
slot means a subsequent preparation replaces both stored operands and the tag.
Any recognized execute consumes that slot, including mismatched-tag execution.
A missing/mismatched preparation returns `0xBAD0CF00` immediately and sets the
internal sticky `protocol_error` diagnostic (visible in RTL simulation, cleared
by reset). This is not an architectural exception or a unique error channel:
a legitimate result can have the same bit pattern. Unknown function IDs return
zero and preserve preparation. Reset discards preparation and pending execution.

Prepare has one-cycle response latency. Successful execute uses the optional
weighted pipeline and its reported latency, with all selected operations padded
to the same number of stages. Invalid execute acknowledges an error in one cycle.
Commands stall during computation or blocked responses. Both prepare and execute
produce one response; writing the prepare result to x0 does not remove that
handshake. Internal pipeline registers retain each accepted operation's operands.

**Single context only:** interrupt handlers and other execution contexts must not
use this CFU. Compiler adjacency cannot prevent interrupt-time corruption of the
preparation slot. The generated combined C wrapper emits both instructions in
one volatile inline-assembly block with a memory clobber. It does not disable
interrupts or implement CFU state save/restore. Separate `_prepare` and `_execute`
wrappers are also available for explicit protocol use; callers own sequencing.

This target expects a standard candidate index whose `EncodingPolicy` is
`cfu_sequence`, with three/four GPR IN operands and one GPR OUT operand. The
original operand order defines input 0 through input 3. Its pure typed trees use
the existing arithmetic/logic/shift lowering; loads, stores, branches, tied
operands, immediates and other unsupported operations remain rejected. Semantic
CoreDSL can describe all inputs, but is not encoded as one physical instruction.

```bash
source scripts/env.sh
python -m isaac_toolkit.generate.hardware.cfu_sequence \
  --index /path/to/sequence-index.yml \
  --manifest /path/to/sequence-manifest.json \
  --output /path/to/generated-sequence-cfu --allocate
```

Add `--pipeline-config` to enable weighted placement. `--allocate` permits new
IDs; omit it to require reuse of an existing allocation. Each operation consumes
two of the 1024 function IDs. The separate manifest binds operand order, semantic
source and tree hashes, and never reinterprets an ordinary CFU ledger. Filtered
sets retain their IDs. Output includes `cfu.sv`, `cfu_sequences.h`, a manifest
snapshot and `cfu_sequence_rtl.json`. The disassembly verifier understands both
manifest policies and checks preparation's rd=x0 and three-input execute's rs2=x0.
The RTL ignores those unused fields; generated software emits their canonical
zero encoding.

This is the step-3 hardware/protocol implementation. The ordinary discovery/query,
ETISS encoding and `demo_cfu` compiler path still target up to two inputs.
Automatic Seal5 matching, pseudo-instruction expansion, state dependencies in
compiler scheduling, and sequence-aware selection costs remain subsequent work.
It is not yet a transparent three/four-input extension of the automatic flow.

To build fresh firmware and evaluate the full pinned VexRiscv SoC in one-, two-,
and three-stage execute modes:

```bash
source scripts/env.sh
python scripts/cfu_sequence_evaluate.py \
  --root /path/to/pinned/CFU-Playground --output /tmp/new-cfu-sequence-evaluation
```

This uses two explicit fused-DAG examples and inline-assembly wrappers, not Seal5
selection patterns. Each mode must pass 390 firmware checks. RTL regressions also
cover reset cancellation, backpressure, operand changes after acceptance, unknown
functions and sticky diagnostics. Run them with:

```bash
source reports/f4pga-integration-20261112/runtime-env.sh  # pinned Yosys, if installed here
source scripts/env.sh
python -m pytest isaac-toolkit/tests/unit-tests/backend/test_cfu_sequence.py -q
```

### Sequence benefit accounting and program evaluation

A sequence consumes **two physical instructions per logical invocation**. New ISE
names tables carry `instructions_per_invocation`; generated sequence targets also
write an annotated `sequence_index.yml`. Existing one-instruction tables default
to one. The `cfu_sequence` policy enforces two and rejects contradictory metadata.

Utilization reports distinguish execution/invocation `count` from
`emitted_instruction_count`. Preparation traces use `<operation>.prepare`, while
execute traces retain the logical operation name. Estimated instruction savings
are `invocations * num_fused_instrs - emitted_instruction_count`, charging all
preparations, including unused replacements. Per-function counts retain both
phases. An unpaired dynamic execute histogram is rejected instead of assuming free input
transfer. These are structural instruction estimates, not measured runtime gains.

The `instructions_per_invocation` field survives count/utilization aggregation
without being summed across programs. Sequence score/count annotations reject
legacy CSVs lacking the two-instruction cost. Negative/zero net savings remain
visible in reports and cannot become positive selection benefit. Encoding analysis
charges two function IDs per sequence. Selection now applies encoding cost linearly
with the requested coefficient; the previous implementation accidentally squared
the per-instruction encoding cost by shadowing that coefficient.

Measured instruction counts already include both phases and must not be charged
again. Per-instruction annotations now expose `instruction_reduction_rel` separately
from `runtime_reduction_rel`. Sequence runtime annotations require measured relative
cycle counts (`Run Cycles (rel.)` or `Cycles (rel.)`); instruction counts alone
leave runtime unavailable. Existing single-instruction instruction-count proxies
are explicitly labelled `runtime_metric_basis: instruction_count_proxy`.

For measured program results, use:

```bash
python -m isaac_toolkit.utils.annotate_sequence_measurements /path/to/index.yml \
  --measurements /path/to/results.json --output /path/to/annotated-index.yml
```

The JSON contains one `baseline` row and validated variant rows with `cycles`,
`instructions`, `operations` (logical names), and optional `pipeline`. Runtime
reduction derives from cycles at the same clock. Candidate-set improvements stay
set-scoped; only isolated, unpipelined measurements produce individual measured
candidate gains. Estimates and measurements use distinct metric names.

A reproducible program-level experiment manually inserts three-input SHA-256
Choice/Majority and a four-input **partial round** expression into Embench's full
`nettle-sha256` benchmark:

```bash
source scripts/env.sh
python scripts/cfu_sequence_benchmark.py \
  --root /path/to/pinned/CFU-Playground --output /tmp/new-cfu-sha256-evaluation
```

It retains the original 475 benchmark repetitions and checks the complete 32-byte
digest (strengthening the upstream eight-byte check). It compares baseline,
individual three/four-input operations, their combination, and a pipelined
combination on the full VexRiscv SoC. All variants use identical freestanding
memory helpers. This tests runtime with the two-instruction transfer cost present;
it does not implement automatic Seal5 matching or establish physical timing.

The SHA experiment also includes a conventional two-input, one-instruction control
for `h + Sigma1(e)`, leaving Choice and Majority native. This checks whether the
larger four-input sequence helps beyond that particular one-word CFU, without
claiming it is the best possible two-input instruction set.

A generated multiply/add instruction provides a concrete case where the full SoC's critical functional path is in the CFU. Pipelining makes it feasible at 50 and 75 MHz, while the non-pipelined implementation fails even at 50 MHz. Both fail at 100 MHz with the current pipeline configuration. This is a diagnostic DAG built from existing RV32 instructions, not a mined application candidate or a demonstrated program-level runtime improvement.

The instruction has two register inputs, one register output, and three dependent `MUL` operations with two intervening `ADD` operations:

```text
t0 = mul32(a, b)
t1 = mul32(add32(t0, a), b)
result = mul32(add32(t1, a), b)
```

Every operation wraps to 32 bits, matching the low-word RV32 multiplication and addition semantics. The instruction is named `MUL_MADD_CHAIN3` and uses the ordinary one-word CFU encoding, not a prepare/execute sequence. It represents five native instructions. The non-pipelined response latency is one cycle; the pipelined response latency is three cycles. Pipeline configuration is `stage_budget: 4`, `weights: {MUL: 3}`, with default weight one. Its first two stages each group a multiply and add, and its final stage contains the last multiply. Cuts occur only between instruction operations.

| MHz | Non-pipelined WNS, ns | Pipelined WNS, ns | Non-pipelined functional slack, ns | Pipelined functional slack, ns |
|---:|---:|---:|---:|---:|
| 50 | −3.071, fail | +1.246, pass | −3.071 | +4.762 |
| 75 | −9.753, fail | +1.246, pass | −9.753 | +1.495 |
| 100 | −12.923, fail | −0.939, fail | −12.923 | −0.939 |

All three requested clock frequencies are implemented exactly, to the report's precision. Functional slack excludes the fixed 2 ns reset-synchronizer max-delay path. That exception determines the aggregate positive WNS in the passing pipelined runs, while the worst clock-period-dependent functional path remains inside the CFU.

At 100 MHz, the non-pipelined worst path starts at `VexRiscv/decode_to_execute_RS1_reg[1]_replica` and ends at `Cfu/op0.v4/B[14]`, a DSP48E1 pin. Its report lists 19.143 ns data-path delay and 17 logic levels, including three DSP48E1 cells and ten CARRY4 cells. This identifies an arithmetic CFU datapath limitation, rather than inferring one solely from operator names or a CFU endpoint. The CPU-to-CFU interface and routing contribute to the reported full path.

At 75 MHz, the pipelined worst functional path starts at the CPU operand register and ends at `Cfu/op0.v2/B[13]`, with 1.495 ns positive slack. At 100 MHz, the pipelined worst path ends at `Cfu/op0.v2_carry__2_i_1_psdsp_2/D` and fails by 0.939 ns. Pipelining therefore substantially shortens the critical path, but this three-stage schedule does not meet 100 MHz. This does not establish an unavoidable single-multiply limit: tighter cuts, different operation weights, more stages, internal multiplier pipelining, or implementation changes have not been evaluated here. The passing 75 MHz point is not a measured maximum frequency; the interval above it is not refined in this experiment.

Every full SoC uses 13 DSPs and 41 block-RAM tiles. At 75 MHz the non-pipelined / pipelined whole-design totals are 2,744 / 2,728 LUTs and 2,232 / 2,189 FFs. These totals include Vivado optimization and register absorption into DSPs, plus CPU implementation differences; they are not isolated CFU register counts. Synthesis/placement optimization at different constraints also means slack need not vary monotonically with frequency.

Both generated RTL variants pass 260 independently calculated input vectors, including zero, high-bit values, signed-looking bit patterns, wraparound, and seeded random operands. The RTL test checks exact response latency, changes input buses while the pipeline is busy, and holds responses under backpressure. The CoreDSL, trusted generated tree, encoding manifest, pipeline schedule, SystemVerilog, testbench, and simulation result/hash are preserved in `probe/`. This is standalone RTL simulation, not program execution on the full CPU.

The timing builds instantiate the generated CFU in the complete pinned CFU-Playground VexRiscv Arty A7-100T SoC with the existing board-linked baseline ROM. The ROM is included to preserve the established board configuration; the arithmetic instructions are not executed for runtime measurement. All six routed reports have zero unclocked registers and unconstrained internal endpoints, and positive worst hold slack. The inherited board constraints still leave two input ports and one output port without I/O delays. No board access or programming took place, including for timing-failing images.

No performance annotation or utility score is inferred from these timing results. A program comparison would need the actual instruction occurrences, native multiplication costs, custom instruction issue/stall costs, the three-cycle response, and a verified clock for each implementation. A shorter clock period alone does not establish a runtime improvement. In contrast, the [SHA clock sweep](../cfu-clock-sweep-20261120/report.md) can use prior full-program measured cycle counts and finds no pipeline benefit from 50 through 100 MHz.

`DIV` / `REM` are currently rejected by the CFU RTL backend, even though the separate Longnail resource library contains divider entries. No divider was silently approximated or included in these results. Divider evaluation would first need explicit RV32 signed/unsigned semantics, divide-by-zero and signed-overflow behavior, matching operation weights, and functional RTL validation. A combinational divider would also remain indivisible under the present instruction-boundary stage-cut mechanism.

Reproduce without programming hardware:

```bash
source scripts/env.sh
python scripts/cfu_arithmetic_probe.py --output /tmp/cfu-arithmetic-probe
python scripts/cfu_arithmetic_timing.py \
  --root /tmp/isaac-cfu-playground-review --probe /tmp/cfu-arithmetic-probe \
  --firmware reports/cfu-sequence-fpga-20261120/baseline/firmware/firmware.bin \
  --vivado /nfs/tools/xilinx/Vivado/2024.1/bin/vivado \
  --output /tmp/cfu-arithmetic-timing --frequencies-mhz 50 75 100
```

`--multiplies` on the probe generator supports two to six dependent multiplies. The timing driver has no programming path. Each point retains synthesis/routed timing, utilization, route status, DRC, constraints, source hashes in build provenance, and extracted results. `summary.json` / `summary.csv` contain all six points. Absolute build and artifact paths in metadata describe the original run; regenerating the probe creates a new local index. The existing FPGA/disassembly regression suite also passes all 12 tests (`tests.log`).

For the current SHA-256 CFUs, the best tested operating point between 50 and 100 MHz is **100 MHz without pipelining**. Both variants meet routed timing at every tested point; no runtime crossover appears in this range. At 100 MHz the estimated program runtimes are 43.070 ms without pipelining and 44.257 ms with it. Pipelining increases cycles by 2.76%, and does not enable a higher tested frequency here.

| Requested MHz | Implemented MHz | Non-pipelined WNS, ns | Pipelined WNS, ns | Non-pipelined time, ms | Pipelined time, ms |
|---:|---:|---:|---:|---:|---:|
| 50 | 50.000 | 1.236 | 1.236 | 86.140 | 88.515 |
| 60 | 60.000 | 1.213 | 1.244 | 71.783 | 73.762 |
| 70 | 69.565 | 1.248 | 1.248 | 61.913 | 63.620 |
| 80 | 80.000 | 1.249 | 1.218 | 53.837 | 55.322 |
| 85 | 84.211 | 0.950 | 0.941 | 51.145 | 52.555 |
| 90 | 90.000 | 1.056 | 0.352 | 47.856 | 49.175 |
| 95 | 94.118 | 0.848 | 0.481 | 45.762 | 47.023 |
| 100 | 100.000 | 0.515 | 0.637 | 43.070 | 44.257 |

![Runtime estimates and routed setup slack](clock-sweep.svg)

The 50 MHz results come from the previous [physical-board evaluation](../cfu-sequence-fpga-20261120/report.md). All higher-clock runtimes are estimates: the measured 4,306,997 / 4,425,736 program cycles divided by the implemented system frequency. No new FPGA programming or UART access took place. The same firmware images and CFU RTL were used throughout. The CSR register and memory maps were checked against the firmware's reference map. Firmware uses a fixed workload, independent of the system-clock constant; UART output is outside the measured region.

The PLL selects frequencies within its default tolerance. Consequently 70, 85, and 95 MHz requests produce the implemented frequencies shown above. The estimates use the implemented frequency reported by Vivado, rather than the request. Frequencies are rounded to the report's 0.001 MHz precision.

Every new point underwent fresh synthesis, placement, and routing with Vivado 2024.1 for the complete CFU-Playground VexRiscv Arty A7-100T SoC. Both variants have zero total negative setup slack, positive worst hold slack, zero unclocked registers, and zero unconstrained internal endpoints at all tested points. The inherited board constraints still report two inputs and one output without I/O delays. This establishes internal timing feasibility under these constraints, not complete external-interface timing coverage. Implementation generated output files locally; no programmer was invoked.

At 100 MHz the whole-SoC resources are 2,790 LUTs / 2,227 FFs without pipelining and 2,799 LUTs / 2,391 FFs with it. Both use 41 block-RAM tiles and four DSPs. The pipeline therefore adds nine LUTs and 164 FFs in this implementation. These are post-placement whole-design totals, not isolated CFU estimates.

The clock limit is not set by the SHA CFU in these runs. At 100 MHz the non-pipelined critical functional path runs from `VexRiscv/decode_to_execute_SRC1_CTRL_reg[1]` to an instruction-cache RAM address pin. The pipelined critical path runs from a decode instruction register to the instruction-fetch PC register's reset pin. At lower frequencies, the worst aggregate slack can instead be the fixed 2 ns reset-synchronizer maximum-delay constraint. The analysis retains the worst reported functional setup path separately, excluding that fixed max-delay exception. It does not estimate Fmax from aggregate WNS.

Placement and routing are repeated at each constraint, so slack need not decrease monotonically with frequency. This is one implementation run per point with the existing default strategy, not a multi-seed robustness study. The 100 MHz recommendation is the fastest feasible point tested in the requested interval; no maximum-frequency claim beyond 100 MHz is made. A different program or CFU may have a different optimum. Arithmetic CFU-critical probes are documented in [the companion experiment](../cfu-arithmetic-critical-path-20261120/report.md).

Reproduce the sweep with the pinned CFU-Playground checkout and the archived board evaluation:

```bash
source scripts/env.sh
python scripts/cfu_clock_sweep.py \
  --root /tmp/isaac-cfu-playground-review \
  --reference reports/cfu-sequence-fpga-20261120 \
  --output /tmp/cfu-clock-sweep --vivado /nfs/tools/xilinx/Vivado/2024.1/bin/vivado \
  --frequencies-mhz 60 70 80 85 90 95 100
MPLCONFIGDIR=/tmp/isaac-matplotlib python scripts/cfu_clock_sweep_report.py \
  --sweep /tmp/cfu-clock-sweep --reference reports/cfu-sequence-fpga-20261120 \
  --output /tmp/cfu-clock-report
```

The scripts contain no hardware-programming path. Each point preserves routed and synthesis timing reports, utilization, route status, DRC, constraints, build provenance, source hashes, and extracted results. `summary.json` / `summary.csv` hold all sixteen points, including the reference pair. `clock-sweep.svg` and `.png` are standalone plots. Build metadata retains original absolute output paths; bitstreams are intentionally not part of this synthesis-only evidence bundle. `SHA256SUMS.json` covers the archived evidence.

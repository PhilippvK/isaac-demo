The generated three/four-input CFUs work on the physical Arty A7-100T with VexRiscv/CFU-Playground. All five images pass the complete 32-byte SHA-256 digest check. Hardware cycle and retired-instruction counts exactly reproduce the earlier full-SoC simulations, including both instructions of every prepare/execute sequence.

| Image | Board cycles | Instructions | Cycle saving | Time at 50 MHz | LUTs | FFs | Routed WNS |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline | 7,200,241 | 3,982,467 | — | 144.005 ms | 2,780 | 2,225 | 1.236 ns |
| One-word two-input control | 5,218,671 | 3,365,917 | 27.52% | 104.373 ms | 2,655 | 2,155 | 1.246 ns |
| Four-input partial round | 4,618,944 | 3,169,267 | 35.85% | 92.379 ms | 2,780 | 2,225 | 1.236 ns |
| Combined sequences | 4,306,997 | 3,041,017 | 40.18% | 86.140 ms | 2,780 | 2,225 | 1.236 ns |
| Combined, pipelined | 4,425,736 | 3,041,017 | 38.53% | 88.515 ms | 2,795 | 2,388 | 1.236 ns |

All images meet the constrained 50 MHz system clock, with zero total negative slack and positive hold slack. Each uses 41 block-RAM tiles and four DSPs. Resource figures are whole-SoC post-placement values; timing is post-route. There are zero unclocked registers, unconstrained internal endpoints, combinational loops, or latch loops. The board constraints leave two inputs and one output without I/O delays; this is not a claim of complete external-interface timing coverage or maximum achievable frequency.

The pipelined combined implementation adds 15 LUTs and 163 FFs, and takes 2.76% more cycles than the non-pipelined combined implementation. Both meet 50 MHz with the same worst setup slack, so this experiment demonstrates no clock or runtime benefit from pipelining. A higher-frequency sweep would be a separate experiment. The four-input partial round takes 11.49% fewer cycles than this particular one-word control; this does not establish the best possible two-input instruction set.

The baseline uses the same CFU-enabled CPU and sequence RTL as the non-pipelined sequence images, with firmware executing no CFU instructions. This isolates the software runtime comparison. Consequently its LUT/FF figures are not a native CPU area baseline or an estimate of CFU area overhead. The sequence images all provide the same three operations, including unused operations; the two-input control provides only its own operation. Synthesis can move/combine logic across hierarchy boundaries, so hierarchy attribution is retained as evidence, rather than presented as standalone CFU cost.

The workload is the same 475 repetitions of Embench nettle-sha256 as [the simulation evaluation](../cfu-sequence-runtime-20261120/report.md). Digest verification and UART reporting run outside the measured region. `SHA_ROUND4` computes only `h + Sigma1(e) + Choice(e,f,g)`, not a complete SHA-256 round. The combined program also uses the majority sequence. Calls are manually integrated C wrappers; automatic Seal5 sequence selection remains future work. Prepared operands remain single-context state, so these measurements use bare-metal execution without interrupt/task use of the CFU.

Firmware was freshly linked against each Arty CSR map, with 128 KiB ROM and 128 KiB integrated RAM. Vivado 2024.1 generated the images for `xc7a100tcsg324-1`; CFU-Playground and dependency revisions are recorded in each build JSON. Board serial `210319C08AE1` was selected explicitly. Programming wrote volatile FPGA configuration only. UART capture acknowledged a buffer flush at the programming boundary before Vivado was allowed to configure the device. Every hardware report records the programmed bitstream hash, successful programming return code, digest pass, and counters.

The integration is in `scripts/cfu_sequence_fpga.py`. From an initialized workspace:

```bash
source scripts/env.sh
python scripts/cfu_sequence_benchmark.py \
  --root /tmp/isaac-cfu-playground-review --output /tmp/sha256-evaluation
python scripts/cfu_sequence_fpga.py \
  --root /tmp/isaac-cfu-playground-review \
  --evaluation /tmp/sha256-evaluation --output /tmp/sha256-fpga \
  --vivado /nfs/tools/xilinx/Vivado/2024.1/bin/vivado --build
python scripts/cfu_sequence_fpga.py \
  --root /tmp/isaac-cfu-playground-review \
  --evaluation /tmp/sha256-evaluation --output /tmp/sha256-fpga \
  --vivado /nfs/tools/xilinx/Vivado/2024.1/bin/vivado \
  --run-hardware --board-serial 210319C08AE1 \
  --port /dev/serial/by-id/usb-Digilent_Digilent_USB_Device_210319C08AE1-if01-port0 \
  --uart-container python:3.12-bookworm
```

`--run-hardware` checks completed-build provenance, every recorded output hash, and internal timing coverage before programming. It can be combined with `--build`. `--variants` limits the set. The UART container uses an existing Python image, an explicit device, the invoking UID, and the device group. The CFU and other Arty runners now share the same board lock. A PTY test exercises real buffer flushing and acknowledgments; a tamper test checks rejection before programming. The focused suite passes 12 tests (`tests.log`). The final integrated driver was also exercised on the pipelined image.

Each variant directory preserves compressed bitstream, generated CFU RTL, board CSR map, firmware ELF/binary and build provenance, routed timing/utilization/DRC reports, constraints, programming Tcl/log, and UART evidence. Build records retain original absolute paths. The `.bit.gz` archives decompress to the exact hashes recorded by the hardware runs. Benchmark sources and sequence allocation manifests are in the linked simulation evidence. `results.json` and `results.csv` contain measured results; a successful UART digest check is required for every row.

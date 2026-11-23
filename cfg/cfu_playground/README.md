# Timing-guided CFU pipelines

`CFU_AUTO_PIPELINE=1` opts the FPGA synthesis flow into feedback-based pipeline
trials. The default remains the existing non-pipelined export. Explicit manual
pipelining with `CFU_PIPELINE_CONFIG` remains available and is mutually exclusive
with automatic trials.

```bash
source scripts/env.sh
export CFU_PLAYGROUND_DIR=/path/to/pinned/CFU-Playground
export CFU_VIVADO=/path/to/vivado
export CFU_RUNNER=fpga
export CFU_SYNTHESIZE_ONLY=1
export CFU_CLOCK_HZ=75000000
export CFU_AUTO_PIPELINE=1
bash scripts/flow_cfu.sh /path/to/embench_iot/benchmark/run
```

This builds the unpipelined design first and inspects its routed timing. The gate
requires timing pressure on a reported critical functional path that contains
combinational cells in generated `Cfu/opN` datapath logic. It does not infer a
CFU bottleneck from an endpoint or net name. Clock-tree cells, fixed max-delay
reset exceptions, hold paths, and CFU controller-only paths do not count.

By default a trial is needed only when functional setup slack is negative.
`CFU_AUTO_PIPELINE_MINIMUM_SLACK_NS` can request positive functional headroom.
The default critical-path window is 0.05 ns: tied CPU/cache paths prevent a trial.
Other reported non-CFU paths below the target margin also prevent a trial,
because stages in the CFU cannot repair them. Unknown report formats, incomplete
internal timing coverage, hold failures, and pulse-width failures skip trials.

Only after the gate permits a trial does the flow read a pipeline configuration
and generate staged RTL. The default is stage budget four, multiply weight three,
and other-operation weight one. `CFU_AUTO_PIPELINE_CONFIG` overrides it with a
weighted YAML file. If no additional stages are inserted, synthesis is skipped
for that trial. Otherwise the candidate is routed again. Selection requires all
reported timing constraints to pass and the requested functional margin to be
met. Among acceptable candidates the driver prefers the lowest response latency.
No timing-failing candidate is selected.

Automatic mode is currently restricted to `--runner fpga --synthesize-only`;
it does not program hardware. Its `auto_pipeline.json` records the input/build
hashes, gate reason, classified timing paths, attempted configurations, response
latencies, and selection. Generated RTL still needs functional verification
before execution. Timing eligibility is not a program-level speedup estimate:
extra execute cycles, instruction occurrence counts, and the implemented clock
must still be included in evaluation. Sequence prepare/execute costs are unchanged.

The standalone driver also supports uniform `cfu_sequence` candidate sets and
can reuse a completed baseline after verifying RTL/ROM hashes, requested clock,
CPU variant, tool versions/sources, dependency revisions, and every output hash:

```bash
python scripts/cfu_auto_pipeline.py \
  --root /path/to/pinned/CFU-Playground \
  --index /path/to/index.yml --manifest /path/to/manifest.json \
  --firmware /path/to/board-linked/firmware.bin \
  --vivado /path/to/vivado --clock-hz 75000000 \
  --output /tmp/cfu-auto-pipeline \
  --baseline-build /path/to/verified/board/build
```

Omit `--baseline-build` to build the unpipelined design. Repeat `--pipeline-config`
to try a finite list of configurations; no trial is generated when the gate
rejects pipelining. Existing explicit operand mappings and instruction encodings
are retained. Firmware must already match the Arty CSR/memory map.

To inspect a report without generating or implementing any hardware:

```bash
python -m isaac_toolkit.generate.hardware.cfu_timing \
  --report /path/to/digilent_arty_timing.rpt \
  --output /tmp/pipeline-decision.json
```

The adapter currently recognizes Vivado post-route timing summaries and generated
`Cfu/opN` hierarchies. It evaluates the paths present in the report (normally ten
per group), rather than claiming exhaustive path coverage. Aggressive hierarchy
flattening or another synthesis backend requires a suitable adapter; it does not
silently guess. Analysis of this limited path set is a heuristic, and each trial
is checked against fresh whole-design timing. This method inserts registers
between existing operations and does not pipeline inside an indivisible operator.

See [the validation report](../../reports/cfu-auto-pipeline-20261121/report.md)
for the SHA skip decision and the multiply-chain trial.

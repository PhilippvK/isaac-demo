# Program runtime benefit of multi-input CFUs — 2026-11-20

Three/four-input CFU sequences improve runtime in the tested full Embench
`nettle-sha256` program, even after paying for preparation and execution as two
separate instructions. These are complete VexRiscv/CFU-Playground SoC simulations,
not instruction-count-only projections. All seven variants pass verification of
the complete 32-byte SHA-256 digest.

## Measured program results

| Variant | CFU inputs / words per invocation | Cycles | Retired instructions | Cycle reduction vs baseline |
|---|---|---:|---:|---:|
| Native baseline | — | 7,200,241 | 3,982,467 | — |
| Choice | 3 / 2 | 7,066,283 | 3,955,867 | 1.86% |
| Majority | 3 / 2 | 6,894,403 | 3,892,217 | 4.25% |
| Partial round | 4 / 2 | 4,618,944 | 3,169,267 | 35.85% |
| Majority + partial round | 3 and 4 / 2 each | 4,306,997 | 3,041,017 | 40.18% |
| Same combination, two-stage execution | 3 and 4 / 2 each | 4,425,736 | 3,041,017 | 38.53% |
| Conventional one-word control: h + Sigma1(e) | 2 / 1 | 5,218,671 | 3,365,917 | 27.52% |

The four-input partial round uses **11.49% fewer cycles than the conventional
two-input control**, while both leave Majority native. Thus its benefit is not
explained solely by fusing the shift/rotate subexpression that already fits a
one-word CFU. This is one concrete two-input control, not a search for the best
possible complete two-input instruction set.

All comparisons assume the same clock. No place/route, FPGA execution, maximum
frequency or physical area/power result is claimed. The larger combinational
function might affect achievable frequency. The pipelined combination would need
about 2.76% higher clock frequency to break even with the unpipelined combination;
that is a conditional calculation from cycles, not a measured frequency gain.
One benchmark/input does not establish that every three/four-input ISE is useful.

## Exactly what was fused

The candidates are manually constructed pure RISC-V operation DAGs and manually
inserted into the program through the generated C wrappers. Automatic Seal5
matching/sequence expansion has not been implemented by this evaluation.

- `SHA_CH3`: `z ^ (x & (y ^ z))` — Choice; three primitive operations.
- `SHA_MAJ3`: `(x & y) ^ (z & (x ^ y))` — Majority; four operations.
- `SHA_ROUND4`: `h + Sigma1(e) + Choice(e,f,g)` — a **partial round**, not an entire
  SHA-256 round; sixteen operations including the primitive shift/OR rotations.
- `SHA_HSIGMA2`: `h + Sigma1(e)` — twelve operations, emitted as an ordinary
  one-instruction, two-input CFU for the control.

The combined configuration uses Majority and the partial round; it does not also
execute the standalone Choice candidate, because that behavior is already inside
the larger DAG. Measured improvements are not additive across overlapping DAGs.

The original 475 repetitions and the benchmark's 56-byte input are retained.
Freestanding memset/memcpy/exit helpers are identical across variants. The upstream
benchmark checks only its first eight digest bytes; this evaluation strengthens
all variants to check all 32 bytes outside the measured counter region. The
initial eight-byte runs and strengthened runs produced the same measured cycles.
The pipelined and unpipelined combination execute identical firmware binaries.
The existing single-context restriction applies; startup disables interrupts and
no other context uses this CFU. Counter regions include benchmark-call and counter-read overhead, excluding
initialization and result verification.

## Correct instruction accounting

The combined trace has 60,800 Majority and 60,800 partial-round invocations:
**121,600 logical operations, but 243,200 physical CFU instructions**. Every
execute has matching preparation. All 3,042,398 retired words/PCs in the complete
trace were validated against the firmware and manifest.

Structural savings now subtract both physical instructions:

| Candidate | Native graph operations | Emitted instructions | Estimated saving per invocation |
|---|---:|---:|---:|
| Choice | 3 | 2 | 1 |
| Majority | 4 | 2 | 2 |
| Partial round | 16 | 2 | 14 |

The combined-trace estimate is 972,800 instructions saved. Assuming one emitted
instruction would incorrectly add another 121,600. The measured benchmark-region
reduction is 941,450 instructions. The structural estimate is not the measured
baseline: compiler scheduling/register allocation/common-expression effects and
scope differences (full trace versus counter region) are not captured by simply
expanding fused graph sizes. Runtime reduction is separately measured from cycles.

The normal ISAAC reporting/annotation path was exercised on this trace, including
per-function counts for `_nettle_sha256_compress`, utilization scores, selection
annotations and measured program annotations. The [accounting](accounting) tables
retain preparation and execution counts and explicit per-invocation costs.
[annotated_index.yml](annotated_index.yml) preserves the final annotations.

## Toolkit changes

Toolkit commit `74b1364` implements the accounting changes. Parent implementation
commit `f797cc8` supplies the benchmark/reproduction flow. The changes include:

- Explicit `instructions_per_invocation` metadata (two for `cfu_sequence`, one for
  existing instructions), graph-savings annotations and generated sequence indexes.
- Static/dynamic reports based on `invocations * num_fused_instrs - emitted_count`.
  Preparation is not another logical invocation; unused replacements are charged.
  Dynamic histograms with insufficient preparations and traces with mismatched
  preparation/execution are rejected. Static sites may share a preparation across
  mutually exclusive execution sites and are charged by their actual word count.
- Cost metadata retained across program aggregation without summing it. Sequence
  annotations reject stale single-instruction count/utilization reports and
  single-ID encoding scores. Negative savings remain visible and yield no positive
  selection benefit. Each sequence reserves two function IDs.
- Encoding selection cost now applied linearly using its coefficient. The old
  implementation shadowed the coefficient and accidentally squared encoding cost.
  This correction can change existing selection scores too.
- Measured instruction reduction separated from cycle/runtime reduction. Sequence
  runtime annotations require cycles; old one-instruction instruction proxies are
  explicitly labelled. Measured counters already include both phases and are not
  charged a second time.
- Candidate-set measurements remain set-scoped. Individual measured gains are
  assigned only for isolated, unpipelined experiments, rather than attributing the
  combined gain to every candidate. Structural utility and measured runtime retain
  distinct field names and provenance.

The focused suite passes **55 tests**. Subsequent histogram/trace hardening passes
14 targeted tests, and the full program trace passes the final preparation-order
validation. Both generated SHA sequence CFUs pass pinned Yosys structural checks
and regenerate exactly. Source/tool provenance is in [toolchain.json](toolchain.json).

## Reproduction and retained evidence

With the ISAAC environment, local LLVM/GNU compilers and pinned CFU-Playground:

```bash
source scripts/env.sh
python scripts/cfu_sequence_benchmark.py \
  --root /path/to/pinned/CFU-Playground --output /tmp/new-sha-sequence-evaluation
```

This builds all seven variants, compiles fresh firmware, audits encoding, runs
full SoC simulations and emits normal ISAAC cost/selection/measurement annotations.
It uses VexRiscv `full+cfu+debug` with CFU-Playground revision
`7f8ec4147b39db98534f8a10f9ddb1c26aca5648`; dependency revisions are in the invocation
JSON files. Selection annotations from the combined trace correctly assign no
utilization to the unused standalone Choice operation; its isolated measured
program gain remains available separately.

[results.json](results.json) and [compare.csv](compare.csv) contain measured metrics.
Each variant retains source, firmware ELF/binary/disassembly, build commands,
encoding audits and simulation logs/invocations. The combined retirement trace is
compressed under [combined/sim](combined/sim). The two-input control retains its
separate ordinary CFU manifest/index and RTL. Candidate indexes contain historical
or report-relative artifact paths; resolve paths against their source location
before direct generator use. Pickles are trusted local generation artifacts.
[sha256.json](sha256.json) covers retained files except itself.

Optional semantic naming remains separate future work. The prototype name
`SHA_ROUND4` above is explicitly a partial round and should not be treated as a
machine-verified claim that it implements the entire SHA-256 round.

# Adjacency build observability benchmark results

**Status: the initial 35-run series is complete; the bounded disabled-mode follow-up and recording audit are pending.**
All initial runs passed duration, output, event-gate and cleanup checks. INFO and complete custom diagnostics meet their
provisional targets under the paired interval model. The disabled-mode estimate is favorable, but its interval crosses
the strict 1% target; the fixed follow-up below addresses this uncertainty without excluding any initial result.

The experiment measures construction of an adjacency candidate over a reused deterministic LMDB fixture. It compares
the original production implementation with the instrumented implementation using the same common test-harness source.
The [specification](specification.md) defines the provisional targets; the [validation report](validation.md) records
functional verification; the [operator guide](operator-guide.md) describes the event semantics and capture workflow.

## Recorded protocol

The authoritative settings are `benchmark-acceptance/comparison-settings.json` in the implementation workspace. Each
arm also retains its exact argument vector in `round-XX-ARM-command.json`. The measured production and tooling checkpoint
is fixed even if this report is completed in a later documentation commit.

| Setting | Recorded value |
| --- | --- |
| Original production revision | `68799c9526893999a6b97cd6bbd8477039ed4da8` |
| Instrumented production/tooling revision | `5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf` |
| JDK | Temurin Java `25.0.5+8-LTS` |
| Runner platform | `Linux-6.18.64-x86_64-with-glibc2.41` |
| JVM heap | `-Xms1g -Xmx2g`; maximum heap 2,147,483,648 bytes |
| Reported processor setting | `-XX:ActiveProcessorCount=2` |
| Native access | `--enable-native-access=ALL-UNNAMED` |
| Configured build workers | 1 |
| Adjacency account budget | 4,294,967,296 bytes |
| Input | 75,000,000 statements; `uniqueRows`; fixture version 1 |
| LMDB indexes | `spoc,posc` |
| Derived node-predicate projection | `ALL_PLANES`, requested explicitly with `--projection all` |
| Process isolation | A separate JVM for every arm |
| Warmup | One complete real construction in the same JVM immediately before the measured construction |
| Cache preparation | Reused fixture and a warmup construction; no OS cache eviction or guaranteed-residency claim |
| Repetition | Five interleaved blocks containing seven arms each: 35 measured constructions and 35 warmups |
| Minimum measured duration | 30 seconds for every individual timed construction |
| Per-arm process deadline | 300 seconds, including JVM startup, warmup, construction, verification and teardown |
| Failed/interrupted child cleanup | Send termination to the controller's own child, allow ten seconds, then kill if needed |

No Maven build, fixture loading, compression, or competing benchmark is part of the planned acceptance measurement
period. Both production classpaths remain fixed throughout the series. This controls scheduled work in this workspace;
it does not establish exclusive ownership of the host, a dedicated cgroup, a fixed CPU frequency, or a physical CPU pin.

### Input identity and shape

The input SHA-256 is:

```text
3627115bf38f64cc19cafc56afda2e9d95b69f78e7c7b6176dc3b1969ee85880
```

The recorded fixture-manifest SHA-256 is:

```text
c31c4813214ae55926f62f2d8e38dbe099190020fad5544f27136961395e723e
```

The [common harness](../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyObservabilityBenchmark.java)
creates raw URI IDs deterministically. For zero-based row `i`, subject payload is `1000 + i`, predicate payload is
`1 + i % 16`, and object payload is `1000000 + 37 * i`. Every fourth row uses the default context; the remaining rows
use URI context payloads 101, 102 and 103. Statement kind follows blocks of 64 rows: `(i / 64 & 7) != 0` is explicit,
with the other block inferred. Consequently, the fixture has sixteen predicates, mixed statement kinds, default and
named contexts, one subject per statement, and one object per statement. Context is correlated with predicate in this
shape; it is not an independent randomized distribution. Loading commits every 250,000 statements, outside timing.

The input digest covers the generated subject, predicate, object, context and explicit/inferred marker, encoded as
little-endian longs in load order. The fixture manifest is written only after loading closes the store. A subsequent
arm reopens that fixture and verifies its statement count, index configuration, distribution and fixture version.
The index uses raw IDs, so lexical value loading/resolution is outside the workload.

The settings file records these source identities:

| Source | SHA-256 |
| --- | --- |
| Common construction harness | `fc61edd3e5e8912c9861091510fe62f66e97f900fcb481657ffc70ae9f33ceb6` |
| Instrumented adapter | `7a95ea7ddf69ea50c0b6c518fdf0fab223b712146c428ee7dd1a15e930d50b41` |
| Comparison driver | `884c759480dfc815a65ba17291f09859123eb12067cdcec7c019cec8e06aaf0d` |

## Arms and matching controls

The [comparison driver](../../scripts/run-adjacency-observability-comparison.py) compiles the common harness separately
against the original and current production classpaths. The current adapter passes the observation context through the
new package-private overloads. The original control calls the existing API in the unmodified production revision.

| Arm | Production | Build INFO | Ordinary JFR | Custom events | Comparison control |
| --- | --- | --- | --- | --- | --- |
| `original-disabled` | Original | Off | Off | None | Original reference |
| `disabled` | Current | Off | Off | None | `original-disabled` in the same block |
| `info` | Current | On | Off | None | `original-disabled` in the same block |
| `control` | Current | On | On | None | Recording reference |
| `sample` | Current | On | On | Build sample | `control` in the same block |
| `pressure` | Current | On | On | Pressure sample | `control` in the same block |
| `all` | Current | On | On | Build sample, pressure sample and slow work | `control` in the same block |

Build INFO is enabled for `LmdbAdjacencyBuildTelemetry`, `LmdbAdjacencyMemoryAccount`,
`LmdbAdjacencyTripleStoreScanner` and `LmdbDirectAdjacencyStore`; the root logger remains at ERROR. Thus INFO here denotes
the selected adjacency-build logging channels, rather than every application logger. The INFO comparison includes the
instrumentation and logging cost relative to the original disabled reference. The complete-diagnostic comparison
measures the incremental custom-event and polling cost over current production with the same INFO and ordinary JFR
settings. It does not include the cost of first enabling general-purpose JFR.

Every recording arm uses **JDK default minus environment/property/process/launch snapshots**. Before recording starts,
the harness disables `jdk.InitialEnvironmentVariable`, `jdk.InitialSystemProperty`, `jdk.JVMInformation` and
`jdk.SystemProcess`. Other default settings remain identical across `control`, `sample`, `pressure` and `all`. Custom
events have stack traces disabled. The safe seven-arm smoke verified zero occurrences of all four excluded event types
in each of its four recordings by inspecting event counts only. Earlier default-JFR calibration/smoke recordings are
private and excluded from published evidence.

### Interleaving

The order below is stored in the settings file. Rotation and alternate reversal reduce a fixed first/last-arm advantage.
The control measured in a block is shared by that block's applicable comparisons; this is five paired blocks per
comparison, rather than a fresh control process before every treatment.

| Block | Execution order |
| --- | --- |
| 1 | `original-disabled`, `disabled`, `info`, `control`, `sample`, `pressure`, `all` |
| 2 | `control`, `all`, `pressure`, `sample`, `original-disabled`, `info`, `disabled` |
| 3 | `info`, `original-disabled`, `disabled`, `pressure`, `all`, `control`, `sample` |
| 4 | `pressure`, `sample`, `control`, `all`, `info`, `disabled`, `original-disabled` |
| 5 | `disabled`, `info`, `original-disabled`, `control`, `sample`, `pressure`, `all` |

## Timing, allocation, output and release boundaries

Fixture loading and JVM startup precede the timed unit. Each JVM performs one warmup with its own arm's settings and
releases that candidate. Recording arms enable the same recording gates during warmup, then stop and close that warmup
recording without dumping it. They start a fresh recording for the measured construction. Consequently, the measured
attempt has a separate recording and active observation period, while initial event/provider initialization may already
have occurred during warmup; this is not a measurement of first-ever diagnostic use in a JVM.

After starting the measured recording where requested, the harness reads the total-allocation baseline followed by the
main-thread baseline and takes a monotonic start time. Timing ends when construction returns the private candidate. It
reads the main-thread allocation endpoint before the total-allocation endpoint, so the total window contains the
main-thread window. Recording stop/dump, correctness checks, canonical hashing, teardown and JSON output follow the
timing/allocation endpoint.

The timed unit includes source-family opening and pinning, base construction, the requested projection, and the
instrumented adapter's construction-return observation. It does not exercise an applier replay backlog or the actual
publication transition. The adapter records `CANCELLED` / `BENCHMARK_PRIVATE_CANDIDATE` when construction returns its
private candidate. Hashing and candidate close occur afterward. The [real-store publication example](examples/store-publication/README.md)
and lifecycle tests separately verify `PUBLISHED` and discard/cancel ownership.

Output hashing uses `canonicalHashVersion=2`. It covers every primary plane, raw predicate, row key, row cardinality,
neighbor and context, followed by every actual projection membership. Projection lookup walks the unsigned union of
the primary key domains and checks projection row counts, detecting omitted or extra projection rows without relying
on physical page addresses. Hashing is outside construction timing and reported separately as `canonicalHashNanos`.

After closing the index and source family, `Built.close()` requires the modeled account to be zero. A run is rejected
if its complete output hash, final modeled bytes, page/shard counts, primary native/modeled-Java bytes, pinned/admitted
readers, range counts or source-visit counts differ from the series reference, or if release is nonzero. Maximum
observed concurrency and scratch peak are reported separately. A requested projection that was refused by the budget
is also a failure, rather than an acceptable cheaper construction.

The driver rejects events from disabled custom gates. Build-sample modes must contain sample records even for short
builds. Applicable pressure and slow-work modes must contain those events for timed builds of at least thirty seconds.
Short smoke runs may legitimately finish before a pressure tick or slow-work threshold and are marked as incomplete
acceptance evidence. All acceptance arms must satisfy the thirty-second requirement individually.

`mainThreadAllocatedBytes` and `totalThreadAllocatedBytes` are Java thread-allocation deltas, not live heap or native
memory. `finalAccountBytes` and `peakAccountBytes` are modeled adjacency charges. `nativeBytes` and `modeledJavaBytes`
describe the primary CSF, while final account charges also include the projection and dictionaries. None of these is
process RSS, LMDB mmap residency, or a direct measurement of retained telemetry heap. The one-worker fixture avoids
terminated parallel readers in this comparison; total allocation includes other JVM-thread allocations within its
measurement window. Missing allocation measurements must remain unavailable rather than being treated as zero.

## Preliminary calibration and fixture selection

These runs selected a real construction large enough to exercise progress cadences. They are not members of the
acceptance series and do not estimate instrumentation overhead. All values below come from the retained calibration
JSON files named in the last column; each used the original production revision, one worker, and one warmup.

| Statements | Projection | Timed construction | Final modeled bytes | Released bytes | Calibration JSON |
| ---: | --- | ---: | ---: | ---: | --- |
| 50,000,000 | Disabled | 9.682723397 s | 438,556,712 | 0 | `benchmark-calibration-50m-unique.json` |
| 50,000,000 | Outgoing | 16.480003454 s | 542,072,128 | 0 | `benchmark-calibration-50m-projection.json` |
| 110,000,000 | Outgoing | 261.945852586 s | 1,192,472,560 | 0 | `benchmark-calibration-110m-projection.json` |
| 75,000,000 | All planes | 39.079099285 s | 1,024,596,128 | 0 | `benchmark-calibration-75m-all.json` |

The 75M all-plane configuration is a practical fit for this runner and exceeds the cadence target through real base and
projection work. It retains the same input across arms and introduces no artificial delay, processor throttling or
scheduling change. The finalization workload is larger than the default outgoing-only projection; conclusions must
retain that configuration qualifier. A warmup and a successful construction do not prove that every input page remains
resident throughout a later arm.

The 110M run exhibited a large nonlinear slowdown relative to the smaller calibrations. Working-set pressure is a
plausible explanation, but this was exploratory: there was no controlled dedicated-cgroup experiment, and known smoke
and archival activity overlapped part of the run. It is unsuitable as a quantitative paging or refault comparison. It
does not establish thrashing, identify an LMDB index as the cause, or justify changing read-ahead/admission policy.
The complete 110M fixture was preserved in an integrity-verified compressed archive before reclaiming its expanded
files. No acceptance conclusion uses its duration.

The 75M calibration independently verified a complete primary-plus-projection output SHA-256 of:

```text
560d38eec9d16aff7eda6603ed6a07dd8f25ecdfcd174a51698d331be5410388
```

Its metadata reports revision 0, one pinned/admitted/active reader, four planned and completed ranges, 150,000,000 source
visits, 146,528 primary pages, 931 primary shards, 656,798,976 primary native bytes, and 623,672 primary modeled-Java
bytes. Canonical verification took 21.258020700 seconds outside construction timing. These are calibration observations;
all 35 initial acceptance runs independently match these construction values and pass teardown parity. Earlier calibration allocation endpoints were
read in a slightly different order; their allocation values are not used to judge acceptance. The final harness uses
the containing allocation windows described above.

## Reproduction

Complete the repository's LMDB/dependency build and relevant verification in separate original and current checkouts
before starting measurements. Keep both compiled production classpaths unchanged for the whole series. Write each
checkout's `java.class.path` value from a passing `core/sail/lmdb/target/surefire-reports/TEST-*.xml` into a separate file.
Those classpaths include the compiled module classes, test dependencies and matching native LMDB library.

To regenerate the fixture through the supported launcher, run from the instrumented checkout with the same JDK:

```bash
fixture_dir=/absolute/path/to/benchmark-fixture-75m-unique
scripts/run-single-benchmark.sh --module core/sail/lmdb \
  --main-class org.eclipse.rdf4j.sail.lmdb.LmdbCsfStreamingBuildBenchmark \
  --jvm-arg -Xms1g --jvm-arg -Xmx2g --jvm-arg -XX:ActiveProcessorCount=2 \
  --jvm-arg --enable-native-access=ALL-UNNAMED \
  --main-arg --action --main-arg init \
  --main-arg --directory --main-arg "$fixture_dir" \
  --main-arg --statements --main-arg 75000000 \
  --main-arg --indexes --main-arg spoc,posc \
  --main-arg --distribution --main-arg uniqueRows \
  --main-arg --projection --main-arg all \
  --main-arg --workers --main-arg 1 \
  --main-arg --mode --main-arg disabled
```

Use an empty directory or the already completed matching fixture. The manifest must carry the input hash above. This
loading command is separate from the comparison and must finish before timed work begins. The comparison controller
uses the harness's own recording modes; do not add an independent startup or attach recording to the measured JVMs,
because effective JFR enablement would then include another recording's settings.

The acceptance invocation in the implementation workspace is:

```bash
python3 scripts/run-adjacency-observability-comparison.py \
  --java /workspace/scratch/d0a0e51b9386/toolchain/jdk-25.0.5+8/bin/java \
  --baseline-classpath-file ../baseline-classpath.txt \
  --current-classpath-file ../current-classpath.txt \
  --baseline-revision 68799c9526893999a6b97cd6bbd8477039ed4da8 \
  --current-revision 5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf \
  --fixture /workspace/scratch/fabc982db7ca/benchmark-fixture-75m-unique \
  --statements 75000000 --indexes spoc,posc --distribution uniqueRows --projection all \
  --workers 1 --budget 4294967296 --xms 1g --xmx 2g --processors 2 \
  --rounds 5 --minimum-seconds 30 --timeout-seconds 300 \
  --output /workspace/scratch/fabc982db7ca/benchmark-acceptance \
  > ../benchmark-acceptance-driver.log 2>&1
```

Substitute checkout-local paths on another machine and record its actual platform, JDK and limits. The driver compiles
the identical common source into separate baseline/current harness directories, records source hashes and exact
commands, and writes one result/log per arm plus a JFR file for recording arms. Reusing an output directory with
different settings is rejected. Completed result files can be reused only under the same settings; failed logs are
preserved. A timeout, output mismatch, gate mismatch or sub-thirty-second construction prevents completed acceptance.

## Initial 35-run acceptance results

All 35 required measured constructions completed. The shortest took **32.656 seconds**, exceeding the thirty-second
minimum. [benchmark-comparison.json](benchmark-comparison.json) retains every raw result and the original paired
summaries; [benchmark-runs.csv](benchmark-runs.csv) provides elapsed time, throughput, allocation, memory, event volume,
output identity and release fields. Event counts are blank for runs without a recording; recorded absent events are zero.
The table below reports construction seconds, excluding warmup, hashing and teardown.

| Arm | Block 1 | Block 2 | Block 3 | Block 4 | Block 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `original-disabled` | 39.362 | 34.193 | 34.724 | 34.675 | 34.195 |
| `disabled` | 33.540 | 32.796 | 33.220 | 33.072 | 34.137 |
| `info` | 33.584 | 32.866 | 32.928 | 33.733 | 34.055 |
| `control` | 33.137 | 33.256 | 34.374 | 33.846 | 33.682 |
| `sample` | 33.012 | 33.961 | 33.730 | 32.656 | 33.834 |
| `pressure` | 33.959 | 33.417 | 33.341 | 32.924 | 33.801 |
| `all` | 32.712 | 33.924 | 33.663 | 33.627 | 33.774 |

For block `i`, the paired throughput ratio is treatment throughput divided by its matching control throughput. Equal
input counts make this the control elapsed time divided by treatment elapsed time. A ratio below one indicates lower
throughput in the treatment. The driver reports all five ratios, their geometric mean, median and range, and a two-sided
95% Student-t interval on paired log ratios. With five blocks it uses four degrees of freedom and critical value 2.776.

These intervals assume approximately normal, independent block-level log ratios. They are per-comparison descriptive
intervals, not simultaneous guarantees across all comparisons. Shared controls, a small sample count, host activity and
cache/thermal drift limit inference. No outlier is silently excluded. Any repeated experiment must retain the initial
series and state the concrete ambiguity the repetition addresses.

| Comparison | Matching control | Provisional maximum throughput regression | Five paired ratios | Geometric mean / 95% interval | Assessment |
| --- | --- | --- | --- | --- | --- |
| `disabled` | `original-disabled` | 1% | 1.17361, 1.04259, 1.04528, 1.04849, 1.00170 | 1.06080 / [0.98529, 1.14210] | inconclusive |
| `info` | `original-disabled` | 2% | 1.17205, 1.04038, 1.05456, 1.02792, 1.00413 | 1.05826 / [0.98246, 1.13991] | within target under paired interval model |
| `sample` | `control` | No separate target | 1.00380, 0.97924, 1.01908, 1.03642, 0.99551 | 1.00662 / [0.97979, 1.03418] | no separate budget |
| `pressure` | `control` | No separate target | 0.97581, 0.99519, 1.03099, 1.02799, 0.99650 | 1.00507 / [0.97623, 1.03477] | no separate budget |
| `all` | `control` | 5% | 1.01301, 0.98031, 1.02112, 1.00649, 0.99729 | 1.00355 / [0.98418, 1.02330] | within target under paired interval model |

The driver's interval-based assessment is within target only if the entire ratio interval lies at or above
`1 - target`; an interval entirely below that threshold indicates a regression beyond the target. An overlapping
interval is inconclusive. Successful correctness/gate validation does not itself establish a performance pass.

## Predeclared disabled-diagnostics follow-up

After all five initial disabled and INFO pairs became available, the disabled comparison remained inconclusive under
the declared 1% regression threshold. Its geometric mean throughput ratio was 1.0608022241833766, with nominal 95%
interval `[0.9852903228713854, 1.1421013002066085]`; the lower endpoint crosses the required 0.99 ratio. The first
original control took about 39.36 seconds and contributes to the observed spread. It remains in the evidence; no
cause for its slower construction is established. The INFO interval's lower endpoint, 0.9824593153606083, already
cleared its separate 0.98 threshold, so this follow-up concerns only the disabled comparison.

Before collecting any follow-up data, exactly five additional original/disabled pairs were selected to clarify that
disabled-comparison uncertainty. This is a follow-up chosen after inspecting the initial inconclusive result. The
pooled nominal interval is descriptive under the same paired log-ratio model, not an unconditional sequential
confidence guarantee. No original result will be excluded, and no further follow-up is scheduled, including if the
pooled interval remains inconclusive.

The dedicated [follow-up controller](../../scripts/run-adjacency-observability-disabled-followup.py) requires the
original 35-arm summary to be complete and to pass duration, parity and event-gate validation before it starts any JVM.
It reuses the original argument vectors and compiled harness classes, changing only result/log destinations. The same
fixture, revisions, JVM settings, one real warmup, 30-second minimum construction duration and 300-second per-arm
deadline apply. Both arms keep INFO and custom JFR disabled. Original raw files and command vectors are preserved;
the controller records their hashes and checks every new output against the original canonical/physical/admission/
count parity tuple, with zero released account charges. It performs no automatic retry of an incomplete prior arm.

Let A denote `original-disabled` and B denote `disabled`. The new pair order is fixed before those data are collected:

| Follow-up pair | Execution order | A elapsed / B elapsed / ratio |
| --- | --- | --- |
| 1 | A, B | Pending |
| 2 | B, A | Pending |
| 3 | A, B | Pending |
| 4 | B, A | Pending |
| 5 | A, B | Pending |

Run this command only after the controller has been reviewed and committed and the original series has completed:

```bash
python3 scripts/run-adjacency-observability-disabled-followup.py \
  --initial-output /workspace/scratch/fabc982db7ca/benchmark-acceptance \
  --output /workspace/scratch/fabc982db7ca/benchmark-disabled-followup \
  > ../benchmark-disabled-followup-driver.log 2>&1
```

The final `followup-summary.json` will report the initial five, new five and pooled ten ratios and intervals separately.
Each five-pair interval uses four degrees of freedom and `t = 2.776`; the pooled ten-pair interval uses nine degrees of
freedom and `t = 2.262`. Pooling retains the initial five pairs followed by all five new pairs without selection. All
follow-up measurements and the pooled conclusion remain pending.

## Source-derived observer state

The following capacities describe the logical live state for one active build with one admitted reader. They are
derived from the implementation, not from a retained-heap measurement. No peak retained telemetry byte count was
measured. This benchmark invokes construction directly; its measured path does not exercise the applier's admission,
worker-queue or completion-inbox handoff scopes.

The counts come from [build telemetry](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyBuildTelemetry.java),
the [shared coordinator](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyBuildTelemetryCoordinator.java),
the [pressure sampler](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyBuildPressureSampler.java)
and the [memory account](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyMemoryAccount.java).

| State | Capacity for this benchmark | Meaning |
| --- | --- | --- |
| Build identity and registration | 1 context and 1 live registry entry | One accepted, active construction attempt |
| Worker slots | 1 reader worker and 1 lifecycle worker | Each worker has `long[4]` count cells and `long[20]` residence cells |
| Plane summaries | 4 | A fixed set independent of statement and range counts |
| Observation history | 14 reference cells | Four initial, four final and four previous-plane references, plus previous-build and previous-INFO references; references can alias |
| Other per-build state | 1 current epoch and at most 1 pending memory milestone | The milestone has `long[13]` category cells; coalescing replaces pending state |
| Shared coordinator | 1 registry and 1 sampling executor | Cadence state and the latest pressure window are shared across active attempts |
| Shared pressure baselines | 2 scopes × 19 long cells | Fixed process/cgroup baselines and scalar identity/generation/sequence/time fields |

An observation contains a four-cell time array and, when captured, a worker-version array with two cells here.
Across concurrent builds, the live application state scales with the sum of admitted workers plus one lifecycle worker
per build and the four fixed planes. It retains no history proportional to ranges or statements. The shared pressure
parser bounds each file read to 256 KiB plus an oversize sentinel and considers at most 16 cgroup-mount candidates;
these bounds do not establish a total heap bound.

Sampling creates temporary observations, worker-snapshot arrays and a fixed-plane event list, with at most three
snapshot attempts per inspected slot. Scopes, JFR events, logging, memory milestones and pressure-file parsing also
allocate temporary objects. The logical live-slot capacities exclude JVM/JFR/logging buffers, thread stacks,
GC-delayed garbage and registry backing capacity left from historical concurrency.

`mainThreadAllocatedBytes` and `totalThreadAllocatedBytes` are cumulative Java allocation deltas over construction,
not retained heap or an observer-memory peak. The total includes workers, the observer and other allocating Java
threads; warmup initialization is outside both measured windows. Account peaks/final values are modeled adjacency
budget charges, `nativeBytes` and `modeledJavaBytes` describe the primary CSF object, and `recordingBytes` is a file size.
None of these fields substitutes for an unmeasured retained telemetry byte peak.

## Remaining evidence and limits

| Required final evidence | Status |
| --- | --- |
| All 35 result files and complete `comparison-summary.json` | Complete; preserved in the initial comparison JSON and evidence bundle. |
| Minimum actual timed duration; five blocks completed without rejected arms | Complete: 32.656 seconds minimum; 35 accepted arms. |
| All-run canonical hash, physical construction and zero-release parity | Complete for the initial 35 runs. |
| Per-run allocation, peak/final modeled memory, event counts and recording sizes | Complete in the initial JSON and CSV tables. |
| Disabled-event absence and required sample/pressure/slow-work presence for long runs | Passed by the original controller; independent recording audit pending. |
| Excluded environment/property/process/launch snapshot event counts in acceptance recordings | Pending |
| Actual process/cgroup source availability, local limits and observation coverage | Pending |
| Actual LMDB file-size and storage-context record in the final manifest | Pending |
| Telemetry-state bound and whether any runtime retained-state peak was directly measured | Pending; modeled adjacency charges must not be substituted |
| Paired ratios, uncertainty, target assessment and reviewed performance conclusion | Pending |
| Reviewable evidence bundle and final source/artifact identity checks | Pending |

This is one synthetic raw-ID fixture, one reader setting and an all-plane projection configuration. It does not bound
performance for multi-reader construction, high fan-in, selected-predicate builds, lexical/literal resolution, live
commit replay, small repositories or a particular production graph. Functional coverage for those applicable paths is
reported separately in [validation.md](validation.md). The benchmark's source-visit count is fused scan/build work; it
does not establish separate LMDB traversal and CSF-construction CPU costs.

Pressure samples, when available, describe their process or resolved cgroup scopes. They are shared context, not exact
LMDB-file I/O or memory consumption. Missing visibility, baseline/reset intervals and local-versus-effective limits
must remain explicit in the final interpretation. No controlled cold/pressured experiment or causal explanation of the
original paging complaint is claimed by this series.

**Final conclusion: pending completion and review of all acceptance evidence.**

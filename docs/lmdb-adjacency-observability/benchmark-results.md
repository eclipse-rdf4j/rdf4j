# Adjacency build observability benchmark results

**Review hardening:** The subsequent asynchronous delivery, cancellation, epoch, metadata, wait-accounting and milestone fixes have not been included in this benchmark series. The revised capture harness drains delivery outside the timed construction window. Transactional maintenance and multi-reader overhead remain to be measured.

**Revision scope:** all 45 timed constructions in this report measure implementation checkpoint
`5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf`. The subsequent correctness refinement at
`0799731d79ff50edb25a71610554dd5bc82df53f` has separate [functional and parity evidence](follow-up-review.md).
Its short seven-arm smoke comparison is not a rerun of these overhead measurements or acceptance intervals. A later INFO freshness correction has separate 166-test evidence and no new overhead measurement.

**Status: all 45 measured constructions and the independent audit of all 20 recordings are complete.** All runs passed
duration, output, event-gate and cleanup checks. The fixed five-pair disabled follow-up meets the provisional 1% target
under the paired interval model; INFO and complete custom diagnostics meet their 2% and 5% targets in the initial series.
The original disabled result remains inconclusive and is retained without exclusions. These are scoped, warmed,
single-reader construction results. Process I/O sampling worked, but cgroup resolution was unsupported here: the
pressure-enabled results do not establish the cost of successfully reading cgroup metric files.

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
| Repetition | Five interleaved seven-arm blocks, followed by a predeclared five-pair disabled follow-up: 45 measured constructions and 45 warmups |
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

The final [benchmark manifest](benchmark-manifest.json) records the protocol, file hashes, compiled-class fingerprints
and fixture metadata. The compiled fingerprints were collected after timing, and all production class modification
times precede the initial settings file. This supports the fixed-classpath account; it is not a cryptographic
attestation of execution history. Production and measured-tooling sources are unchanged from the checkpoint above.

### Actual fixture storage

After every timed run finished, a read-only LMDB metadata helper inspected the four existing named databases using
`mdb_stat`. It opened one read transaction, traversed no triples, and made no write transaction or commit. The evidence
bundle preserves the helper, exact command, source hash, before/after file metadata and native result. The read
transaction and last committed LMDB transaction were both 302. This native transaction identifier is distinct from
the harness's logical adjacency snapshot revision 0.

| Named tree | Entries | Branch pages | Leaf pages | Live tree bytes |
| --- | ---: | ---: | ---: | ---: |
| `spocspoc` | 65,624,960 | 2,871 | 429,634 | 1,771,540,480 |
| `spocspoc-inf` | 9,375,040 | 412 | 61,377 | 253,087,744 |
| `poscposc` | 65,624,960 | 10,414 | 814,991 | 3,380,858,880 |
| `poscposc-inf` | 9,375,040 | 1,488 | 116,423 | 482,963,456 |

Each tree has 4,096-byte pages, depth four and zero overflow pages. Together the `spoc` trees use 2,024,628,224 live
bytes and the `posc` trees use 3,863,822,336 live bytes. The four-tree total, 5,888,450,560 bytes, excludes free pages,
the main catalog and other metadata; it is not a complete physical partition of the file.

`data.mdb` has logical length **5,889,359,872 bytes** and filesystem allocation **5,889,363,968 bytes**. Its size,
allocation, modification/change times, inode and device remained unchanged across metadata inspection. Normal reader
registration changed `lock.mdb` bookkeeping. The **9,600,000,000-byte map capacity** is an address-space capacity, not
file size, resident memory or a memory limit. No successful cgroup limit/headroom observation was available in these runs.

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

To reproduce this historical series, build and verify separate checkouts pinned to original revision
`68799c9526893999a6b97cd6bbd8477039ed4da8` and measured revision `5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf`.
For a new experiment, use the actual tested revisions and a new output directory. The `--current-revision` argument
records provenance; it does not select or rebuild the production classpath. Keep both compiled production classpaths
unchanged for the whole series. Write each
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
commands, and writes one result/log per arm plus a JFR file for recording arms. For new runs, the driver fingerprints
the ordered classpaths, including harness classes, resources, jars and contents reached through symlinked packages.
Unreadable entries and directory cycles stop validation. The driver expands wildcard JAR entries in sorted order and
resolves relative entries from the original working directory. Resumption and the disabled follow-up use that directory
for the measured JVMs, including when the controller is started from elsewhere.

The controllers run Java with their explicit JVM arguments and omit `JDK_JAVA_OPTIONS`, `JAVA_TOOL_OPTIONS` and
`_JAVA_OPTIONS` from the subprocess environment. They fingerprint the launcher, record the Java installation path and
verify the effective runtime version, maximum heap and processor count against every recorded arm.

Keep the original output directory, each arm's `-evidence.json`, and all timed `.jfr` files in place. The driver verifies
the settings, classpath fingerprints, commands, raw results and recorded JFR sizes and SHA-256 hashes before launching
any missing arms. Start a new directory when the original evidence schema differs. Failed logs are preserved. A timeout,
output mismatch, gate mismatch or sub-thirty-second construction prevents completed acceptance.

Either controller reaps its Java child on timeout, SIGINT or SIGTERM, including during setup. After cleanup it exits
with the original signal when interrupted. A comparison arm that left only its command and log can resume. If an
interrupted arm left an unsealed `.jfr`, archive it under a different name before resuming. If sealed evidence remains
without the result JSON, restore the original result and any recording from backup or start in a new output directory.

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
confidence guarantee. No original result was excluded, and the fixed stopping rule was honored: exactly five additional
pairs and no further repetition. The controller and protocol were pushed in commit
`32ab65a5b5ee8180a2d8ca8f97a3a4bf7a1e468e` before any follow-up construction began.

The dedicated [follow-up controller](../../scripts/run-adjacency-observability-disabled-followup.py) requires the
original 35-arm summary to be complete and to pass duration, parity and event-gate validation before it starts any JVM.
It reuses the original argument vectors and compiled harness classes, changing only result/log destinations. The same
fixture, revisions, JVM settings, one real warmup, 30-second minimum construction duration and 300-second per-arm
deadline apply. Both arms keep INFO and custom JFR disabled. Original raw files and command vectors are preserved;
the controller checks their hashes and the sizes and hashes of the original recordings. It checks every new output
against the original canonical/physical/admission/count parity tuple, with zero released account charges. It performs
no automatic retry of an incomplete prior arm.

Let A denote `original-disabled` and B denote `disabled`. The new pair order is fixed before those data are collected:

| Follow-up pair | Execution order | A elapsed / B elapsed / ratio |
| --- | --- | --- |
| 1 | A, B | 33.510 s / 33.268 s / 1.007267 |
| 2 | B, A | 34.039 s / 32.474 s / 1.048192 |
| 3 | A, B | 34.110 s / 33.125 s / 1.029749 |
| 4 | B, A | 33.360 s / 33.021 s / 1.010269 |
| 5 | A, B | 33.229 s / 33.451 s / 0.993346 |

Run this command only after the controller has been reviewed and committed and the original series has completed:

```bash
python3 scripts/run-adjacency-observability-disabled-followup.py \
  --initial-output /workspace/scratch/fabc982db7ca/benchmark-acceptance \
  --output /workspace/scratch/fabc982db7ca/benchmark-disabled-followup \
  > ../benchmark-disabled-followup-driver.log 2>&1
```

The final [follow-up JSON](benchmark-disabled-followup.json) reports the initial five, new five and pooled ten ratios
and intervals separately; [the follow-up CSV](benchmark-disabled-followup-runs.csv) preserves all ten run rows.
Each five-pair interval uses four degrees of freedom and `t = 2.776`; the pooled ten-pair interval uses nine degrees of
freedom and `t = 2.262`. Pooling retains the initial five pairs followed by all five new pairs without selection.

| Disabled comparison | Pairs | Geometric mean throughput ratio | Nominal 95% interval | 1% target assessment |
| --- | ---: | ---: | --- | --- |
| Original series | 5 | 1.060802 | [0.985290, 1.142101] | Inconclusive; retained unchanged |
| Fixed follow-up | 5 | 1.017585 | [0.991454, 1.044406] | Within target under paired interval model |
| Pooled series | 10 | 1.038969 | [1.004322, 1.074812] | Within target under model; descriptive after follow-up selection |

The follow-up alone supports the scoped disabled-mode target: its interval corresponds to a throughput change between
**-0.85% and +4.44%**. The pooled interval also clears the threshold but must retain the selection qualification above.
Neither point estimate establishes a general performance improvement. The shortest construction across all 45 runs was
32.474429172 seconds and the longest 39.362355281 seconds. Every run retained the same complete output digest, four
completed ranges, 150,000,000 source visits, physical/account values and zero charges after teardown.

## Allocation and recording volume

These are the medians of the five original runs in each arm. The JSON/CSV files retain every observation and endpoint.
Allocation values are cumulative bytes across the construction window; recording sizes include ordinary JDK events.

| Arm | Main-thread allocated bytes | All-thread allocated bytes | Recording bytes |
| --- | ---: | ---: | ---: |
| `original-disabled` | 40,329,176 | 40,332,704 | Not recorded |
| `disabled` | 40,334,672 | 40,342,808 | Not recorded |
| `info` | 40,344,176 | 40,412,432 | Not recorded |
| `control` | 40,344,248 | 40,409,696 | 260,994 |
| `sample` | 40,356,320 | 40,465,384 | 276,686 |
| `pressure` | 40,344,248 | 43,510,904 | 291,208 |
| `all` | 40,357,896 | 43,568,584 | 302,289 |

Across all 45 constructions, the final modeled account was 1,024,596,128 bytes and its peak was 1,024,600,560 bytes;
scratch peaked at 39,156,136 bytes. The identical primary CSF has 656,798,976 native bytes, 623,672 modeled Java bytes,
146,528 pages and 931 shards. No run retained an account charge after close. The extra cumulative Java allocation in
pressure-enabled arms includes polling and other JVM-thread allocation; it is not a retained telemetry heap peak.

## Independent recording audit

The [recording audit](benchmark-recording-audit.json) covers all 20 acceptance JFR files. After timing finished, the
frozen decoder was compiled once and each recording was decoded sequentially in a JVM limited to 128 MiB heap and
one active processor. Actual JFR counts agree with every run JSON and decoded table.

| Arm | Recordings | Build/plane samples | Pressure observations | Slow spans |
| --- | ---: | ---: | ---: | ---: |
| `control` | 5 | 0 | 0 | 0 |
| `sample` | 5 | 243 | 0 | 0 |
| `pressure` | 5 | 0 | 334 | 0 |
| `all` | 5 | 241 | 332 | 25 |
| **Total** | **20** | **484** | **666** | **25** |

Every recording contains zero events from the four excluded snapshot types and zero `jdk.DataLoss` events. All ten
sample/all captures retain four plane ends totaling 150,000,000 source visits and the correct private-candidate terminal.
All coverage-error counters are zero. Every one of the 442 nonempty timeline pressure references resolves exactly;
110 repeated references reuse shared pressure rows without copying their resource consumption into the timeline.
Validity/baseline/reset masks are disjoint and scope-correct, unavailable metric cells stay blank, and pressure
sequences and acquisition windows are coherent. The 25 slow spans are 20 inclusive `SCAN_BUILD` spans and five
`BUILD_FINALIZE` spans; they are not summed as exclusive worker or CPU time.

There are 333 process observations, all with source status `OK`: ten counter baselines and 323 valid read-byte deltas.
Of these deltas, 266 are zero and 57 are positive, totaling 1,093,632 bytes across independent process acquisition
intervals. This is shared process storage I/O, with no attribution to an individual build or index. It does not show
that cache churn is absent. Median process acquisition duration is 0.393302 ms, with a maximum of 24.724232 ms;
collection spans include scheduling delay and must not be interpreted as disk busy time.

All 333 cgroup observations report `UNSUPPORTED`. Their 5,994 applicable metric cells remain unavailable, masks are
zero, and ancestor visibility is unknown. No host or ancestor metric is substituted. Thus **the pressure/all timings
exercise process I/O sampling and unsuccessful cgroup resolution; successful cgroup metric-file acquisition cost is
not measured**. These recordings provide no cgroup PSI, refault, reclaim, memory-limit or effective-headroom finding.
Synthetic parser/resolver tests cover supported layouts and error cases separately.

Pressure acquisition windows remain independent of count windows, including delayed plane boundaries. The decoder
preserves both clocks, so an endpoint may precede or follow the associated count observation by approximately one tick.
Numeric build/resource identities are interpreted within a recording/runtime and are never joined across JVMs.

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

## Completed evidence and limits

| Required final evidence | Status |
| --- | --- |
| All 35 result files and complete `comparison-summary.json` | Complete; preserved in the initial comparison JSON and evidence bundle. |
| Minimum actual timed duration; all blocks/pairs completed without rejected arms | Complete: 32.474 seconds minimum; 45 accepted arms. |
| All-run canonical hash, physical construction and zero-release parity | Complete for all 45 runs. |
| Per-run allocation, peak/final modeled memory, event counts and recording sizes | Complete in the initial and follow-up JSON/CSV tables. |
| Disabled-event absence and required sample/pressure/slow-work presence for long runs | Passed by controllers and the independent audit of all 20 recordings. |
| Excluded environment/property/process/launch snapshot event counts in acceptance recordings | Zero in every recording; zero `jdk.DataLoss` events. |
| Actual process/cgroup source availability, local limits and observation coverage | Process I/O available; cgroup metrics/limits unavailable; explicitly qualified above. |
| Actual LMDB file-size and storage-context record in the final manifest | Read-only metadata captured after timing and included in the manifest. |
| Telemetry-state bound and whether any runtime retained-state peak was directly measured | Source-derived fixed-slot capacities documented above; no retained-byte peak claimed. |
| Paired ratios, uncertainty, target assessment and reviewed performance conclusion | Complete, with initial inconclusive result and postselection qualification retained. |
| Reviewable evidence and source identities | Raw results, exact commands, logs, JFRs, decoded tables, provenance and checksums retained in the evidence bundle; measured source checkpoint fixed above. |

This is one synthetic raw-ID fixture, one reader setting and an all-plane projection configuration. It does not bound
performance for multi-reader construction, high fan-in, selected-predicate builds, lexical/literal resolution, live
commit replay, small repositories or a particular production graph. Functional coverage for those applicable paths is
reported separately in [validation.md](validation.md). The benchmark's source-visit count is fused scan/build work; it
does not establish separate LMDB traversal and CSF-construction CPU costs.

Pressure samples, when available, describe their process or resolved cgroup scopes. They are shared context, not exact
LMDB-file I/O or memory consumption. Missing visibility, baseline/reset intervals and local-versus-effective limits
must remain explicit in the final interpretation. No controlled cold/pressured experiment or causal explanation of the
original paging complaint is claimed by this series.

**Conclusion for measured revision `5341f49`:** that implementation meets the provisional disabled, INFO and complete-custom-event overhead
targets under the declared paired model for this warmed 75M-statement, one-reader, all-plane construction workload.
Correctness, event gates and teardown passed in every measured run, and the independent recording audit found no
integrity issue. Cgroup acquisition cost, multi-reader overhead, first-use initialization cost, cold/pressured behavior
and production paging diagnosis remain outside the measured conclusion. No additional repetition is scheduled.

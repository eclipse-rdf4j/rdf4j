# Capture and interpret an LMDB adjacency build

The adjacency build diagnostics identify one construction attempt from admission through source pinning, scanning,
candidate replay and publication. A completed candidate and a published base are separate outcomes. The diagnostics
observe the existing build policy; they do not add a permit, change readers, reorder source ranges or alter memory
admission.

Use JDK 25 or later. The decoder uses the supported `jdk.jfr.consumer.RecordingFile` API and needs no RDF4J classpath or
third-party libraries. Run the commands below from the repository root, with the JDK's `java`, `jcmd` and `jfr` on `PATH`.
Use a new capture directory and keep the recording, decoded tables, application INFO log and completed manifest together.

If an attempt reports `NOT_BUILDABLE_WITH_INDEX_CONFIG`, check the statement indexes visible to the build's snapshot.
Outgoing rows need either `spoc` or `psoc`. Incoming rows need `posc`. Within each row, the neighbor must precede
the context. Indexes such as `spco` and `pocs` cannot supply that order across contexts. If a background reindex
adds the missing order, the store retries the build as soon as the new indexes become readable, even without a
data commit.

## Delivery and shutdown semantics

INFO and build/slow-work JFR events are delivered asynchronously in separate bounded queues. A blocked sink does not delay repository shutdown or worker ownership cleanup. Keep the recording active through the terminal observation and allow pending delivery to drain before stopping it. Delivery is best effort: a saturated queue or stopped recording can omit events. Do not treat a missing terminal record as proof of a running attempt. The pressure sampler has its own cadence.

Use the captured observation timestamps for samples and the explicit span duration for slow work. `producerThreadId` identifies the worker that began a slow span; the implicit JFR event thread may identify the delivery consumer instead. `cancellationRequested` means publication has been ruled out by a close decision; a worker may still be scanning. A terminal observation with `countsValid=false` and unavailable timing must not be treated as an exact final count. Historical plane records retain their own candidate state, outcome, source revision and memory gauge. The explicit queue-wait operation names identify actual wait residence, rather than miscellaneous work.

## 1. Select the evidence and retention window

Ordinary INFO logging produces lifecycle messages and approximately one progress line per active build every ten
seconds. The line reports actual elapsed time, build identity, current phase, active planes and reader counts without
requiring JFR. `scannedStatements` counts source-cursor visits, including rows discarded by coverage filtering.
A statement visited in both directions contributes once to each direction. A seek past unvisited records does not
count them. Compare rates only within compatible observations.

Configure build progress with the `org.eclipse.rdf4j.sail.lmdb.LmdbAdjacencyBuildTelemetry` logger. Memory milestones
use the independent `org.eclipse.rdf4j.sail.lmdb.LmdbAdjacencyMemoryAccount` logger, including during a build.
Use `buildId` to correlate the two.

INFO retains coherent cumulative counts even when their publication is stale or its age is unknown. In those cases
`scanStatementsPerSecond` is `unavailable`; the first fresh endpoint establishes a baseline and only a subsequent
compatible fresh endpoint supplies a rate. An observed INFO-disabled period breaks the baseline too. This avoids
turning delayed batch publication into an unqualified zero followed by a throughput spike.

`adjacency-build.jfc` enables the three custom events and a small set of standard CPU, GC and safepoint events.
`adjacency-build-control.jfc` has identical ordinary JVM settings and disables all three custom events. Use that control
when measuring the incremental cost of the custom recording. The event gates are independent:

| Event | Evidence and initial settings |
| --- | --- |
| `org.eclipse.rdf4j.lmdb.AdjacencyBuildSample` | Approximately one sample per active plane per second, lifecycle/short-plane boundaries, current work and exclusive worker residence. |
| `org.eclipse.rdf4j.lmdb.AdjacencyBuildSlowWork` | Completed inclusive spans at real coarse boundaries, with an initial 100 ms threshold. |
| `org.eclipse.rdf4j.lmdb.AdjacencyBuildPressureSample` | One shared process acquisition and one shared cgroup acquisition per tick while builds are active; zero threshold. |

All custom events are disabled by default and suppress stack traces. To collect only build samples, copy the full preset
and set the other two custom `enabled` settings to `false`. Pressure alone does not enable worker timing, and build/slow
events alone do not read platform pressure files. To change the slow threshold, edit its JFC `threshold` value before
starting the recording. There is no additional RDF4J enable flag.

JFR combines the effective settings of concurrent recordings. Stopping one recording does not disable a custom event
still enabled by another. The implementation notices gate changes at coordinator ticks and coarse work boundaries. It
does not claim to detect a disable/re-enable sequence entirely between those observations. Mid-build recording starts
from a fresh observed baseline; it does not recreate earlier work or retroactively begin a full slow span.

The example below keeps the most recent 30 minutes and at most 256 MiB. These are retention bounds, so earlier data can
be evicted. The result is a **rolling window**, even if the application has been running much longer. A whole-build
capture requires starting before the attempt and retaining its start, source-plane boundaries and terminal result. For
a build expected to take longer, choose an adequate age/size budget before starting and verify coverage afterward. Do
not describe a file as whole-build evidence merely because it contains a terminal event.

## 2. Record an existing JVM

Create the capture directory and set the target to the application's process ID. Attach using the same operating-system
user as the JVM, or the existing approved service-management method.

```bash
capture_dir=/absolute/path/to/new-adjacency-capture
rdf4j_pid=12345
mkdir -p "$capture_dir"
cp docs/lmdb-adjacency-observability/manifest-template.json "$capture_dir/manifest.json"

jcmd "$rdf4j_pid" JFR.start name=adjacency-build \
  settings="$PWD/docs/lmdb-adjacency-observability/adjacency-build.jfc" \
  disk=true maxage=30m maxsize=256m dumponexit=true \
  filename="$capture_dir/adjacency-build-exit.jfr"
jcmd "$rdf4j_pid" JFR.check name=adjacency-build verbose=true
```

Start before opening the repository if admission and initial pinning matter. Starting during a slow build is also useful:
samples show ongoing operation/range identity immediately, with `OBSERVED_SUFFIX` timing where the true start was not
observed. An operation that remains unfinished when recording stops can therefore still be diagnosed; a missing completed
slow span does not mean that no work occurred.

To preserve a snapshot while the recording continues:

```bash
jcmd "$rdf4j_pid" JFR.dump name=adjacency-build \
  filename="$capture_dir/adjacency-build-snapshot.jfr"
```

After the relevant attempt finishes, or when the desired stall is present, stop and save the retained recording:

```bash
jcmd "$rdf4j_pid" JFR.stop name=adjacency-build \
  filename="$capture_dir/adjacency-build-final.jfr"
jfr summary "$capture_dir/adjacency-build-final.jfr"
java scripts/AdjacencyBuildJfr.java "$capture_dir/adjacency-build-final.jfr" "$capture_dir/decoded"
```

The decoder refuses to replace existing output files. Use a new output directory for another decode. No application
classes are loaded by the decoder. Standard JVM events remain in the original recording for JDK Mission Control or other
supported JFR tooling; the CSV decoder exports only the three adjacency event types.

For startup capture, supply the same settings and bounds in the JVM's startup arguments, before the application's normal
arguments:

```text
-XX:StartFlightRecording=name=adjacency-build,settings=/absolute/path/adjacency-build.jfc,disk=true,maxage=30m,maxsize=256m,dumponexit=true,filename=/absolute/path/adjacency-build-exit.jfr
```

Preserve the existing application heap, GC, adjacency budget, reader and index settings. Capture tooling must not change
the workload being diagnosed. The JDK documents the [recording and retention commands](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
and the [JFR command-line reader](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jfr.html).

## 3. Read the decoded tables

The decoder makes two streaming passes. The first retains primitive metadata, compact count endpoints and pressure
reference/window entries; the second writes rows. It never loads every recorded event into memory. Count observations
and distinct pressure references each have a one-million-entry limit; split an unusually large capture into bounded
recordings before decoding. Metadata fields are retained generically, including future primitive/String payload
additions. Missing numeric observations are blank.

| File | Meaning |
| --- | --- |
| `build-samples.csv` | Aggregate build boundaries, terminal results and non-scanning heartbeat samples. |
| `plane-samples.csv` | Baseline, interval and closing observations for each source plane. |
| `slow-work.csv` | Completed coarse operation spans, with JFR start/end/duration and inclusive semantics. |
| `pressure-samples.csv` | Shared resource records, masks, per-metric states, source statuses and each resource's own window. |
| `timeline.csv` | Build/plane observation plus links to pressure row numbers and resource windows. It does not copy consumption metrics. |
| `coverage.json` | Missing/ambiguous references, count invalidity, stale observations, resets, gaps and source-status totals. |

Plane IDs are 0 outgoing explicit, 1 incoming explicit, 2 outgoing inferred and 3 incoming inferred. Blank plane in the
aggregate build table represents the raw event's `plane=-1`. Empty or unavailable planes need not have active samples.
Planes can overlap. To see what limited scan concurrency, compare the reader counts in INFO progress and JFR samples.

- `readersConfigured` gives the configured maximum.
- `readersPinned` gives the number of LMDB readers that pinned the same snapshot. Available reader slots can limit
  this count. It is unavailable until pinning succeeds.
- `readersAdmitted` gives the worker count after range planning and workspace reservation. A refusal before the
  workspace is ready leaves this count at zero, even when readers already pinned the snapshot.
- `readersActive` counts workers inside the scanner call, including synchronous inline encoding. Use the pressure
  samples to investigate disk activity separately.

Absent encoder and queue measurements remain blank because this build path has no independent encoder queue.

If the sampler cannot capture a consistent worker state during a transition, it reports `timingCoverage=UNAVAILABLE`
and `readersActive=-1`. Treat that occupancy as unknown. The next coherent observation establishes a new baseline
for worker time, and the following compatible interval can report durations again.

JFR uses a stable opaque repository label of the form `repo-` followed by 32 hexadecimal characters. Absolute repository
paths do not enter custom event payloads. Correlate `buildId` with the established lifecycle log's repository field when a
human needs to identify the store; the existing log field remains available for that purpose.

Build sample time comes from `buildElapsedNanos` and `observationEpochMillis`, which preserve the actual observation even
when emission is later. Count differences are keyed by build, plane and sampling epoch. `PLANE_END` closes a preceding
valid count window, so a plane that finishes before the first periodic tick still has useful evidence. If sampling
starts or resumes during the last range, the closing sample belongs to the new epoch. If sampling starts at
the closing observation, the baseline and end share one timestamp and count. The decoder marks that end
`NON_INTERVAL` and leaves the rate blank. Build boundaries are an alternative aggregate view and must not be added
to plane counts.

CSV rows preserve `RecordingFile` order, which can differ from observation order because of per-thread recording
buffers. The decoder orders compact count endpoints by producer `sampleSequence` within each build/plane/epoch before
deriving windows. Sort a table by observation time when displaying a chronological timeline; late delivery does not by
itself invalidate counts. `OUT_OF_ORDER` instead identifies an inconsistent timestamp or duplicate sequence within that
producer order.

The derived `countWindowNanos` uses the actual two count-observation endpoints. If an intermediate retained record is
missing, a compatible cumulative count difference can span the gap; `countWindowSpansMissingInterval` labels that wider
window. Each endpoint must still be fresh within its own recorded sampling interval, even across a gap.
The decoder never interpolates missing samples. Missing/invalid count observations break their baseline; a new
epoch starts a new baseline. Out-of-order observations are retained but do not receive an invented rate. A stale count
observation or one with unknown observation age has a labelled count difference and no derived rate. A timing-only
invalid observation does not erase usable count evidence. After a stale or unknown-age observation, the first fresh
endpoint establishes a new `BASELINE`; rates resume from the following compatible fresh endpoint. This prevents delayed
progress from appearing as a one-interval recovery spike. The same rule applies when the first retained observation is
stale or has unknown age. A first retained endpoint is checked against its recorded sampling interval; without a usable
interval, only a zero-age endpoint establishes a fresh baseline.

Pressure joins require `(scopeKind, scopeId, scopeGeneration, sampleSequence)`. `FOUND` means the referenced record is in
the capture, not that all its metrics are available. `MISSING_RECORD` is a recording gap; `ABSENT` means the build had no
current reference. Duplicate conflicting identities are labelled `AMBIGUOUS_REFERENCE`. Do not fill either case with
zero or another scope's latest value.

The decoder supports one independently loaded LMDB runtime per recording. Custom build and pressure IDs identify that
runtime; they are not JVM-global. If one custom event name occurs under multiple JFR event type IDs, decoding fails
before creating output files, because combining those observations could silently merge unrelated build or pressure
identities. Applications with independently loaded LMDB runtimes must create separate recordings that enable only the
event type IDs belonging to one runtime, using the programmatic
[JFR recording API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html). Enabling by the
shared event name does not provide that separation. Keep the runtime instance identity in the manifest and include it
when comparing or joining different captures; bare numeric IDs must not join separate runtimes.

A pressure delta's window ends at its current **acquisition start** and begins one `sampleIntervalNanos` earlier. Its
acquisition end and `sampleReadDurationNanos` expose the uncertainty of reading several files. They are not that delta's
denominator. Pressure windows need not coincide with a build's one-second window. Several builds can reference the same
pressure row; count that shared row once when analysing resource totals.

Each metric has one of `VALID`, `BASELINE`, `RESET`, `UNLIMITED`, `UNAVAILABLE` or `NOT_APPLICABLE`. Baseline/reset/unlimited
cells have no numerical delta. A failed file read breaks that file's counter baselines; a missing individual key breaks
only that key. The next successful value is a baseline, so a recovery cannot silently report several seconds of work as
one second. Gauges are snapshots. Known data revisions use `snapshotRevisionKnown`, so a valid revision value is never
discarded merely because it equals a numeric missing-value sentinel used elsewhere.

## 4. Interpret work and pressure together

`SCAN_BUILD` is the fused scanner call: cursor read, decoding, grouping and inline encoding. Its wall time does not identify
disk time. Range finalization, candidate finalization, replay, publication and actual admission waits have separate coarse
labels where the implementation has those boundaries. Exclusive worker-state residence includes still-open operations.
Its sum can exceed build elapsed time because workers run concurrently. Slow-work spans are inclusive and can overlap;
do not sum nested spans as exclusive time.

`completedRanges` is a count, not a frontier. Compare it with the lowest unfinished and furthest real claim independently.
An old live range while later work completes indicates skew or an ongoing stall. If some live starts were not observed,
`oldestSelectionComplete=false` selects a deterministic representative; it does not prove that range is longest-running.
Use its operation and observed age together with standard CPU/GC/safepoint evidence.

On Linux, process read bytes come from `/proc/self/io` `read_bytes`, not `rchar`. They are shared process storage-read
context, not exact LMDB-file reads. Cgroup v2 membership and mount roots are resolved and direct membership is verified
before reading resource metrics. Missing permissions, unsupported layouts and disappearing sources remain explicit. The
sampler does not fall back to host/parent counters, traverse ancestors, read `io.stat`, or derive device I/O.

Cgroup file-refault counts are pages with retained refault history, not bytes or file-specific attribution. Major faults
do not separate first touches from refaults. File bytes include shared/tmpfs memory; shmem is overlapping detail, not an
additional total. PSI `some`/`full` and memory/I/O pressure can overlap and must not be added to worker residence or CPU
time. `memory.high` and `memory.max` are the resolved cgroup's **local** settings. `max` does not establish unlimited
effective memory: enclosing constraints remain unknown. The sampler records whether `memory.events` uses hierarchical
counts or the known `memory_localevents` mount option.

Rising refaults and I/O pressure coinciding with falling build throughput support investigating cache churn in that scope.
They do not identify which index file is responsible. High reads with flat observed refaults do not prove or exclude
thrashing. Long fused work with little observed pressure warrants CPU/GC and range-skew analysis. A dedicated cgroup or
quiet workload improves attribution; establish the cgroup before JVM startup/loading because migration does not
retroactively move all existing charges. See the primary [cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html),
[proc](https://docs.kernel.org/filesystems/proc.html) and [PSI](https://docs.kernel.org/accounting/psi.html) documentation.

## 5. Preserve a repeatable comparison

Complete `manifest.json` with the exact code/JDK/kernel revisions; dataset identity and input/output hashes; LMDB orders
and index sizes; configured/pinned/admitted readers; heap and adjacency budgets; cache-state method; observed pressure
availability/local limits; other activity; recording settings/hash and retention coverage. Preserve every timed run and
the INFO log. Define a canonical output hash over actual adjacency/query content; statement counts alone do not establish
output parity.

Measure original/disabled, INFO-only, sample-only, pressure-only where relevant, and all-custom modes against matched
controls. Keep ordinary JVM/JFR settings constant. Use at least five interleaved paired runs for each acceptance comparison
and at least thirty seconds per timed build arm so real cadences execute. Record elapsed throughput, allocation, event
volume, recording size, output parity and post-teardown modeled charges. Report spread and uncertainty. The design targets
are 1% disabled, 2% INFO and 5% incremental complete-diagnostic overhead; noisy evidence is inconclusive, not proof of a
small cost. No timing percentage belongs in a flaky CI assertion.

A representative production build is needed before a claim about the original paging problem. It is separate from the
deterministic correctness/overhead evidence for this instrumentation. If the slowdown occurs while key signals are
unavailable, record that limitation and plan a better-observed experiment before changing scheduling or read-ahead policy.

## 6. Produce a small deterministic construction capture

The existing streaming-build benchmark has a standalone launcher through the repository's supported benchmark script.
The following example initializes one million deterministic mixed explicit/inferred statements, performs a warm-up build,
then records one construction with all custom events. Loading, canonical hashing and output-file writes are outside the
timed construction. Use an empty fixture directory and retain its generated manifest.

```bash
fixture_dir="$capture_dir/fixture"
runner=(scripts/run-single-benchmark.sh --module core/sail/lmdb \
  --main-class org.eclipse.rdf4j.sail.lmdb.LmdbCsfStreamingBuildBenchmark \
  --jvm-arg -Xmx2g)
fixture_args=(--main-arg --directory --main-arg "$fixture_dir" \
  --main-arg --statements --main-arg 1000000 \
  --main-arg --indexes --main-arg spoc,posc \
  --main-arg --distribution --main-arg spread \
  --main-arg --projection --main-arg outgoing \
  --main-arg --workers --main-arg 1)

"${runner[@]}" "${fixture_args[@]}" --main-arg --action --main-arg init
"${runner[@]}" --skip-build "${fixture_args[@]}" \
  --main-arg --action --main-arg run \
  --main-arg --warmup --main-arg 1 \
  --main-arg --mode --main-arg all \
  --main-arg --revision --main-arg "$(git rev-parse HEAD)" \
  --main-arg --recording --main-arg "$capture_dir/fixture.jfr" \
  --main-arg --output --main-arg "$capture_dir/fixture.json"
java scripts/AdjacencyBuildJfr.java "$capture_dir/fixture.jfr" "$capture_dir/fixture-decoded"
```

The launcher returns `canonicalOutputSha256`, elapsed/allocation metrics and `releasedAccountBytes`; the latter is zero
after teardown. The fixture covers construction of a private candidate, not applier publication. It records
`CANCELLED` / `BENCHMARK_PRIVATE_CANDIDATE` when construction returns the private candidate. Hashing and candidate close
follow that decision; `releasedAccountBytes=0` verifies release after teardown. This terminal must not be presented as a
store-publication measurement. `LmdbAdjacencyBuildStoreJfrTest` separately exercises the real store through `PUBLISHED`.

After the repository's required quick reactor install, retain that integration test's real publication capture with:

```bash
mvn -o -Dmaven.repo.local=.m2_repo -DskipITs -pl core/sail/lmdb \
  -Dtest=LmdbAdjacencyBuildStoreJfrTest \
  -Drdf4j.lmdb.adjacency.observability.capture="$capture_dir/store-publication.jfr" verify
java scripts/AdjacencyBuildJfr.java "$capture_dir/store-publication.jfr" "$capture_dir/store-publication-decoded"
```

The test copies the recording only after its assertions pass. This is a small publication/capture example, not a
production-sized or periodic-overhead benchmark.

This small example proves the capture/decoder path. It usually finishes before a ten-second INFO tick and cannot establish
periodic overhead. Increase the fixture size/distribution for performance comparisons until each individual timed build
arm exceeds thirty seconds.

For a run in `control`, `sample`, `pressure` or `all` mode, supply `--recording <file.jfr>`. The `disabled` and `info`
modes reject `--recording` so an earlier capture cannot supply event counts for the current run.

The `control`, `sample`, `pressure` and `all` harness modes use identical ordinary settings:
JDK `default` minus environment, property, process and launch snapshots. Before each recording starts, the harness
disables `jdk.InitialEnvironmentVariable`, `jdk.InitialSystemProperty`, `jdk.JVMInformation` and `jdk.SystemProcess`.
These settings differ from the operator preset above. Compare matched harness modes to each other and retain that
configuration distinction in the run manifest. The public store-publication example contains only custom events and is
unaffected. Earlier development smoke recordings made with unmodified JDK `default` settings remain private and are
excluded from the repository and public evidence archives. Do not add the script's separate `--enable-jfr` switch to
these programmatically recorded modes: an additional recording would change the effective event gates and comparison.

## 7. Validate the tools

The decoder tests create and read an actual JFR file. They cover short-plane closing rates, independent resource windows,
shared reference reuse, missing/ambiguous references, masks, resets, recording epochs, stale and out-of-order observations,
delayed commits and per-thread buffer ordering, duplicate custom event names across distinct JFR event type IDs,
CSV escaping, inclusive spans and refusal to overwrite outputs. They also load both presets using the JDK and assert
identical ordinary recording settings.

```bash
python3 -m unittest scripts/test_adjacency_build_jfr.py -v
```

The module's `LmdbAdjacencyBuildPressureSamplerTest` adds deterministic source/mount/parser and live JFR checks. Run it
with the repository's normal Java 25 Maven/test workflow after installing the current reactor dependencies. Production
recording commands and the decoder need no privileged pressure setup; unavailable Linux sources are legitimate recorded
outcomes.

The standalone decoder's public launcher and `main` method are command-line entry points only. The pressure sampler and
its event type remain package-private internal LMDB code, with no new supported application API.

Development validation used JDK 25.0.5+8: both JFCs loaded, the real-recording decoder tests passed, and the bounded
`-XX:StartFlightRecording` startup recipe produced a readable recording. Dynamic `jcmd` attachment was unavailable in the
development runtime because its target attach socket was inaccessible; the attach commands above follow the JDK 25
command contract but need a deployment that permits attachment. Startup capture and programmatic recording do not depend
on that attach path. The standalone startup smoke was a tool check, not an adjacency performance result.

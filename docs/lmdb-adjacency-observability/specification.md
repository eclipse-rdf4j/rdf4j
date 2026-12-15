# RDF4J LMDB adjacency-build observability

**Implementation specification — revision 4 — 12 December 2026**

### Review hardening (revision 4)

This amendment supersedes the earlier delivery and terminal-accounting details where they conflict:

- A close decision requests cancellation, but a submitted attempt remains observable until its worker completion callback. If the bounded shutdown wait expires or is interrupted before completion delivery, the terminal record explicitly has invalid counts and unavailable timing. `cancellationRequested` distinguishes the request from completion.
- INFO and build/slow-work JFR delivery use separate, bounded queues (1,024 pending tasks each) and independent daemon consumers. Saturation drops diagnostics, never executes sink code on the producer and never waits for capacity. The periodic pressure sampler remains independent of these consumers. The application lifecycle never waits for diagnostic delivery. Test and benchmark capture barriers are not application lifecycle operations.
- Slow-work duration is ended on the producer before delivery. `producerThreadId` records the producer thread; JFR's implicit event thread can be the delivery thread. Samples retain actual observation time, not delivery time. A stopped recording or saturated delivery queue may omit observations; delivery remains best effort.
- A delayed plane observation owns its captured phase, outcome, candidate state, reader admission, pinned revision and account gauge. An unknown age of the account's last mutation remains unavailable, rather than implying a measured age.
- A gate transition is installed only against the epoch read before that gate observation. A failed compare-and-set rereads the effective gate. Observations cannot combine timing from a newer epoch with an older one.
- `WORKER_QUEUE_WAIT`, `APPLIER_QUEUE_WAIT`, `COMPLETION_QUEUE_WAIT`, and `MAINTENANCE_DEFERRED_WAIT` are actual waits and contribute to `waitWorkerNanos`.
- Memory reservations without a pending log do not traverse the parent chain for milestone delivery. No milestone snapshot is created if its consumer is disabled.

See [review-fixes.md](review-fixes.md) for the implementation and validation status.

**Status:** reviewed measurement contract. Implementation and validation status are maintained in [exec-plan.md](exec-plan.md) and [validation.md](validation.md).

**Review baseline:** `HASMAC-AS/rdf4j` and `eclipse-rdf4j/rdf4j` at `8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8`. Revalidate integration points against the implementation branch before editing.

**Companion:** [implementation-plan.md](implementation-plan.md).

## 1. Purpose, scope and decisions

Capture enough evidence from one very large adjacency construction run to correlate lost throughput with observed file-cache refaults, cold read volume, fused scanning/building work, range skew, actual backpressure, or admission at a phase boundary. The capture must remain useful while an operation is still running.

The earlier comparison reported a 12M-statement workload as 9.4% faster cold and 19.3% slower warm at its final default, with equal cold disk bytes and matching outputs. Its ballast run did not produce timed file-page refault evidence. Those figures are historical motivation, not independently reproduced results of this revision or confirmation of thrashing. The implementation report must link the underlying benchmark evidence before reusing the figures as a comparison. Logical range proximity is not physical mmap locality.

The first implementation changes observability only: INFO progress, opt-in custom JFR events, a best-effort Linux sampler, tests, a decoder, and a capture/benchmark runbook. It does not change read scheduling, encoding placement, build permits, concurrency limits, snapshot admission, memory budgets, publication, or cancellation policy. It covers initial adjacency construction and rebuilds through candidate replay/publication; ordinary transactional delta maintenance, compaction policy, query-execution morsels, and the native query flight recorder are outside this patch.

### 1.1 Decisions fixed by this revision

| Topic | Required first implementation |
| --- | --- |
| Build versus plane | Build lifecycle is separate from concurrent source-plane activity. |
| INFO cadence | One periodic line per build, approximately every 10 seconds using actual elapsed time. |
| Detailed cadence | One shared coordinator, approximately once per second, independent of the build worker pool. |
| Events | `AdjacencyBuildSample`, `AdjacencyBuildSlowWork`, and a separate shared `AdjacencyBuildPressureSample`. |
| Slow-work threshold | JFR default of 100 ms, configurable through JFR settings. |
| Current stalls | Coherent ongoing worker/range state and age; interval state-residence accounting includes unfinished operations. |
| Linux read volume | Separately scoped process `/proc/self/io` `read_bytes`; cgroup `io.stat` is deferred. |
| Linux limits | Local cgroup settings, with effective hierarchical headroom unknown; no ancestor-monitoring subsystem. |
| Event gating | Three independent effective event gates. Only the pressure gate enables platform polling. |
| Timing detail | Coarse real boundaries; the current fused scanner/inline-build operation is labelled `SCAN_BUILD`. |
| Delivery guarantees | Exactly one logical terminal transition on controlled paths; diagnostic delivery is best effort. |
| Acceptance | Correctness, failure isolation, recording interpretation, and measured overhead are separate gates. |

Requirements using **must** are acceptance requirements. Optional measurements may be omitted only with the specified unavailable/not-applicable representation. They must not be replaced with misleading approximations.

## 2. Identity, ownership and lifecycle

### 2.1 Attempt identity

Create one small telemetry context when the existing lifecycle accepts a concrete build attempt, before any existing build-permit or resource-admission wait and before opening the source. A deferred request repeatedly checked by a scheduler is not a new attempt on every check. Do not introduce an admission mechanism on a branch that lacks one.

Each context has a process-local unique positive `buildId`, the existing safe repository label, and a monotonic creation time. Use one shared ID generator for the telemetry runtime; if multiple independent runtime/classloader instances are supported, include an instance identity in the capture manifest and preserve uniqueness of the effective join key. IDs and counters are never reused across attempts. A retry creates a new context and ID; a retry relationship may be reported in lifecycle metadata without joining its work counters.

Use monotonic time for durations and rates. JFR/log wall timestamps provide external alignment. Before the source is pinned, `snapshotRevisionKnown=false`; populate the actual data revision after pinning. Do not substitute an LMDB transaction ID for the data revision or query the source merely to populate a diagnostic field.

The context is owned by the attempt lifecycle, not by one scanner. Carry its identity through asynchronous completion, candidate construction, replay, successful publication, and candidate discard. A generic notification that the published base changed is not proof that this attempt published: consolidation and other replacements can also change a base.

### 2.2 Build lifecycle

| Phase code | Meaning |
| --- | --- |
| `WAITING_ADMISSION` | The attempt exists but an existing permit/resource admission is pending. |
| `OPENING_SOURCE` | Opening/pinning the actual source family. |
| `PREPARING` | Catalog enumeration, coverage/range planning, or existing initial workspace admission. |
| `SCANNING` | One or more source planes have scan/build work. |
| `FINALIZING` | Finishing ranges/fragments, assembling the candidate, or building optional derived structures. |
| `REPLAYING` | Applying existing catch-up/replay work to the candidate. |
| `CANDIDATE_READY` | The candidate is built and awaits publication or discard. |
| `PUBLISHING` | Existing publication operation is in progress. |
| `TERMINAL` | The attempt has reached one logical terminal outcome. |

These are observational labels, not a new state machine governing the build. Follow actual branch behavior; a phase may be absent or revisited. Range finalization can overlap other scanning, so local operation state may be `RANGE_FINALIZE` while build phase remains `SCANNING`. Record non-range work with plane/range unavailable.

Source-plane identity uses the existing four plane IDs: outgoing-explicit, incoming-explicit, outgoing-inferred, incoming-inferred. Preserve the branch's existing numeric mapping. A sample associates its plane with the actual index order when known. Empty or inapplicable planes must not be invented as active work.

### 2.3 Outcomes and terminal ownership

Terminal codes are `PUBLISHED`, `CANCELLED`, `MEMORY_REFUSED`, `INVALIDATED`, `SUPERSEDED`, `UNAVAILABLE`, and `FAILED`. `UNAVAILABLE` covers supported source/index/reader-capacity limitations that prevent an attempt from proceeding; it must carry a bounded reason code. The lifecycle owner selects the outcome according to the existing result, never according to a telemetry-side policy. A failure of an optional derived structure is a capability limitation, not automatically a terminal failure of the base build.

Candidate-built and publication messages remain distinct. Record `candidateBuilt`, the pinned revision, and replay/applied revision when available. A candidate discarded after construction must terminate without a false publication message. A publication-versus-cancellation race must report the actual winning lifecycle transition.

Every controlled completion, exception, cancellation, early close, and shutdown path must arbitrate one logical terminal transition and unregister the context. Abrupt process death cannot guarantee event delivery. An emitter failure must not replace the original exception, alter interruption state, prevent cleanup, or keep a context alive. A late worker completion after shutdown must still release/discard its candidate according to existing ownership rules.

The sampler registry holds bounded diagnostic state, not ownership of transactions, scanners, arenas, candidates, or retained snapshots. Successful publication transfers real allocation ownership normally. Tests assert release of temporary/unpublished resources on failure and full release after published state/readers are torn down, rather than demanding zero charges immediately after successful publication.

## 3. Work, ranges and concurrent observation

### 3.1 Count definitions

A source statement visit is one quad returned to the adjacency scanner by its source cursor/iterator. Count visits before coverage filtering. A visited statement rejected by filtering still counts; keys bypassed by a seek do not. Visiting the same RDF statement in both directions counts once in each scan. Predicate/context catalog enumeration is preparation work, not an extra pass of source-statement visits.

Maintain monotonically increasing per-plane visit counts and an attempt aggregate. Optional matched statements, skipped visits, emitted pairs and output rows must have separate names. An emitted pair is not a source visit when the scanner can filter. An output row is a completed logical adjacency row; partial row fragments must not be presented as unique rows. Leave that gauge unavailable if the implementation cannot expose it cheaply and accurately.

Use existing batch boundaries to publish counts and flush remainders at range completion, failure and cancellation. Plain local arithmetic inside a record loop is allowed when already needed for scanning; do not add per-record shared atomics, timers, JFR objects, or logger calls. For non-batched paths, publish at an existing bounded progress/cancellation checkpoint, or a cheap count-based checkpoint with a documented maximum lag. Never change data processing to satisfy telemetry cadence.

Cover full scans, selected-predicate scans, predicate-constrained/range scans, and fallback scanner paths. The current scanner's `cursorRowsScanned`, `cursorRowsMatched`, and `cursorRowsSkipped` are reference semantics; its logging paths are not interchangeable. Preserve cancellation polling independently when moving existing logging.

An empty matched predicate catalog does not imply an empty source scan: a fallback cursor may still visit rejected statements. Preserve those real range observations and source visits. Distinguish them from the synthetic empty fragment required for merging when the source has no active planes; that fragment does not invent an active scan plane.

### 3.2 Range definitions

Range IDs are the existing immutable build-local ordinals after planning/coalescing. The range key is `(buildId, rangeOrdinal)` with plane and index as metadata. Do not renumber live ranges or interpret ordinal distance as physical pages.

| Field | Meaning |
| --- | --- |
| `claimedRanges` | Number of real ranges successfully assigned to workers in the sample scope. |
| `completedRanges` | Number successfully completed in scope; a count, not a completion frontier. |
| `lowestUnfinishedRangeOrdinal` | Lowest ordinal among claimed, nonterminal ranges in scope. |
| `furthestClaimedRangeOrdinal` | Highest real ordinal successfully claimed in scope. |
| `oldestRangeOrdinal` | Longest-running live range when all starts are known, with ties broken by ordinal; otherwise a deterministic representative, explicitly marked incomplete. |
| `oldestRangeAgeNanos` | Actual age when its start was observed; otherwise unavailable. |
| `oldestRangeState` / `oldestStateAgeNanos` | Current coarse operation and its age, distinct from the range's age. |

Exhausted scheduler counter increments are not claims. Failed/cancelled ranges do not become successful completions. No field infers an unfinished ordinal from a completion count. If any live range's actual start was not observed, set `oldestSelectionComplete=false` and select the lowest live ordinal as a representative. The decoder labels this a representative, not the longest-running range; its full age remains -1 when unknown. Current range/state evidence must remain available even when every live range began before recording was enabled.

A plane finishes only after all its planned real ranges are terminal, or attempt termination guarantees no more work for it. A temporarily zero active-reader count between ranges is not plane completion.

### 3.3 Bounded observation

Use one fixed diagnostic slot per admitted worker plus a coordinator/lifecycle slot. Each slot contains a coherent plane/range/state tuple, observed start times, counts, and a fixed number of cumulative state-time cells. Additional telemetry memory is O(workers × four planes), plus O(active attempts) registry state; it must not grow with statements or completed ranges.

Publish tuples with a Java-memory-model-correct bounded snapshot protocol. A sampler may retry a contended slot a small fixed number of times (initial target: three). It must not block on a build lock or wait for workers to reach a barrier. If it cannot obtain coherent required state, mark the affected sample partial/unavailable and reset its timing baseline. Retain observation age for stale counts rather than manufacturing a zero-progress interval.

When a required worker slot is incoherent, `readersActive` is unavailable (-1), not the sum of the remaining readable slots. A partial count cannot be presented as exact occupancy in either INFO or JFR.

Different workers can be observed at slightly different instants. Aggregate samples are observational, not globally atomic cuts. Per-worker tuple coherence and honest validity are required; exact global synchronization is prohibited. The monotonic observation timestamp must fall inside the successful validation window for the slot's cumulative totals and open-state tuple. Do not extrapolate an accepted older tuple using an unvalidated later timestamp. Use bounded validation/retry or mark the observation unavailable; no build lock or mutable application callback is acquired to take the timestamp.

## 4. INFO logging

Reuse and extend existing start, scan progress, candidate-built, memory milestone and publication log sites. Preserve existing field names and append build identity/scope fields where necessary. Replace competing scan-progress emitters with one build-level cadence; do not leave duplicate per-worker progress output.

Emit lifecycle messages for attempt start, significant phase/plane changes, candidate completion, publication, and terminal non-publication outcomes. Log a noticeable admission wait explicitly; use the 10-second progress interval as the initial noticeable-wait threshold. State changes may emit immediately, but are not additional periodic scan lines.

While an attempt remains active, the coordinator proposes at most one periodic INFO line per 10-second interval. During scanning it contains repository, build ID, build phase, actual active-plane set/index orders, attempt-cumulative `scannedStatements`, interval `scanStatementsPerSecond`, and reader counts. If more than one plane is active, use an explicit mixed/set representation rather than the most recently entered plane. Outside scanning, emit the current operation/wait state and elapsed age; do not present a permit wait as a zero-throughput scan.

The rate is the difference between valid attempt counter observations divided by the actual monotonic elapsed interval, not a fixed 10 seconds. Round only the display value. Reset the rate baseline after an observation gap or incompatible counter observation. If INFO starts disabled or a disabled INFO gate is observed, the first later progress line has no rate. Subsequent rates require two compatible fresh endpoints. Gate changes entirely between coordinator observations are not observable. Coherent counts whose publication age spans the observation interval, or whose age is unknown, cannot seed a rate. Retain their cumulative count, report the rate as unavailable, and require a fresh baseline followed by another compatible fresh endpoint before rates resume. This uses existing batch-publication timestamps and adds no worker timing. No percent-complete estimate is allowed without a denominator representing the same work.

Each reader count describes a different stage of the build.

- `readersConfigured` is the configured build-reader maximum.
- `readersPinned` records how many LMDB readers successfully pinned the source snapshot, or -1 when unavailable.
- `readersAdmitted` counts workers admitted to scan after range planning and initial workspace reservations. If those reservations fail, zero workers have been admitted.
- `readersActive` counts workers inside the source-scan call in this scope, including synchronous inline work. Detailed samples report wait states separately.

Optional separate encoder or queue fields are present only when that architecture exists. Guard formatting, summaries and varargs construction with the relevant logging gate. Worker hot paths only publish primitive diagnostic state. No logger call, platform read or event payload formatting is added inside a cursor callback or lock-critical section.

## 5. Coarse timing and ongoing work

### 5.1 Timing boundaries

All reported times are wall-clock residence times unless explicitly named CPU time. Worker-time sums may exceed build elapsed time. They are not estimates of disk-I/O time. CPU sampling is optional follow-up evidence using standard JFR/profiling facilities; the first custom schema does not infer CPU or I/O from wall time.

| Operation code | Instrument only at this real boundary |
| --- | --- |
| `SCAN_BUILD` | Outer scanner invocation, including fused cursor read, decode, grouping and synchronous inline encoding. |
| `RANGE_FINALIZE` | Existing range-local finishing operation outside the scanner invocation. |
| `BUILD_FINALIZE` | Existing candidate assembly/merge/optional derived construction, with bounded detail codes if useful. |
| `PERMIT_WAIT`, `MEMORY_WAIT` | An existing contiguous blocking admission wait; an immediate refusal is an outcome, not an invented wait. |
| `RANGE_WINDOW_WAIT`, `PLANE_BARRIER_WAIT` | Only an existing scheduling wait on the target branch. |
| `ENCODER_INPUT_WAIT`, `ENCODER_OUTPUT_WAIT` | Only an existing separate-encoder queue wait. |
| `OPEN_SOURCE`, `PREPARE`, `REPLAY`, `PUBLISH`, `OTHER` | Existing coarse non-range operations. |

Do not wrap per-record decoder calls, `pair`/visitor callbacks, or individual RDF values. Initially the source implementation has fused scan/build work: a long `SCAN_BUILD` event locates the operation but cannot alone distinguish disk access from computation. A separate coarse timer may be introduced only when the real implementation already has a suitable boundary.

The sample's time buckets are exclusive per observed slot: scan/build, finalization, explicit waits, and other tracked work. Nested waits suspend the outer residence bucket. Slow-work spans may be inclusive; their `timingSemantics` states `INCLUSIVE_SPAN` and the decoder must not sum nested spans as exclusive time.

### 5.2 Interval occupancy including open operations

For each coherent worker observation at monotonic time t, compute cumulative residence as completed state residence plus the observed suffix of the currently open state. Interval residence is the difference between successive compatible cumulative observations. Closing a state and opening its successor must publish consistently so the same duration is not added again at completion.

A wait spanning three sample intervals contributes to all three intervals. Its completed slow-work span may arrive later. At least the live range/operation identity, current state and observed age remain visible in a recording captured before the wait completes. Outside scanning, the lifecycle slot provides the same ongoing-state evidence for admission, pinning, replay and publication.

Timers are gated by the sample or slow-work event's effective enablement. On observed sample enablement, establish a new measurement epoch and baseline; do not backfill pre-enable work. If the actual range/state start was not observed, its full age is unavailable and `timingCoverage=OBSERVED_SUFFIX`; observed residence after the baseline remains usable. On incompatible or incoherent timing observations, publish unavailable interval times and establish a fresh timing baseline. `measurementEpoch` changes on an observed sample-gate restart or incompatible work-count-domain reset. A timing-only reset does not increment it or discard valid count baselines.

## 6. JFR event contract

Use category `{"RDF4J", "LMDB"}`, `@Enabled(false)` and `@StackTrace(false)` for all three events. Use primitives and `String` payload fields; never rely on boxed numbers, enum objects, arrays or `Optional` fields. Annotate duration/byte fields with their correct JFR units. JFR supports a restricted payload type set, and defaults otherwise require explicit opt-out annotations [R1–R4].

Strings use stable bounded codes. Unknown strings are null. Numeric nonnegative metrics use -1 for unavailable/not applicable unless a validity flag/mask is defined below. Zero is always a measured zero. Actual data revisions use an explicit known flag, not a reserved revision value. The decoded table expands statuses to readable values and leaves unavailable numbers blank.

### 6.1 `org.eclipse.rdf4j.lmdb.AdjacencyBuildSample`

This is an instantaneous event with no slow-work threshold. Emit at most one periodic sample per active plane per approximately one-second tick during scanning. Emit aggregate build boundary/terminal events and one aggregate heartbeat per tick outside scanning. Emit initial and final plane samples even for short planes. When sampling is enabled before a plane begins, retain its primitive count baseline and observation time before its first visit, then a final flushed observation after its last real range becomes terminal. A later coordinator emission preserves those actual observations; it must not reconstruct both from one later counter read. Keep only fixed initial/final cells for each of four planes, without a per-range event queue. For mid-plane enablement, baseline the actual observed counters rather than inventing an initial zero. Notifications never add a build barrier.

If sampling starts or resumes while the last range is finishing, close the plane in the epoch that observed it active. A later epoch must not replay a completed plane.

A periodic observation must not overtake an already captured final plane observation. Within a plane and measurement epoch, observation times remain monotonic in producer sequence, including when final-snapshot publication is delayed or a periodic snapshot is already in flight. Preserve the real closing interval without adding a worker lock or barrier.

| Field(s) | Type/unit | Contract |
| --- | --- | --- |
| `buildId`, `measurementEpoch`, `sampleSequence` | long | Attempt ID; observed sampling epoch; attempt-monotonic sequence, never reused. |
| `repository` | String | Existing safe repository label. |
| `snapshotRevisionKnown`, `snapshotRevision` | boolean, long | Actual pinned revision when known. |
| `sampleKind` | String | `BUILD_BOUNDARY`, `BUILD_TERMINAL`, `BUILD_INTERVAL`, `PLANE_BASELINE`, `PLANE_INTERVAL`, `PLANE_END`. |
| `phase`, `phaseDetail`, `outcome` | String | Build lifecycle, bounded optional detail, terminal result or null. |
| `candidateBuilt` | boolean | Whether this attempt completed candidate construction. |
| `plane` | int | Existing plane ID; -1 for aggregate build scope. |
| `indexOrder` | String | Actual order for the plane, otherwise null. |
| `buildElapsedNanos`, `observationEpochMillis` | long, ns/ms | Actual observation time since attempt creation and its wall timestamp for external alignment; preserve both when emission is delayed. |
| `intervalNanos` | long, ns | Actual compatible interval, including a closing `PLANE_END` interval; -1 for a first/baseline or non-interval lifecycle record. |
| `scannedStatements`, `outputRows` | long, counts | Cumulative source visits and optional logical output rows in the stated scope. |
| `countsValid`, `countsObservationAgeNanos` | boolean, long/ns | Whether counts are a coherent usable observation and age of the oldest contribution. |
| `claimedRanges`, `completedRanges` | long, counts | Defined in section 3.2. |
| `readersConfigured`, `readersPinned`, `readersAdmitted`, `readersActive` | int, readers | Section 4 defines these counts. Each sample retains the values at observation time. |
| `lowestUnfinishedRangeOrdinal`, `furthestClaimedRangeOrdinal`, `oldestRangeOrdinal` | long | Valid real ordinals or -1. |
| `oldestRangeAgeNanos`, `oldestStateAgeNanos` | long, ns | Actual observed ages or -1. |
| `oldestRangeState`, `workerRole`, `timingCoverage` | String | Coarse state; `READER`, `ENCODER`, `COORDINATOR` or null; `FULL`, `OBSERVED_SUFFIX`, `UNAVAILABLE`. |
| `oldestSelectionComplete` | boolean | False when unknown start times prevent a reliable oldest-by-age selection. |
| `scanBuildWorkerNanos`, `finalizeWorkerNanos`, `waitWorkerNanos`, `otherWorkerNanos` | long, ns | Exclusive interval residence; -1 when invalid/baseline. |
| `queueDepth`, `queuedBytes`, `encodersActive` | int, long/bytes, int | Optional existing separate-encoder measurements; -1 if inapplicable/unavailable. |
| `adjacencyAccountBytes`, `adjacencyAccountObservationAgeNanos` | long, bytes/ns | Cheap already-available account gauge and age, or -1. This is account-wide modelled/charged usage, not measured heap or attempt-only allocation. |
| `processPressureScopeId`, `processPressureGeneration`, `processPressureSequence` | long | Latest PROCESS pressure tuple available at observation time, all -1 if absent. |
| `cgroupPressureScopeId`, `cgroupPressureGeneration`, `cgroupPressureSequence` | long | Latest CGROUP_V2 pressure tuple available at observation time, all -1 if absent. |

For non-range heartbeats, `oldestRangeOrdinal=-1`; the state/role/state-age fields describe the lifecycle operation. Completed final plane records retain final cumulative counts. The decoder derives statement/row deltas from compatible cumulative observations keyed by `(buildId, plane, measurementEpoch)` and actual observation times. Aggregate boundary counts and plane counts are alternative views and must never be added together. Baseline/gap handling applies independently to count and timing validity.

### 6.2 `org.eclipse.rdf4j.lmdb.AdjacencyBuildSlowWork`

Use `@Threshold("100 ms")`. Gate allocation with this event's effective type enablement. Begin at an observed coarse operation/wait start, end at completion, then use `shouldCommit()` before collecting expensive payload. Do not duplicate the configurable threshold with a hard-coded filter. Effective settings can be shared across concurrent recordings [R1, R5].

Payload fields are `buildId:long`, `repository:String`, `snapshotRevisionKnown:boolean`, `snapshotRevision:long`, `measurementEpoch:long`, `phase:String`, `plane:int`, `indexOrder:String`, `rangeOrdinal:long`, `workerRole:String`, `operation:String`, `timingSemantics:String`, `timingCoverage:String`, `scannedStatements:long`, `outputRows:long`, and `outcome:String`. Work counts are the observed operation's deltas, not attempt totals. Unknown range/counts use -1. Outcome codes are `COMPLETED`, `CANCELLED`, `REFUSED`, `INVALIDATED`, and `FAILED`, according to actual operation behavior.

Capture the current sample measurement epoch at span start if one exists, otherwise use -1. It is contextual: slow-work creation does not require the sample gate, and consumers join spans by build/range identity rather than demanding an epoch match. A span retains its start epoch if sampling changes while it runs.

Use the built-in JFR start time and duration. For work already in progress at enablement, do not invent a retroactive full span. Start a slow-work event at the next observed operation boundary; the periodic sample supplies the observed suffix of the current operation. An unfinished span is explained by ongoing samples rather than assumed to have been committed.

### 6.3 `org.eclipse.rdf4j.lmdb.AdjacencyBuildPressureSample`

This event has no `buildId`: it measures a shared resource scope. Use JFR `begin()` at acquisition start and `end()` when the acquisition attempt finishes, with a zero threshold rather than the slow-work threshold. Its built-in start timestamp identifies acquisition start even if commit/emission occurs later. Emit at most one PROCESS record and one CGROUP_V2 record per coordinator tick. Each build sample references the two scopes separately. Repeated references are context, never independently attributable consumption.

| Field(s) | Type/unit | Contract |
| --- | --- | --- |
| `scopeKind`, `scopeId` | String, long | `PROCESS` or `CGROUP_V2`; opaque process-local ID with no path. |
| `scopeGeneration`, `sampleSequence` | long | New generation after source replacement or observed pressure-collection restart; sequence within it. |
| `sampleIntervalNanos`, `sampleReadDurationNanos` | long, ns | Actual elapsed time between acquisition starts, and current acquisition duration. First interval is -1. |
| `validMask`, `baselineMask`, `resetMask`, `unlimitedMask` | long bit masks | Meanings below; bit positions fixed by the metric table. |
| `processIoStatus`, `cgroupResolutionStatus`, `memoryStatStatus`, `memoryEventsStatus`, `memoryPsiStatus`, `ioPsiStatus`, `memoryCurrentStatus`, `memoryHighStatus`, `memoryMaxStatus` | String | `OK`, `PARTIAL`, `ABSENT`, `DENIED`, `IO_ERROR`, `PARSE_ERROR`, `UNSUPPORTED`, `NOT_APPLICABLE`. |
| `ancestorVisibility`, `memoryEventsScope` | String | `UNKNOWN` in v1; events scope `HIERARCHICAL`, `LOCAL_BY_MOUNT_OPTION`, or `UNKNOWN`. |

Every metric field below is a primitive long. Byte gauges use bytes; PSI totals use microseconds; page/fault/event counts remain counts. An invalid numeric field is ignored regardless of its Java default. A mask bit is `1L << bit`.

| Bit | Metric field | Source/key | Kind/unit |
| --- | --- | --- | --- |
| 0 | `processReadBytesDelta` | `/proc/self/io`: `read_bytes` | Counter delta, bytes; PROCESS only. |
| 1 | `cgroupFileRefaultPagesDelta` | `memory.stat`: `workingset_refault_file` | Counter delta, base pages. |
| 2 | `cgroupMajorFaultsDelta` | `memory.stat`: `pgmajfault` | Counter delta, faults. |
| 3 | `cgroupReclaimScannedPagesDelta` | `memory.stat`: `pgscan` | Counter delta, pages across reclaim, not file-only. |
| 4 | `cgroupReclaimedPagesDelta` | `memory.stat`: `pgsteal` | Counter delta, reclaimed pages. |
| 5 | `cgroupFileBytes` | `memory.stat`: `file` | Current bytes, including tmpfs/shared memory. |
| 6 | `cgroupAnonBytes` | `memory.stat`: `anon` | Current bytes. |
| 7 | `cgroupShmemBytes` | `memory.stat`: `shmem` | Current bytes; overlaps `file`, not additive. |
| 8 | `cgroupMemoryCurrentBytes` | `memory.current` | Current bytes. |
| 9 | `cgroupLocalMemoryHighBytes` | `memory.high` | Local configured limit, bytes or unlimited. |
| 10 | `cgroupLocalMemoryMaxBytes` | `memory.max` | Local configured limit, bytes or unlimited. |
| 11 | `cgroupMemoryHighEventsDelta` | `memory.events`: `high` | Counter delta, events. |
| 12 | `cgroupMemoryMaxEventsDelta` | `memory.events`: `max` | Counter delta, events. |
| 13 | `cgroupMemoryOomEventsDelta` | `memory.events`: `oom` | Counter delta, events. |
| 14 | `cgroupMemoryOomKillEventsDelta` | `memory.events`: `oom_kill` | Counter delta, events. |
| 15 | `cgroupMemorySomeMicrosDelta` | `memory.pressure`: `some total` | Counter delta, microseconds. |
| 16 | `cgroupMemoryFullMicrosDelta` | `memory.pressure`: `full total` | Counter delta, microseconds. |
| 17 | `cgroupIoSomeMicrosDelta` | `io.pressure`: `some total` | Counter delta, microseconds. |
| 18 | `cgroupIoFullMicrosDelta` | `io.pressure`: `full total` | Counter delta, microseconds. |

`validMask` means the gauge or interval delta is meaningful. `baselineMask` means a readable counter lacks a comparable predecessor. `resetMask` means a counter decreased and this interval has no delta. `unlimitedMask` means a limit was read as `max`; its numeric field is ignored. A bit cannot be simultaneously valid, baseline, reset, or unlimited. Unknown keys are ignored; missing/malformed known keys invalidate only affected fields/groups and never produce zeroes.

## 7. Linux sampler and attribution

### 7.1 Collection and source changes

Use an injected platform-neutral interface and a no-op implementation off Linux. Resolve the process's cgroup v2 membership using `/proc/self/cgroup` and mount information, accounting for mount roots and namespace-relative paths. Verify the resolved process scope. A namespace-relative `/` is valid when resolution identifies it as the process's actual cgroup. Ambiguous resolution, unavailable controllers, permission errors, unsupported layouts, or availability only of broader host/parent sources produce explicit unavailable status. Never substitute a broader scope for the resolved process scope [R6, R7].

Detect source identity changes/migration at the coordinator cadence. If identity changes during acquisition, discard that cgroup acquisition and baseline the newly observed scope. Do not repartition a mixed interval. When resolution becomes unavailable, invalidate cgroup counter baselines and stop presenting the previous generation as current: clear the build's cgroup tuple or reference the emitted unavailable observation. Keep raw paths internal; no absolute paths, RDF values, raw keys, or query text enter these events.

The sampler reads a bounded fixed set of files. PROCESS and CGROUP_V2 records have distinct scope identities; process I/O can remain valid when cgroup metrics are unavailable. `memory.events` is the selected file, not `.local`; preserve the known mount-option scope or label it unknown. Local limit gauges do not represent effective ancestor headroom, and no headroom number is derived.

A failed source read invalidates baselines for all counters in that source group. A missing or malformed individual counter in an otherwise readable source invalidates only that counter's baseline. The first subsequent successful reading of each affected counter is a baseline, not an interval delta; unaffected counters and groups continue normally. A decreasing counter sets its reset bit, emits no delta for that interval, and retains the new reading as its next baseline. A new source generation invalidates all previous counter baselines for that scope. Gauge validity applies only to the current reading. Never clamp negative deltas to zero or span an unavailable observation silently.

Measurements across several files are not an atomic kernel snapshot. `sampleReadDurationNanos` exposes acquisition skew. If collection overruns the cadence, skip missed ticks; do not queue catch-up reads. Use actual intervals for rates. Preserve group status in the decoder even when some sibling metrics are valid.

### 7.2 Limits of inference

Refault page counts are neither disk bytes nor file-specific evidence. Low or flat observed refaults do not prove cold first reads or absence of cache churn: scope and retained kernel refault history matter [R8]. Major faults do not distinguish a first touch from a refault.

Process `read_bytes` is a process-scoped storage-read signal; it is not exact LMDB-file I/O and is not substituted with `rchar` [R7]. Cgroup `io.stat`, device-topology discovery, device aggregation, host counters, and ancestor monitoring are deferred. No sampler changes OS hints, cache state, limits, or workload placement.

PSI `some`/`full` categories overlap, and memory/I/O pressure may overlap. Keep them separate; never add them to exclusive worker-time totals. A PSI percentage uses the pressure sample's own elapsed interval [R9]. Resource context is shared with other workloads in that scope, even when only one adjacency build is active.

## 8. Enablement, cadence and observer isolation

Use one shared bounded coordinator service, independent of the build worker pool. It tracks only active attempts and necessary pressure state. It performs periodic state snapshots and output without blocking worker progress or resource cleanup. INFO and detailed schedules share it; do not create a sampler per worker or a pending task per record/range.

| Effective gate | Enables |
| --- | --- |
| INFO only | Cheap counts, lifecycle and 10-second progress; no detailed worker timers or platform polling. |
| Build sample | Coarse worker timing/state and one-second build/plane sampling. |
| Slow work | Allocation/timing of actual coarse spans. |
| Pressure sample | Platform polling and shared scope records, only while at least one attempt is registered. |

All eight combinations of the three event gates are supported. Pressure alone does not enable worker timers. Sample/slow-work alone performs zero platform reads. When the last attempt unregisters, stop platform collection and discard its baselines; a later active period begins fresh. The scheduler must release repository-associated state when idle.

Check effective event enablement at coordinator ticks and relevant coarse operation boundaries. Changes take effect by the next such observation. Baselines reset on observed effective enablement gaps, not when any arbitrary recording starts/stops. Do not promise detection of an off/on toggle entirely between observations. Stopping one recording must not disable instrumentation still enabled by another. Recording-state callbacks may wake the coordinator but do not replace event-gate checks [R1, R10].

If a JFR periodic callback is used, it emits prepared snapshots and returns promptly; blocking file reads/logging do not execute inside it [R11]. An unavailable/broken JFR facility must leave normal build behavior and INFO logging usable. Do not add an independent enable flag that must be set in addition to JFR settings.

Catch diagnostic failures only at diagnostic boundaries, preserving original work exceptions and interruption. Isolate one bad provider/context so it does not permanently suppress later ticks for other attempts. Do not retain an unbounded retry/event buffer. Logging or pressure collection delays can delay observations; the capture exposes actual intervals and gaps instead of claiming a hard real-time cadence.

## 9. Decoding and capture interpretation

Provide a documented decoder based on supported JFR reading APIs. Its outputs include build/plane samples, slow-work spans, shared pressure samples, and a joined timeline. Join pressure records by the complete scope/generation/sequence tuple. A missing referenced record is a gap; it must not become zero or a freshly fabricated interpolation. Report the pressure interval separately from the build interval. A pressure delta covers the preceding-to-current acquisition-start interval in one generation; acquisition duration exposes sampling uncertainty, not that delta interval. Build observations use preserved observation time, not delayed event-emission time. Do not sum pressure references across builds or aggregate boundary counts with plane counts.

The decoder must retain baseline/reset/unlimited/unavailable states, timing coverage, count observation age, actual intervals and source generations. Compute rates only from compatible observations. A lifecycle boundary record may supply final cumulative counts without itself being an interval record. A final plane observation closes its preceding compatible count interval even for a short plane; timing is valid only if a timing baseline existed.

Retaining a count endpoint for diagnosis does not make it eligible as a rate baseline. After a stale or unknown-age endpoint, the first fresh count observation establishes a new baseline; rates resume only across the following compatible fresh interval. Apply this rule even when a rolling recording begins at the stale or unknown-age endpoint. Retain raw cumulative counts without compressing unobserved progress into a one-tick rate.

| Observed together | Supported first interpretation | Next discrimination |
| --- | --- | --- |
| High process read volume, low observed refaults, good throughput | Compatible with cold first touches or over-read; thrashing is not established. | Check scope/coverage, index sizes and controlled fresh/cached comparisons. |
| Rising file-refault rate and I/O pressure with falling scan/build throughput | Evidence of cache churn in the observed scope. | Correlate planes/ranges/readers; repeat in an isolated cgroup if attribution is ambiguous. |
| Long-running range with later ranges complete | Work skew or a stalled range. | Inspect current operation/age, completed slow spans, standard CPU/GC evidence and read/pressure context. |
| Existing queue saturation or explicit admission waits | Evidence of actual backpressure/admission. | Compare producer/consumer occupancy and budget decisions; do not invent queues absent from the branch. |
| Long `SCAN_BUILD`, little observed I/O pressure | Work is slow inside the fused scan/build operation. | Use standard CPU sampling/profiling to separate decode, grouping, encoding, GC or scheduling effects. |

A slow cold run, an OOM message, wall-minus-CPU time, or a low refault count alone does not establish or exclude a page-cache problem.

## 10. Verification and acceptance

### 10.1 Deterministic contract tests

Inject monotonic clocks, diagnostic sinks, event gates and platform sources. Verify actual-interval rates, 10-second INFO cadence, one-second detailed cadence without catch-up bursts, retry IDs, baseline/epoch changes, numeric validity and JFR metadata units. Test each event gate combination and assert zero platform reads when pressure is disabled.

Hold one plane's range while another plane proceeds; verify correct plane/index/range attribution and absence of a telemetry barrier. Complete ranges out of order and exhaust the scheduler counter; verify counts, real maximum claim and unfinished/oldest fields independently. Keep an operation open across at least three samples and stop a recording before it ends; verify ongoing-state evidence and interval occupancy with no completion-time double count. Force an incoherent slot read and verify bounded work, explicit invalidity and rebaselining.

Test unified/root namespace/subtree mounts, alternate mount locations, missing/hybrid controllers, reordered/unknown keys, partial missing metrics, `max`, permission and parse failures, a decreasing counter, recovery after a failed read, source migration/replacement, and source changes during acquisition. Include a known counter missing for one otherwise successful sample and returning on the next: recovery must produce a baseline, not a delta spanning the missing observation. A valid process sample must survive cgroup failure. Verify the shared pressure tuple is not duplicated as build-attributed consumption.

### 10.2 Lifecycle, parity and ownership

Use deterministic explicit/inferred, incoming/outgoing, named/default-context fixtures with full and selected coverage, enough skew to exercise range overlap and continuation. Cover normal build/replay/publication, required and optional memory refusal, supported source unavailability, invalidation/retry, candidate discard/supersession, cancellation in each reachable phase, shutdown, and waiting/cancelled permit paths only where they exist.

Verify exact adjacency/query output or an independently defined canonical content hash; counts alone are insufficient. Check cancellation polling with INFO and all custom events disabled. Inject a diagnostic failure while the build also fails and ensure the original error survives. Check final context deregistration, unchanged resource ownership and charge release after the appropriate teardown point.

### 10.3 Real JFR integration

Record a short real build with the custom events enabled and read it back. Verify field presence/types/units, build and scope joins, short-build/plane boundaries, terminal uniqueness, threshold control and missing states. Test settings changes during an ongoing operation and two overlapping recordings with different settings. Use injected-clock unit tests for exact duration arithmetic; integration timing assertions allow scheduling tolerance and never require an exact sleep duration.

### 10.4 Measured overhead

The following are engineering acceptance targets chosen for this patch, not measured results: at most 1% throughput regression with custom instrumentation/INFO disabled; at most 2% for INFO mode; at most 5% incremental overhead for the complete custom diagnostic mode against its matched recording control. Preserve the same ordinary JVM/JFR settings in each comparison. These targets do not describe the overhead of enabling a different general-purpose profiling configuration.

Measure original controls and the new disabled, INFO, sample-only, pressure-only where relevant, and complete diagnostic modes with repeated interleaved runs. The complete mode enables all three custom events. Use at least five paired runs per acceptance comparison and runs long enough to include several intervals (initial target: at least 30 seconds per timed arm). Report every result, paired throughput ratios, spread/uncertainty, allocation, peak telemetry state, event counts and recording size. Include warm controls and a reproducible cold/pressured setup when available.

No new per-record allocation/shared atomic/timer is accepted. Telemetry memory must remain bounded as specified. A tiny benchmark that never reaches a periodic tick is not evidence of periodic overhead. Noisy/inconclusive measurements must be labelled inconclusive; a material unexplained regression blocks performance acceptance. Do not put fragile percent-level assertions into ordinary unit-test CI. Revisit measurement noise or implementation cost with a bounded follow-up, not indefinite benchmarking or selective best-run reporting.

### 10.5 Production diagnostic run

Record exact code/JDK/kernel revisions, dataset identity and input/output hash, relevant LMDB index sizes/orders, reader configuration/admission, heap and adjacency budgets, cgroup source/limits/visibility, storage context, other workload activity and initial cache condition. Establish a dedicated cgroup before JVM startup/loading/warm-up when available; migration does not retroactively move all existing memory charges [R6]. Obtain an unloaded baseline externally or through the harness without adding an artificial build barrier.

Provide a tested JFR settings file and commands/runbook, INFO logs, a bounded recording, decoded tables and coverage/gap metadata. State whether retention covers the whole build or a rolling window; bounded size/age may remove earlier events [R12]. Rolling-window samples must retain enough identity/configuration context to be useful without the start event. Standard CPU, GC and pause context may be enabled in the capture preset and must be held constant in matched overhead controls.

The production run is required for a claim about the real paging problem, not to merge correctly tested instrumentation. If relevant refault/pressure/read signals were unavailable during the slowdown, the cache-churn conclusion is inconclusive even when the sampler correctly represented its limitations. The instrumentation must not promise a cause from an under-observed run.

## 11. Later policy experiments

Keep adaptive reader counts, scheduling barriers/windows, one-scan reverse-run construction, and LMDB read-ahead changes out of the observability implementation. Under a real visible cache limit, establish repeated refault evidence and show that the baseline is actually affected before changing policy. Compare baseline, barrier only, window only, and both at fixed reader count, then vary two/four/eight readers with total workers held constant where applicable. Interleave warm/cold controls and preserve all outputs/results.

Adaptive admission should be considered only if fewer readers improve a demonstrated pressured case. One-scan reverse runs must account for extra sorting, temporary writes/reads and CPU while preserving contexts and statement kind. A normal-versus-`MDB_NORDAHEAD` comparison belongs in an isolated build/read experiment, not a global live setting change [R13]. Keep JVM-wide build-permit decisions separate from paging claims.

## 12. References and implementation anchors

References support API/kernel semantics; performance targets and architecture choices above are design decisions of this specification.

- **R1:** [JDK 25 JFR Event API](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Event.html).
- **R2:** [Enabled annotation](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Enabled.html).
- **R3:** [StackTrace annotation](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/StackTrace.html).
- **R4:** [Timespan annotation](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Timespan.html).
- **R5:** [Threshold annotation](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Threshold.html).
- **R6:** [Linux cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html).
- **R7:** [Linux proc filesystem, process I/O and mount information](https://docs.kernel.org/filesystems/proc.html).
- **R8:** [Linux workingset/refault implementation](https://github.com/torvalds/linux/blob/master/mm/workingset.c).
- **R9:** [Linux Pressure Stall Information](https://docs.kernel.org/accounting/psi.html).
- **R10:** [FlightRecorderListener](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/FlightRecorderListener.html).
- **R11:** [FlightRecorder and periodic callbacks](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/FlightRecorder.html).
- **R12:** [Recording retention](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html).
- **R13:** [LMDB flags](https://github.com/LMDB/lmdb/blob/mdb.master/libraries/liblmdb/lmdb.h).
- **S1:** [Paged builder](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbPagedCsfBaseBuilder.java): range planning/claiming, fused callbacks, range finalization and optional projection refusal.
- **S2:** [Source scanner](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyTripleStoreScanner.java): all scan paths and existing visit counters.
- **S3:** [Source transaction family](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyBuildTxnFamily.java): pinned revision and actual scanner capacity.
- **S4:** [Direct adjacency store](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore.java): candidate build, replay and publication logs.
- **S5:** [Memory account](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyMemoryAccount.java): modelled/charged categories and milestones.
- **S6:** [Existing native event pattern](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeExecutionPhaseEvent.java): category, enablement and stack-trace defaults.
- **S7:** [Adjacency applier](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/AdjacencyApplier.java): attempt scheduling, asynchronous completion/discard and shutdown ownership.

## 13. Revision history

- **Revision 1, 11 December 2026:** initial INFO/JFR observability proposal and evidence-before-policy constraints.
- **Revision 2, 11 December 2026:** separates concurrent planes and attempt lifecycle; defines ongoing interval timing, range semantics, shared pressure events and concrete schemas; chooses process read bytes for v1; specifies validity, dynamic gates and terminal ownership; adds fault/overlap coverage, measured overhead targets, and production-retention rules.
- **Revision 3, 12 December 2026:** clarifies fresh count-baseline recovery in both INFO and decoding, observed INFO gaps, unknown reader occupancy, closing-plane observation order, and real fallback visits with an empty matched catalog. These refinements preserve the event schema and build policy; follow-up validation is recorded separately from the original performance checkpoint.

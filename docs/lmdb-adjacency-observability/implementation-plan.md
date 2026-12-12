# LMDB adjacency-build observability — implementation plan

**Plan date:** 11 December 2026

**Implementation status (12 December 2026):** WP0–WP7 and the requested follow-up review are complete. The final follow-up source passes 166 Java tests; the unchanged decoder has fourteen passing tests. The preceding refinement checkpoint also passed a seven-arm output/cleanup/event-gate smoke comparison. [PR #6631](https://github.com/eclipse-rdf4j/rdf4j/pull/6631) carries the branch. See [follow-up-review.md](follow-up-review.md), [exec-plan.md](exec-plan.md) and [validation.md](validation.md) for current evidence and limitations. The original 45 measured builds and twenty-recording audit remain historical evidence for their pinned revision.

**Implemented baseline:** `68799c9526893999a6b97cd6bbd8477039ed4da8`. The measured checkpoint is `5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf`. Follow-up commit `0799731d79ff50edb25a71610554dd5bc82df53f` changes observation and decoder correctness. A final INFO freshness correction is identified by validated LMDB tree `7779ea6cbd1b78c480b7629eed7dc08dfbf2f773` in `validation-results.json`; its exact delivery commit is in the source manifest. Java benchmark source is unchanged. The short follow-up comparison verifies parity and event gates, not overhead targets.

**Reviewed baseline:** `HASMAC-AS/rdf4j` and upstream `main`, commit `8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8`.

**Target:** a new branch on `HASMAC-AS/rdf4j`, initially named `GH-0000-lmdb-adjacency-build-observability`, based on the current `main` when implementation begins. Record its exact base SHA.

**Authority:** revision 3 of [specification.md](specification.md) controls field names, availability semantics and acceptance requirements. This plan identifies implementation sequence, source hooks and evidence to produce.

## 1. Delivery boundaries

Deliver one observability change, organized into reviewable commits. It provides one attempt identity through admission, source pinning, construction, replay and publication; one INFO progress line per active build every 10 seconds; opt-in one-second JFR build samples, thresholded slow-work events initially at 100 ms, and separately scoped shared pressure samples.

Preserve the existing scheduler, range ordering, worker-count calculation, transaction-family admission, memory-account admission, publication and reference-count ownership. Do not introduce plane barriers, a global build permit, separate encoding workers, a new queue, read-ahead changes, cache eviction or adaptive concurrency. Instrument only waits and queues that actually exist at the implementation revision. Diagnostic code must not extend the lifetime of a transaction, candidate, arena, charge or published base.

A production-sized capture is required before drawing conclusions about paging policy. It is not a prerequisite for merging a correct, measured instrumentation patch. Merge validation uses deterministic fixtures, the existing build benchmark and lifecycle integration tests.

## 2. Source map and initial decisions

Production paths below are relative to `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/`. Test paths are relative to the corresponding `src/test/java/org/eclipse/rdf4j/sail/lmdb/` directory. Reconfirm each hook after updating the checkout.

| Source | Reviewed behavior | Planned responsibility |
|---|---|---|
| `AdjacencyApplier.java` | `startRebuild()` submits construction; `onBuilt()` owns candidate installation or discard; `close()` drains late worker outcomes. A rebuild can first drop a base and wait for retained readers. | Establish attempt ownership before applicable admission waits; carry an opaque observation token through the worker and completion callback; observe the existing final decision. |
| `AdjacencyIndexOps.java` | `Candidate` carries base, overlays and revisions; `build()` returns it to the applier. | Add the smallest package-private, no-op-compatible observation hook necessary to connect attempt start, worker execution and terminal result. Avoid a second ownership system. |
| `LmdbDirectAdjacencyStore.java` | `IndexOps.build()` pins the family, constructs the base and replays the sealed tail before returning a candidate; `published()` also sees base replacements from other maintenance. | Record pin, construction, replay and candidate-ready boundaries; reuse lifecycle log sites; associate publication with the originating attempt, not merely a changed base pointer. |
| `LmdbAdjacencyBuildTxnFamily.java` | Creates thread-confined readers under the existing pinning mechanism, caps available reader slots, and closes partial families on failure. | Record admitted scanners and pinned revision; provide build-scoped observation to sibling scanners without changing pinning or cleanup. |
| `LmdbPagedCsfBaseBuilder.java` | Plans/coalesces ranges, limits workers by workspace, dispatches all planes through one shared range cursor, builds inline, merges fragments and optionally constructs a projection. | Record planned/admitted workers, per-plane range state, inclusive work categories, finalization and candidate construction; keep range policy unchanged. |
| `LmdbAdjacencyTripleStoreScanner.java` | Full and covered batched scans have 2,048-row batches; selected outgoing scans also have a separate non-batched path. Cheap cursor scanned/matched/skipped counts already exist. | Publish source-visit counters at safe bounded boundaries for every scan path; move progress output off reader paths; record actual index names and count semantics. |
| `LmdbAdjacencyMemoryAccount.java` | Exposes synchronized modeled charge getters; allocation paths currently emit memory milestones. | Reuse modeled memory values where cheap; move diagnostic formatting/output outside accounting critical sections; do not add reservations or reinterpret charges as actual heap/RSS. |
| `evaluation/NativeExecutionPhaseEvent.java` | Existing events use the RDF4J/LMDB category, disabled-by-default enablement and stack-trace suppression. | Follow naming, registration and gating conventions; do not reuse native-query identities or query-recorder ownership. |

The current dispatch can overlap planes. The attempt has a lifecycle phase such as scanning; each range and per-plane sample has its own direction/statement-kind identity. The existing builder calls encoding callbacks inline, so an outer range timer is inclusive read/decode/group/encode work. Publish narrower timing only for genuine coarse boundaries.

## 3. Dependency order

| Work package / suggested commit | Depends on | Main output |
|---|---|---|
| WP0 — revalidate baseline and freeze the measurement contract | None | Source-hook map, schema, run manifest and initial baseline |
| WP1 — add attempt state and bounded coordinator | WP0 | Small package-private telemetry core and deterministic contract tests |
| WP2 — connect lifecycle ownership and INFO output | WP1 | Complete attempt lifecycle including candidate discard and cleanup |
| WP3 — instrument all scan paths and in-flight work | WP1, WP2 | Correct per-plane counts, worker state and honest timing boundaries |
| WP4 — add opt-in JFR events and recording controls | WP1, WP3 | Build samples, slow work, pressure-event schema, live enablement tests |
| WP5 — add shared Linux pressure sampling | WP1; schema coordinated with WP4 | One best-effort sampler and parser/availability tests |
| WP6 — prove parity, isolation and measured overhead | WP2–WP5 | Focused integration results and interleaved benchmark report |
| WP7 — finish capture tooling and operator guide | WP4–WP6 | Tested recording settings, decoder, sample capture and merge checklist |
| Operational follow-up — capture the large build | Merged patch and available workload | Evidence for subsequent paging experiments |

WP5 can proceed independently after WP1 freezes the sample schema. Keep changes to a shared file owned by one work package at a time. Tests supporting each commit land with that commit; WP6 assembles end-to-end evidence rather than deferring all testing.

## 4. Work packages

### WP0 — revalidate the implementation target

Create an isolated branch from the chosen current main revision, record the exact base SHA, and read repository instructions. Compare changed build code with the reviewed baseline. Locate any existing JVM-wide build permit or queue added since the review; instrument it only if present.

Inspect the applier's candidate ownership and all exception/close paths before choosing the observer interface. Establish one attempt per admitted construction attempt, including retries, without creating a new attempt for every coalesced rebuild request. If waiting for a retired base precedes source pinning, keep that wait observable without opening a reader early.

Check the specification's fixed field dictionary against implementation hooks: names, units, scope, cumulative versus interval meaning, validity indicators, reset rules, supported/not-applicable distinctions, and timing inclusivity. Keep the normative three-event encoding and Linux metric set. Use the existing post-coalescing global ordinal: range identity is `(buildId, rangeOrdinal)`, with plane as metadata. Do not renumber per plane. Preserve the baseline and all run parameters. Apply the provisional engineering targets selected in the specification: at most 1% throughput regression when custom instrumentation is disabled, 2% for INFO-only, and 5% for all custom diagnostic recording. These are acceptance targets, not measured results.

**Exit:** hooks and schema match the actual branch, and the original revision can run the chosen deterministic fixture.

### WP1 — build a bounded telemetry core

**Purpose:** make measurement state safe, bounded and independently testable before connecting it to construction.

Introduce a small attempt context, fixed-size per-worker state and a process-level coordinator. Names such as `LmdbAdjacencyBuildTelemetry` and `LmdbAdjacencyBuildTelemetryCoordinator` are proposed internal types, not existing APIs.

An attempt owns copied identity strings, primitive counters and small observation state. The build owner owns registration. The coordinator must not retain transactions, candidates or mutable build resources. Remove registrations on every terminal path; stop polling idle resources when no relevant recording or attempt exists. Keep a single bounded cadence and avoid an executor, sampler or retained history buffer per worker.

Use monotonic timestamps for rates, phase age and duration. Keep baseline epochs independent of the attempt ID so recording enable/disable can restart measurements without restarting the build. Snapshot worker state safely without build-wide locks or a stop-the-workers barrier.

Represent current range, operation/wait category, start age and last progress publication. Implement exclusive cumulative state residence including the observed suffix of open operations; derive compatible sample deltas without crediting time again at completion. A baseline gap or incoherent observation produces unavailable interval timing and rebaselining. This fallback is for invalid observations, not permission to omit normal interval occupancy. Do not split fused work into unsupported subcategories.

**Checks:** injected-clock cadence and rate arithmetic; two attempts and retry isolation; no cross-plane counter resets; bounded registrations; stale/torn observation handling; open interval spanning several samples and later completion; observer exceptions isolated from the build.

**Exit:** the core passes deterministic contract tests without invoking an LMDB reader or changing build policy.

### WP2 — attach lifecycle and INFO at the owning layer

**Purpose:** connect one observation identity to the real owner of every build outcome and make long phases visible without JFR.

Carry the attempt observation through the existing submitted worker and its completion callback. A callback-captured attempt token is preferable to a new map keyed by base objects. Preserve the current ownership handoff; the observation does not own the candidate.

At the applicable admission point, register an attempt and record requested settings. In the store and transaction family record source opening/pinning, the known snapshot revision, planning, scanning, fragment merge, optional projection, replay and candidate-ready state as they actually occur. Do not manufacture missing phases or mandatory transitions.

Use the applier's existing completion decision to distinguish published, discarded/cancelled, unavailable, invalidated/retried, memory-refused and failed outcomes according to the revised spec. A completed constructor is not a published base. A fold or other maintenance publication must not be joined to an unrelated build ID.

Reuse the existing creating/built/published log sites and preserve established fields. The coordinator owns periodic INFO output, limited to one progress line per build each 10 seconds using actual elapsed time. Report active planes and correctly scoped rates. A long admission, planning, finalization or replay phase remains visible as that state rather than a zero-throughput scan.

Move memory-milestone and scan-progress formatting/output out of accounting locks and cursor callbacks. Preserve underlying milestone semantics and cancellation checks. Diagnostic emission must not replace the original exception or prevent release of candidates, overlays, holds or charges.

**Checks:** normal publication; pinned-source failure; discard after candidate construction; retry with a fresh ID; cancellation before workers start and during scan/replay/publication; close with a late outcome; one logical terminal result and deregistration. Reuse stepping-applier fixtures for deterministic races.

**Exit:** every controlled terminal path produces one correctly classified result, existing ownership is unchanged, and periodic logs meet the cadence and scope contract.

### WP3 — publish scan progress and in-flight work

**Purpose:** distinguish progress, overlap and ongoing stalls using counters and coarse states that correspond to actual scanner work.

Instrument `scanBatched()`, `scanBatchedCovered()`, selected-predicate and selected-outgoing fallback paths. Use existing local cursor counters and batch boundaries; eliminate shared per-row progress increments and synchronous logging from reader loops. Preserve the scan and seek decisions.

Counters must distinguish cursor visits from matched output. A source row skipped by coverage still counts as a cursor visit if it was fetched; an index seek does not invent visits to skipped rows. Dictionary/catalog planning work is a separate activity. Directed incidences and unique RDF statements are separate quantities.

In `planRanges()`, `planWorkspace()`, `runRangeTasks()` and `runRangeTask()`, record configured, admitted and currently occupied workers, claimed/completed/failed ranges, per-plane current work and oldest unfinished age. Define whether active workers include inline encoding. No counter should imply a separate encoder queue in this branch.

Time only coarse boundaries. The complete scan callback path includes inline encoding; `finishIndex()`, fragment merge and projection construction can be reported separately if their boundaries are clean. Keep nested timings explicitly inclusive unless worker state occupancy proves exclusivity.

Take a final observation before abandoning a range so partial work and cancellation are visible. Preserve the existing `finally` decrement and worker shutdown/join sequence. Do not add per-record clocks, events or allocations.

**Checks:** deterministic mixed explicit/inferred and incoming/outgoing fixture; full and selected coverage; both preferred and fallback index paths; empty planes; one long range while another plane starts; reader cap and workspace cap; failure within a range; exact output/canonical hash and unchanged charge-release behavior.

**Exit:** all scan paths report correct units and plane identity, ongoing work remains visible before completion, and deterministic output and cleanup match the uninstrumented build.

### WP4 — implement and read back the JFR contract

**Purpose:** turn the tested observations into independently enabled recording events with verifiable metadata and enablement behavior.

Add disabled-by-default custom events in the RDF4J/LMDB category:

- `org.eclipse.rdf4j.lmdb.AdjacencyBuildSample`: nominal one-second observations, including lifecycle and per-plane scope as specified.
- `org.eclipse.rdf4j.lmdb.AdjacencyBuildSlowWork`: timed coarse operations and real waits, initially 100 ms threshold and tunable in JFR settings.
- `org.eclipse.rdf4j.lmdb.AdjacencyBuildPressureSample`: shared process/cgroup observations, emitted independently of individual build rows.

Use stable fields, explicit units, stack traces disabled by default and the revised availability representation. A build sample references shared pressure records using scope/generation/sequence tuples; it does not multiply shared I/O or refault deltas across builds. Emit at most one PROCESS and one CGROUP_V2 pressure sample per coordinator tick.

Check relevant event enablement before allocation and fine timing. Sample-only and slow-work-only enablement must work independently. Enable platform polling only for the pressure event and only while a relevant observed attempt exists. A recording enabled mid-build starts a fresh valid baseline. Work already in progress either starts an explicitly partial measured interval or remains unavailable until a clean boundary; never backfill elapsed work.

Read actual recordings using the JDK recording reader. Confirm thresholds, names, metadata, IDs, event volumes, sample scope and first-sample validity. Stop a recording while a slow range remains open and verify that build samples still expose its state and age.

**Checks:** all eight combinations of the three gates, including no recording and an unrelated recording; two concurrent recordings with different settings; enable/disable/re-enable within a build; no OS reads when pressure events are disabled; absent queue/encoder fields; no RDF values, keys, queries or absolute paths.

**Exit:** recording readback proves the schema, joins, thresholds, availability and dynamic enablement behavior, including a capture stopped during unfinished work.

### WP5 — add one shared pressure sampler

**Purpose:** supply pressure context once per process/cgroup observation window without claiming per-build attribution.

Implement a platform-neutral interface with a Linux cgroup v2/process implementation and an explicit no-op elsewhere. Use injected filesystem/counter sources in parser tests. Resolve current cgroup membership and mount mapping; do not assume a container path or silently fall back to host counters.

Keep pressure sampling independent of worker clocks and per-build counters. Produce one shared sample and stable scope identity per observation window. Detect source changes, resets, disappearance and permissions failure, and restart affected baselines. Preserve per-metric availability instead of converting missing or reset data to zero.

Read cumulative PSI totals, file refault/reclaim/fault context, cgroup-local memory gauges/limits and process read_bytes where available. Memory gauges and limit values are snapshots, not deltas. Process read bytes belong to the PROCESS sample; they are not cgroup read bytes or per-build I/O. Defer io.stat device selection and aggregation to a later extension.

Do not traverse ancestor cgroups in this patch. Label limits as local to the resolved cgroup and effective memory headroom as unknown; an unlimited local limit does not prove an unlimited enclosing hierarchy. Do not inspect or change OS hints/cache policy as a side effect. Polling and parse failure remain non-fatal.

**Checks:** normal and nested mounts, escaped paths, inaccessible files, missing optional counters, unlimited local limits, counter resets, cgroup migration, overlapping builds sharing one pressure window, non-Linux behavior and zero reads when disabled. Assert no io.stat polling or ancestor traversal, and at most one PROCESS plus one CGROUP_V2 record per tick.

**Exit:** synthetic source tests and a live platform smoke check prove scope resolution, reset/availability semantics and bounded polling; unsupported platforms remain a safe no-op.

### WP6 — establish correctness and overhead evidence

**Purpose:** demonstrate that observability preserves behavior and meets the declared performance expectations under repeatable conditions.

**Completed evidence:** the unmodified baseline passed 85 selected Java tests; the original implementation passed 157 Java tests and ten decoder tests. The first follow-up passed 164 Java tests; the final INFO correction passes 166. The unchanged decoder has fourteen passing tests. The following performance evidence remains tied to measured checkpoint `5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf`. All 45 timed constructions retain exact output, physical construction, admission/count and post-teardown charge parity, with individual durations of 32.474–39.362 seconds. The initial five disabled pairs were inconclusive at the 1% target. A fixed five-pair follow-up, declared before collecting its data, clears that target: geometric mean ratio 1.0175853512633897, nominal 95% interval `[0.9914535641634745, 1.044405895075387]`. Every initial result is retained; the pooled ten-pair interval is descriptive after that selection, not an unconditional sequential confidence guarantee. Initial INFO and full-custom comparisons clear their separate 2% and 5% targets under the declared model. No further follow-up is scheduled. [validation.md](validation.md) and [benchmark-results.md](benchmark-results.md) preserve the controls, all three disabled summaries and qualifications.

Add focused telemetry tests and extend relevant existing suites after inspecting their fixtures: `AdjacencyApplierModelTest`, `AdjacencyApplierShutdownTest`, `AdjacencyApplierBuildUnavailableTest`, `LmdbAdjacencyBuildTxnFamilyTest`, `LmdbAdjacencyBuildInvalidationTest`, `LmdbPagedCsfParallelBaseBuilderTest`, `LmdbPagedCsfStreamingBuildTest`, `LmdbAdjacencyWeightedRangePlanTest`, `LmdbDirectAdjacencyBuildInterleavingTest`, `LmdbAdjacencyMemoryAccountTest` and executor-lifecycle tests. These are source touchpoints, not a requirement to edit every suite.

Inject a failing counter provider, event emitter, logger adapter and coordinator task. Verify original exception/cancellation behavior, continued subsequent sampling, terminal deregistration, no resource retention and unchanged release of unpublished/temporary charges, followed by full release after published-state and reader teardown.

Extend `LmdbCsfStreamingBuildBenchmark` for deterministic construction measurements. It currently isolates a warm LMDB snapshot and calls the builder directly; add a separate store-lifecycle scenario for admission/replay/publication rather than claiming the direct-builder benchmark covers those phases. The protected-store `LmdbAdjacencyBuildBenchmark` is optional supporting evidence.

Compare at least: original revision, instrumented revision with custom telemetry disabled, INFO-only, build JFR without pressure polling, and the full diagnostic recording. Use at least five paired, interleaved runs for each acceptance comparison with the same dataset, JVM, reader settings and cache condition. Scale the fixture so each timed arm lasts at least 30 seconds and observes actual progress cadences; accumulated time from many builds that each end before the first INFO line is insufficient. Keep ordinary JVM/JFR recording settings matched between controls. Include short/failing builds separately for lifecycle overhead. Separate warm and controlled cold results.

Record all runs, elapsed time/throughput, allocation per build or per source visit, event count/recording size, canonical output hash, final modeled memory and release result. Report uncertainty and repeat a comparison only to resolve a concrete ambiguity. Evaluate the provisional 1% disabled, 2% INFO-only and 5% full-diagnostic budgets against matching controls. A measurement too noisy to evaluate a budget is inconclusive; it does not establish negligible overhead. No mode may introduce per-record allocation or unbounded telemetry state.

**Merge gate:** relevant unit/integration tests pass; no output or cleanup differences; event schema is verified by recording readback; disabled gating is proven; benchmark results and limitations are reviewable. Keep performance assessment out of flaky timing assertions in CI. An unresolved measured material regression blocks complete acceptance. No production workload is required to meet this gate.

### WP7 — provide a tested capture and interpretation workflow

**Purpose:** make the next operational capture reproducible and interpretable without inventing data joins or missing-value rules.

**Completed evidence:** settings, the decoder, fourteen recording tests, the operator guide and the refreshed actual store-publication example are available. The historical audit of all 20 long acceptance recordings from measured checkpoint `5341f49` passes independent count, gate, availability, window and join checks: 484 build/plane samples, 666 pressure observations, 25 slow spans and 442 exact pressure-reference joins. The 333 process observations have `OK` source status; all 333 cgroup observations report `UNSUPPORTED` resolution. Consequently, these overhead measurements cover process sampling and unsuccessful cgroup resolution, not successful cgroup metric-file acquisition. The [benchmark report](benchmark-results.md) distinguishes source-derived state capacity from unmeasured retained heap; the [manifest](benchmark-manifest.json) records separate filesystem/live-index/map-capacity measurements, and the [recording audit](benchmark-recording-audit.json) preserves capture checks and capability limits.

Deliver versioned JFR settings, recording start/stop examples, a bounded-recording recipe and a decoder using the existing project/JDK tooling conventions. Verify commands against the implementation JDK before publishing the runbook.

The decoded artifact should retain separate build, plane, pressure and slow-work tables, with an optional joined view that references shared pressure samples and never sums them once per build. Include validity/status columns and real window timestamps. Lifecycle records must survive short builds that never reach the periodic sample deadline.

Deliver a small representative recording and decoded output from the deterministic fixture, plus a run manifest template covering revision, dataset identity/hash, relevant index sizes and index orders, requested/admitted readers, heap and adjacency limits, cgroup-local scope/limits, process-I/O source availability, cache-state method, other workload and enabled JFR settings. Document that effective ancestor-constrained headroom and per-device I/O are unavailable in this patch. Explain missing-signal interpretation and pairing with standard GC/safepoint/CPU JFR evidence without attributing wall-minus-CPU to disk I/O.

The implementation handoff includes the complete changed/new source and tests, a git patch containing just the diff, benchmark results, a recording/decoder example and the operator guide. Confirm every packaged file exists and the archive is complete.

**Exit:** another maintainer can follow the guide to create, decode and join a bounded fixture recording, and every handoff artifact is complete and verified to exist.

## 5. Production diagnostic run — after merge

This is a separate operational next step, not unfinished implementation or an additional merge gate. The completed fixture evidence establishes the instrumentation's behavior and scoped overhead; it does not diagnose the original production slowdown or establish a paging-policy benefit.

Use the next sufficiently large real build with the merged instrumentation and a bounded detailed recording. Preserve INFO logs, the recording, the exact manifest and decoded tables. A dedicated cgroup or quiet baseline improves attribution; if that cannot be obtained, retain the shared-workload limitation.

First assess whether reduced throughput aligns with ongoing range work, CPU/GC pauses, genuine waits, pressure/refault changes or finalization. Correlation can prioritize an experiment; it cannot identify which LMDB file refaulted on its own.

Only after observing repeatable relevant pressure should a separate policy experiment compare reader counts, barriers, windows, read-ahead or reverse-run construction. Those experiments require equal settings, all samples and output parity. They are outside this implementation patch.

## 6. Implementation mechanics resolved during execution

The measurement contract remained fixed by specification revision 2. The following implementation mechanics were resolved and are recorded with the resulting tests and decisions in [exec-plan.md](exec-plan.md):

1. A callback-carried, package-private observation token connects the existing applier hooks without introducing a resource owner.
2. Coherent worker-slot publication uses bounded three-attempt snapshots with explicit unavailable observations; residence includes the currently open state.
3. The 75-million-statement fixture, one reader, all-plane projection and matched standalone controllers produced 35 initial and ten predeclared follow-up measured builds.
4. The JDK decoder and comparison controllers live in `scripts/`; versioned settings, examples, evidence and the runbook live in this documentation directory.
5. Retained-base waits and actual applier/worker/completion queues remain observable; no new permit, queue or admission policy was added.

These choices do not reopen event scope, cadence, Linux sources, validity masks or the separation of build phase from plane activity.

## 7. Review-to-delivery traceability

| Accepted review finding | Specification section | Owning work package | Required evidence |
| --- | --- | --- | --- |
| Overlapping planes and range frontier semantics | 2, 3, 6.1 | WP1, WP3 | Held outgoing range while incoming proceeds; out-of-order completion and exhausted-claim tests. |
| Unfinished operations and honest fused timing | 5, 6.1–6.2 | WP1, WP3, WP4 | Multi-interval wait and recording stopped before completion; no double counting. |
| Shared OS identity and resource intervals | 6.3, 7, 9 | WP4, WP5, WP7 | Two builds reference the same pressure tuple; decoder preserves separate intervals. |
| Concrete schema, missing values and resets | 6–8 | WP1, WP4, WP5 | Metadata readback; mask/status/reset/recovery tests and decoded blanks. |
| Local limits and weak negative refault evidence | 7, 9 | WP5, WP7 | No derived headroom or host fallback; accurate interpretation guide. |
| Independent gates and overlapping recordings | 8, 10.3 | WP4, WP5 | All eight gate combinations and zero platform reads without pressure. |
| Candidate/published distinction and cleanup | 2, 10.2 | WP2, WP6 | Stepped publication/discard/cancel races; no retained context or leaked charge. |
| Enabled recording cost and bounded retention | 10.4–10.5 | WP6, WP7 | Interleaved measured report and tested rolling/whole-build capture recipe. |

## 8. Completion checklist

### Ready for implementation

- [x] Scope and reviewed baseline identified.
- [x] Three event schemas, units, missing-value rules and sampling ownership specified.
- [x] Source integration points and dependent work packages mapped.
- [x] Required tests, provisional performance budgets and capture acceptance defined.

### Implementation and delivery

- [x] WP0 records the actual branch base and validates hooks. See `exec-plan.md` for the implemented baseline.
- [x] WP1–WP3 implement bounded observation, complete lifecycle and every scanner route.
- [x] WP4–WP5 implement independent JFR events and scoped Linux collection.
- [x] WP6 demonstrates parity, cleanup, fault isolation, gating and measured overhead with all 45 runs retained.
- [x] WP7 delivers tested settings, a decoder, an actual publication recording, its manifest and a runbook; all 20 acceptance recordings pass audit.
- [x] Independent implementation, command/statistics and recording reviews are complete; verified defects are fixed and no implementation issue remains under the documented scope.
- [x] Original delivery packaging: complete-source archive, exact binary diff and evidence bundle verified. The follow-up handoff repeats identity checks for its final pushed revision and links the existing PR.

### Follow-up refinement

- [x] Reproduce eight Java assertions and four decoder cases before changing production behavior; preserve red reports.
- [x] Correct final-plane ordering without worker waits, unknown occupancy, observed INFO gaps, failure labels, fallback source visits and decoder baseline eligibility.
- [x] Pass the same focused Java cases, the expanded 166-test selection, all fourteen decoder tests and independent review of the final changes.
- [x] Preserve the original recording while refreshing its decoder metadata; verify all nine checksum entries and unchanged CSV data.
- [x] Verify seven-mode construction/output/cleanup parity at the preceding `0799731` refinement checkpoint; keep both smoke and overhead claims tied to their measured revisions.
- [x] Align INFO publication freshness with decoder semantics; preserve four pre-fix failures, five focused passes and all 166 expanded passes.
- [x] Disclose the killed broader integration fork as inconclusive; do not infer a confirmed OOM or claim the complete integration suite passed.

### Separate post-merge work required before making a production paging claim

- [ ] A real large-build capture records the relevant slowdown with adequate signal coverage.
- [ ] Interpretation preserves shared-scope, refault-history and retention limitations.
- [ ] Any proposed scheduling/read-ahead change has a separate controlled experiment and exact output parity.

## 9. Source references

All source observations in this plan refer to the pinned reviewed revision; they must be rechecked at implementation start.

- [Reviewed repository revision](https://github.com/eclipse-rdf4j/rdf4j/tree/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8).
- [AdjacencyApplier: scheduling, completion and shutdown ownership](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/AdjacencyApplier.java).
- [AdjacencyIndexOps: candidate and observer boundary](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/AdjacencyIndexOps.java).
- [Direct adjacency store: pin, construction, replay and publication](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore.java).
- [Paged builder: range/worker/inline-build hooks](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbPagedCsfBaseBuilder.java).
- [Source scanner: full/covered/fallback paths](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyTripleStoreScanner.java).
- [Source family: reader admission and pinned snapshot](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyBuildTxnFamily.java).
- [Existing deterministic streaming-build benchmark](https://github.com/eclipse-rdf4j/rdf4j/blob/8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8/core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbCsfStreamingBuildBenchmark.java).

The specification's reference section supplies the primary JDK/Linux semantic references used by the design.

# Observe LMDB adjacency construction through publication

This is a living ExecPlan, maintained under `.agent/PLANS.md` (Routine D in `AGENTS.md`). The checked-in `specification.md` and `implementation-plan.md` in this directory are the reviewed measurement contract and work-package breakdown. This document records the actual implementation, decisions, commands and results.

## Purpose / Big Picture

An operator building an LMDB adjacency index will be able to see which attempt is waiting, scanning, finishing, replaying changes, or publishing. INFO reports one progress line per ten seconds. Optional Java Flight Recorder (JFR) events report ongoing range work every second, completed slow operations, and separately scoped process and Linux cgroup pressure. A cgroup is the kernel's resource-accounting group: its counters may include other workloads and cannot be attributed to an individual build.

The instrumentation must leave query results, source visits, range scheduling, reader admission, memory accounting and publication ownership unchanged. The output should identify plausible performance experiments, without claiming that a slow scan alone demonstrates paging.

## Progress

### Additional INFO freshness consistency review

While the pushed follow-up revision `70f5dc95f3e68fe6c104f53b51e7a3f4fdb7a18a` runs in CI, a cross-check of the
producer's INFO rate against the corrected decoder identified one remaining contract inconsistency. `emitInfo()`
accepts coherent count endpoints without considering their publication age. A stale endpoint can produce an
unqualified zero followed by a rate based on delayed publication; neither rate is established as source-work
throughput. The existing cadence test also published its counts before advancing the entire observation interval,
which unintentionally encoded the weaker freshness behavior while testing cadence and denominator arithmetic.

- [x] Independently confirm the INFO freshness inconsistency against the specification and existing tests.
- [x] Add and observe focused failing regressions: five tests, four failures before the fix; five passes afterward. INFO baseline eligibility now uses one coordinator-owned freshness flag.
- [x] Complete the implementation review and delivery inputs: all 166 expanded tests pass; independent code and documentation review are complete. Publish the reviewed revision and bind refreshed artifact identities to it at handoff. GitHub CI is a separately reported external gate; any reported failure must be investigated before claiming release verification.

No production edit precedes the failing regression. Existing source/evidence packages and logs remain intact.

### Follow-up hardening requested 12 December 2026

The user requested another implementation and architecture pass after delivery of commit
`2581837fb7fa40dba3f3dfd64fc0382a38f56c0e`. This pass starts from that exact pushed tree. The completed
45-run comparison below remains evidence for its recorded implementation checkpoint; later fixes must be
validated separately and must not silently inherit a fresh performance claim.

- [x] Independently review implementation and diagnostic boundaries.
- [x] Reproduce and fix confirmed review findings: eight focused Java failures and four decoder failures were observed before their production fixes.
- [x] Verify affected contracts and architectural simplifications: all 164 Java tests and fourteen decoder tests pass; independent reviewers found no additional defect in the final changes.
- [x] Review and finalize the implementation and documentation; publish the reviewed commits and verify refreshed delivery artifacts against the final revision. The handoff records the exact remote and archive identities.

Three independent reviews cover telemetry/coordinator concurrency, lifecycle/scanner ownership, and Linux
pressure/decoder correctness. The primary contributor owns builds, git operations, the living plan and
integration. Reviewers begin without production edits. Every behavioral fix first needs an in-repository
failing regression test; changes remain confined to verified issues or simplifications with demonstrated
coverage. Existing logs and earlier evidence stay intact.

### Original implementation and acceptance

- [x] (2026-12-12) Recover and read reviewed specification and implementation plan.
- [x] (2026-12-12) Create branch from fork main `68799c9526893999a6b97cd6bbd8477039ed4da8`; verify build hooks against review baseline.
- [x] (2026-12-12) Establish Java 25 toolchain and preserve a separately built main checkout.
- [x] (2026-12-12) Implement bounded telemetry, lifecycle hooks, scanner observations and pressure sampling.
- [x] (2026-12-12) Verify recording contracts, parity and failure cleanup; fix independent review findings.
- [x] (2026-12-12) Complete 35 initial measured builds plus the predeclared ten-build disabled follow-up; retain every run and document uncertainty.
- [x] (2026-12-12) Complete capture tooling, ten decoder recording tests and independent implementation review.
- [x] (2026-12-12) Audit all 20 acceptance recordings, verify exact joins and capability limits, and complete final implementation/evidence review.
- [x] Verify and prepare the complete-source, exact binary diff and evidence packages for the final branch/PR-link handoff. Archive verification checks every tracked blob; patch verification reconstructs the exact tree. The delivery command repeats these checks for the final pushed revision.

All 45 timed constructions completed in 32.474–39.362 seconds with identical output, physical construction, admission/count metadata and zero post-teardown account charges. INFO and full-custom modes meet their provisional targets under the declared paired model. The initial disabled interval crosses the strict 1% target; the predeclared additional five pairs clear it with geometric mean ratio 1.0175853512633897 and nominal 95% interval `[0.9914535641634745, 1.044405895075387]`. All ten disabled pairs are also reported together, with ratio 1.038969106334075 and interval `[1.00432191112036, 1.0748115638664602]`. This pooled interval is descriptive after selecting the follow-up, not an unconditional sequential confidence guarantee. No run is excluded and no further repeats are scheduled. See [benchmark-results.md](benchmark-results.md) and [benchmark-disabled-followup.json](benchmark-disabled-followup.json).

## Surprises & Discoveries

The follow-up decoder regressions reproduce a stale-baseline recovery defect: all four real-JFR tests expect a fresh `BASELINE`, but the original decoder emits `VALID`. The raw failing output is preserved in `observability-followup-decoder-red.log`. The focused pre-fix Java selection now reproduces all eight assertions: two slow-work classification cases, one empty-selected-coverage count case, two INFO-baseline cases, one unknown-reader-occupancy case and two final-plane ordering interleavings. Surefire reports eight failures with zero errors/skips; the empty-selected-coverage build reports zero visits instead of the independently observed 1,024. Original report files are preserved under `observability-followup-evidence/java-red`. The decoder fix passes all fourteen tests, including the four new recovery regressions.

The same eight Java regressions pass after the fixes. The expanded seventeen-class selection passes 164 tests with zero failures, errors or skips (`observability-followup-java-combined.log`, Maven `verify -DskipITs`, 17.910 seconds). An earlier focused `verify` omitted `-DskipITs` and also started broader integration benchmarks after all eight unit tests passed. That extra run ended with exit 137 in the 8 GiB `LmdbPharmaNativeRegressionInvestigationIT` fork. The output does not identify the killed phase, and an out-of-memory kill cannot be confirmed from the available system counters. Its log is preserved separately; the full integration verification remains inconclusive.

The checkout's default Java executable is a Java 21 runtime without a compiler. The project requires Java 25. A cached Temurin Java 25 toolchain and Maven are available in the workspace; validation will use those explicitly. Maven dependencies are copied into this checkout's own `.m2_repo` so another task's repository is never modified.

Since reviewed commit `8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8`, the relevant direct-store changes only add pinned-query adjacency access. The build, replay, range dispatch and scanner hooks remain unchanged at branch creation. There is no new scheduling mechanism to instrument.

The full root quick install cannot resolve the unrelated `spring-boot-starter:4.1.2` dependency in this environment. The LMDB module and its complete reactor dependency set install successfully, and all 85 selected baseline tests pass. Subsequent module compilation and tests use those installed dependencies. This does not establish a successful full-repository build.

The small [real-store publication recording](examples/store-publication/README.md) exercises opening, preparation, scanning, finalization, replay, candidate readiness and actual publication. Its terminal sample reports 108,185,803 ns, approximately 108 ms, for the observed attempt; test/JVM wall time is a separate quantity. It proves lifecycle event behavior but is too short to measure the ten-second INFO cadence. The 75-million-statement performance fixture therefore uses actual construction work lasting more than 30 seconds per arm; no artificial delay is inserted.

The final recording audit finds usable process I/O visibility but no resolved cgroup capability in this environment: 333 process observations are `OK`, while all 333 cgroup observations are `UNSUPPORTED`. Unavailable cgroup cells stay blank and no host or ancestor values are substituted. The pressure-enabled overhead measurements therefore do not include successful cgroup metric-file acquisition. This limits the measured platform scope; injected-source tests cover the collector's supported parsing, reset and availability behavior.

The existing source-order admission rejects a full build with `psoc` selected for the incoming grouping order. A new test initially used that unsupported index configuration. Full-build parity cases now use supported `spoc,posc` and `spoc,posc,ospc` configurations; separate selected-predicate tests retain `psoc` coverage. The implementation does not change index choice or admission policy to accommodate a test.

## Decision Log

Follow-up decisions: distinguish the scan plan's existing synthetic empty fragment from an empty set of matched predicates, so real fallback scans keep their observations without changing range creation or output. Suppress periodic plane samples once all planned ranges are terminal and recheck after observation, rather than introducing a worker/observer lock. Preserve raw stale count endpoints separately from eligibility to seed a rate; the first fresh recovery observation rebaselines. Keep generic applier retry policy intact when aligning diagnostic failure labels. INFO enablement observed by a coordinator tick breaks its prior rate baseline; an unobserved off/on toggle between ticks is not promised to be detected.

Use the existing build completion callback to carry a package-private observation token. Do not associate telemetry with candidate allocation ownership or keep a base-to-attempt map. The applier selects the terminal result because only it knows whether a candidate actually publishes.

Use one shared sampler and bounded per-attempt state. Pressure collection belongs to the shared coordinator, and its event gate alone authorizes Linux reads. Each pressure observation has an opaque scope, generation and sequence; builds reference that tuple rather than copy its deltas.

Keep new classes and methods package-private unless an existing Java interface requires public access. Introduce no external dependencies or independent enable flag. Use the repository's JFR event conventions and its existing LMDB test fixtures.

Parallel ownership is explicit: one contributor owns new telemetry core/sample/slow-work files; one owns pressure sources/event/tests; one owns applier/store/account lifecycle hooks; the primary contributor owns scanner/builder/family integration, validation, benchmark tooling and git operations. No two contributors edit the same source concurrently.

Fault review exposed a publication ownership edge case: a post-publication notification can throw after the atomic state replacement has transferred ownership. Release the old state in `finally`, and determine whether the candidate won by checking that exact replacement state before deciding to discard it. A deterministic applier test checks the reference releases. This is a bounded cleanup fix needed to keep diagnostic failure from releasing the winning candidate.

Keep exact visit counters independent from timing failures. Restore an already-set interruption flag around diagnostic scanner hooks, clocks and sinks. Concurrent cancellation must retain the terminal lifecycle state even when a worker is still completing a coarse phase update. These are correctness requirements for observation, not changes to the build's scheduling or cancellation policy.

Retain an observation of the existing completion inbox after candidate construction and before callback consumption. Transfer the single lifecycle span atomically without owning the candidate; terminal-first cancellation plus the worker recheck closes it once. Resumption before worker submission is APPLIER_QUEUE, not WORKER_QUEUE. A failed registration rolls back before returning an inert observation token.

The existing repository identity is an absolute directory path, so it cannot be copied into the new events as a supposedly safe label. Use a bounded `repo-` label derived from 128 bits of SHA-256 of the existing identity. Existing lifecycle logs still supply the established repository field and the build ID for correlation. JFR readback explicitly verifies that neither sample nor slow-work repository fields contain the path.

## Outcomes & Retrospective

The production implementation passes its combined regression selection: **157 tests, zero failures, zero errors, zero skips**, after an 85-test passing unmodified baseline. The selection covers the original lifecycle, invalidation, scanner, parallel-builder and memory-account behavior plus deterministic telemetry/fault tests and actual JFR readback. The real-store recording proves the candidate publishes and leaves no active observation behind. Full-build parity cases preserve every incidence; fault tests preserve interruption and modeled-memory cleanup. Project formatting and copyright checks pass. The standalone decoder passes ten actual-recording tests, and the checked-in publication example retains its original recording, manifest and decoded tables.

The 45-build comparison and fixed follow-up are complete. All 20 acceptance recordings pass the final independent audit, with 484 samples, 666 pressure observations, 25 inclusive slow spans and 442 exact pressure-reference joins. Disabled, INFO and full-custom overhead evidence meets the declared targets within the documented statistical and platform scope. No retained telemetry byte peak or successful cgroup metric-file acquisition overhead was measured, and no production paging conclusion is claimed. Production and Java benchmark source have not changed since measured checkpoint `5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf`.

Independent implementation review, command/statistical verification and recording readback have no remaining implementation finding. WP0–WP7 and scoped release review are complete. Source/diff/evidence packaging is verified and ready for the final branch and PR-link handoff. A real production capture and any later paging-policy experiment are separate post-merge operational work. Detailed results are in [validation.md](validation.md), [benchmark-results.md](benchmark-results.md), [benchmark-manifest.json](benchmark-manifest.json) and [benchmark-recording-audit.json](benchmark-recording-audit.json).

## Context and Orientation

All production changes are inside `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/`. `AdjacencyApplier` accepts an asynchronous construction request, waits for existing resource admission if needed, and decides publication or discard. `AdjacencyIndexOps` is its internal adapter. `LmdbDirectAdjacencyStore.IndexOps.build` opens a family of pinned LMDB read transactions, constructs the index, and replays newer changes into a candidate. A candidate is a fully constructed but not necessarily published index.

`LmdbAdjacencyBuildTxnFamily` caps readers by actual LMDB capacity. `LmdbPagedCsfBaseBuilder` plans immutable globally numbered ranges and dispatches all four source planes through a shared cursor. A plane combines direction (outgoing or incoming) and statement kind (explicit or inferred). Planes may overlap; telemetry must not add a barrier. The builder's scanner calls encode inline, so the encompassing operation is `SCAN_BUILD`, not pure I/O. `LmdbAdjacencyTripleStoreScanner` has both batched and selected/fallback iterator paths. A source visit is a returned quad before coverage filtering; a seek does not count keys it skipped. `LmdbAdjacencyMemoryAccount` tracks modeled charges, not measured heap or resident memory.

Tests belong under the matching module test package. Operational tooling belongs in `scripts/` and this documentation directory. Retain raw local logs and recordings under ignored build/output directories; check in concise reproducible evidence and scripts.

## Plan of Work

### Milestone 1: bounded observations and real ownership

Add `LmdbAdjacencyBuildTelemetry` and its shared coordinator with a fixed lifecycle slot, one slot per admitted worker, and four fixed plane records. Use copied identities, primitive counters and snapshots, never transaction/candidate references. Register once per concrete attempt and remove exactly once on every controlled outcome. Have the applier carry the token through worker execution and late completion. Source opening, preparation, replay, candidate readiness and publication update observational phase labels. Existing logs retain their fields and gain build identity.

Slot snapshots must have a coherent plane, ordinal, state and observation time. Use a bounded three-try protocol; an incoherent observation marks only affected values unavailable. Cumulative exclusive state residence includes the open state's observed suffix. The difference between compatible observations supplies interval residence without crediting time twice when an operation closes. Recording enablement starts a fresh measurement epoch; work begun earlier has unknown full age and observed-suffix timing. Count and timing validity remain independent.

Verify this milestone with injected clocks, gates and sinks and the applier's stepped executor fixtures. Test exact terminal ownership, retry identity, admission visibility, shutdown late completion, failure isolation and no retained registrations.

### Milestone 2: scan progress, events and pressure

Pass the context through the source family and builder using backwards-compatible internal overloads. Instrument batch boundaries in every scanner route; remove per-row shared progress increments and competing reader logs while preserving cancellation checks. Instrument successful real range claims, terminal ranges and coarse scan/finalization boundaries. The final worker count can be below the pinned-reader count. Count successful completions independently from the lowest unfinished and highest actually claimed ordinal. Keep true primitive plane start/end observations even when the entire plane finishes between sampler ticks.

The three disabled-by-default event names are `org.eclipse.rdf4j.lmdb.AdjacencyBuildSample`, `org.eclipse.rdf4j.lmdb.AdjacencyBuildSlowWork` and `org.eclipse.rdf4j.lmdb.AdjacencyBuildPressureSample`. All use RDF4J/LMDB categories and no stack trace. Samples are instantaneous, slow work has a configurable 100 ms threshold, and pressure events span actual data acquisition with zero threshold. The complete field dictionary in checked-in `specification.md` is normative. Unknown numbers use -1 unless masks govern validity; no absent value becomes zero.

The Linux collector reads `/proc/self/io` and resolves the actual process cgroup v2 through `/proc/self/cgroup` and `/proc/self/mountinfo`. It reads only the fixed files in the spec. It never traverses ancestors, falls back to the host, polls `io.stat`, or changes OS settings. Failed groups reset their counter baselines; individual missing counters reset only their own baseline. Migration during an acquisition invalidates that observation. A process sample survives cgroup failure. One coordinator tick emits at most one sample of each pressure scope across all active attempts.

Verify all event gate combinations, live enable/disable, overlapping recordings, short planes, unfinished work and actual JFR metadata/readback. Test parsers against injected source trees including root/subtree mounts, escaping, limits, resets, missing fields and recovery.

### Milestone 3: evidence, operator workflow and review

Run the relevant existing lifecycle, scanner, parallel builder, invalidation and memory-account tests plus new contracts. Compare exact canonical output and release of temporary charges. Inject failing diagnostic providers without losing the original build error or interruption. Exercise selected/full coverage, both statement kinds, both directions, context variation, range skew and fallback paths.

Use the deterministic `LmdbCsfStreamingBuildBenchmark` for construction comparisons and a separate store-lifecycle fixture for end-to-end recordings. Preserve an original checkout at the branch base. Compare at least five interleaved pairs per acceptance comparison, with each timed build long enough to exercise the one-second and ten-second cadence (target at least thirty seconds). Match ordinary JFR settings in control and diagnostic arms. Report every run, uncertainty, throughput, allocation, event count/size, output hash and cleanup. The provisional budgets are 1% disabled, 2% INFO, and 5% incremental full diagnostics. Inconclusive noise is reported as inconclusive; unexplained material regression prevents acceptance.

Provide a JFR settings file, bounded-recording commands, a JDK-API decoder, an example capture/decoded output, and a run manifest. Preserve separate build and pressure intervals and full tuple joins. Do not sum a shared pressure observation once per build or add aggregate count views to plane views. Independently review the implementation against the normative contract, fix verified issues, rerun affected checks, then push the final commit and provide a PR creation URL.

## Concrete Steps

Run all Maven commands from the repository root with Java 25 on PATH and a checkout-local `.m2_repo`. Start with the required dependency install, offline first, then one online retry for missing dependencies. The full initial root build is:

    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install

For subsequent module installs use `-pl core/sail/lmdb -am -Pquick install` with tests skipped. Do not use `-am` or `-q` when running tests. Focused validation uses:

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -DskipITs -pl core/sail/lmdb -Dtest=LmdbAdjacencyBuildTelemetryTest,LmdbAdjacencyBuildPressureSamplerTest verify

Exact selections and completed results are retained in [validation-results.json](validation-results.json). Java copyright/Codex-signature checks with `scripts/checkCopyrightPresent.sh` and project formatting have passed for follow-up implementation `0799731d79ff50edb25a71610554dd5bc82df53f`. Stage only the intended source/docs/tests and delivery evidence. Commit messages and branch names use `GH-0000` because no issue number was supplied. Push normal fast-forward commits to `origin`; never force-push.

Completed baseline dependency installation:

    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -am -Pquick install

The baseline test selection includes `AdjacencyApplierModelTest`, `AdjacencyApplierShutdownTest`, `AdjacencyApplierBuildUnavailableTest`, `LmdbAdjacencyBuildTxnFamilyTest`, `LmdbAdjacencyBuildInvalidationTest`, `LmdbPagedCsfParallelBaseBuilderTest`, `LmdbPagedCsfStreamingBuildTest`, `LmdbAdjacencyWeightedRangePlanTest`, `LmdbDirectAdjacencyBuildInterleavingTest` and `LmdbAdjacencyMemoryAccountTest`. Preserved logs and [validation-results.json](validation-results.json) record individual results. No further runtime test is needed for the documentation-only final handoff; final artifact identity checks remain part of delivery.

## Validation and Acceptance

A passing build alone is insufficient. An operator must be able to record a deterministic adjacency build, decode it, distinguish candidate construction from publication, identify a range still active when recording stops, and see shared pressure validity and acquisition intervals. Test assertions prove source-count definitions, coherent state, gate isolation, cancellation/cleanup parity and unchanged output. Performance results must include their uncertainty and limitations. Release readiness requires fixing review findings and making all stated deliverables available.

## Idempotence and Recovery

Tests, decoding and non-destructive git reads are repeatable. Preserve benchmark input directories for reproducibility; use separate output paths for each run. The worker owns transaction and index cleanup exactly as before. Diagnostic failure is contained at observer boundaries and never becomes a build failure or a retry policy. If an implementation decision conflicts with a verified source hook, update this plan and document the reason before changing course. Keep all untracked artifacts; do not restore unrelated working files.

## Artifacts and Notes

Branch: `GH-0000-lmdb-adjacency-build-observability` on `HASMAC-AS/rdf4j`.

Exact base: `68799c9526893999a6b97cd6bbd8477039ed4da8`.

Reviewed design: specification revision 3 clarifies the follow-up observation contracts; revision 2 was originally reviewed against `8a115d82fc5b30696dbdb9c902eeae41ef4bb8c8`. The copied files preserve their review provenance; this ExecPlan records subsequent implementation status.

## Interfaces and Dependencies

Use only Java 25 JFR, concurrency and file APIs, SLF4J already in this module, and existing test dependencies. `LmdbAdjacencyBuildPressureSampler.tick(boolean enabled)` is coordinator-owned and returns immutable process/cgroup reference tuples; disabled ticks perform zero platform reads and clear collection baselines. The source/builder integration uses a package-private context with worker slots and no public API change. Freeze concrete method signatures between contributors before editing shared callers.

Revision note (2026-12-12): created at implementation start to establish the actual base, source ownership, execution order and acceptance criteria before production changes.

Revision note (2026-12-12, follow-up): reopened for the user's additional bug-fixing and architecture review,
with independent review ownership, test-first fixes and explicit separation from the earlier benchmark evidence.

Follow-up evidence (2026-12-12): commit `0799731d79ff50edb25a71610554dd5bc82df53f` is pushed. All seven short comparison arms match output, physical/count metadata and zero post-teardown charges; four smoke recordings contain no excluded snapshot or data-loss events. These 33.6–88.2 ms constructions do not remeasure overhead targets. The publication example retains its binary and all five CSVs, with current decoder provenance and all nine checksums verified. Final documentation review also corrected focused capture/verify recipes to include `-DskipITs`, preventing unintended Failsafe benchmark execution. Source/patch/evidence identity is checked against the final delivered revision.

Final follow-up review (2026-12-12): the corrected focused-capture recipes and all evidence qualifications were independently checked. No concrete implementation or documentation finding remains. The final commit changes documentation and derived example metadata only; Java production, tests and decoder remain identical to validated commit `0799731d79ff50edb25a71610554dd5bc82df53f`. GitHub CI remains a separately reported external gate.

Additional INFO evidence (2026-12-12): the stale-publication regression showed rates `[10, 0, 30, 10]` instead of `[10, unavailable, unavailable, 10]`. Unknown-age recovery and the strengthened enablement/gap cases also failed before the fix. The same five-case selection now passes; all seventeen expanded classes pass 166 tests with zero failures/errors/skips in 13.910 seconds. Raw counts remain visible. The existing cadence fixture retains 12-second/23-second rate arithmetic and its cadence assertions, with publication moved to the actual observation endpoints. The final validated LMDB tree is `7779ea6cbd1b78c480b7629eed7dc08dfbf2f773`; no worker-side changes, clocks, allocations, locks, dependency or schema changes were introduced by this final correction. Earlier source/evidence packages and measurements remain preserved under their original identities.

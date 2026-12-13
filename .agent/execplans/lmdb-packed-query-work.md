# Reduce repeated LMDB state lookups and packed join work

This living ExecPlan follows `.agent/PLANS.md` and builds on the DBLP findings in `.agent/execplans/lmdb-native-filter-fusion.md`. Start from cd3f126e38. Run commands from the RDF4J repository root.

## Purpose / Big Picture

Repeated EXISTS checks should reuse published state without making unrelated workers wait. Large joins should avoid allocating full buffers for every short list. A four-worker aggregate should be able to choose an efficient parallel plan. Preserve every count, duplicate, graph restriction, error, cancellation and resource lifetime. Leave persisted data and public interfaces alone.

## Progress

- [x] (2026-12-13 12:51Z) Review recorded DBLP calls and profiles.
- [x] (2026-12-13 13:00Z) Prove and remove admission on hits.
- [x] (2026-12-13 13:06Z) Price aggregate alternatives using actual work.
- [x] (2026-12-13 13:11Z) Bound repeated neighbor intersection scratch storage.
- [x] (2026-12-13 13:13Z) Verify results across execution modes.
- [x] (2026-12-13 13:20Z) Check resident and worker branch costs.
- [x] (2026-12-13 13:24Z) Recheck integrated modes after review.
- [ ] [in_progress] Measure changed builds and review results.

## Surprises & Discoveries

Review found two differences between planned and actual work. Branch.result bypasses its result memo on direct adjacency access. A cached neighbor run still needs its predicates evaluated again. LmdbNativeParallelAggregation selects a factorized tail for each eligible worker but had priced a group update per fully joined row.

The existing native state table already publishes values through a concurrent map. The slow path still entered a monitor on every hit and the two EXISTS implementations constructed bound state factories on each call. The regression checks the monitor at the actual key lookup.

The serial factorized plan charged for zero predicate dispatches on a 128-row prefix. The intersection test observed eight different neighbor buffers across four parent lanes with two simultaneous ordered runs.

The earlier four-worker control recorded a 33.807 s warm Q39 on the automatic serial plan versus 1.428 s with packed parallel execution. At the default 15-worker limit, Q39 spent 66% of sampled query CPU in nativeState. Q47 allocated 19.3 GB per invocation with bulk reads, 1.76 GB without them. These costs also exist on clean main.

## Decision Log

2026-12-13, Codex. Use the selected source from LmdbNativeAccessFacts when pricing repeated branch keys. Preserve the separate grouped-pair memo. Count independent worker memos up to the prefix row count, and account for each worker's own scan admission and full sweep. Keep the ordinary pipeline quote for a declined tail.

2026-12-13, Codex. Before measuring, exercise both review findings with dedicated cost assertions. Reuse the tail calculation across eligible worker and serial paths. Keep work estimates separate from actual execution and do not add a new cache.

2026-12-13, Codex. Let each packed runtime reuse a neighbor array sized to its widest ordered intersection, plus context storage for the maximum simultaneous context-sensitive runs. Charge the optional windows once. If the memory ledger declines them, keep using scalar reads. Bind the edge set once per node and reset the valid span and window at each parent.

2026-12-13, Codex. Pass the actual filter placement and branch memo keys to LmdbNativeCostVectors.factorizedTail from NativeGroupStep.java. Reuse the sequential predicate pricing in LmdbNativePlanExecutionProfile.java. Distinguish prefix rows, prefix-only gates and branch scan candidates. Preserve a full-scan ceiling for witnesses that reject all records. Leave the selector margin unchanged.

2026-12-13, Codex. Read already published values from the concurrent map, then check the volatile close flag. Misses still recheck under the admission monitor before creating a state. Each EXISTS recipe holds a constructor reference. Mutable state remains scoped to its original execution context and key.

2026-12-13, Codex. Keep the general worker margin and memory limits. Target the work that is priced and executed. Avoid special cases for the benchmark and keep the original probes and generic comparison semantics. Use the previous matched trials as baselines so only changed builds need new timings.

## Outcomes & Retrospective

The resident fixture explicitly selected adjacency and still priced 200 filter evaluations for 600 candidates. The parallel proposal priced 600 updates for six prefix rows. Both assertions failed before the correction and passed afterward, including the four scans expected from two distinct keys seen by two workers. The exact selector is LmdbNativeFactorizedTailFilterQuoteTest#residentRunsRepeatTheirFiltersEvenWhenTheProbeKeyRepeats+parallelWorkersFoldCountsPerPrefixAndOwnSeparateMemos. See review-access-red and review-green. The bounded windows were published in eb10712075.

The final combined run passed all 299 tests in 24 selected classes, with no skips, failures or errors. The command, XML reports and retained Maven log are recorded in final-gate/evidence.txt and logs/mvnf/20261213-132250-verify.log. The selection exercises correlated and lexical witnesses, string filters, generated and interpreted serial and parallel execution, worker rebinds, cancellation and early close. Copyright, formatting and whitespace checks passed. The tracked patch did not change during formatting or verification. The measured LMDB JAR has SHA-256 48f9960da5d8a958e41fb4ae960031c8cc64dbd867a8b47c85baacdbca938571.

The first integrated selection passed 59 tests including the compiled and interpreted aggregate matrix, row parity, intersections and state lifecycle. See integrated/evidence.txt. Final verification will also include a brace-only formatting correction.

LmdbNativePackedFtreeIntersectionTest failed on the original eight buffers. All seven tests passed with the bounded implementation, including unsigned extremes, context-sensitive duplicates, early close and memory refusal. The combined packed, planner and cancellation selection passed 142 tests with no failures, errors or skips. See q47-red, q47-green and packed-parity under the local evidence directory. The state and planner fixes were published as 443dadd705 and 86cc1abd58.

The focused planner test observed zero dispatches instead of 128 on the original quote and passed after the change. Its filtered count is 192, versus 384 without the filter. See cost-red and cost-green for commands and reports.

The initial root quick install passed. LmdbNativePackedMorselsTest passed 65 tests. NativeContextClosingIterationCancellationTest ran 15 tests with one failure in nativeStateHitAvoidsTheAdmissionMonitor. The key observed the nativeState monitor during a map hit. The test also exercises discard, replacement and terminal close. After the change all 15 tests passed. Four more filter, EXISTS, cleanup and snapshot selections passed 52 tests on the completed sources. The first attempt to run these selections compiled a partially edited intersection class and ran no tests. See state-red, state-green and state-parity-retry in the local evidence directory.

## Context and Orientation

The main directory is `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/`. Tests are in `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/`. In NativeExecutionContext.java, nativeState uses a concurrent map for already constructed objects and a monitor for publication, removal and close. NativeBooleanFilter.java has a separate EXISTS filter per worker. A packed join in LmdbNativePackedFtree.java traverses rows as numeric IDs. A run contains all neighbors for one key, and a window holds a small batch of those IDs. LmdbNativeSelector.java compares costs for legal execution strategies.

## Plan of Work

First exercise nativeState with a published key and a colliding or unrelated key. Keep first creation synchronized, reject closed contexts and share each successful initialization. Remove per-call construction of a bound factory for EXISTS. Next reproduce the four-worker decision through the planner and correct the underlying work estimate with nearby controls. Then check that per-run temporary storage in intersectRuns is bounded and safe for independent runs, changing contexts, short final windows and early exits. Review each patch separately.

## Concrete Steps

Use Java 25 or newer, Maven and the repository cache. Begin with the offline quick install. Capture the baseline and run one focused selector at a time with retained logs. Record the report before the next run. Run each new regression before and after its change.

    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativePackedMorselsTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py NativeContextClosingIterationCancellationTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeFilterEvaluationScopeTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFactorizedTailFilterQuoteTest#prefixWitnessQuotesOneDispatchPerPrefixRow' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativePackedFtreeIntersectionTest --retain-logs
    (cd scripts && ./checkCopyrightPresent.sh)
    mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources
    git diff --check

## Validation and Acceptance

Use deterministic assertions for synchronization, allocation or executed work, and independent checks on exact RDF results. Verify generated and interpreted behavior where those choices apply. For optional measurements, use a new clone of the same 613,629,327-statement DBLP snapshot per JVM. Wait for direct adjacency readiness and capture the actual route. Measure call one and the median of calls three through seven separately. Q39 counts 61,961,860 and Q47 counts 30,807,854. Retain Q45 and Q104 as controls with counts zero and 171,292,732. Timings are observations only.

## Idempotence and Recovery

Keep old artifacts, copy test reports and use unique output paths. Retry an offline dependency failure once online, then resume offline. On error preserve the first divergence, close resources and rerun only the affected selections. Do not reuse mutable state between queries or workers.

## Artifacts and Notes

Local evidence belongs under `logs/lmdb-packed-iteration-20261213/`. Earlier calls, profiles and strategy decisions live in `logs/q39-q104-q47-q45-20261213/`. No large data files belong in Git.

## Interfaces and Dependencies

Use existing LMDB internal classes and Java facilities. The execution context owns state through final close. A worker may reuse mutable scratch only for nonoverlapping operations under the same owner. No new dependency or tuning switch is required.

Revision 2026-12-13. Began a focused implementation after the matched DBLP investigation.

Revision 2026-12-13 13:00Z. Recorded the state lookup change and captured the two independent regressions before changing their implementations.

Revision 2026-12-13 13:07Z. Documented aggregate filter costs after the focused reproduction passed.

Revision 2026-12-13 13:11Z. Recorded bounded staging and its focused and combined checks.

Revision 2026-12-13 13:25Z. Integrated the two review corrections and checked the final executable.

# Reduce repeated LMDB state lookups and packed join work

This living ExecPlan follows `.agent/PLANS.md` and builds on the DBLP findings in `.agent/execplans/lmdb-native-filter-fusion.md`. Start from cd3f126e38. Run commands from the RDF4J repository root.

## Purpose / Big Picture

Repeated EXISTS checks should reuse published state without making unrelated workers wait. Large joins should avoid allocating full buffers for every short list. A four-worker aggregate should be able to choose an efficient parallel plan. Preserve every count, duplicate, graph restriction, error, cancellation and resource lifetime. Keep persisted data and external contracts unchanged.

## Progress

- [x] (2026-12-13 12:51Z) Review recorded DBLP calls and profiles.
- [x] (2026-12-13 13:00Z) Prove and remove admission on hits.
- [x] (2026-12-13 13:06Z) Price aggregate alternatives using actual work.
- [x] (2026-12-13 13:11Z) Bound repeated neighbor intersection scratch storage.
- [x] (2026-12-13 13:13Z) Verify results across execution modes.
- [x] (2026-12-13 13:20Z) Check resident and worker branch costs.
- [x] (2026-12-13 13:24Z) Recheck integrated modes after review.
- [x] (2026-12-13 13:31Z) Measure direct calls on fresh snapshots.
- [x] (2026-12-13 13:38Z) Compare HTTP timings and complete bindings.
- [x] (2026-12-13 13:48Z) Reproduce and correct star join estimates.
- [x] (2026-12-13 13:59Z) Reproduce uncertain branch cursor ceilings.
- [x] (2026-12-13 14:05Z) Verify packed counts and execution parity.
- [ ] [in_progress] Remeasure revised candidate and compare bindings.

## Surprises & Discoveries

Review found two more cases where estimated key counts cannot bound cursor opens. An individual worker may attempt a sweep even if the mean falls below admission. An opaque prefix can prevent a point estimate without eliminating the branch.

The expanded run's only failure was LmdbNativePackedFtreePhysicalRowsQuoteTest.anAggregateRetainsTheRealSubtreeCountPass. An exact key domain without support for exporting terminal groups still needs 16 operations, not four. The existing source metadata cannot distinguish these providers.

The first complete HTTP run passed bindings but found a strategy regression. Q3, Q4, Q5 and Q7 switched from packed parallel aggregation to parallelAggregation, adding 75.493 s. Packed execution can borrow unrestricted terminal counts without packing their members. The aggregate estimate still charged for materializing and counting each member. Factorized branches also open raw cursors on misses.

On 89460fe894, the normal four-worker decision chose packedFtreeAggregate(parallel) in each new JVM. The selector's expected prices were 11.190 s for packed parallel, 14.263 s for parallelAggregation, 19.656 s for serial packed and 25.101 s for factorizedTail. Those are model outputs. The actual four-worker first call took a median of 0.989 s. The previous automatic decision chose factorizedTail at an expected price of 12.373 s.

Review found two differences between planned and actual work. Branch.result bypasses its result memo on direct adjacency access. A cached neighbor run still needs its predicates evaluated again. LmdbNativeParallelAggregation selects a factorized tail for each eligible worker but had priced a group update per fully joined row.

The existing native state table already publishes values through a concurrent map. The slow path still entered a monitor on every hit and the two EXISTS implementations constructed bound state factories on each call. The regression checks the monitor at the actual key lookup.

The serial factorized plan charged for zero predicate dispatches on a 128-row prefix. The intersection test observed eight different neighbor buffers across four parent lanes with two simultaneous ordered runs.

The earlier four-worker control recorded a 33.807 s warm Q39 on the automatic serial plan versus 1.428 s with packed parallel execution. At the default 15-worker limit, Q39 spent 66% of sampled query CPU in nativeState. Q47 allocated 19.3 GB per invocation with bulk reads, 1.76 GB without them. These costs also exist on clean main.

## Decision Log

2026-12-13, Codex. A worker's observed workload decides admission. Keep one possible extra cursor per eligible worker even if the expected plan has no sweep. Retain an unknown upper bound for branch opens when the fan-out cannot be estimated.

2026-12-13, Codex. Add a default-declining internal capability to the source bridge. The planner in evaluation needs this information from LmdbSailStore without opening a probe. Only the store's direct adapters and transparent wrappers should advertise it. A composite without a single active source declines. This requires an internal cross-package method and its public Java overrides on internal source implementations.

2026-12-13, Codex. Preserve the true number of weighted updates. Verify the costs of both aggregate alternatives against what their executors do. Keep full upper bounds when borrowing is estimated but can decline. Rerun measurements only with the revised build.

2026-12-13, Codex. Use the selected source from LmdbNativeAccessFacts when pricing repeated branch keys. Preserve the separate grouped-pair memo. Count independent worker memos up to the prefix row count, and account for each worker's own scan admission and full sweep. Keep the ordinary pipeline quote for a declined tail.

2026-12-13, Codex. Before measuring, exercise both review findings with dedicated cost assertions. Reuse the tail calculation across eligible worker and serial paths. Keep work estimates separate from actual execution and do not add a new cache.

2026-12-13, Codex. Let each packed runtime reuse a neighbor array sized to its widest ordered intersection, plus context storage for the maximum simultaneous context-sensitive runs. Charge the optional windows once. If the memory ledger declines them, keep using scalar reads. Bind the edge set once per node and reset the valid span and window at each parent.

2026-12-13, Codex. Pass the actual filter placement and branch memo keys to LmdbNativeCostVectors.factorizedTail from NativeGroupStep.java. Reuse the sequential predicate pricing in LmdbNativePlanExecutionProfile.java. Distinguish prefix rows, prefix-only gates and branch scan candidates. Preserve a full-scan ceiling for witnesses that reject all records. Leave the selector margin unchanged.

2026-12-13, Codex. Read already published values from the concurrent map, then check the volatile close flag. Misses still recheck under the admission monitor before creating a state. Each EXISTS recipe holds a constructor reference. Mutable state remains scoped to its original execution context and key.

2026-12-13, Codex. Keep the general worker margin and memory limits. Target the work that is priced and executed. Avoid special cases for the benchmark and keep the original probes and generic comparison semantics. Use the previous matched trials as baselines so only changed builds need new timings.

## Outcomes & Retrospective

The revised build passed 422 tests across 35 selected classes with zero failures, errors or skips. The retained command and reports are under candidate/verified/evidence.txt and logs/mvnf/20261213-140310-verify.log. The source patch SHA-256 was unchanged after formatting and verification. The archived JAR has SHA-256 11268752076c36789e522b73ab875e8fe1fb37be2d3ca3c5d8430e7418d1a928.

LmdbNativePackedFtreePhysicalRowsQuoteTest passed all five tests with the new source capability. The borrowable run exported twice, copied zero members, returned six joined rows and priced four lane visits. The copy-only source retained all 16 visits. See borrow-green. The exact two-method command under ceiling-red and ceiling-green first failed twice and then passed twice. A skewed-worker ceiling of 100,000 now includes ten more possible sweeps. An opaque prefix now leaves an unknown ceiling.

The star regression priced zero cursor opens for 3,000 misses and charged for unrestricted child lanes. LmdbNativePackedFtreeQuoteTest#aStarCountBorrowsUndemandedTerminalGroupsWithoutPackingTheirMembers and LmdbNativeFactorizedQuoteTest#aTailOpensOneRawCursorForEachUncachedKey both failed before the correction. The grouped DISTINCT case in LmdbNativeFactorizedQuoteTest#groupedPairsCannotMemoizeDistinctValuesFromAnotherBranchSlot separately showed 3,000 opens where the executor needs 9,000. See star-red, star-green, grouped-red and grouped-green. The expanded selection then found one failure in 364 tests, preserved in candidate/final-gate/evidence.txt.

The first full run on 89460fe894 took 140.133 s. All 105 response cardinalities matched, with 99 byte-identical responses, five equivalent binding multisets and validated SAMPLE choices for Q51. The four strategy changes account for more than the net regression. Retain the evidence under http/final as an intermediate run.

The first candidate was 89460fe89413ec6b2af48d040762596e7f87389f. The archived patch plus the new test digest match the committed LMDB changes exactly. See tested-equality.json. All 91 timed repository calls across 13 fresh Java 27 processes returned their expected single integer binding. Q39, Q45 and Q47 ran packed parallel aggregation, Q104 used adjacencyCensus. All calls used adjacency with zero raw dictionary reads and zero recorded declines to LMDB.

| Direct DBLP query | New JVMs | Main first / warm (s) | Prior branch first / warm (s) | New first / warm (s) |
| --- | ---: | ---: | ---: | ---: |
| Q39, four workers | 3 | 34.864 / 33.876 | 34.381 / 33.807 | 0.989 / 0.546 |
| Q39, 15 workers | 3 | 2.352 / 2.030 | 2.442 / 2.003 | 0.788 / 0.192 |
| Q47, 15 workers | 3 | 0.906 / 0.245 | 0.939 / 0.245 | 0.567 / 0.106 |
| Q45, 15 workers | 2 | 1.664 / 1.149 | 1.689 / 1.184 | 1.614 / 1.109 |
| Q104, 15 workers | 2 | 0.669 / 0.065 | 0.671 / 0.064 | 0.665 / 0.065 |

At 15 workers Q39's warm median fell from 307,187 to 1,522 involuntary context switches per query and from 9.86 to 2.84 process CPU seconds. Q47's warm allocation fell from 19,317 MB to 600 MB per call, measured over all JVM threads. Q45 and Q104 were controls. Small timing differences are inconclusive.

The comparison uses earlier runs of main f6bf7e16c8 and the preceding LMDB build 61d788b58146 (JAR SHA-256 prefix). Only the new build ran in this iteration. Each four-worker baseline had one process. Other baselines had four or six. The direct harness starts after adjacency readiness on a fresh filesystem clone with the optional node-predicate projection off. First means the first invocation in a JVM, including preparation. There was no system page-cache flush. Warm is the median of calls three through seven per JVM, then the median across JVMs. See comparison.csv, direct-calls.csv and trials/r*-four-Q39/decision.txt.

The resident fixture explicitly selected adjacency and still priced 200 filter evaluations for 600 candidates. The parallel proposal priced 600 updates for six prefix rows. Both assertions failed before the correction and passed afterward, including the four scans expected from two distinct keys seen by two workers. The exact selector is LmdbNativeFactorizedTailFilterQuoteTest#residentRunsRepeatTheirFiltersEvenWhenTheProbeKeyRepeats+parallelWorkersFoldCountsPerPrefixAndOwnSeparateMemos. See review-access-red and review-green. The bounded windows were published in eb10712075.

The first candidate passed all 299 tests in 24 selected classes, with no skips, failures or errors. The command, XML reports and retained Maven log are recorded in final-gate/evidence.txt and logs/mvnf/20261213-132250-verify.log. The selection exercises correlated and lexical witnesses, string filters, generated and interpreted serial and parallel execution, worker rebinds, cancellation and early close. Copyright, formatting and whitespace checks passed. The tracked patch did not change during formatting or verification. The measured LMDB JAR has SHA-256 48f9960da5d8a958e41fb4ae960031c8cc64dbd867a8b47c85baacdbca938571.

The first integrated selection passed 59 tests including the compiled and interpreted aggregate matrix, row parity, intersections and state lifecycle. See integrated/evidence.txt. The next verification included a brace-only formatting correction.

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
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativePackedFtreePhysicalRowsQuoteTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFactorizedQuoteTest#aSkewedWorkerMayAttemptASweepBelowTheAverageThreshold+anOpaquePrefixCannotBoundBranchCursorOpens' --retain-logs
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

Revision 2026-12-13 13:25Z. Integrated the two review corrections and checked the first executable.

Revision 2026-12-13 13:31Z. Recorded the fresh-process decisions, result checks and median timings.

Revision 2026-12-13 14:05Z. Reproduced and corrected the regression in star joins, required explicit borrowing capability and preserved cursor ceilings under worker skew. Verified the revised candidate before the full comparison.

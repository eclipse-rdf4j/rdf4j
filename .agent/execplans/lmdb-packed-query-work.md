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
- [x] (2026-12-13 14:10Z) Remeasure revised candidate and compare bindings.
- [x] (2026-12-13 14:31Z) Reproduce the remaining witness pricing regression.
- [x] (2026-12-13 14:39Z) Verify witness work across admitted kernels.
- [x] (2026-12-13 14:46Z) Verify full suite and warm controls.
- [x] (2026-12-13 14:55Z) Measure fresh processes and forced routes.
- [x] (2026-12-13 15:06Z) Assess repeatability with request counters.
- [x] (2026-12-13 15:14Z) Check string aggregate order effects.
- [x] (2026-12-13 15:14Z) Review results and publish evidence.
- [x] (2026-12-13 15:44Z) Recheck four increases in suite order.
- [x] (2026-12-13 15:59Z) Compare recorded and prepared dictionary pages.
- [x] (2026-12-13 16:05Z) Trace projection and resolution across kernels.
- [x] (2026-12-13 16:09Z) Review the controlled timing evidence.

## Surprises & Discoveries

Q77's calculation of integer values 0 and 1 repeatedly reaches the shared snapshot transaction monitor. Disabling the computed-value cache moves that contention from ValueStore.valueLookupScope to ValueStore.getId. Q68 uses the short ASCII matcher on both execution paths. Q58 can be slower with almost no reads when less parallel CPU time is available. Q83 still has a substantial cost on fully resident data.

Q77 and Q78 traded places across repeated pairs. Recompilation followed the first integer-cast aggregate and the first suffix match. The first aggregate was sometimes faster. The slowest suffix call overlapped 1.736 s of JVM safepoints.

The final build's total on three processes ranged from 65.090 to 81.414 s despite identical selected routes. Each repeat had 105 matched process observations. Q83 recorded 310 to 360 MB of disk reads, 18,976 to 21,991 page-ins and 5.94 to 6.02 CPU seconds. The first run has no equivalent request-level evidence. Q77 ran compiled on every pass at 2.515 to 2.611 s versus the preceding 2.165 s. The next query has an almost identical shape and ran in 2.157 and 2.167 s in the repeats.

The first complete run of a3f4aa5492 used the archived adaptive strategies for every query. The ten-million-row export still increased from 6.401 to 12.891 s. Three extra digest-checked requests took 5.943, 6.026 and 6.363 s, and a separate null sink took 6.078 s for the same byte count. The control phase did not reproduce the first request cost. It cannot establish the cause of the original spike.

A debugger on the measured JAR confirmed that Q37 has a subject in slot 6 and a fresh object in slot 5. The latter is absent from the filter mask and unbound at entry. Q39 uses slots 5 and 6 respectively. Both endpoints have a slot number, so packed planning rejects the direct witness. Worker rebinding also encounters a close-once wrapper before it sees the predicate. On Q37 all 15 workers entered the generic filter, with 2,344 MB of allocation versus 2.65 MB under forced IR. In contrast to Q37's direct IR Exists, Q39 has a PlanRows bridge. The aggregate's physical IR quote takes precedence over its logical profile.

In the f7e27e2fa1 HTTP run only Q37 changed strategy relative to the adaptive baseline. Its packed aggregate took 2.416 s after the 0.391 s interpreted parallel IR run. The aggregate IR had lowered EXISTS to a direct probe. An initial hypothesis concerned extra filter dispatch on IR. The admitted compiled route has zero interpreted rows, which rules out that explanation. The packed route has interpreted filters and no index seeks. Capture the actual planning shapes before changing any pricing rule.

Review found two more cases where estimated key counts cannot bound cursor opens. An individual worker may attempt a sweep even if the mean falls below admission. An opaque prefix can prevent a point estimate without eliminating the branch.

The expanded run's only failure was LmdbNativePackedFtreePhysicalRowsQuoteTest.anAggregateRetainsTheRealSubtreeCountPass. An exact key domain without support for exporting terminal groups still needs 16 operations, not four. The existing source metadata cannot distinguish these providers.

The first complete HTTP run passed bindings but found a strategy regression. Q3, Q4, Q5 and Q7 switched from packed parallel aggregation to parallelAggregation, adding 75.493 s. Packed execution can borrow unrestricted terminal counts without packing their members. The aggregate estimate still charged for materializing and counting each member. Factorized branches also open raw cursors on misses.

On 89460fe894, the normal four-worker decision chose packedFtreeAggregate(parallel) in each new JVM. The selector's expected prices were 11.190 s for packed parallel, 14.263 s for parallelAggregation, 19.656 s for serial packed and 25.101 s for factorizedTail. Those are model outputs. The actual four-worker first call took a median of 0.989 s. The previous automatic decision chose factorizedTail at an expected price of 12.373 s.

Review found two differences between planned and actual work. Branch.result bypasses its result memo on direct adjacency access. A cached neighbor run still needs its predicates evaluated again. LmdbNativeParallelAggregation selects a factorized tail for each eligible worker but had priced a group update per fully joined row.

The existing native state table already publishes values through a concurrent map. The slow path still entered a monitor on every hit and the two EXISTS implementations constructed bound state factories on each call. The regression checks the monitor at the actual key lookup.

The serial factorized plan charged for zero predicate dispatches on a 128-row prefix. The intersection test observed eight different neighbor buffers across four parent lanes with two simultaneous ordered runs.

The earlier four-worker control recorded a 33.807 s warm Q39 on the automatic serial plan versus 1.428 s with packed parallel execution. At the default 15-worker limit, Q39 spent 66% of sampled query CPU in nativeState. Q47 allocated 19.3 GB per invocation with bulk reads, 1.76 GB without them. These costs also exist on clean main.

## Decision Log

2026-12-13, Codex. Keep the diagnostic cache change local to one process. It shifts locking and increases sampled allocation. The next optimization to test is a typed aggregate input for proven Boolean-to-integer casts. Preserve errors, multiplicities, numeric semantics, source identity, grouping and function overrides. Keep materialization for values used elsewhere. Do not apply a general SUM-to-COUNT rewrite.

2026-12-13, Codex. Retain the observed Q77 and Q83 increases as open timing differences. Reversing the predicates and measuring the same exports warm failed to isolate a stable predicate or execution regression. Avoid changing unrelated operators on that evidence.

2026-12-13, Codex. Reverse the order of the prefix and suffix string aggregates in two fresh processes after identical label requests. Both expressions cast a Boolean string predicate to an integer and sum the result. Isolate their shared first-call work before drawing conclusions about prefix matching. Keep diagnostic requests outside all suite totals.

2026-12-13, Codex. Retain the initial full run and add two complete repeats of the identical verified JAR in fresh processes, with request-boundary counters and pause logs. Keep the suite order and file-backed client intact. Report the median of the totals separately from individual query medians. Do not rerun older builds.

2026-12-13, Codex. Let only the packed witness recognizer inspect a worker's close-once wrapper. Recheck the actual entry row, dependency mask and every produced slot at worker binding. Restrict the direct lookup to fresh local endpoints, wildcards and the existing constant cases. The general predicate cost now uses the bindings installed by the packed runtime. No learned weights, query-specific thresholds or kernel changes were needed.

2026-12-13, Codex. Establish the local-endpoint and worker failures independently. Preserve correlation, bound slots, fixed terms, named graphs and ownership. Test the estimate for remaining generic packed witnesses separately. Keep the physical aggregate estimate for structured IR.

2026-12-13, Codex. Keep the independent IR dispatch hypothesis as an unrun scratch test only. Its targeted feature does not explain this workload. Compare the actual execution inputs and features before deciding which estimate to change. Keep HTTP transport and export controls separate from timed repository calls.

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

### Follow-up on the four timings

The additional full SPARQLoscope run took 68.857 s on the same a3f4aa5492 binary. It matched 100 responses by hash and five by equivalence. The other 230 checks were separate warm controls, profiles and paired experiments. Six JVMs ran sequentially on separate APFS clones. No older binary was rerun. Across the archived run and four current suite runs the four queries kept the same candidate counts, prices, routes and adjacency counts. The single older observation lacks request-level CPU, I/O and pause counters. The following results explain current costs. They cannot identify the commit responsible for each historical difference.

| Query | Prior run | Earlier three-run median | Additional run | Warm median of four |
| --- | ---: | ---: | ---: | ---: |
| Q83 | 6.401 s | 7.232 s | 6.930 s | 6.904 s |
| Q77 | 2.165 s | 2.576 s | 2.685 s | 2.743 s |
| Q58 | 3.306 s | 3.545 s | 3.303 s | 4.200 s |
| Q68 | 3.546 s | 3.742 s | 4.057 s | 0.454 s |

Q77 returned integer 72 in both compiled parallel controls. The cast and sum took 2.369 s at the median against 0.497 s for a filtered count in three interleaved sweeps. Each cast sends 0 or 1 through computed-term resolution and numeric aggregation. Both interpreted and generated workers contend for the shared dictionary transaction while checking scope before a possible cache hit. Disabling the cache moved waits to direct lookups and raised estimated median allocation from 4.11 to 5.60 GB per compiled request. Wait counts overlap across workers. The older implementation has the same locking code.

Q68 used the short ASCII matcher in both parallel kernels. Holding the interpreted route constant, preparing dictionary pages reduced process reads from 6.373 GB to 144 MB and request time from 4.282 to 0.992 s. Preparation itself took 3.389 s. This shifts the cost and leaves the cold 400 ms target open.

Q58 returned to within 3 ms of the older run. Decoding candidates dominates the warm comparison profile. Three requests used 43.3 to 43.9 CPU seconds while elapsed time ranged from 4.225 to 6.594 s. Any comparison shortcut must preserve RDF semantics and Java UTF-16 ordering.

Q83 matched all 1,466,179,364 bytes by hash. Projection and JSON writing run on the request thread for this export. Automatic parallel JSON encoding requires literal samples. Two warm downloads took 6.971 and 8.478 s with zero page-ins and CPU times within 0.105 s. The available measurements cannot distinguish descheduling from output backpressure.

The local report and diagnostic archive are in logs/lmdb-regressions-20261213. The tables attempts.csv, controls.csv, residency.csv and cache-profile.csv separate route selection, repeated requests, page preparation and monitor observations. The investigation changes no production behavior or defaults.

### Previous implementation review

The completed review covered state publication and close, worker rebinding, correlation and graph restrictions, memory refusal, and the cost of terminal groups and uncached probes. The source and binary check succeeded on a3f4aa5492. Only this plan changed after the final measurements. The local witness/report.html, witness/http-comparison.csv and witness/dblp-iteration.zip capture the results. All 151 file checksums, the archive integrity check and the report row counts passed. The supplied JSON matches the archived input by SHA-256. No older build was rerun in this iteration.

### Verified HTTP comparison

All three runs used a3f4aa5492 and the same LMDB jar SHA-256, 559e6838689dd825c1e5344bb935cff45a4e2a1b72879296f5af75a04598236d. Each used Java 27.0.1, a 32 GiB heap and its own APFS clone of 613,629,327 DBLP statements. Adjacency with the node-predicate projection occupied 6,025,479,664 bytes. All 615 other server entries were unchanged. Timings cover HTTP POST through complete response download after adjacency readiness. See witness/http/{final,repeat-1,repeat-2}, witness/http-comparison.csv, witness/warm-http.csv and witness/three-runs.json.

| Run | HTTP total (s) | Geometric mean (s) | Identical responses | Equivalent responses | Route changes |
| --- | ---: | ---: | ---: | ---: | ---: |
| First | 81.414 | 0.2103 | 93 | 12 | 0 |
| Repeat one | 65.090 | 0.1899 | 103 | 2 | 0 |
| Repeat two | 65.544 | 0.1905 | 103 | 2 | 0 |

All 315 full responses and 48 subsequent warm counts passed. Q51 chose different SAMPLE values in the repeats. The harness verified membership in the respective groups on the same snapshot. No process restarted. The median of suite totals was 65.544 s, down 11.0% from the supplied 73.617 s and 2.3% from the preceding adaptive 67.057 s. The median geometric mean was 3.8% lower than the preceding run. Only 42 of 105 individual medians were lower. The previous single runs are historical controls. Small differences cannot establish causality.

| Query | Supplied (s) | Prior (s) | Median in order (s) | Warm (s) |
| --- | ---: | ---: | ---: | ---: |
| Q39 EXISTS chain | 2.233 | 2.478 | 0.250 | 0.132 |
| Q45 UNION | 1.358 | 1.473 | 1.352 | 1.127 |
| Q47 multicolumn join | 0.604 | 0.738 | 0.235 | 0.113 |
| Q104 literal count | 0.198 | 0.350 | 0.206 | 0.077 |

Warm is the median of the four additional calls on each server, then the median across servers. Q3, Q4, Q5 and Q7 stayed on packed parallel execution at 0.274, 0.122, 0.103 and 2.601 s. Q37 used interpreted parallel IR at 0.402 s in suite order. These choices match the adaptive run. The revised costs corrected the intermediate plan regressions without moving these other queries to a different strategy.

The largest median increases against the preceding run were Q83 (+831 ms), Q77 (+411 ms), Q58 (+239 ms), Q68 (+197 ms), Q60 (+145 ms) and Q82 (+135 ms). Q58 also ran slightly faster once. Q82 and Q83 both use a simple batch projection without packed intersections or EXISTS checks. Q83's first export took 7.232 and 6.890 s in the repeats. Overlapping GC pauses lasted at most 2.743 ms. Neither repeat reproduced 12.891 s. Q68 took 3.742 s in suite order and 0.416 s warmed on the first server. Its two measured first requests read 6.316 and 6.352 GB, with roughly 365,000 page-ins each and no overlapping pause. Both used interpreted parallel IR pending compilation. The earlier isolation in logs/q68-isolation-20261213/report.md independently varied dictionary residency and compilation. First access on cold pages remains far above 400 ms.

On the same verified JAR, two further JVMs executed Q68–76 then four pairs of Q77 and Q78, reversing their order on the second server. All 34 responses matched. All 16 measured aggregates used compiled parallel IR. The first pair took 2.112 s for Q77 then 2.739 s for Q78. The reverse order took 2.800 s for Q78 then 2.767 s for Q77. Later pairs crossed over. Compilation events occurred in both orders and do not establish the cause of the full-run timing difference. See witness/order/findings.md and witness/order/comparison.csv.

### Verified direct comparison

All 91 timed calls in 13 new processes on a3f4aa5492 returned the expected integer binding. Q39, Q45 and Q47 used packed parallel aggregation and Q104 used adjacencyCensus. The harness verified all code sources, distinct cloned data files, positive adjacency use, zero raw dictionary reads and no declines to LMDB. The following table gives seconds for first and warm calls. Two control queries had two processes each. All baselines came from the archived comparison. The four-worker baselines each used a single process.

| Query | Workers | New JVMs | Main first / warm | Prior first / warm | Verified first / warm |
| --- | ---: | ---: | ---: | ---: | ---: |
| Q39 | 4 | 3 | 34.864 / 33.876 | 34.381 / 33.807 | 0.945 / 0.354 |
| Q39 | 15 | 3 | 2.352 / 2.030 | 2.442 / 2.003 | 0.692 / 0.207 |
| Q45 | 15 | 2 | 1.664 / 1.149 | 1.689 / 1.184 | 1.650 / 1.147 |
| Q47 | 15 | 3 | 0.906 / 0.245 | 0.939 / 0.245 | 0.585 / 0.110 |
| Q104 | 15 | 2 | 0.669 / 0.065 | 0.671 / 0.064 | 0.620 / 0.061 |

The warm Q47 allocation per call dropped from 19,317 MB on the previous branch to 600 MB, including all JVM threads. At 15 workers Q39 had 1,628 involuntary context switches per warm call versus 307,187 on the preceding branch. Each fresh JVM opened a fresh filesystem clone. The clock starts after adjacency readiness and includes query preparation. No OS cache flush was performed. Warm is the median over calls three through seven in each JVM and then across JVMs. The direct harness disabled the optional node-predicate projection. See witness/direct-summary.txt, witness/comparison.csv and witness/direct-calls.csv.

### Intermediate results and verification

The measured source matches commit a3f4aa5492878c32c631d1c15a8d34e30573a837. See witness/tested-equality.json. In the follow-up forced comparison Q37's packed execution took 0.393 s, 5.394 CPU seconds and 306.3 MB allocated per call versus 2.253 s, 33.305 CPU seconds and 2,344.4 MB on f7e27e2fa1. All cases returned 61,961,860. Compiled and interpreted parallel IR medians were 0.381 and 0.442 s. The automatic offer priced packed at 2.710 s and compiled IR at 2.637 s. It used the interpreter during compilation, then the compiled kernel. See witness/q37/features-run.

The first a3f4aa5492 HTTP pass took 81.414 s. All 105 responses matched the archived adaptive build, 93 byte for byte and 12 by binding comparison. All 16 ordinary warm calls and 21 additional binding checks passed. Q37 and Q39 took 0.433 and 0.304 s. The seven controls ran after the suite. The raw Darwin CPU times require conversion by 125/3 ns per Mach tick. See witness/http/final/control/derived-cpu.csv. GC attachment failed during these extra controls.

All three focused regressions passed after the change. An unbound witness-local endpoint can use the direct check in both orientations. The test returned two assignments in one direction and one in the reverse direction. The worker retained its own predicate. For a fully correlated pair the planner charged 9,000 accesses and 9,000 dispatches. See witness/shape-green and witness/filter-green. Copyright, formatting and whitespace checks passed. The integrated run under witness/verified/evidence.txt and logs/mvnf/20261213-143715-verify.log passed 478 tests across 39 selected classes with no skipped tests. The tested LMDB JAR has SHA-256 559e6838689dd825c1e5344bb935cff45a4e2a1b72879296f5af75a04598236d.

The two conversion tests each expected one direct witness and found zero. The separate quote test expected 9,000 correlated lookups on a child and found zero. See witness/shape-red and witness/filter-red for exact selectors and reports. Debugger evidence is under q37-diagnostic/jdi/terms. The source probe did not alter the measured JAR.

On f7e27e2fa1 the direct Q37 comparison reproduced the route difference. Repeated medians were 2.253 s packed, 0.317 s compiled IR and 0.388 s interpreted IR. Every count was 61,961,860. The automatic offer priced these routes at 2.269, 2.637 and 2.730 s. The first forced compiled attempt declined while compilation was pending. The separate diagnostic used synchronous compilation and retained first-call costs. See q37-diagnostic/sync-run/results.json and q37-diagnostic/features-run.

The second candidate f7e27e2fa1 took 68.965 s over HTTP versus 67.057 s for the preceding adaptive run. All 105 responses matched, 101 byte for byte, three by binding multiset and Q51 by validating its SAMPLE choices in each group. All 16 warm probes passed. Q3, Q4, Q5 and Q7 returned to packed parallel aggregation at 0.261, 0.114, 0.104 and 2.544 s respectively. Q37 added 2.025 s on a new route. Q83's ten-million-row export added 1.789 s on the same batch route. Preserve candidate/http/final and investigate the changed decision before fresh-process measurements.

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

Revision 2026-12-13 14:39Z. Traced the Q37 plan and the Q39 control on the measured JAR. Corrected witness recognition and pricing, then verified the related kernels, groups and worker ownership.

Revision 2026-12-13 15:14Z. Added the verified direct comparison, three complete HTTP runs, the order reversal and the limits on timing attribution. Reviewed the final changes and retained the evidence bundle outside Git.

Revision 2026-12-13 16:09Z. Verified four reported timing increases against the archived run. Added separate measurements for page residency, aggregate inputs, shared transaction waits and export variance.

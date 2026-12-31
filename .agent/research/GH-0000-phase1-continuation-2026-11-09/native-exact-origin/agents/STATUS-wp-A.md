# WP-A status (worktree wt-a)

Before (62 listed cases red). After the one fix below: 41 of the 62 listed cases are green; 21 remain red (list at the
end). Final run: 172 tests in the 16 WP-A classes, 23 red (13 failures + 10 errors, includes 2 cases not in the list:
`ChunkPipelineTest#sipMasksPublishPerRootKeySlotOnAMultiKeyStage` and `ParallelPipelinesTest#pureWitnessRebinds...`,
both red WITHOUT my fix too, so not caused by it).

| class#case | cause | verdict | evidence |
|---|---|---|---|
| HashJoinBatchTest x6 (primitive..., buildCap..., byteAdmission x3, hashJoinIsQuoted...) | C1 | REGRESSION (fixed) | green after fix |
| HashJoinChainStats, HashScanFallbackBound x2, DomainRootHashQuote x4, KernelHashBuildQuote x5, ParallelHashBuildQuote x6, ParallelHashProbeOpenQuote x3, PositiveEstimateHashQuote x4, RangedProbeHashQuote x3, ZeroEstimateHashQuote x1, KernelRangedHashBuildParity x3 | C1 | REGRESSION (fixed) | green after fix |
| ChunkPipelineTest#chunkPrefixBuildsHashTable..., #sipMaskFiltersRootRows..., #sipMaskSeeksRootRuns..., (#mergeWalkSeeks... flips run to run) | C1 (+C2 for the flip) | REGRESSION (fixed) / C2 | green after fix (flood/mergeWalk flip between runs, see C2) |
| ChunkPipelineTest#chunkPrefixMatchesGenericAndReplays, #chunkPrefixMemoServes..., #chunkPrefixMergesOrderAligned, #adjacencyKeyDomainMasks..., (#mergeWalkSeeks..., #chunkPrefixBuildsHash... on some runs) | C2 | OUTDATED-TEST (planner chooses another join order) | plan dump below |
| HashJoinBatchTest#bushyBuildDrainsMinusGroupOnce..., #bushyBuildKeepsNullableUnion... | C3 | ORIGIN-MACHINERY (Minus) / planner shape (Union) | below |
| SampledCardinalityQuoteBoundTest x5 (Route BATCH) | C4 | OUTDATED-TEST (test builds a shape production never holds) | below |
| ParallelPipelinesTest#constantRootRetains... | - | UNKNOWN | not examined |
| ScanBackedHashBuildParityTest filteredEmpty x2, constants x2, guarded x2 ; ParallelHashBuildQuote#fullyDrainedRootWindows... | - | UNKNOWN | numbers below |

## C1 REGRESSION: contextual row count read as a scan size (fixed)
Root cause: `LmdbNativeAggregatePatternCompiler.compileStatementPattern` (the `PatternPlan` constructor argument, was
`algebraEstimate(sp)`) takes `sp.getResultSizeEstimate()` as the pattern's standalone `staticEstimate`. The packed
planner annotates a pattern that it probes under a correlation (`plannedRepeatedInvocations` > 1) with the rows over ALL
invocations (e.g. explain: `?right ex:key ?key` `resultSizeEstimate=2000, plannedRepeatedInvocations=200,
plannedRowsPerInvocation=10`, while the relation holds 200 rows; `plannedContextGlobalRows` carries the standalone 200,
set in `LmdbEstimationEngine.conditionOnPrefix`). Native code reads `staticEstimate` as "rows of an unbound scan"
(`PatternPlan.estimateForBoundMask`), so hash-join cost gates (`LmdbNativeHashJoin.tryPlan`: hash = 200+2000 >=
8*200 -> `reject: higher-cost`; `tryPlanKernel`, kernel/parallel hash build quotes) saw a build/probe relation as big as
the join output and refused hash. main annotates standalone rows, so main passed.
Experiment: DBG print of `leftRows/rightRows` gave `200.0 2000.0` (should be 200/200). Replacing the estimate by
the source estimate turned 6/8 HashJoinBatch cases green; using the planner's own `plannedContextGlobalRows` (fallback:
source estimate) keeps planning-time statistics, which `ScanBacked...underestimatedNoAdjacencyBuild...` needs (the
source-estimate variant broke that test; the global variant is green).
Fix (fix.patch, ~17 lines): new `scanEstimate(...)` used by `compileStatementPattern`: when
`plannedRepeatedInvocations > 1` use `plannedContextGlobalRows` else source estimate; otherwise unchanged
`algebraEstimate`. Does not touch origin facts.
Before/after (same selections): HashJoinBatchTest 8 red -> 2 red; HashJoinChainStats, HashScanFallbackBound,
DomainRootHashQuote, KernelHashBuildQuote, ParallelHashProbeOpenQuote, RangedProbeHashQuote, ZeroEstimateHashQuote,
PositiveEstimateHashQuote all green; whole 16-class set: 62 listed red -> 21 listed red.

## C2 planner picks a different join order than the test assumes (ChunkPipelineTest)
Query `?s p1 ?x . ?x p2 ?y . ?y p3 ?z` (p1 50 rows, p2 200, p3 600). Telemetry: actualOrder = p2 -> p3 -> p1
(`optimizer plannerId=lmdb-packed-cascades`, objective 15.8K; p2-first needs ~800 seeks vs ~1050 for p1-first, and the
packed model charges random seeks). The tests (comments "p1 is strictly smallest so it roots the plan") need p1 as root
for replay buffer / memo / merge walk / adjacency mask to have repeated or order-aligned keys, so counters stay 0.
Chunk pipeline code differs from main only in readOnly/fixed-output guards that are inactive here. Verdict
OUTDATED-TEST: the old "smallest pattern roots" rule was replaced by cost-based ordering. Proposed test change (not
applied): make the data so that p1-first is cheaper under seek pricing (e.g. p2/p3 with fewer, denser keys) or pin
the order. Not verified that p1-first is actually faster at runtime. Some of these cases flip between runs (flood /
mergeWalk), so the chosen order is also statistics/run dependent.

## C3 bushy MINUS / UNION (HashJoinBatchTest)
Minus query: `needsSemanticProjection` (`NativeRootPipeline.java:~205`) is true because
`NativeBGPOrigin.of(Join(Difference,Pattern))==null` and `NativeProjectionAuthorityProof.of(...)==null` (DBG:
`producer=null authority=null arg=Join`) -> `projectionBoundary` -> the join runs in the ordinary evaluator (explain
shows `Join (JoinIterator)` over a native Minus fragment), so `LmdbNativeHashJoin.tryOpenBushy` is never reached.
ORIGIN-MACHINERY: to run native, the Minus-bearing join would need an origin proof (BGP origin / authority proof for
Difference). Union query: authority proof exists (not boundary); planner puts Union as outer and the pattern as probe,
build=Union is correctly refused (`bushy-unassured-key`), but the test expects a second two-pattern hash build that this
plan shape does not contain: planner shape (not confirmed further).

## C4 SampledCardinalityQuoteBoundTest Route.BATCH
Test passes `new JoinPlan(root, tail)` to `NativeRowsStep`. Branch `NativeFilterLease.borrowPlan` re-runs
`SlotPlan.join(...)` for a JoinPlan ("Reapply relational identity/flattening while cloning", NativeFilterLease.java
~366), so the attempt's plan becomes a `MultiJoinPlan` of two patterns; merge/hash are disabled in the test, so
`MultiJoinPlan.proposeBatch` returns null -> `cursor-unavailable` (DBG: `openDirectBatch execution=MultiJoinPlan`).
Production never holds a JoinPlan of two flattenable patterns, so the test shape is artificial: OUTDATED-TEST.
Proposed fix: build the binary join from a non-flattenable pair (not applied).

## UNKNOWN
- ScanBackedHashBuildParityTest constants/filteredEmpty (`preferredRowHashPlan` null): DBG in `tryPlanKernel`:
  `left=1024 right=512 chain=32279 buildExp=23063 probeExp=23063 hash=47150` -> hash rejected because the expected
  work of the 512-row constant-bearing build pattern is priced 23063 (same as the probe); not traced further
  (suspect `LmdbNativeWork.expectedPatternEstimate` for constant-subject/object or ranged patterns).
- ScanBacked guarded x2 (`irKernel(Interpreted)` forced, declined `no-fusion-...`), ParallelHashBuildQuote#fullyDrained
  (`irKernelParallelInterpreted` opener returned null), ParallelPipelinesTest#constantRoot... : not examined.

# Forced-strategy declines (104 red cases), 2026-11-18

Method: private copy of 314bba3beb (pre-merge; all 104 were red there too) with a temporary diagnostic in
`LmdbNativeDispatchLoop.forcedUnavailable` (target, dispatch-site state, recorded declines) and a
`-Ddiag.boundaryOff=true` switch making `NativeRootPipeline.projectionBoundary` return null. Runs: D0 (as is), D1
(boundary off), D2/D3 (boundary off, richer diagnostic). Data: `forced_diag.json`, `res_D0..D3_*`, `log_D*`.
The real tree was not changed. Boundary-off is a diagnostic, not a fix (2 other cases in these classes go red).

## 77 caused by the semantic projection boundary
With the boundary off 72 turn green and 5 pass the forced dispatch and fail later for another reason.
Under the boundary the projection argument is evaluated by the ordinary evaluator over native leaves, so the forced
strategy is offered a single StatementPattern (or a fragment), not the join.
- irKernel 25, irKernelInterpreted 22, irKernelParallel 5: `hasFusionOpportunity` false (one scan).
- packedFtree 21: `unsupported-shape` on the fragment.
- orderedFactorizedTopK 1 (never a candidate), factorizedRows 1 and parallelPipelines 1 (`not-multi-join`),
  batch 1 (`correlated-entry`: the leaf is entered with bound values).
- Fail later: LmdbNativeScanBackedHashBuildParityTest x2 (nestedLoop runs), LmdbNativeServiceQueryCompletenessTest
  [67],[68] (red in D1, green in D2), LmdbNativePackedAlgebraTest#originalOptionalUnion... (label
  `packedFtree(serial)` where `packedFtree` is expected).

## 27 not caused by the boundary
- VALUES rows inside the join (12): LmdbNativePackedFtreeWitnessTest x6 (`Planner.plan` returns null for
  Values + 4 patterns + depth-4 filter, opener returns null); LmdbNativeGroupedOptionalStabilityTest [6],[7]
  (`root-too-small`, root is Values(rows=2)) and [2], having... (orderedDistinctGroups: plan not specialised, no hash
  channel eliminated); LmdbNativeIrKernelParallelTest#parallelDistinct... (`root-too-small` inside the opener);
  LmdbNativeExpressionSemanticsDivergenceTest (batch: mergeJoin/hashJoin `non-pattern-child`).
- GRAPH body compiled as a NativeGraph node (5): NativeCensusCostQuoteTest [1],[5] (adjacencyCensus),
  LmdbNativeFactorizedTailAggregationTest#groupByTailVariable... (Join(Pattern, NativeGraph), no multi-join),
  LmdbNativePrimitiveGroupingTest#unsafeContextFirstOrder... (parallelAggregation),
  NativeAggregateMetadataCostTest (`root-not-partitionable`).
- Binary Join instead of a multi-join (7): LmdbNativeSampledCardinalityQuoteBoundTest x5 (Join(Pattern, Pattern)),
  LmdbNativeInnerJoinSweepTest x2 (Join(Minus, Pattern); also under the boundary) -> batch `cursor-unavailable`.
- Singles (3): LmdbNativeAggregateExplanationRouteTest (Filter over a pattern whose predicate is a valued variable,
  no adjacency-aggregate plan built); LmdbNativeMedicalQ0SemanticTest (Extension over a multi-join, ordered distinct
  not specialised); LmdbNativeHashJoinChainStatsTest (mergeJoin disabled, hashJoin `below-min-rows`).

## The 77 boundary cases by what blocks native admission (2026-11-18 evening)

Method: same private copy; runs D4/D5 add, to the forced-decline message, why `needsSemanticProjection` held and at
which point `NativeSealedProjection.plainBody` refused (first refusal only; `diag_ordinals.txt` maps the tags).
Per-case data: `boundary_why.json`. History: the boundary dates from 2026-11-04 (full-row native composites were
withdrawn because hash/merge join, memoized OPTIONAL and UNION do not keep per-row LOCAL origin flags); the sealed
projection is the narrow native re-admission, extended slice by slice. These tests pin the earlier full-row route.

- SERVICE cluster, 34 (`LmdbNativeServiceQueryCompletenessTest`): one local construct + SERVICE. First refusals:
  `LmdbValueVar` constant 20, VALUES 10, path 4; every body also holds a Service node. Earlier finding
  (`triage-families/a3-service-facts`): sealed rows cannot reproduce the origin facts of a SERVICE row.
- BIND expression outside the whitelist, 10: COALESCE, LCASE and other function calls, volatile (UUID/RAND).
- Filter node in the body, 15: Compare 7 (all inside an OPTIONAL arm), EXISTS 6, Or 2.
- SingletonSet (constant-only BIND / empty group) 4; VALUES 2; GRAPH 3.
- Scope-change or independent-scope nodes, 7: LeftJoin 2, MINUS 2, subquery 1, Union 1, StatementPattern 1.
- Path 1; object-only join key 1.

COALESCE probe (run C1: `Coalesce` added to the whitelist in the copy; 10 classes, 453 cases): 2 red->green
(`LmdbNativePackedMorselsTest#rowBagsMatchGeneric[4],[8]`), 1 green->red = the test that pins COALESCE as refused.
The other 8 "BIND" cases have further blockers: non-Var ORDER BY keys above an assignment (`plainObservers`) 3,
function calls 4, volatile 1. First-refusal counts therefore overstate what one slice turns green.

COALESCE increment applied to the real tree (uncommitted): see the "COALESCE increment" section of
`.agent/designs/GH-0000-computed-bind-under-sealed-projection-2026-11-18.md`. Forced-decline reds: 104 -> 102.

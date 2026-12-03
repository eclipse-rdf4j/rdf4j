# WP-B status (native aggregate strategies)

| class#case | cause | verdict | evidence |
|---|---|---|---|
| LmdbNativeKernelAggregateTest graphVariable* (3) | C1 | REGRESSION, fixed | 3 cases green after fix |
| NativeCensusCostQuoteTest (5), LmdbNativeCensusAggregateTest (5 of 5 listed) | C1 + C2 | REGRESSION, fixed | all green after fix |
| LmdbNativeFactorizedTailAggregationTest (10), NativeAggregateMetadataCostTest (1), LmdbNativeAggregateExplanationRouteTest (3 of 4), LmdbNativeGroupedOptionalStabilityTest (partly) | C2 | REGRESSION, fixed | green in run3 / run2 |
| LmdbNativeKernelRangeTest (9), ExplanationRoute#metadataOnlyDistinct | C3 | ORIGIN-MACHINERY? (planner choice, see below) | open |
| LmdbNativeAggregateDemandTest (5 left), LmdbKeyedSubqueryJoinTest, LmdbTypeMatrixSubqueryCensusTest | C4 | boundary / nested group in NativeSubquery | open, not analysed |
| LmdbNativeNonCountAggregateTest (3) | C5 | see below | open |
| others (IrAggregateCompleteness, Janino, IrAggregateParallel, IrKernelParallel, PrimitiveGrouping, GroupedOptional forced) | - | UNKNOWN | not analysed |

## C1: fused GRAPH ?g body rejected by NativeContextSelection.supports
Root cause: `NativeContextSelection.supports` (NativeContextSelection.java, `supports(scope, operand, ...)`, the
`operand != null` branch) returns false for a runtime graph variable unless a dataset selects ordinary named graphs.
With no dataset (`graphs == null`) every `GRAPH ?g { ... }` was therefore refused after `NativeGraphFusion` had lowered
it, so `compile()` fell back to the semantic `NativeGraph(selector=g)` plan (`LmdbNativeAggregateCompiler.compile`,
the `!supports(physical.expression())` branch). On main there is no such check; the fused plan is protected by
`NativeGraphAliasGuardStep` (selector in `Prepared.guardedSelectors`), which routes an invocation binding of a
default-graph alias to the semantic alternative. All aggregate specialists (census, adjacency, kernels) match
`Pattern` and never see `NativeGraph`.
Experiment: debug print showed `step=null supports=false guards=[g]`; after the fix the fused plan compiles.
Fix: `NativeContextSelection.withGuardedSelectors(...)` thread-local; `supports` accepts a runtime graph variable when it
is a guarded selector (non-path, no dataset selection). `LmdbNativeAggregateCompiler.compile` wraps the physical compile
and the fallback check with the guarded set. Test pinned by LmdbNativeStatementTermRoleTest (bare pattern, no guard)
remains null. (about 35 lines)

## C2: serial early-out in LmdbNativeGroupStep skips arbitration
Root cause: `NativeGroupIteration.evaluateInitialized` and `explainStrategies` (LmdbNativeGroupStep.java) had a
`if (requiresSerialDispatch()) { ... irAggregate kernel or nestedLoop ... }` block that returns before
`evaluateArbitrated`, so census / adjacencyAggregate / other legal alternatives are never offered whenever one value
authority is required (computed values such as `SUM(IF(isIRI(?o),1,0))`, full-row DISTINCT, non-replay-safe input).
Main (after the one-measured-selector rewrite, 855a77e816) has no such block: `offerCandidates` already handles
`singleAuthority`. Branch kept the old block through the merge. Tests (`serialValueAuthorityKeepsEveryLegalIrTier...`,
census tests) pin the main behaviour. Confirmed by the Optimized explain, which listed only irAggregateWildcard/nestedLoop.
Fix: remove both blocks and the now unused `aggregateRouteMatchesForcedFamily`. (-97 lines, deletion only.)

## C3: packed planner replaces a range FILTER with finite VALUES (KernelRange)
`rule=packed-finite-filter-values` / `packed-predicate-range-anchor` turn `FILTER(?score >= 2)` into
`Join(BindingSetAssignment, Pattern)`; `LmdbAdjacencyAggregatePlan.tryCreate` only accepts a bare Pattern
(`ResolvedInput.tryCreate`), declining with `input=MultiJoinPlan children=[ValuesPlan, PatternPlan]`.
Not fixed: it is a planner choice (new packed rule) and needs adjacency aggregate to understand a VALUES-bound object
(or the planner not to fold ranges for an adjacency-eligible aggregate). Needs an owner decision.

## C5 binding-name order (NonCount, PrimitiveGrouping#eightKey)
The tests compare `BindingSet.toString()` of native vs generic rows. Both are `QueryBindingSet` (HashMap backed), so the
printed name order depends on map capacity/bucket order, not on result semantics. On main native projection built a
`MapBindingSet` (insertion order, NativeBindingSetProjectionStep.project); the branch builds a `QueryBindingSet` to carry
`BindingSetOrigin` (origin machinery), so order now follows hash order ("c","sum","n"). Verdict OUTDATED-TEST (the
assertion pins a non-semantic property); the FactorizedTail cases went green already via C2 (different producer).
Fix proposed in tests.patch: compare rows with sorted binding names. Verified: NonCount + PrimitiveGrouping classes
30 tests, 0 failures.

## Open / not analysed
- C3 KernelRange (7 adjacencyAggregate + exactFullOrderedDomain + groupedSubject...), ExplanationRoute#metadataOnlyDistinct:
  see C3 above (packed-finite-filter-values rule; LmdbAdjacencyAggregatePlan.ResolvedInput.tryCreate accepts only Pattern).
- LmdbNativeAggregateDemandTest (5 left), KeyedSubqueryJoin, TypeMatrixSubqueryCensus: group inside NativeSubquery
  (`entryPlan=Extension(... NativeSubquery(...))`), inner group path not published -> sealed-subquery boundary family.
  Not confirmed by experiment.
- IrAggregateCompleteness count-distinct-star-undef (3 left), JaninoAggregate#unusedValuesIdentity,
  IrAggregateParallel (2), IrKernelParallel#parallelDistinct, GroupedOptionalStability forced (orderedDistinctGroups,
  irAggregateParallel*): not analysed (some were red in run3 also for cases outside the work package).

## Test counts (my worktree)
Before (TSV): 66 reds in the package. After C1+C2 (+C5 test fix): NativeCensusCostQuoteTest 5/5, LmdbNativeCensusAggregateTest
all green, LmdbNativeFactorizedTailAggregationTest all green, NativeAggregateMetadataCostTest green,
LmdbNativeKernelAggregateTest 3/3 graph cases green, ExplanationRoute 3/4, NonCount+PrimitiveGrouping green with
tests.patch. Not run: whole-module suite.

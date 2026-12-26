# WP-B status, second wave (native aggregate strategies)

Baseline of this wave (my own first runs, tree with wave-1 fixes): Demand 6 red, KeyedSubqueryJoin 12, TypeMatrix 2,
Completeness 4 (of 337), Janino 1, IrAggregateParallel 3, IrKernelParallel 1, GroupedOptional 4, ExplanationRoute 1,
KernelRange 9, FactorizedTail 9 (all other classes of the package green).

| class#case | cause | verdict | evidence |
|---|---|---|---|
| FactorizedTail: filteredBranchWithValueAggregates, floatingWeightedFloatSumAndAvgFallBackToEncounterOrder, floatingWeightedSumAndAvgFallBackToEncounterOrder, groupByMixedPrefixAndTailFallsBack, groupByTailContextVariable, groupedSumOverBranchValues, mixedValueAndCountAggregates, distinctNumericBranchValuesUseGlobalMembershipBeforeFactorWeights, presenceOnlyReducersDoNotDemandAnOverflowingSiblingProduct | D1 | OUTDATED-TEST (row toString order) | 56/56 green with tests.patch |
| Demand: lengthOnlyDemandCrossesLexicalAliases..., distinctAndErrorOnlyInputsUseMaterializedStringEligibility, aProvedFullValueSerialAlternativeRemainsAvailableToALengthConsumer[1],[2] | D2+D3+D4 | REGRESSION, fixed | Demand 12 -> 10 green (2 red left) |
| Demand: shadowedSubqueryDefinitionsKeepIndependentDemands, termObserversForceFullValuesBeforeLengthConsumption | D5 | ORIGIN-MACHINERY (inferred for termObservers) | refusal NODE_CLASS:Group (shadowed, measured) |
| KeyedSubqueryJoin (12), TypeMatrixSubqueryCensus (2) | D5 | ORIGIN-MACHINERY | refusal NODE_CLASS:Group / SCOPE_CHANGE:Union measured on 9 of 12 + both TypeMatrix; 3 keyed cases only inferred (counter assertions) |
| Janino#unusedValuesIdentity..., ExplanationRoute#metadataOnlyDistinct... | D6 | REGRESSION (not fixed) | ValuesInputGuard hides the pattern from adjacency |
| KernelRange (9) | D7 | planner rule (confirmed for exactFullOrderedDomain only) | see below |
| GroupedOptional forced (4) | D8 | OUTDATED-TEST or planner choice (inferred) | see below |
| Completeness count-distinct-star-undef (4) | D9 | UNKNOWN (narrowed) | see below |
| IrAggregateParallel (3), IrKernelParallel#parallelDistinct... | D10 | mixed, see below | |

## D1 binding-name order (FactorizedTail)
Same as wave-1 C5: tests compare `BindingSet.toString()`; native rows are QueryBindingSet (hash order), generic rows
list names in another order, content equal. tests.patch compares name-sorted `name=value` renderings (same helper as
NonCount/PrimitiveGrouping).

## D2 aggregate demands are keyed by GroupElem identity; the packed planner rebuilds every GroupElem
`PackedPlanMaterializer.group(...)` (core/queryalgebra/evaluation, line ~480) does `new Group(...)`/`new GroupElem(...)`.
`LmdbNativeEvaluationStrategy.optimize` analyses the tree BEFORE `super.optimize` and
`NativeAggregateDemandAnalysis.demand(GroupElem)` is an `IdentityHashMap` lookup, so after planning every aggregate
misses and silently becomes FULL_VALUE (LEXICAL_LENGTH never reached). Experiment: temporary stack print in `demand`
on a miss: `miss total elemRoot=X known=cat@rootX total@rootX` (same QueryRoot, different object); `size=0` in the
nested copy. Fix: `NativeAggregateDemandAnalysis.rebind(optimized)` carries a demand onto a rebuilt element by name +
complete definition (GroupConcat separator included); ambiguous matches keep a demand only when all agree, and never
share the definition token. Called from `optimize()` through `NativeValuePositionAnalysis.rebindAggregateDemands`.
(~65 lines.) Root cause belongs in the planner, but the lmdb side must not depend on node identity surviving.

## D3 nested compile of a pinned unit reused the outer Templates
Once demands survive, the inner group's step `requiresPhysicalResults()`; `compileAggregateRootStack` then needs
`templates.contains(node)`. `Templates.capture` returned the active outer snapshot also for a detached pinned clone of a
unit (compileNativeSubquery compiles `GenericSubplanDescriptor.pinnedExpr()`), so `contains` was false, the unit
returned null and the sub-select became a `GenericEvalPlan` island. Fix: `capture` reuses the active snapshot only when
`root` is under the snapshot's root (`covers`), else pins its own. (14 lines, NativeSubSelectScopeBoundaryStep.java.)

## D4 a sub-select that is directly the grouped input was never compiled natively
`LmdbNativeAggregatePlanner.compileTupleRoot` set `lexicalCompileRoot = expr`; the branch guard
`expr != lexicalCompileRoot` (compileTupleUncached, "current root already owns its lexical scope") then sent
`Group(Projection(subselect))` to `island(expr)` (main has no such guard for sub-selects, line 2253 there). Experiment:
stack print in `island` for a Projection: `compileGroup -> compileTupleRoot -> compileTuple -> compileTupleUncached:2467`.
Fix: the guard's root is the Group when `expr` is the Group's input (the recursion it prevents concerns the root being
compiled, not the Group's operand). One line.

Result for D2-D4: Demand lengthOnly, distinctAndErrorOnly, aProved[1], aProved[2] green (aProved[1] needed D4,
lengthOnly needed D2+D3). Ran with the fix: Demand/Janino/Keyed/TypeMatrix/FactorizedTail/Census/MetadataCost/
KernelAggregate/NonCount/PrimitiveGrouping/ExplanationRoute: 230 tests, 18 red, all of them the open causes below.
Side effect: `NativeSealedShapeMatrixTest#everyShapeKeepsItsPinnedAdmission` flipped (shape "subselect: alias
projection" is now `sealed`, was `PLAN_NODE_CLASS:GenericEvalPlan`); fixture row flipped in tests.patch (the
differential parts of that class stay green).

## D5 aggregate sub-select refuses the sealed projection (ORIGIN-MACHINERY)
Rule table says it: "Still refused: An aggregate sub-select (`NODE_CLASS:Group`)". Measured
`nativeSealedProjectionRefusal=NODE_CLASS:Group` for KeyedSubqueryJoin (rowsWhoseKeyHasNoSubqueryRowAreDropped, census,
joinInsideAGraphBody, complexSubqueryWithTheProbeOperandFirst, adjacencyKillSwitch, typingsDuplicated,
keyedSubqueryAsTheRightOperand, datasetRestricted), `SCOPE_CHANGE:Union` (countLiteralsAgreeWithStoredLiterals...),
`NODE_CLASS:Group` for both TypeMatrixSubqueryCensus cases and Demand#shadowed. Query shape: root Projection over
Join(Projection(...), Projection(Extension(Group))); the boundary runs the ordinary evaluator over native leaves, so
the keyed-subquery join / type-matrix specialist (which live in the native Join/Group plan) never see the join. Gate:
NativeSealedProjection.java, the node-class chain that ends `return why.no(Refusal.NODE_CLASS, node)` (the `Group`
type is not in it; `subSelect(node)` admits only a Projection over an exact body). What a native plan must prove:
the sub-select's output names are all produced locally on every row (group keys are bound, aggregate aliases are local
on every row, mask 0), its Group yields no request-bound names; physical side must admit `NativeSubqueryPlan` /
`NativeKeyedSubqueryJoinPlan` with a Group step in the closed leaf. Not attempted (origin semantics).
The three Keyed cases with empty refusal (complexSubqueryIsIndexedOnceByTheGenericProvider,
committedDeltaTakesTheDecodeFallback, adjacencyProviderProbesOnlyTheKeysTheProbeProduces) assert keyed-join counters that
stay 0; same query family, refusal not read from their message (inferred).

## D6 VALUES operand wrapped in a runtime guard hides the pattern from adjacencyAggregate
Janino#unusedValuesIdentity...: planned text `Join(left=ValuesInputGuard(names=[unused], folded=Singleton,
retained=SharedPlan#1(Values(rows=1))), right=Pattern(...))`. `NativeValuesFoldPlan` is branch-only (main folds the
unused VALUES to the singleton identity at compile time); `LmdbAdjacencyAggregatePlan.ResolvedInput.tryCreate` (same
file as main) accepts a bare pattern, so adjacencyAggregate is absent. A fix has to unwrap the guard when `folded` is
the singleton and decline at run time when the request supplies one of `inputNames` (that is the guard's reason to
exist); more than the 60-line budget and touches the guard contract. ExplanationRoute#metadataOnlyDistinct shows the
same decline ("never a candidate"), inferred, not measured.

## D7 KernelRange
exactFullOrderedDomain: message contains `packed-finite-filter-values` and `Values(`; the 7+1 adjacencyAggregate cases
show candidate set [nestedLoop, irAggregate, irAggregateInterpreted] without adjacencyAggregate for a single pattern
plus range FILTER: same shape, so same cause is inferred, not measured per case (the failure text does not carry the
decline reason). Not fixed, as agreed.

## D8 GroupedOptional forced (4)
orderedDistinctGroups "never a candidate" (2) and irAggregateParallel(+Interpreted) declined `root-too-small` (2) on
`?enc recordedOn ?date FILTER(?date IN (d1,d2))`. The test comment says the parallel kernels partition the filtered
recordedOn pattern's date keys (8 keys, needs >= 2 per worker); with the packed rule the IN list becomes a 2-value
domain root (`packed-finite-filter-values`), so each of 2 workers gets 1 key. Inferred from the rule and the decline
text, plan not printed. Test fix idea (not applied): put >= 4 dates in the IN list.

## D9 count-distinct-star-undef (4)
Probe with counters (scratch test, removed): `COUNT(DISTINCT *)` over `VALUES (?x ?y) {(1 UNDEF)(1 UNDEF)(UNDEF 1)(1 1)
(UNDEF UNDEF)}` forced to irAggregate / irAggregateInterpreted returns the right row (n=4) with
AGG_*_BINDS +0; the same query without UNDEF, `COUNT(*)` and `COUNT(DISTINCT ?x)` over the same VALUES bind +1. The
Optimized strategy list shows irAggregate eligible (priced), so a forced irAggregate silently falls back at execution
for DISTINCT * over UNDEF rows. Lowering code (`lowerValues`) is identical to main. Cause not found.

## D10 parallel classes
- IrAggregateParallel#unprojectedWitnessInputsReach...: with the native engine OFF the ordinary evaluator returns 0 rows
  instead of 600 for `FILTER EXISTS { SELECT ?probe ... FILTER(?probe = ?v) }`: this is the known deferred
  "SPARQL 1.2 context solution for EXISTS { SELECT }" item, not the native engine.
- IrAggregateParallel#lateralLexicalWitnessesRebind...: IllegalState "native lexical boundary has no worker construction
  recipe" (not analysed further).
- IrAggregateParallel#lexicalRootProducersRetainTheirNaturalPartitionGuard, IrKernelParallel#parallelDistinct...
  (`irKernelDistinctParallelInterpreted` opener returned null): not analysed.
- 'snapshot-unavailable' (the lead): `LmdbSailStore...openParallelSources` returns null when `storeTxnStarted` (a
  write transaction of this connection) or when a sibling LMDB txn id differs from the owner's. The test data are
  committed before the queries, so the first is not it by reading alone; I did not reproduce the decline, nor did
  lexicalExistsAggregatesKeepIndependentWorkerFrames fail in my run (it was green here, so the unmodified-tree failure
  mentioned in the brief did not reproduce for me).

## Pre-existing reds seen in the related classes (identical with and without my patch, 11 before / 10 after)
LmdbNativeLateralDifferentialTest (2), NativeNestedAggregateProjectionAuthorityTest (4), NativeSubqueryNullWritebackTest
(4), NativeSubquerySummaryNullCompatibilityTest (1): not in this work package, not analysed.

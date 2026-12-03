# STATUS wave 3, package A (native row-plan classes nobody had root-caused)

Runs: HEAD_REPO set, runner `runtest.sh`, worktree wt-a, started 2026-11-19 ~12:47. First run = "before".
Before (this tree, boundary ON): 29 failures + 1 error of 150 in batch 1 (InteriorIsland, WildcardPredicateBatch,
GeneralPath, AliasJoinEncounterOrder, ExpressionSemanticsDivergence), 29 failures of 195 in batch 2 (PropertyPath,
LegacyScalar, NativeScalarCosts, InnerJoinSweep, ZeroLengthNodeIds, TermDomain, VariablePredicateKernel,
OrderedDistinct, PathPlanner, ZeroLengthBindingMembership, PackedSort, WideQuery, ScopeAndValuesRegression).
Green now: WildcardPredicateBatch (0 red of 6), LmdbNativeTermDomain/VariablePredicateKernel keep 1 each. InteriorIsland 9 -> 8
reds, GeneralPath 5 -> 8 reds, PropertyPath 2 -> 3 (counts differ from this morning because this tree has the boundary
and the later sealed rules).

After (fix.patch + tests.patch): ScopeAndValuesRegression 29/29, PathPlanner 4/4, ExpressionSemanticsDivergence 13/15
(was 4 red: str and strlen green; nestedTriple and numericComparisons remain), related classes
(ValuesFilterFoldShapes 65/66 with the same single red as without the fix, EntryBindingSeed, NativeSealedShapeMatrix,
BatchExecution, UniformValuesJoin) otherwise green: 259 run, 3 not green (the three named above).

## Table

| class#case | cause | verdict | evidence |
|---|---|---|---|
| ScopeAndValuesRegression#externalBindingConflictingWithInlineValuesYieldsNoRows | C1 | REGRESSION, fixed (fix.patch) | before: 28/29 green, case red at :505; after: 29/29 |
| PathPlanner#sameVariableAlgebraCompilesNatively | C2 | OUTDATED-TEST (tests.patch) | DBG print: `p` var is anonymous but not constant, compileTerm gives a fixedValueSlot (slot) so compilePathAlternatives rejects it |
| ExpressionSemanticsDivergence#strRejectsBlankNodesInValueAndStringExpressionPaths, #strlenCountsUnicodeCodePointsInNativePlans | C3 | OUTDATED-TEST (tests.patch) | telemetry: `nativePhysicalPlan=SealedProjection(NativeRows(arg=Filter/Extension...`, batch ran; test pins the unwrapped prefix |
| ExpressionSemanticsDivergence#nestedTripleComponentExpressionsMatchGenericWithNativeExecution | C4 | ORIGIN-MACHINERY | `nativeSealedProjectionRefusal=CONDITION_NAME` (filter reads `?missing`, a name no operand binds), NativeSealedProjection.java:1019-1021, 1031-1034 |
| ExpressionSemanticsDivergence#numericComparisonsUseTheDatatypePromotionLattice | C5 | UNKNOWN | forced `batch` declined `cursor-unavailable` (LmdbNativeRowStep.java:2282/2429), not investigated |
| GeneralPath x8 (nestedCompound*, siblingNested*) | C6 | ORIGIN-MACHINERY | `PATH_SHAPE` (DBG: NativeSealedProjection.pathDomain:392 called from plainBody:918): a closure whose step contains another closure is not "plain default-graph steps" |
| PropertyPath#rdfListPathAfterFivePatternsBuildsTargetsOnceWithoutAdjacency, #allPairsStarKeepsDatasetWide... | C6 | ORIGIN-MACHINERY | `PATH_SHAPE` (zero-length step with two variable endpoints, rule table) |
| PropertyPath#bidirectionalSearchSupportsInverseAlternationAndFixedGraphs | C6 | ORIGIN-MACHINERY | `NODE_CLASS:Graph` (constant GRAPH around a closure that is a lowered physical form) |
| ZeroLengthNodeIds x7 | C7 | ORIGIN-MACHINERY | `NODE_CLASS:ZeroLengthPath` (67 refusals), `NODE_CLASS:Distinct` (7), `NODE_CLASS:Graph` (6); the zero-length node-domain operator is not run, the ordinary evaluator hosts the leaf |
| InteriorIsland x6 (independentNativeSubqueryKeepsPatternBagReorderable, ...HoistsWithItsCompleteHandBag, ...HoistPreservesDuplicateUndefAndNesting [1],[2], finalSailSelectOpensTheOptimizedInteriorInput, repeatedIndependentBoundariesRetainTheirFullHandBag) | C8 | ORIGIN-MACHINERY | `PLAN_NODE_CLASS:Carrier` (also `PLAN_EXTENSION`, `PLAN_NOT_ROWS` in the nested/second variant): the hoist `Carrier` plan (LmdbNativeInteriorPlans.java:535) is not in the sealed physical rules (NativeSealedProjection.java:1339, 1563) |
| InteriorIsland#minusLexicalScopePreservesPublicDomainsAndApiInputs [1],[2] | C9 | UNKNOWN (core module, inferred) | assertion `empty.isCardinalitySet()` false; FilterOptimizer sets cardinality 0 on the empty BSA, `PackedPlanMaterializer.bindingSetAssignment` (core/queryalgebra/evaluation, not rebuilt here) rebuilds the BSA without it |
| AliasJoinEncounterOrder#volatileBindAboveAliasJoin..., #volatileBindForcedBatch... | C10 | ORIGIN-MACHINERY | `PLAN_NODE_CLASS:NativeAliasJoinPlan` |
| AliasJoinEncounterOrder#correlatedMemoRetainsOrderedAndOccupiedEntryBoundaries, #correlatedAliasOriginalNativeAggregateControl (x2 soft failures) | C11 | UNKNOWN | no refusal metric (aggregate root); forced irAggregate with adjacency selects `irAggregate.adjacency[0]` once but the correlated fragment is opened 10 times via `Pattern(s=?focus#4...)` instead of one `irAggregate.adjacency[1]` capture |
| PackedSort x3 | C12 | ORIGIN-MACHINERY | projection boundary composes ORDER BY over the semantic projection: `RootPipeline(stages=[Order(keys=3)], plan=NativeOrder(keys=3))` over `SealedProjection(NativeRows(...orderSlots=[]...))`, NativeRootPipeline.java:~158-172 (`compose(projected, wrappers, keys)`); the packed top-K / spill sort counters stay 0 |
| WideQuery x4 | C13 | ORIGIN-MACHINERY | `TOO_MANY_SLOTS` for the OPTIONAL-heavy queries (the planner's wide-query census never runs because the boundary owns the root); internalHeavy: boundary taken (`DBGBOUNDARY sealed=false`), no refusal metric |
| InnerJoinSweep x2 | C14 | ORIGIN-MACHINERY | `SCOPE_CHANGE:Difference` (MINUS group in a join), boundary not sealed; the sweep is a planner alternative of the unsealed native root |
| TermDomain#ordinaryFilters...ConvertedProjections (variant 1) | C15 | UNKNOWN | variant 1 (`FILTER(REGEX(CONCAT(..)))` inside GRAPH) runs sealed (4 sealed boundaries in the class); `NativeExpressionDomain.EVALUATIONS` does not move |
| OrderedDistinct#orderedUnionCanBeClosedAfterFirstRow | C16 | OUTDATED-TEST (inferred) | the optimizer collapses `{A} UNION {A}` under DISTINCT into one `Pattern` (explain shows `NativeRows(arg=Pattern..., distinct=true)`), so "OrderedUnion" cannot appear; use two different arms |
| ZeroLengthBindingMembership#compoundBothBoundCasesRetainTheExistingGenericBehavior | C17 | REGRESSION (wrong rows), NOT fixed, NOT in this module | `VALUES ?s {missing} ?s (absent?)+ missing` returns [s=missing] in generic AND native mode; the generic evaluator, not the native engine, answers |
| LegacyScalarExpression x2, NativeScalarCosts x2, VariablePredicateKernel#wildcardCodegenSwitchOff... | C18 | UNKNOWN | LegacyScalar: root `Extension(BSA)` compiles to `NativeRowsStep` (supported) but no `NativeScalarSubqueryValueEvaluator` is created; NativeScalarCosts: aggregate root (`NativeBindingSetProjectionStep`), no dispatch selection record is ever observed for the forced irAggregate; no refusal metric, not the boundary |
| ValuesFilterFoldShapes#nativePlanAndResultsMatchExpectation[5] | - | PRE-EXISTING red, not mine | red with and without fix.patch |

## C1 external binding vs inline VALUES (fixed)

Root cause: `ValuesCursor.next` / `ValuesBatchCursor.fill` (LmdbNativeRowPlans.java, LmdbNativeBatch.java) bind a VALUES
column with `bindOrCheckTerm` against the row slot only. A request binding that an optimization input keeps as a
retained parameter of the row's origin (`BindingSetOrigin.of(row.base).parameterValue(name)`) is not in the slot, so the
column never saw `v = wrong` and `v = match` was bound. The generic fix (BindingSetAssignmentQueryEvaluationStep) already
drops the conflicting row.
Fix (43 lines, no origin-fact semantics touched): `RowState.conflictsWithSuppliedParameter(slot, id)`
(LmdbNativeRowState.java) compares the supplied parameter with the VALUES term (`RdfTermKey.of(supplied).matches(
source.lazyValue(id, mask))`), once per RowState resolved lazily; both cursors reject a conflicting row. An equal value is
kept; an UNDEF cell has no slot so the supplied value stays with the row's origin and the projection exports it.
Experiment: the class had exactly 1 red (`externalBindingConflictingWithInlineValuesYieldsNoRows:505`) before; 29/29 after.

## C2 PathPlanner (outdated test)

DBG print (removed) showed `compileStatementPattern` returns a pattern with `p.hasSlot()=true`. The test builds
`Var.of("p", iri, true)`: that is anonymous but not constant. On the branch `compileTerm`
(LmdbNativeAggregatePlannerBase.java:1391-1412) keeps the producer role of a non-constant valued var
("Anonymous spelling does not erase a variable's producer role") and returns `Term.fixedValueSlot`, so
`compilePathAlternatives` (`pattern.p.hasSlot()`) declines. Parsed queries make constant predicates with
`constant=true`. tests.patch uses `Var.of("p", iri, true, true)`.

## C3 plan text wrapper (outdated test)

The sealed projection wraps the native plan: `nativePhysicalPlan=SealedProjection(NativeRows(arg=Filter(...` and the
executed strategy is still `batch`. tests.patch accepts the optional wrapper.

## C4, C6-C8, C10, C12-C14 origin machinery

Refusal reasons are in the table (quoted from the explanation / DBG prints). What a native plan would have to prove:
- C4: a FILTER may read a name that no operand of its body can bind (a free `?missing`) only when no request binding
  can supply it; the run-time `Choice` already guards request bindings, so a rule "free name is unbound" is admissible
  but is an origin-fact rule (NativeSealedProjection.java:1019-1034).
- C6: nested closures need a physical `GeneralPathPlan` whose step is itself a closure body proved as a closed body.
- C8: the hoist `Carrier` (lexical/optimized alternatives chosen at run time) needs a closed-leaf rule in the physical proof.
- C12: ORDER BY above the semantic projection runs as `NativeOrderStep` over binding sets; the packed sort buffer would
  have to be fed by the sealed rows (the design note keeps Order/Slice outside the sealed body).

## Not finished (UNKNOWN)

C5, C9, C11, C15, C17, C18: narrowed only as stated in the table. C17 is a wrong-rows difference visible even with the
native engine off, so the cause is in the shared evaluator (core module), which this runner does not rebuild.

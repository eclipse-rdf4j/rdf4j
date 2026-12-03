# STATUS agent c (LMDB evaluation: aggregate / feedback lifecycle, 17 cases)

Baseline c-i1 (HEAD fb49754922): 18 red in the six classes (the 17 listed + LmdbNativeIrAggregateParallelTest had 2, see below).
Rows are right in every case: every failure is after the row oracle passed, or is a route/counter/lifecycle assertion.
(Temporary DBG prints exist in main/test files while investigating; all must be gone before the end.)

## NativeQueryRootFeedbackLifecycleTest (9)
- naturallyHostedIntersection... [1][2]: DEFECT (missing telemetry). GenericRootPlan.evaluate never recorded the hosted root's
  actual route (only logDirect = log line), so QueryRoot nativeExecutionPath was null. Fix: GenericRootPlan.evaluate records
  PATH_GENERIC_FALLBACK like every other generic fallback (FilteringIteration.genericFallback:~801). Green c-i2 (c-i1 red).
- limitEofCannotUpgrade... [1][2]: OUTDATED TEST (premise). RowBatchCursor.fill (NativeBatch.java:168) fills a batch of up to
  16384 rows (NativeBatch.DEFAULT_ROWS), so LIMIT 1 over 128 inputs drains all 128 inside the first fill; the filter census IS complete
  (passed=32 rejected=96, eof, no incompleteness; DBG trace c-d1) and the root EOF is real. Test now holds the batch at 8 rows
  (rdf4j.lmdb.nativeBatch.rows) so the LIMIT really stops the input early, assertions unchanged. Green c-i2.
- naturalQueryRoot...[2][4] and uninstrumentedPublicRoot...: counter part is OUTDATED (LENGTH_SUMMARY_RESULTS moves only in the
  table summary producer; GROUP_PHYSICAL has priced the full-value alternative against it since 855a77e816, and on 32 rows
  the kernel wins; the forced-id route is not isolable: "nestedLoop" is a family and matches nestedLoop(fullValue) too).
  Witness rewritten to nativeAggregateWitness() = LENGTH_SUMMARY_RESULTS + AGG_COMPILED_BINDS + AGG_INTERPRETED_BINDS (moves only
  when a native typed aggregate producer ran). BUT these 3 cases are still red afterwards, now on a REAL DEFECT (not IR specific):
  assertLearned: learnedFilterCount == 0. Trace c-d6: filter Invocation completes clean (eof, passed=32, rejected=96, not
  incomplete) but Outcome.publish gets rootComplete=false (NativeExecutionContext.filterRootExhausted=false, partial=false,
  failed=false). Publication is triggered inside NativeGroupResultCursor.next -> finishSelection (NativeGroupResultCursor.java:565)
  -> selectionLease close -> context finishClose -> publishFilterOutcomesIfReady (NativeExecutionContext.java:2110), i.e. at the
  GROUP's own EOF, because the typed physical chain (NativeProjection/BindingSetExtension/SubSelectScope/RdfIteration,
  NativeResultSteps.java:~238) has no owner that holds the context until the chain's EOF and sets filterRootExhausted
  (the only caller is NativeContextClosingIteration.hasNext:96). COUNT roots go through NativeContextClosingIteration and pass.
  Not fixed: calling filterRootExhausted() at group EOF would publish before downstream failures (breaks the veto contract that
  LmdbNativeQualifiedFilterFeedbackTest pins); the correct fix is a root-owning wrapper for typed physical roots = lifecycle design.
- innerGroupEofDoesNotPublishBeforeTheOuterUnionTailFinishes [1][2]: UNDECIDED (test premise no longer holds). Root plan is
  hybridRoot NativeRows(Union(left=GenericEvalPlan(Projection), right=Values)): the Group arm is a generic island (compileTuple
  returns null for Projection(Group); LmdbNativeAggregatePlannerBase.island()), the island evaluates Group with GroupIterator
  over a native FILTER fragment; the fragment is its own root and publishes at its EOF, which precedes the first union row.
  No native Group nested in a native Union exists to own the receipt. Needs decision: build native Group arms in Union, or
  rewrite the test to the island contract.

## LmdbNativeQualifiedFilterFeedbackTest#failedNestedCompatibility... : TEST DEFECT, fixed
  (1) the trap literal's input was turned into a REQUEST binding by the entry adapter and ScopeJoinCursor.compatible
  (NativeSubSelectScopeBoundaryStep:~311) skips request-vs-local names by design; input is now BindingSetOrigin.produced(row, [count]).
  (2) the stack assertion inspected a pre-constructed exception whose trace was filled at construction; the trap now calls
  primary.fillInStackTrace() where it throws. Green c-i3 and later.

## NativeSubquerySummaryNullCompatibilityTest: OUTDATED TEST, fixed
  GROUP_PHYSICAL prices the lexical-summary producer against the full-value alternative since 855a77e816; on three rows the
  alternative wins so no summary cell is retained. Test leaves the summary producer the only candidate
  (NativeGroupStep.fullValueCompiler = null, package-private field), everything else unchanged. Green c-i4.

## LmdbNativeParallelAggregationTest#singlePatternPlainCountDefaultsToExactIndexedCardinality: OUTDATED TEST, fixed
  Trace (c-d4): nativeDecisionOutcome winner=nestedLoop "Lowest expected price (70650 ns) among 2 eligible candidates",
  indexedCount priced 146650 ns (INDEX_SEEK:7). Dominance (NativeGroupStep.java:~1525) now applies only when groupChoice == null or
  its payload is an LmdbGroupDecisionProgram; this scalar COUNT carries the planner's selectScalar decision, so the selector
  prices it and on the fixture's 200-row p1 the row aggregate (~350 ns/row) is cheaper than the fixed seek price (break-even ~415 rows).
  Test now adds 20000 pBig rows and asks about that pattern; all assertions unchanged. Green c-f1.

## LmdbNativeIrAggregateParallelTest#lexicalExistsAggregatesKeepIndependentWorkerFrames: UNDECIDED (design)
  Failing predicate (c-d9): NOT EXISTS { ?m q2 ?probe FILTER(?probe != ?v) MINUS { {SELECT ?m ?probe ...} FILTER(?probe = ?v) } }.
  irAggregateParallel declined 'filter-not-forkable' (LmdbNativeParallelKernelAggregate.java:287): NegatedNativeBooleanFilter ->
  ExistsFilter.parallelWorkerForkable (NativeBooleanFilter.java:1154) -> NativeWorkerPlanBinder.canBind(subPlan) is false because the
  MINUS body is a GenericEvalPlan island (materialized Difference selected, GenericEvalPlan.java ctor, added by 437fd596ea) and
  NativeWorkerPlanBinder (canBindUncached tail returns false) has no branch for islands. Deterministic, not machine dependent.
  Rows right; only the forced parallel rung is lost. Binding a generic island in a worker is a concurrency design change; not done.
## LmdbNativeIrAggregateParallelTest#unprojectedWitnessInputsReachEachActualWorkerInBothVersions: UNDECIDED (owner decision, not mine)
  Fails on its first assertion with the native engine OFF (generic evaluator): FILTER EXISTS { SELECT ?probe ... FILTER(?probe = ?v) }
  with ?v not projected returns 0 where the test expects 600. Same open question as STATUS-d.md ("EXISTS sub-select scope: visible
  vs fresh"): memory ExistsSubSelectScopeTest pins "fresh" (0). Needs the owner decision; the native rungs are never reached.
## LmdbNativeIrAggregateCompletenessTest[29..32] count-distinct-star-undef: UNDECIDED
  Rows right (parity assertions pass). Forced irAggregate / irAggregateInterpreted never bind (AGG_*_BINDS unchanged) for
  SELECT (COUNT(DISTINCT *)) WHERE { VALUES (?x ?y) {(1 UNDEF)...} }: plan is NativeGroup(arg=Values(rows=5)); the Telemetry
  explain carries no actual native metrics for the Group, so the aggregate never ran through the kernel dispatch (one-variable
  VALUES cases of the same class bind). lowerValues falls to lowerNativeOperator for multi-column VALUES with UNDEF
  (LmdbNativeKernelLowering.java:4234). Test exists since be1f4ad254; no evidence it was ever green. Not built.

## Verification
c-f1 (6 classes + LmdbNativeKernelAggregateTest, AggregateDemand, KernelGroupedDistinct, FilterAttemptCompletion, GroupedPredicatePlanning,
TypeMatrix, GenericRootHost, ApiParameterParity, DuplicateProjectionParameter, EmptyValuesMembership, EvaluationStatisticsMemoization,
DistinctStableOrderAdjacency): 874 tests, 26 red, every red is in lw.sorted (comm -23 empty). Fixed vs baseline: 7 cases.
Files: GenericRootPlan.java (main); tests: NativeQueryRootFeedbackLifecycleTest, LmdbNativeQualifiedFilterFeedbackTest,
NativeSubquerySummaryNullCompatibilityTest, LmdbNativeParallelAggregationTest. No DBG prints left.

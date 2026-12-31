# STATUS wp-E (38 cases)

Evidence conventions: "confirmed" = a run in this worktree showed it (patched case green, or temporary print). "inferred" = read from code only.
The machine was at load ~100, so each Maven run took 15-30 min; group 2 got fewer experiments than group 1.

| class#case | cause | verdict | evidence |
|---|---|---|---|
| LmdbNativeRowPlanPollPointTest#pollingIsInertWithoutAnActiveDeadlineScope | C1 | REGRESSION, fixed (fix.patch) | green after fix (class 4/4) |
| LmdbNativeComparisonCompilerTest#semanticBooleanRetainsItsExactSlotReadMask; LmdbNativeCompoundExistsTest x2; LmdbNativeCompoundExistsPlacementTest#compilerPinsAnOutOfScope... | C2 | OUTDATED-TEST (tests.patch) | green after stubbing the mock's policy |
| LmdbNativeCompoundExistsPlacementTest#compiledCompositeWitnessUsesTheLegalPrefixOfAUnionJoin | C3 | OUTDATED-TEST (tests.patch) | green after fixture change |
| ScopedUnionFilterStoreTest x4 (+ correlatedSelectSubqueries... [1],[2], not in WP) | C4 | OUTDATED-TEST (tests.patch) | class 14/14 expected green; the 4 WP cases confirmed green, correlatedSelect edit made after the run |
| LmdbNativeEntryBindingSeedTest#storeAbsentBindingOnProjectionOnlyVariable...; LmdbNativeScopeAndValuesRegressionTest#copiedExternalBindingAbsentFromStoreMatchesGeneric | C5 | OUTDATED-TEST (tests.patch) | green after edit |
| LmdbNativeValueOverlayTest#coveredRecords...; LmdbNativeZeroFractionDateTimeTest#computedDateValues... | C6 | OUTDATED-TEST (tests.patch) | green after edit |
| LmdbNativeParallelNodeDomainIntersectionTest x2 | C7 | OUTDATED-TEST (tests.patch) | green after edit |
| LmdbNativeScopeAndValuesRegressionTest#externalBindingConflictingWithInlineValuesYieldsNoRows | C8 | REGRESSION (wrong rows), NOT fixed | see C8 |
| LmdbNativeMedicalQ0SemanticTest#q0Counts... | C9 | plan shape (inferred), owner decision | see C9 |
| LmdbNativeExpressionSemanticsDivergenceTest#numericComparisons..., LmdbNativeInnerJoinSweepTest x2 | C10 | forced 'batch' declined, not investigated | see C10 |
| LmdbNativePackedFtreeWitnessTest x4 | C11 | UNKNOWN (narrowed) | see C11 |
| LmdbNativeLegacyScalarExpressionTest x2, NativeScalarCostsTest x2, LmdbNativeTermDomainTest, NativeTermDomainExecutionTest, LmdbNativeVariablePredicateKernelTest, LmdbNativeWildcardPredicateBatchTest | C12 | probably ORIGIN-MACHINERY (computed BIND / extension routed away from native), UNKNOWN | see C12 |
| LmdbNativeRowStepIterationTest x2 | C13 | UNKNOWN (narrowed) | see C13 |
| LmdbNativeGoldenDecisionsTest | C14 | OUTDATED-TEST for the selector rows, ORIGIN-MACHINERY for the boundary rows | see C14 |
| LmdbNativeGeneratedQueryCoverageTest x2 | C15 | not run (time) | |

## C1 FilterCursor NPE (REGRESSION, fixed)
Root cause: `LmdbNativeRowPlans.java:360` (`FilterCursor.next`) dereferenced `row` after draining, but the constructor (line 329) and the loop (340-346) explicitly allow `row == null`. `filter.inputExhausted()` is new on the branch (absent on main). Fix: `if (row == null || !row.cancellation.isCancellationRequested())`. Before: LmdbNativeRowPlanPollPointTest 3/4. After: 4/4 (confirmed, together with C2/C3 classes: 77 tests, 0 failures).

## C2 Mock strategy has no policy (OUTDATED-TEST)
`LmdbNativeFilters.java:267` (`NativeValueOutcomeBooleanFilter.prepareShared`) now calls `QueryEvaluationUtility.querySafetySnapshot(expression, strategy.getQueryExecutionPolicy())`; main used the thread-local policy. A Mockito mock of `LmdbNativeEvaluationStrategy` returns null and `querySafetySnapshot` rejects null. Real strategies never return null (interface default is `QueryExecutionPolicy.DEFAULT`). Fix is in the tests: `when(strategy.getQueryExecutionPolicy()).thenReturn(QueryExecutionPolicy.DEFAULT)`.

## C3 Valued but non-constant predicate Var in a fixture (OUTDATED-TEST)
Confirmed by a temporary print: `FilterBindingScope.conditionBindingReads` returned `[outer, constant-witness, constant-detail, local, value]`. The test's `pattern()` builds `new Var("constant-x", IRI)` (named, valued, not constant). The branch (`TupleExprs.bindingObservationDomain`, comment "Optimizer values do not remove named caller compatibility") counts such a var as a read, so `allowsAllConditionBindings` is false, the planner takes the projected-filter route and does not push the filter down. Parsed queries make constants with `constant=true`. Fix: `new Var(name, value, true, true)` in the fixture; test green.

## C4 EXISTS sub-select scope (OUTDATED-TEST)
All 8 failures in `witnessSubqueryInputsMatch...` and both in `projectedAndVersion12...` are the independent MemoryStore assertion, i.e. the shared evaluator, not LMDB. Memory now returns [] for `FILTER EXISTS { SELECT ?z WHERE { ?z q ?v FILTER(?x = 1) } }` and all four rows for NOT EXISTS: a variable the sub-select does not project is fresh inside it. Pinned by the branch-only `core/sail/memory/.../ExistsSubSelectScopeTest` ("a sub-select inside that body only exposes its projected variables"). LMDB generic and native agree with Memory (no LMDB assertion failed). tests.patch updates the expected bags (EXISTS: empty, NOT EXISTS: 1,1,2,empty, BIND(EXISTS): ok=false) and the 1.2 VALUES case in `correlatedSelectSubqueriesPreserveEntryBindingsInLmdb`.

## C5 Request binding exported by the root projection (OUTDATED-TEST)
Confirmed with a scratch test on Memory, LMDB generic and LMDB native: `SELECT ?s ?x WHERE {?s p ?o}` with `setBinding("x", absent)` returns `x=` in all three (also `?external ?copy` case). The branch's `ProjectionIterator` exports a request-bound variable that nothing in the child produces (`parameterSources`, `BindingSetOrigin.parameterValue`); main's LMDB path dropped it while Memory kept it (`MemoryInitialBindingBindingParityTest` "BIND API read with unprojected target" is identical on main and pins the Memory behaviour). Tests now expect the binding.

## C6 Standalone ValueStore is modern now (OUTDATED-TEST)
`ValueStore(File, LmdbStoreConfig)` -> `standaloneProperties` (ValueStore.java ~1400) writes the modern capabilities for a fresh directory (canonical lower-case language tags, zero-fraction date-time ids). Main left them off. ValueOverlay: decoded language is `nb` for `nB` (StoreProperties.LANGUAGE_TAG_KEY_CANONICAL doc). ZeroFraction: a store with the capability off is only reachable through the package-private properties constructor; tests.patch adds `ValueStoreTestSeams` (test tree, package `...sail.lmdb`) and uses it.

## C7 Result list replays through the ledger (OUTDATED-TEST)
`NativeResultReplay.cursor()` (:269) reserves reader bytes from the query ledger; the test closed `source.executionContext()` in `finally` before calling `results.get(0)`, and the branch returns a lazy `NativeReplayBindingList`. Fix: copy the list before the context closes. Both cases green.

## C8 VALUES + conflicting request binding (REGRESSION, wrong rows, NOT fixed)
Query: `SELECT ?s ?v WHERE { ?s <p> ?v . VALUES ?v { <match> } }`, request binding `v=<wrong>`. Data: focus p match, other p match, focus p wrong. Expected (main LMDB generic, and Memory on branch): no rows. Actual on branch: LMDB generic AND native both return one row `s=focus, v=match`. Both engines are fed the same optimized plan (confirmed with explain): the packed/Cascades planner (`LmdbCascadesOptimizer`, absent on main) turned `Join(pattern, VALUES)` into `Join(VALUES, pattern)` and the pattern's object `Var` carries `value=wrong` (`bindingState=bound`). The pattern matches `focus p wrong`, the VALUES row supplies `v=match`, and the join never checks the two against each other. Memory with the textual order gives [] but with `VALUES` first (`SELECT ... { VALUES ?v {<match>} ?s p ?v }`) gives the same one row, so Memory is order-dependent too; the test pins the textual-order answer. Not fixed: a fix belongs in the join-order legality (do not reorder across a VALUES that declares a name which the other operand holds as a request-bound Var) or in the pattern evaluation under a conflicting input; both are larger than 60 lines and touch origin facts.

## C9 MedicalQ0 forced orderedDistinctGroups (inferred)
Confirmed: automatic and the two forced IR routes give 3. `orderedDistinctGroups` is only offered when `orderedDistinct.specialized()` (`LmdbNativeGroupStep.java:1700`, `eliminatedHashChannels > 0`). The executed plan on the branch is `MultiJoin(order=[?enc recordedOn ?date, ?patient hasEncounter ?enc, ?patient a Patient ...])`: the null-rejecting OPTIONAL became an inner join and the planner starts at the encounter-date pattern, so DISTINCT ?patient is not in index order. On main the plan starts at `?patient a Patient` (inferred, main not run). The test pins a route the planner no longer produces for this shape; correctness is covered by the other routes. Needs an owner decision (drop the route from the list for Q0, or assert only when offered).

## C10 forced 'batch' declined (not investigated)
`LmdbNativeInnerJoinSweepTest` x2 ('correlated-entry', raised in LmdbNativeMergeJoin:141, LmdbNativeHashJoin:189/284, LmdbNativeRowStep:2250) and `LmdbNativeExpressionSemanticsDivergenceTest#numericComparisons...` ('cursor-unavailable', LmdbNativeRowStep:2282/2429). Same family as the forced-route cases in other packages; I did not get to an experiment.

## C11 packedFtreeAggregate opener returns null (UNKNOWN, narrowed)
Temporary prints (removed): the opener returns null at `LmdbNativePackedFtree.tryEvaluateAggregate` line 752 because `Planner.plan` returns null (first guard: a child is not a `PatternPlan`, or `admissiblePattern` fails). In one run the failing guard was `!pattern.p.isConstant()` (code 9002) for 2 of 2 tests. The tests whose query has `FILTER(?value IN (50, 60, 70))` fail; `groupedWitnessMatchesPackedOff` (no IN) passes. The IN is pushed into the pattern as a `MultiValuePatternPlan` (`compileFilterIntoStatementPattern`), which is not a `PatternPlan`. I could not show that main differs here. The six tests in the class with that prefix are red, so 2 more than the 4 listed.

## C12 computed BIND / extension not run natively (probably ORIGIN-MACHINERY, UNKNOWN)
Common signature: counters of native scalar work do not move. NativeScalarCosts: no `irAggregate` selection is recorded for `SUM(?first)` over `BIND` inside the group (explain shows `NativeGroup(Extension(Extension(LeftJoin)))` planned); LegacyScalar: no `NativeScalarSubqueryValueEvaluator` is created (`NativeBindingSetValueCompiler.compile` is the only caller, `NativeBindingSetExtensionStep.java:464`); TermDomain variant 0 (`(STRLEN(..) AS ?value)`): `NativeExpressionDomain.EVALUATIONS` does not rise; WildcardBatch: payload rows decoded 1041 vs 695 for `BIND(STR(?p))` over a DISTINCT sub-select. The branch's own design note `.agent/designs/GH-0000-computed-bind-under-sealed-projection-2026-11-18.md` says a computed BIND is refused by `NativeSealedProjection.plainBody` and evaluated by the ordinary Extension evaluator. These four tests are red even when run alone (confirmed for VariablePredicateKernel, TermDomain, WildcardBatch). Not confirmed which gate.

## C13 RowStepIteration cancellation (UNKNOWN, narrowed)
Both cases expect a `KernelQueryCancelledException` and a failed scalar attempt when a filter's `close()` requests cancellation. The branch moved filter ownership to `NativeFilterLease` (`LmdbNativeDispatchLoop.finishFilters`, `NativeUnorderedInput.filterAttempt`) and in `evaluateAllInitialized` (`LmdbNativeRowStep.java` ~1127) calls `row.acceptScalarFilterAttempt()` before `ordered.finish(null)`. The attempt is published with 3 calls (expected -1) and no exception is observed. Not confirmed which step swallows it.

## C14 Golden decisions
Fixture diff (82 fixture-only lines, 122 actual-only lines, all stores): (a) chainThree, optionalNick, existsKnows now have an extra leading `nativeProjectionBoundary` execution path with a nested row/join decision (batch, irKernel, bareExists): ORIGIN-MACHINERY (projection boundary wraps the query). (b) selector changes: filterAge chunkPipeline -> factorizedRows(prefix=chain); cycle3CountCityInterest (adjacency) wcoj -> packedFtreeAggregate(serial); cycle5ValuesCountMailboxHomepage (spoc) wcoj -> packedFtreeAggregate(serial); cycle3GroupedInterest (spoc) nestedLoop -> janinoAggregate; cycle4 (spoc) irKernel -> wcoj; cycle3DistinctCityOrdered (spoc) irKernel -> factorizedRows(prefix=chain); chainThree (spoc) packedFtree(serial) -> irKernel. These are measured, cost-based choices of the new planner; the fixture should be regenerated by the owner after reviewing (a), not blindly. I did not regenerate it.

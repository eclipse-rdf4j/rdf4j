# Requalification report (after the three merges)

Generated 2026-11-10. Workspace `phase1-requal-20261110`. Evidence under `/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/evidence/requal-0N-*/`.
Per-test comparison files (markdown + json with full test lists): `/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/requal-compare/`.
Comparison key = classname + testcase name (including the parameter display name) parsed from `TEST-*.xml`. "Same message" = same failure kind and identical message attribute.
No source file was edited; `source_stable` was true for all six runs (unexpected_paths empty). Each run left 2 generated `testsuites/benchmark/dependency-reduced-pom-*.xml` files (recorded in summary.json `generated_poms`, accounted for in install.log); they were left in place.

## Totals

| run | module | tests now | failures | errors | before tests / fail / err | source_stable | exit |
|---|---|---|---|---|---|---|---|
| requal-01-core-module | core/queryalgebra/evaluation | 7683 | 124 | 53 | 7671 / 155 / 55 | true | 1 |
| requal-02-lmdb-192 | core/sail/lmdb | 205 | 0 | 0 | 205 / 0 / 0 | true | 0 |
| requal-03-lmdb-phase1-affected | core/sail/lmdb | 52 | 1 | 0 | 52 / 1 / 0 | true | 1 |
| requal-04-lmdb-fallback | core/sail/lmdb | 214 | 0 | 0 | 214 / 11 / 182 | true | 0 |
| requal-05-lmdb-feedback | core/sail/lmdb | 310 | 8 | 0 | 229 / 10 / 10 (before covered only 11 of the 18 selected classes) | true | 1 |
| requal-06-lmdb-planner-consumers | core/sail/lmdb | 75 | 6 | 0 | no before (4 of the 10 classes exist in qualify-03) | true | 1 |

No test exceeded its own timeout in any run (a regex over every red message/stack found one hit, which was only the method name `withCascadesOptimizationTimeout` inside a stack frame), so no isolated reruns were made.


## requal-01-core-module

- now: tests=7683 failures=124 errors=53 skipped=0 (from XML; 435 classes)
- summary.json: return_code=1 tests=7683 failures=124 errors=53 skipped=0 source_stable=True
- before: tests=7671 failures=155 errors=55 skipped=0 (435 classes)

| category | count |
|---|---|
| red now | 177 |
| red now, red before, same kind+message | 174 |
| red now, red before, different message | 3 |
|   of which differ only in numbers/hex ids | 1 |
|   of which failure kind changed (failure<->error) | 0 |
| red now, passing before | 0 |
| red now, not present before | 0 |
| red now, skipped before | 0 |
| red before, passing now | 33 |
| red before, skipped now | 0 |
| present before, missing now (any status) | 0 |
|   of which were red before | 0 |
| not present before, passing now | 12 |
| red before (total) | 210 |

HEAD split of red-now (counterfactual reports cover 35 classes, 1231 tests, 192 red there):

| red now ... | count |
|---|---|
| also red at committed HEAD | 177 |
| not red at HEAD: test passed at HEAD | 0 |
| not red at HEAD: test absent at HEAD (class covered) | 0 |
| class not covered by the HEAD run (HEAD status unknown) | 0 |

Red now and red at HEAD, per class: TupleFunctionResultVariableSemanticsTest=73, TupleFunctionApiInputNullContractTest=23, ExistsFilteredProbePreparationTest=20, TupleFunctionMappedApiInputContractTest=12, JoinRepresentativeRouteDiagnosticTest=7, FilterOptimizerTest=5, QueryJoinOptimizerAdversarialTest=5, ServiceQueryEvaluationStepBindingScopeTest=5, TupleFunctionNullableAssuranceTest=5, PackedTupleFunctionNullableAssuranceTest=4, BindingSetOriginRequestEntryTest=2, FilterInValuesOptimizerTest=2, GraphScopeOptimizerTest=2, PackedTupleFunctionApiInputAssuranceTest=2, ScopedUnionFilterOptimizerTest=2, BindingSetAssignmentInlinerTest=1, MaterializedReplayJoinIteratorCancellationTest=1, QueryJoinOptimizerEmptyStatisticsTest=1, QueryJoinOptimizerExistenceScopeTest=1, QueryJoinOptimizerMergeJoinBoundVarsTest=1, QueryJoinOptimizerTest=1, ServiceQueryEvaluationStepWireBindingsTest=1, ValuedProducerFixedOutputFactsTest=1

Red now, not red at HEAD (passed there), per class: 

Red now, test absent at HEAD (class covered), per class: 

Red now, class not covered by HEAD run, per class: 

Red now, not red at HEAD, and also red before (same key): 0

### RED NOW, PASSING BEFORE (0)

none

### RED NOW, NOT PRESENT BEFORE (0)

none

### RED NOW, SKIPPED BEFORE (0)

none

### RED NOW AND BEFORE, DIFFERENT MESSAGE (3)

- **1 x failure** | frame `org.eclipse.rdf4j.query.algebra.evaluation.impl.QueryJoinOptimizerAdversarialTest.positiveLengthPathExportsItsIntermediateBindingWhenTheEvaluatorDoes(QueryJoinOptimizerAdversarialTest.java:157)`
  - message: `[positive-length paths guarantee inner bindings] expected: ["intermediate", "path", "end", "start"] but was: ["start", "end"]`
  - before-message (1): `[positive-length paths guarantee inner bindings] expected: ["path", "end", "start", "intermediate"] but was: ["start", "end"]`
  - QueryJoinOptimizerAdversarialTest (1): positiveLengthPathExportsItsIntermediateBindingWhenTheEvaluatorDoes
- **1 x failure** | frame `org.eclipse.rdf4j.query.algebra.evaluation.optimizer.FilterInValuesOptimizerTest.defaultPipelineKeepsCorrelatedNotExistsRepeatableAndAdmitsAdaptivePlacement(FilterInValuesOptimizerTest.java:890)`
  - message: ` Expected size: 1 but was: 2 in: [org.eclipse.rdf4j.query.algebra.evaluation.optimizer.FilterPlacementAnalyzer$Envelope@7923b859, org.eclipse.rdf4j.query.algebra.evaluation.optimizer.FilterPlacementAnalyzer$Envelope@6c24aa1f]`
  - before-message (1): ` Expected size: 1 but was: 2 in: [org.eclipse.rdf4j.query.algebra.evaluation.optimizer.FilterPlacementAnalyzer$Envelope@7878921d, org.eclipse.rdf4j.query.algebra.evaluation.optimizer.FilterPlacementAnalyzer$Envelope@7cb8502d]`
  - FilterInValuesOptimizerTest (1): defaultPipelineKeepsCorrelatedNotExistsRepeatableAndAdmitsAdaptivePlacement
- **1 x failure** | frame `org.eclipse.rdf4j.query.algebra.evaluation.optimizer.cascades.packed.PackedTupleFunctionApiInputAssuranceTest.unvaluedAndAuthoredValuedPositionsKeepDistinctAssuranceAfterRoundTrip(PackedTupleFunctionApiInputAssuranceTest.java:62)`
  - message: `expected: <[authored, fixed]> but was: <[nullable, fixed, flagged, authored]>`
  - before-message (1): `expected: <[authored, fixed]> but was: <[fixed, flagged, authored, nullable]>`
  - PackedTupleFunctionApiInputAssuranceTest (1): unvaluedAndAuthoredValuedPositionsKeepDistinctAssuranceAfterRoundTrip

### Red now and before, same message: per-class counts (174)

TupleFunctionResultVariableSemanticsTest=73, TupleFunctionApiInputNullContractTest=23, ExistsFilteredProbePreparationTest=20, TupleFunctionMappedApiInputContractTest=12, JoinRepresentativeRouteDiagnosticTest=7, FilterOptimizerTest=5, ServiceQueryEvaluationStepBindingScopeTest=5, TupleFunctionNullableAssuranceTest=5, PackedTupleFunctionNullableAssuranceTest=4, QueryJoinOptimizerAdversarialTest=4, BindingSetOriginRequestEntryTest=2, GraphScopeOptimizerTest=2, ScopedUnionFilterOptimizerTest=2, BindingSetAssignmentInlinerTest=1, FilterInValuesOptimizerTest=1, MaterializedReplayJoinIteratorCancellationTest=1, PackedTupleFunctionApiInputAssuranceTest=1, QueryJoinOptimizerEmptyStatisticsTest=1, QueryJoinOptimizerExistenceScopeTest=1, QueryJoinOptimizerMergeJoinBoundVarsTest=1, QueryJoinOptimizerTest=1, ServiceQueryEvaluationStepWireBindingsTest=1, ValuedProducerFixedOutputFactsTest=1

### Red before, passing now (33): per-class counts

PackedBushyOutputOverlapTest=8, PackedSearchTest=5, PackedWinnerTableTest=4, PackedJoinOrderedPrefixTest=3, PackedIndependentPhysicalOracleTest=2, PackedOperatorComponentRefinementTest=2, PackedOptionalAlternativesTest=2, PackedProviderMemoryBindingTest=2, PackedAccessEnablingSeedBudgetTest=1, PackedExecutableFallbackTierTest=1, PackedFrontierSubsetKernelContractTest=1, PackedInfeasibleContinuationTest=1, PackedPlanOrderIndependenceTest=1

### Timeout-looking red tests now (0)

none


Notes for run 1:
- The three "different message" tests have the same expected/actual contents; only element order of a set rendering (two tests) or an object identity hash (FilterInValuesOptimizerTest) differs.
- All 177 red-now tests were also red at committed HEAD (counterfactual-head-core-4). The counterfactual reports hold 35 classes (36 were listed in core-red-classes.txt; PackedIndependentPhysicalOracleTest has no report there; it is passing now).
- Tests not present before, passing now (12): PackedPlanningBudgetTest=7, PackedWinnerTableTest=4, PackedExecutableFallbackTierTest=1.


## requal-02-lmdb-192

- now: tests=205 failures=0 errors=0 skipped=0 (from XML; 21 classes)
- summary.json: return_code=0 tests=205 failures=0 errors=0 skipped=0 source_stable=True
- before: tests=205 failures=0 errors=0 skipped=0 (21 classes)

| category | count |
|---|---|
| red now | 0 |
| red now, red before, same kind+message | 0 |
| red now, red before, different message | 0 |
|   of which differ only in numbers/hex ids | 0 |
|   of which failure kind changed (failure<->error) | 0 |
| red now, passing before | 0 |
| red now, not present before | 0 |
| red now, skipped before | 0 |
| red before, passing now | 0 |
| red before, skipped now | 0 |
| present before, missing now (any status) | 0 |
|   of which were red before | 0 |
| not present before, passing now | 0 |
| red before (total) | 0 |

### RED NOW, PASSING BEFORE (0)

none

### RED NOW, NOT PRESENT BEFORE (0)

none

### RED NOW, SKIPPED BEFORE (0)

none

### RED NOW AND BEFORE, DIFFERENT MESSAGE (0)

none

### Red now and before, same message: per-class counts (0)

none

### Red before, passing now (0): per-class counts

none

### Timeout-looking red tests now (0)

none


## requal-03-lmdb-phase1-affected

- now: tests=52 failures=1 errors=0 skipped=0 (from XML; 7 classes)
- summary.json: return_code=1 tests=52 failures=1 errors=0 skipped=0 source_stable=True
- before: tests=52 failures=1 errors=0 skipped=0 (7 classes)

| category | count |
|---|---|
| red now | 1 |
| red now, red before, same kind+message | 0 |
| red now, red before, different message | 0 |
|   of which differ only in numbers/hex ids | 0 |
|   of which failure kind changed (failure<->error) | 0 |
| red now, passing before | 1 |
| red now, not present before | 0 |
| red now, skipped before | 0 |
| red before, passing now | 1 |
| red before, skipped now | 0 |
| present before, missing now (any status) | 0 |
|   of which were red before | 0 |
| not present before, passing now | 0 |
| red before (total) | 1 |

### RED NOW, PASSING BEFORE (1)

- **1 x failure** | frame `org.eclipse.rdf4j.query.algebra.evaluation.optimizer.cascades.packed.PackedPlanCacheOwnershipSnapshotTest.fallbackRecipeOwnerAndPlanningTemplateShareTheRealOwnedBudget(PackedPlanCacheOwnershipSnapshotTest.java:74)`
  - message: `fallback recipe owner and planning template are genuinely separate packed arenas ==> expected: <false> but was: <true>`
  - PackedPlanCacheOwnershipSnapshotTest (1): fallbackRecipeOwnerAndPlanningTemplateShareTheRealOwnedBudget

### RED NOW, NOT PRESENT BEFORE (0)

none

### RED NOW, SKIPPED BEFORE (0)

none

### RED NOW AND BEFORE, DIFFERENT MESSAGE (0)

none

### Red now and before, same message: per-class counts (0)

none

### Red before, passing now (1): per-class counts

LmdbPipelinePlanCacheTest=1

### Timeout-looking red tests now (0)

none


## requal-04-lmdb-fallback

- now: tests=214 failures=0 errors=0 skipped=0 (from XML; 3 classes)
- summary.json: return_code=0 tests=214 failures=0 errors=0 skipped=0 source_stable=True
- before: tests=214 failures=11 errors=182 skipped=0 (3 classes)

| category | count |
|---|---|
| red now | 0 |
| red now, red before, same kind+message | 0 |
| red now, red before, different message | 0 |
|   of which differ only in numbers/hex ids | 0 |
|   of which failure kind changed (failure<->error) | 0 |
| red now, passing before | 0 |
| red now, not present before | 0 |
| red now, skipped before | 0 |
| red before, passing now | 193 |
| red before, skipped now | 0 |
| present before, missing now (any status) | 0 |
|   of which were red before | 0 |
| not present before, passing now | 0 |
| red before (total) | 193 |

### RED NOW, PASSING BEFORE (0)

none

### RED NOW, NOT PRESENT BEFORE (0)

none

### RED NOW, SKIPPED BEFORE (0)

none

### RED NOW AND BEFORE, DIFFERENT MESSAGE (0)

none

### Red now and before, same message: per-class counts (0)

none

### Red before, passing now (193): per-class counts

LmdbFallbackQuantityTransportTest=145, LmdbPhysicalFallbackFrameAuthorityTest=37, LmdbNativeAndUnknownBindingContractTest=11

### Timeout-looking red tests now (0)

none


Notes for run 4: the 193 before-reds were: 145 + 37 errors `Cannot invoke ...LmdbFrontierReadSelection.matchesSource(...) because "this.readS..."` (LmdbFallbackQuantityTransportTest 145, LmdbPhysicalFallbackFrameAuthorityTest 37) and 11 assertion failures in LmdbNativeAndUnknownBindingContractTest (`array contents differ at index [1] / [0]`). All 193 pass now.


## requal-05-lmdb-feedback

- now: tests=310 failures=8 errors=0 skipped=0 (from XML; 17 classes)
- summary.json: return_code=1 tests=310 failures=8 errors=0 skipped=0 source_stable=True
- before: tests=229 failures=10 errors=10 skipped=0 (11 classes)

| category | count |
|---|---|
| red now | 8 |
| red now, red before, same kind+message | 0 |
| red now, red before, different message | 0 |
|   of which differ only in numbers/hex ids | 0 |
|   of which failure kind changed (failure<->error) | 0 |
| red now, passing before | 0 |
| red now, not present before | 8 |
| red now, skipped before | 0 |
| red before, passing now | 18 |
| red before, skipped now | 0 |
| present before, missing now (any status) | 2 |
|   of which were red before | 2 |
| not present before, passing now | 75 |
| red before (total) | 20 |

### RED NOW, PASSING BEFORE (0)

none

### RED NOW, NOT PRESENT BEFORE (8)

- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbFilterSamplingSafetyTest.cachedAndQueuedEvidenceRecheckCurrentFunctionRepeatability(LmdbFilterSamplingSafetyTest.java:210)`
  - message: `expected: <1.0> but was: <-1.0>`
  - LmdbFilterSamplingSafetyTest (1): cachedAndQueuedEvidenceRecheckCurrentFunctionRepeatability(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbFilterSamplingSafetyTest.cachedUnscopedFilterEvidenceDoesNotCrossIntoActiveGraph(LmdbFilterSamplingSafetyTest.java:180)`
  - message: `expected: <1.0> but was: <-1.0>`
  - LmdbFilterSamplingSafetyTest (1): cachedUnscopedFilterEvidenceDoesNotCrossIntoActiveGraph(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbFilterSamplingSafetyTest.registeredNonvolatileArgumentFunctionKeepsNativeSampling(LmdbFilterSamplingSafetyTest.java:116)`
  - message: `expected: <1.0> but was: <-1.0>`
  - LmdbFilterSamplingSafetyTest (1): registeredNonvolatileArgumentFunctionKeepsNativeSampling(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbPostCommitLearnedStateFailureTest.failingFilterSelectivityHookMustNotRollBackOrFailTheDurableCommit(LmdbPostCommitLearnedStateFailureTest.java:92)`
  - message: `precondition: learned services are enabled for this store ==> expected: not <null>`
  - LmdbPostCommitLearnedStateFailureTest (1): failingFilterSelectivityHookMustNotRollBackOrFailTheDurableCommit(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbPostCommitLearnedStateFailureTest.failingOperatorFeedbackHookMustNotRollBackOrFailTheDurableCommit(LmdbPostCommitLearnedStateFailureTest.java:57)`
  - message: `precondition: learned services are enabled for this store ==> expected: not <null>`
  - LmdbPostCommitLearnedStateFailureTest (1): failingOperatorFeedbackHookMustNotRollBackOrFailTheDurableCommit(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbPostCommitLearnedStateRecoveryTest.partialPostCommitFailureSettlesEachReceiptOnceAndPreservesThePrimaryError(LmdbPostCommitLearnedStateRecoveryTest.java:157)`
  - message: `each distinct committed receipt reaches operator maintenance once ==> expected: <[1, 2]> but was: <[2]>`
  - LmdbPostCommitLearnedStateRecoveryTest (1): partialPostCommitFailureSettlesEachReceiptOnceAndPreservesThePrimaryError(String, Path)[1]
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbPostCommitLearnedStateRecoveryTest.partialPostCommitFailureSettlesEachReceiptOnceAndPreservesThePrimaryError(LmdbPostCommitLearnedStateRecoveryTest.java:160)`
  - message: `only an operator service with uncertain maintenance is reset ==> expected: <1> but was: <0>`
  - LmdbPostCommitLearnedStateRecoveryTest (1): partialPostCommitFailureSettlesEachReceiptOnceAndPreservesThePrimaryError(String, Path)[2]
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbPostCommitLearnedStateRecoveryTest.postCommitNativeBarrierFailureSettlesBothServicesAtTheActualReceipt(LmdbPostCommitLearnedStateRecoveryTest.java:223)`
  - message: `Multiple Failures (2 failures) org.opentest4j.AssertionFailedError: both actual receipts settle filter maintenance exactly once ==> expected: <[1, 2]> but was: <[2]> org.opentest4j.AssertionFailedError: both actual receipts settle operator maintenanc`
  - LmdbPostCommitLearnedStateRecoveryTest (1): postCommitNativeBarrierFailureSettlesBothServicesAtTheActualReceipt(Path)

### RED NOW, SKIPPED BEFORE (0)

none

### RED NOW AND BEFORE, DIFFERENT MESSAGE (0)

none

### Red now and before, same message: per-class counts (0)

none

### Red before, passing now (18): per-class counts

LmdbGenericPreparedFilterReadScopeTest=5, LmdbPackedCostModelFullyBoundLookupTest=5, LmdbAccessQuoteEvidenceQualificationTest=3, LmdbOperatorFeedbackStatsTest=3, LmdbPackedCostModelAnnotatedFilterTest=1, LmdbRuntimeFeedbackTargetTest=1

### Present before, missing now (2)

- LmdbPackedCostModelFullyBoundLookupTest (2): defaultDomainWithSyntacticallyUnboundContextStillHasDefaultContextProbe; fullyBoundEdgeBehindLineageAndFiniteDomainYieldsAtMostOneRowPerInvocation

### Timeout-looking red tests now (0)

none


Notes for run 5:
- The "before" run covered only the first 11 classes of the 18 selected. The 8 red-now tests are all in classes that were NOT part of the before run (LmdbFilterSamplingSafetyTest=3, LmdbPostCommitLearnedStateFailureTest=2, LmdbPostCommitLearnedStateRecoveryTest=3), so "not present before" means "class not run before"; there is no before result for them. The three classes are tracked, unmodified files in the working tree (git status clean for them).
- All 11 classes that were in the before run have 0 reds now (20 before-reds -> 0).
- LmdbFilterSelectivityStatsTest is in the selection but there is no such class in the repo (`find core -name 'LmdbFilterSelectivityStatsTest*'` is empty); it matched nothing and produced no report. 17 report files exist for 18 selected names.
- Present before, missing now (2, both red before, in LmdbPackedCostModelFullyBoundLookupTest which still has 7 tests): `defaultDomainWithSyntacticallyUnboundContextStillHasDefaultContextProbe` and `fullyBoundEdgeBehindLineageAndFiniteDomainYieldsAtMostOneRowPerInvocation`; two differently named tests are present now and pass: `defaultDomainWithSyntacticallyUnboundContextProbesTheStoreDefaultUnion`, `fullyBoundEdgeBehindOpaquePrefixWithoutTransitionKeepsItsIsolatedPopulation`.
- Not present before, passing now (75) = tests in the 5 not-previously-run classes that pass (73) + the 2 renamed tests above.
- Multi-failure detail: LmdbPostCommitLearnedStateRecoveryTest#postCommitNativeBarrierFailureSettlesBothServicesAtTheActualReceipt = 2 sub-failures: `both actual receipts settle filter maintenance exactly once ==> expected: <[1, 2]> but was: <[2]>` and `both actual receipts settle operator maintenance exactly once ==> expected: <[1, 2]> but was: <[2]>`.


## requal-06-lmdb-planner-consumers

- now: tests=75 failures=6 errors=0 skipped=0 (from XML; 10 classes)
- summary.json: return_code=1 tests=75 failures=6 errors=0 skipped=0 source_stable=True
- before: none available

### red now (6)

- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbBenchmarkQueryPlanTest.preparePlanQualityAudit(LmdbBenchmarkQueryPlanTest.java:467)`
  - message: `LMDB plan-quality audit rejected a valid retained-byte limit`
  - LmdbBenchmarkQueryPlanTest (1): planQualityAuditPreservesExactFrontierStateAcrossEquivalentJoinOrders(File)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbDeferredProviderRealQueryRegressionTest.run(LmdbDeferredProviderRealQueryRegressionTest.java:76)`
  - message: `the real prebound target must belong to the query's committed snapshot ==> expected: <4> but was: <3>`
  - LmdbDeferredProviderRealQueryRegressionTest (1): realQueryCompiledAfterPublicationLearns(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbDeferredProviderRealQueryRegressionTest.run(LmdbDeferredProviderRealQueryRegressionTest.java:88)`
  - message: `exhausted actual query must teach its store after providers are published ==> expected: <true> but was: <false>`
  - LmdbDeferredProviderRealQueryRegressionTest (1): realQueryCompiledBeforePublicationLearnsAfterward(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbPhysicalRecipeBindingTest.assertBound(LmdbPhysicalRecipeBindingTest.java:154)`
  - message: `packed selection must remain attached to this statement ==> expected: not <null>`
  - LmdbPhysicalRecipeBindingTest (1): cachedRecipeRebindsAndSeesTheNextCommittedSnapshot(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbProviderPublicationCacheTest.commitPublicationHidesEvidenceAndChangesItsPlanningRevision(LmdbProviderPublicationCacheTest.java:64)`
  - message: `the current observation is visible before commit ==> expected: not <null>`
  - LmdbProviderPublicationCacheTest (1): commitPublicationHidesEvidenceAndChangesItsPlanningRevision(Path)
- **1 x failure** | frame `org.eclipse.rdf4j.sail.lmdb.LmdbUnifiedPhysicalPlanningTest.selectedStatementAccessMatchesTheExecutedSource(LmdbUnifiedPhysicalPlanningTest.java:93)`
  - message: `Multiple Failures (6 failures) org.opentest4j.AssertionFailedError: at least two configured executable index candidates must compete ==> expected: <true> but was: <false> org.opentest4j.AssertionFailedError: the competing indexes must receive physica`
  - LmdbUnifiedPhysicalPlanningTest (1): selectedStatementAccessMatchesTheExecutedSource(Path)

Per class red: LmdbDeferredProviderRealQueryRegressionTest=2, LmdbBenchmarkQueryPlanTest=1, LmdbPhysicalRecipeBindingTest=1, LmdbProviderPublicationCacheTest=1, LmdbUnifiedPhysicalPlanningTest=1


Notes for run 6:
- Supplementary before comparison for the 4 classes that were in qualify-03 (LmdbPipelinePlanCacheTest, LmdbCascadesPlanningFailSafeTest, LmdbPackedProviderAdmissionTest, LmdbNativeProviderPayloadOwnershipTest): before 41 tests / 1 failure (LmdbPipelinePlanCacheTest#planThatFitsAggregateDecisionBudgetIsNotRejectedByRoutingSegmentShare) -> now 41 tests / 0 failures. No test red now, passing before; no test missing. (requal-compare/requal-06-4classes-vs-qualify-03.md)
- The other 6 classes have no before from this series. Red classes: LmdbBenchmarkQueryPlanTest (tracked, modified in working tree), LmdbPhysicalRecipeBindingTest (untracked), LmdbUnifiedPhysicalPlanningTest (untracked), LmdbDeferredProviderRealQueryRegressionTest (tracked, clean), LmdbProviderPublicationCacheTest (tracked, clean). LmdbBenchmarkPlanningReceiptTest (14 tests) is green.
- Multi-failure detail, LmdbUnifiedPhysicalPlanningTest#selectedStatementAccessMatchesTheExecutedSource has 6 sub-failures: `at least two configured executable index candidates must compete ==> expected: <true> but was: <false>`; `the competing indexes must receive physical quotes ==> expected: <true> but was: <false>`; `packed search must identify its selected executable recipe ==> expected: not <null>`; `the bound cursor must report its actual physical recipe ==> expected: not <null>`; `selected recipe identity ==> expected: <false> but was: <true>`; `the actual receipt must also be attached to the observed cursor event: LMDB native physical plan (executed)...`.
- LmdbBenchmarkQueryPlanTest red: the AssertionError is `LMDB plan-quality audit rejected a valid retained-byte limit` with cause `UnsupportedCascadesOperatorException: Unsupported Cascades operator org.eclipse.rdf4j.query.algebra.Filter at root.requiredInputFrame` (PackedQueryCodec.encode via PackedInputFrameNormalizer).


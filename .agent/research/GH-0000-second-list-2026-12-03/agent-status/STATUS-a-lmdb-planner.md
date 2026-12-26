# Agent a, task 3 (core/sail/lmdb planner tests). Only test files changed; no production code.

Evidence tags: a3-p1 (red before: Minus 5, Scoped 6, Reflexive 3), a3-s1 (Minus 5 green), a3-s2 (Minus, Reflexive storesAgree, OptimizerPipeline 2 green; scratch).

## Fixed (outdated tests, rewritten as strictly)
- LmdbMinusReferencedVariablesTest (5 tests): outdated test. The results are right in all five (the oracle check passes).
  The plans keep a structural Difference (MINUS operator, materialized compatibility hash) or fold the body to an empty VALUES.
  `LmdbMappedSemiAntiCosting.refineRawDifference` (:161-164) stamps `optimizer.semiAntiKind=minus-assured-shared` on any such Difference,
  and the executor reads that stamp only on Filters (FilterIterator:409). The test used "hint absent" as a proxy for "no
  substitution rewrite". Now `assertStaysMinus` requires a Difference node and no Filter node in the plan tree. Green in a3-s1/a3-s2.
- LmdbReflexivePathTest#storesAgreeOnReflexiveStarsAtEveryTreePosition: outdated test, but see "wrong answer" below.
  Only `VALUES ?s {:a :missing "not-on-p" "absent"} ?s :p* ?s` with ?s supplied as :a differs: Memory returns 4 rows, both LMDB engines [a].
  Scratch run (a3-s1): even `VALUES ?s {:a :missing} ?s :p ?o` with ?s=:a gives Memory [a,b] + [missing,b], LMDB (generic and native) [a,b].
  Memory's row for :missing contradicts the supplied ?s=:a, so Memory is the odd one. The test already pinned this for the native engine
  (437fd596ea); the generic engine now behaves the same, so the pin applies to both. Green in a3-s2.
- LmdbOptimizerPipelineTest#lmdbPipelineRunsSharedExactValuesPassAfterCascadesPlanning: outdated. LmdbDistinctOrderMarkingOptimizer is a
  deliberate generic-finalization pass (5c856b3b29/93ef5ad04b, Nov 20) and LmdbOptimizerPipelineTest:599 already expects it. Expected list updated. Green.
- LmdbOptimizerPipelineTest#stableDistinctPipelineDetailsArePackagePrivate: outdated. The 5-arg experimental constructor is public + @InternalUseOnly
  since 855a77e816/2007a9fdbb (Nov 6-7) because LmdbNativeEvaluationStrategyFactory (package evaluation) calls it. Test now pins public + InternalUseOnly; the standard pipeline stays package-private. Green.

## Wrong-answer check (priority 1)
- No wrong LMDB answer found. LmdbMinus: right. LmdbReflexivePath: LMDB right, Memory differs on a supplied binding vs VALUES (above).
- ScopedUnionFilterStoreTest (6 red): undecided: sub-select scope decision. Every red case is `FILTER [NOT] EXISTS { SELECT ?z ... FILTER(?x = 1) }`
  with ?x unprojected; the failures are labelled "Memory ..." / "independent Memory result", i.e. the MemoryStore itself disagrees with the test's expectation. Nothing changed.

## Undecided / not fixed
- LmdbReflexivePathTest#typePatternLeadsTheJoinWithTheReflexiveStar and #storePipelinesPlanTheZeroLengthPath: probable planner defect (generic engine only).
  Plan for `SELECT ?s {?s a :Type . ?s :p* ?s}` puts ZeroLengthPath first, priced at resultSizeEstimate=40/cost 80 although it enumerates ~2800 graph nodes
  (400 typed, the type pattern is 400 rows, 10 p-edges); `SELECT DISTINCT ?s {?s :p* ?s . ?s a :Type}` stays Filter(SameTerm)+ArbitraryLengthPath, so the
  ReflexiveStarPathOptimizer rewrite did not fire (storePipelines test). ReflexiveStarPathOptimizer javadoc says the rewrite runs after join ordering in the generic
  pipeline. Not traced to a commit; start at LmdbPackedCostModel.estimatePropertyPath (:4961) / LmdbPropertyPathEstimator.candidates(ZeroLengthPath) (:94).
- LmdbTemporalFiniteFilterCostingTest (5), LmdbFiniteValuesJoinSurfacePlanningTest (9), LmdbGenericFilterFactorReadContextTest (4), LmdbFiniteProbeExactnessLabelTest (4): same theme, undecided.
  Scratch (a3-s3): temporal fixture, after `rebuildFrontierStatistics()` returns READY, `estimatorRuntime().estimate(pattern)` still answers `lmdb-storage-summary`
  (not frontier) and `estimateFilter` returns `uniform-filter` 4.5 instead of `frontier-v2-finite-filter-semantic-uncertain` 2.0; stable over 8 s, so not a race.
  Suspect: LmdbStorageEstimatorEvidence.filterEvidence returns empty (statistics==null in the provider view or authoritative()==false) after d11868587a/e59d74be3b/311e34cfd9 (Dec 1-2 retirements);
  the tests were ported in those commits so they were green on Dec 1. FiniteProbeExactnessLabel: planned source is now `lmdb-finite-derived-surface`/`exact_connected_surface`
  (LmdbPackedCostModel.exactDerivedSurface ~:5480) instead of `lmdb-finite-binding-lookup` with a VALUES-joined pattern and FrontierEstimatorMode.OFF.
- LmdbFilterSamplingSafetyTest (3), LmdbForegroundFilterSamplingEpochTest (4): same cluster (legacy filter sampling returns -1.0); not investigated beyond reading
  estimateLiveFilterPass (LmdbFilterSelectivityStats:793).
- LmdbBoundSimplifierOptimizerTest#leavesScopeChangedFilterOnOptionalRightSideUntouched: undecided. Code folds the scope-changed Bound(?x) to EmptySet (spec-correct for a nested group), test says untouched; BindingScopeAnalysis decides.
  #preSketchReplacesImpossibleBoundFilterWithEmptySet: a later pre-cascades pass turns EmptySet into BindingSetAssignment([]) (not identified).
- LmdbEvaluationStrategyTest (4): outdated in principle (BindingSetOrigin.produced wraps the step iteration in ProducedIteration, DefaultEvaluationStrategy:2052, 65e9a38dcf/437fd596ea),
  but the wrapped class cannot be asserted without reflection; left red. Proposal: expose the wrapped class or assert via telemetry.
- LmdbOptimizerPipelineTest: lmdbPackedPipelineHonorsSharedExactValuesDistinctLimitOnColdAndWarmPlans (IN filter with 32 constants is no longer turned into VALUES; 1 constant still is;
  FilterInValuesOptimizer MAX_VALUES=64 unchanged), lmdbPipelineKeepsConservativeFilterWithoutFiniteAccessProfile, narrowingProjectionSurvives..., pageOnlyPipelineKeepsExists...: not investigated.
- Not looked at: LmdbAASQuery2/3, LmdbBenchmarkQueryPlanTest, LmdbOptionalJoinOrderTest, LmdbIndependentFiniteAnchorJoinPlanningTest, LmdbPackedCostModelV2SessionTest,
  LmdbPackedRepeatedVariableAccessCostTest, LmdbPlanningGraphEvidenceTest, LmdbSubSelectDirectLookupEstimateTest, LmdbFilterSimplifierOptimizerTest.

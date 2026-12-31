# Agent a, task a4 (frontier read-scope / estimate source triage)

## LmdbTemporalFiniteFilterCostingTest (5 red -> 0 red)  [outdated test]
- Cause: tests call estimatorRuntime().estimate/estimateFilter with no frontier read scope. frontierReadPopulation()
  (LmdbEstimatorRuntime.java:145) is UNSUPPORTED outside a scope for a store-backed runtime, so
  LmdbMappedFilterEvidence.estimate (:60) returns empty and LmdbFilterEstimateTransform:35 falls back to uniform-filter.
  Scope requires an owned paired planning read (LmdbFrontierReadSelection.capture:102). Added by 4b2a72bc4c (2026-11-04).
- 5th test (completedStoredTermSupport...): published filter provider is null until post-ready init completes
  (LmdbSailStore publishedProviders); test now awaits LmdbTestUtil.awaitPostReadyInitialization.
- Changed: LmdbTemporalFiniteFilterCostingTest.java only (helper estimateInOwnedRead + await). No production change.
- Evidence: a4-dbg1 (red, population=UNSUPPORTED), a4-t1 (5/5 green).

## LmdbFilterSamplingSafetyTest (3 red)  [undecided, not changed]
- supportsSampling (LmdbFilterSelectivityStats:2211) rejects: ScalarEvaluationEffects.functionEffect (:153) ->
  QueryEvaluationUtility.isRepeatable(function) with activePolicy()=CONSERVATIVE_POLICY=EXPERIMENTAL outside a
  safety phase -> UNSPECIFIED determinism is a barrier. Test functions use UNSPECIFIED; the two green siblings
  declare DETERMINISTIC. Logic identical at 4b2a72bc4c. Javadoc of functionEffect says undeclared = REPEATABLE.
- Evidence: a4-dbg7 (ret3 = !supportsSampling).

## Not investigated: LmdbFiniteValuesJoinSurfacePlanningTest, LmdbGenericFilterFactorReadContextTest,
LmdbFiniteProbeExactnessLabelTest, LmdbForegroundFilterSamplingEpochTest.

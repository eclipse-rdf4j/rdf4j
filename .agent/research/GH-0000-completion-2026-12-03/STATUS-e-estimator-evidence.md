# STATUS agent e

## Step 1 table (tags e-auto, e-exact; red/green)

| case | auto | exact |
|---|---|---|
| LmdbFilterSamplingSafetyTest#cachedAndQueuedEvidenceRecheckCurrentFunctionRepeatability(Path) | red | red |
| LmdbFilterSamplingSafetyTest#cachedUnscopedFilterEvidenceDoesNotCrossIntoActiveGraph(Path) | red | red |
| LmdbFilterSamplingSafetyTest#registeredNonvolatileArgumentFunctionKeepsNativeSampling(Path) | red | red |
| LmdbFiniteProbeExactnessLabelTest#exactFiniteProbeKeepsDatabaseExact(File) | red | red |
| LmdbFiniteProbeExactnessLabelTest#exactFiniteProbeOverBothPlanesIsOnlyACertifiedBound(File) | red | red |
| LmdbFiniteProbeExactnessLabelTest#exactZeroFiniteProbeStaysDatabaseExactWithInferredRows(File) | red | red |
| LmdbFiniteProbeExactnessLabelTest#sampledFiniteProbeIsNotLabelledDatabaseExact(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#cascadesConnectedPlannerUsesFinitePrefixValuesForObjectLookup(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#disconnectedDecoratedFactorsPreserveProviderRowScope(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#finiteFilterAlternativeSurvivesSelectionBeforeContextualization(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#finiteLiteralFilterPublishesQueryOwnedDomainWithoutDiscountingScanWork(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#finiteLookupSeparatesDuplicateBagInvocationsFromDistinctProbes(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#patternLocalFilterPassDoesNotCrossConnectedFanout(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#physicalJoinCannotInheritNonEquivalentLogicalContract(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#unifiedAutoKeepsFiniteBranchPrefixAcrossExistsPredicate(File) | red | red |
| LmdbFiniteValuesJoinSurfacePlanningTest#unifiedAutoKeepsFiniteBranchPrefixAcrossSemiAndAntiPredicates(File) | red | red |
| LmdbForegroundFilterSamplingEpochTest#missingLeadingIndexKeepsRetirementsDurableUntilExplicitRecovery(String, Path)[1] | red | red |
| LmdbForegroundFilterSamplingEpochTest#missingLeadingIndexKeepsRetirementsDurableUntilExplicitRecovery(String, Path)[2] | red | red |
| LmdbForegroundFilterSamplingEpochTest#missingLeadingIndexKeepsRetirementsDurableUntilExplicitRecovery(String, Path)[3] | red | red |
| LmdbForegroundFilterSamplingEpochTest#nestedForegroundSamplingUsesItsAlreadyAdmittedReadView(Path) | red | red |
| LmdbGenericFilterFactorReadContextTest#actualDetachedSnapshotRetainsItsOwnExplicitConsumerIdentity | green | red |
| LmdbGenericFilterFactorReadContextTest#actualPipelineDetachedRefreshCannotApplyExplicitCostsToItsFullFamily | red | red |
| LmdbGenericFilterFactorReadContextTest#actualPipelineDetachedRefreshConsumesMatchingExplicitEvidence | red | red |
| LmdbGenericFilterFactorReadContextTest#exhaustedActualGenericQueryChangesNextFactorCostEvidence | green | red |
| LmdbGenericFilterFactorReadContextTest#sameReadFactorCacheRetainsQualifiedEvidenceWithinOneOptimizationScope | red | green |
| LmdbGenericFilterFactorReadContextTest#subsequentActualPipelinePlanAndCacheHitRetainLearnedCostSource | red | red |
| LmdbIndependentFiniteAnchorJoinPlanningTest#plannerCombinesIndependentFiniteUserAnchorsBeforeFollowsBridge(File) | red | red |
| LmdbNativeKernelRangedCycleParityTest#aSelectedCycleCannotDropAnExecutableRange(boolean)[1] | red | red |
| LmdbNativeKernelRangedCycleParityTest#aSelectedCycleCannotDropAnExecutableRange(boolean)[2] | red | red |
| LmdbPackedCostModelV2SessionTest#mappedV2PackedTransitionUsesCompositeOmniBridge | red | red |
| LmdbPackedRepeatedVariableAccessCostTest#fullyConstantIsolatedFactorUsesThePerInvocationBound | red | red |

Correction: Ranged[1] and [2] are red in both runs. No case is red-without/green-with exact search, so kind A is empty.
Run-to-run flips (class run in a different order/load): GenericFilterFactorReadContextTest sameReadFactorCache... (red auto, green exact),
exhaustedActual... and actualDetachedSnapshot... (green auto, red exact): learned-filter evidence consumption is nondeterministic.

## Results (tags: e-auto/e-exact before, e-final after; interim e-fs1, e-v2fix, e-fv1..fv9, e-fp4)
Common cause of most estimator reds: since read-authority work (LmdbEstimatorRuntime.frontierPlanningReadSelection:132-138,
LmdbFrontierReadSelection.matchesSource:161, LmdbEstimatorStorageAccess.packedReadRowsQualified:261-312) Frontier evidence and statement probes are
only served to a request that owns a paired planning read of its source. A model/runtime/optimizer without one (LmdbPackedCostModel(runtime),
new LmdbCascadesOptimizer(statistics, false), runtime.estimate outside a scope) answers from the fallbacks ("no-current-evidence", uniform-filter,
lmdb-finite-derived-surface). So "Frontier READY but estimator answers uniform-filter" is by design for an unowned caller, not a lost evidence path
(earlier hypothesis of STATUS-a retired-synopsis commits: not the cause; verified with debug prints, e.g. runtime.estimate unowned -> source=no-current-evidence).
Fixes follow LmdbTemporalFiniteFilterCostingTest.estimateInOwnedRead: detached planning snapshot + pinPlanningReads + beginFrontierReadScope.

OUTDATED TEST, FIXED (green in e-final):
- LmdbFilterSamplingSafetyTest x3 (+activeGraph neighbour): UNSPECIFIED-determinism function is a barrier outside a preparation phase
  (QueryEvaluationUtility:242-251, :609-616); functions now declare DETERMINISTIC like the green racing-reset test. 12/12 green (e-fs1).
- LmdbPackedRepeatedVariableAccessCostTest#fullyConstantIsolatedFactorUsesThePerInvocationBound, LmdbPackedCostModelV2SessionTest#mappedV2PackedTransitionUsesCompositeOmniBridge:
  mock selection returned selectedContextLimit 0 (437fd596ea, LmdbPackedCostModel.fullyBoundContextMultiplicity:6437) -> rows clamped to 0; stubbed to Selection.STORE (-1) as LmdbOwnedFrontierReadTestSupport does. 60/60 green (e-v2fix).
- LmdbFiniteValuesJoinSurfacePlanningTest: finiteLiteralFilterPublishesQueryOwnedDomain..., disconnectedDecoratedFactorsPreserveProviderRowScope,
  patternLocalFilterPassDoesNotCrossConnectedFanout (connected prefix now priced by mapped omni component ratio, source frontier-v2-omni-finite-filter, rows still 200),
  finiteFilterAlternativeSurvivesSelectionBeforeContextualization, cascadesConnectedPlannerUsesFinitePrefixValuesForObjectLookup, finiteLookupSeparatesDuplicateBagInvocationsFromDistinctProbes:
  now run in an owned read (helpers inOwnedRead / planInOwnedRead). Numbers unchanged.
- LmdbFiniteProbeExactnessLabelTest x4: plan in an owned BOTH-plane read (packedReadRowsQualified:310-312 accepts the legacy both-plane page count as a positive point only for a BOTH_PLANES read). All 4 assertions unchanged, 4/4 green (e-fp4).

NOT FIXED:
- LmdbFiniteValuesJoinSurfacePlanningTest#physicalJoinCannotInheritNonEquivalentLogicalContract: undecided. Owned read now gives the mapped session and filterKey passes, but
  session.appendFactor(...) leaves factor.evidenceStateId()==0, so the hand-built physical join event has no state, applyPhysicalIntermediateJoin is skipped and no
  optimizer.logicalLearningKey is stamped (LmdbFrontierStatisticsCostSession.refineIntermediateJoin:358-380). Either the mapped session declines evidence for the CONTAINS-filtered connected join (then the hand-built event in the test is outdated) or appendFactor lost a state: needs the session owner.
  The test is left partly rewritten (owned read), still red.
- unifiedAutoKeepsFiniteBranchPrefixAcrossSemiAndAntiPredicates / ...ExistsPredicate: undecided. Explicit SearchMode.AUTO; status BUDGET_EXHAUSTED/AUTO_EFFORT with ruleWork=0 and 130 / 67 candidate evaluations; red in
  auto and exact runs and with planningNanosPerWorkUnit=2000 (e-auto2). The AUTO allowance ends the search before the finite-prefix alternative wins: an AUTO search-order/allowance question.
- LmdbIndependentFiniteAnchorJoinPlanningTest: undecided, probably a planner defect. Chosen plan [u anchor, bridge, v anchor], cost 252, cardinality 1 (true answer 30 rows). The data are skewed
  (6 query users with 255 follows each, 1500 single-edge followers): the average out-degree is about 2, so the bridge with one-sided SP prefix is priced cheap while really 6x255=1530 rows
  versus 36 point lookups for the combined anchors. Evidence for the named u values is not used. Red with exact search too.
- LmdbGenericFilterFactorReadContextTest (3 listed + flips): undecided. Learned-filter evidence consumption is nondeterministic: in e-auto sameReadFactorCache.. was red, exhaustedActual.. and actualDetachedSnapshot.. green;
  in e-exact the reverse; class alone (e-noval) red 4 incl. detachedSnapshot. Separately the three plan-cache cases get planCacheLookupOutcome null instead of USE_AND_REFRESH even with
  rdf4j.lmdb.planCache.readLog.validation=false (e-noval), i.e. the stale-plan-served-then-refreshed contract is not reached; not traced.
- LmdbForegroundFilterSamplingEpochTest x4: undecided, value-store retirement family (not the planner): ValueStore.hasRetiredIds() false right after a removal while an old dataset is pinned ([1]-[3]) and the
  deleted subject's retirement not drained by a later write (nestedForeground...). Same family as LmdbNestedRetirementLivenessTest in lw.sorted; not traced.
- LmdbNativeKernelRangedCycleParityTest#aSelectedCycleCannotDropAnExecutableRange [1],[2]: KIND B, see below.

## KIND B (reported, test not rewritten)
Red in auto AND exact run (both parameter values). Plan printed from the test (temporary println, removed): the optimized tree is
Join(Join(Join(BindingSetAssignment n IN 32..63 (32 rows), StatementPattern ?x build ?n [finite derived surface]), StatementPattern ?y probe ?n), StatementPattern ?x link ?y).
The FILTER(?n >= 32) is not dropped: the pushed range is expressed as a finite VALUES anchor of the 32 accepted values. The native plan is MultiJoinPlan with children
[MultiValuePatternPlan, MultiValuePatternPlan, PatternPlan], filters=[] and no PatternPlan.range. Rows are right: optimized.bag() equals the Memory oracle (32 rows, each 1), as do the earlier Memory/generic asserts.
=> outdated test for this plan (range replaced by a finite domain); the assertions "join.filters empty" holds, "one PatternPlan with range" and the ScanQuad/range scanSites assertions do not.
Proposed rewrite: assert two MultiValuePatternPlan children whose values are exactly {32..63}, no range anywhere, join.filters empty, and keep the final bag equality for generic/native/interpreted; add a second case with a
range wider than the finite-domain limit if the executable-range lowering must stay covered.

## Final state (e-final, e-final2; 9 classes together, 148 tests): red 14 -> 13
Remaining red: sampledFiniteProbeIsNotLabelledDatabaseExact (order dependent: green alone in e-fp4/e-fp5, red whenever any other class ran earlier in the JVM:
e-pair [+LmdbFilterSamplingSafetyTest], e-pair2 [+LmdbPackedRepeatedVariableAccessCostTest], e-final, e-final2; failure is the plan's pattern having no estimate source at all, only a "leaf" cost event;
not clock/search mode (pinned to exact on all 4 FiniteProbe methods, evidence: red/green identical without the pin in e-final, with pin in e-final2), not traced - provider memory/work budget or a static cache are the suspects),
physicalJoinCannotInherit..., unifiedAuto x2, IndependentFiniteAnchor, Generic x3, ForegroundSampling x4, Ranged[1] (+[2] red in all runs but e-final2: flaky).
Pins: LmdbFiniteProbeExactnessLabelTest, all 4 methods, @SetSystemProperty rdf4j.optimizer.lmdb.cascades.mode=exact (they assert planned decisions of a completed search);
no case turned green by it (kind A table was empty), so this pin is precautionary and costs nothing; say so if you prefer it removed.
No production code changed (git diff: 5 test files). Debug printlns removed (grep TMPDBG empty).

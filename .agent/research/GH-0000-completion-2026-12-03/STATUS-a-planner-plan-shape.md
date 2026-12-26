# STATUS agent a

## Step 1 table (a-auto = default mode, a-exact = cascades.mode=exact). 30 listed cases + 1 extra
| case | auto | exact |
|--|--|--|
| ExactFilterPipelineBenchmarkTest#candidateAndBaselinePipelinesReturnTheSameLowSelectivityCount | RED | RED |
| LmdbAASQuery2CascadesHypergraphPlanningTest#query2PlanQualityAuditRetainsEndpointBoundAlternative(File) | RED | RED |
| LmdbAASQuery2CascadesHypergraphPlanningTest#query2UsesConnectedEndpointBoundPathWithBoundedWork(File) | RED | RED |
| LmdbAASQuery3MappedInputIdentityTest#actualAasSelectedEstimateRetainsItsPairedNativeInput(Path, Path) | RED | RED |
| LmdbAASQuery3MappedInputIdentityTest#currentSourceWithHistoricalBulkBatchRetainsItsPairedNativeInput(Path, Path) | RED | RED |
| LmdbAdjacencyPlannerEvidenceTest#detachedPlannerCanAcquireANewSubjectProof(Path) | RED | RED |
| LmdbBenchmarkQueryPlanTest#planQualityAuditPreservesExactFrontierStateAcrossEquivalentJoinOrders(File) | RED | RED |
| LmdbBenchmarkQueryPlanTest#planQualityPhysicalIdentitiesSurviveIndependentFrontierRebuilds(File) | RED | RED |
| LmdbBoundSimplifierOptimizerTest#leavesScopeChangedFilterOnOptionalRightSideUntouched | RED | RED |
| LmdbBoundSimplifierOptimizerTest#preSketchReplacesImpossibleBoundFilterWithEmptySet | RED | RED |
| LmdbCorrelatedScopeRewriteTest#boundOfOuterNameInsideSubSelectWithinExistsIsFalseBySpec | RED | RED |
| LmdbExactFactExecutionContextTest#optionalSideOpenedSeveralTimesWithOuterBindingsMustNotTeachTheUnboundRowPosterior(Path) | RED | RED |
| LmdbFilterSimplifierOptimizerTest#keepsLiteralAnchorOutsideVolatileOptionalRightArg | RED | RED |
| LmdbFilterSimplifierOptimizerTest#mergingAdjacentFiltersRetainsEveryPhysicalInput | RED | RED |
| LmdbFilterSimplifierOptimizerTest#rewritesNullRejectingOptionalConjunctWithNestedExistsToMandatoryJoin | RED | RED |
| LmdbFrontierPlanningIntegrationTest#readyV2ThreePatternPlanningNeverReadsStatementSource(Path) | RED | RED |
| LmdbFrontierRebuildSchedulingTest#deltaTierDebtRebuildsBaseWhileSmallCommitsContinue(Path) | RED | RED |
| LmdbGenericOptionalMemoTest#evictsOlderCompletedRunsWithoutChangingFanout(File) | RED | RED |
| LmdbMappedPlanningPublicationRaceTest#packedSearchCompletesWhenPublicationStartsAfterSessionAdmission(Path) | RED | RED |
| LmdbOptimizerPipelineTest#lmdbPackedPipelineHonorsSharedExactValuesDistinctLimitOnColdAndWarmPlans | RED | RED |
| LmdbOptimizerPipelineTest#lmdbPipelineKeepsConservativeFilterWithoutFiniteAccessProfile | RED | RED |
| LmdbOptimizerPipelineTest#narrowingProjectionSurvivesPrepassesAndIsCostedBeforeBlockingOrder | RED | RED |
| LmdbOptimizerPipelineTest#pageOnlyPipelineKeepsExistsAfterSelectiveJoinBeforeOptional(File) | RED | RED |
| LmdbPlanningGraphEvidenceTest#universalRangeDoesNotProveSelectedGraphMembershipOrCount(Path) | RED | RED |
| LmdbPlanningReadLogStoreTest#aDetachedRefreshServedByThePackedCacheYieldsAnIncompleteLog(Path) | RED | RED |
| LmdbPreparedSparseBindingContinuationTest#actualPlannerPreservesNativeQuantitiesAfterFreshAliasAntiSelection(boolean, Path)[1] | RED | RED |
| LmdbPreparedSparseBindingContinuationTest#actualPlannerPreservesNativeQuantitiesAfterFreshAliasAntiSelection(boolean, Path)[2] | RED | RED |
| LmdbReflexivePathTest#storePipelinesPlanTheZeroLengthPath(Path) | RED | RED |
| LmdbReflexivePathTest#typePatternLeadsTheJoinWithTheReflexiveStar(Path) | RED | RED |
| LmdbSubSelectDirectLookupEstimateTest#subSelectPlanDoesNotDoubleCountRepeatedDirectLookupRows | RED | green |
| LmdbPlanningReadLogStoreTest#aLearnedLogicalEstimateRecordsTheMappedBoundsCheckAndReplaysIt (NOT in lw list) | RED | green |

## Result (final run a-final: 327 tests, 24 red, none outside lw.sorted; 6 of 30 fixed)
Kind A (red auto, green exact, plan assertion): LmdbSubSelectDirectLookupEstimateTest#subSelectPlanDoesNotDoubleCountRepeatedDirectLookupRows -> pinned exact (a-auto red, a-exact green, a-r3/a-final green).
Kind D: LmdbPlanningReadLogStoreTest#aLearnedLogicalEstimateRecordsTheMappedBoundsCheckAndReplaysIt (not in lw list) red in a-auto, green in a-exact and a-final; not edited.
Kind B: none.
C outdated (fixed): BoundSimplifier x2 (FilterOptimizer 6cc97f2503 yields empty VALUES with declared names; scope-changed filter is own-group only per BindingScopeAnalysis so BOUND(?x) folds to EmptySet; test renamed foldsBoundOfOuterNameInsideScopeChangedOptionalGroupToFalse), OptimizerPipeline#lmdbPipelineKeepsConservativeFilterWithoutFiniteAccessProfile (b89b1fcca6: shared FilterInValuesOptimizer no longer authors VALUES), GenericOptionalMemo#evicts... (437fd596ea charges ~20 cells/row so 1200-row runs exceed 16384 per-run budget; now 700 rows), MappedPlanningPublicationRace (437fd596ea wraps session in LmdbPlanningCutAwareCostSession).
C undecided / suspected defect (not changed): see final report.

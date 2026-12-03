# Sealed-proof refusal census of the projection-boundary classes (commit fb49754922, 2026-12-03)

One line per test class: red cases in the whole-module list, sealed compiles that succeeded, refusals, and the most frequent refusal reasons. A refusal is printed for every sealed compile of the class, also in green cases.

- LmdbNativeKernelGroupedDistinctTest: red 2, sealed 2, refused 0: 
- LmdbNativePackedAlgebraTest: red 3, sealed 25, refused 17: NO_BRANCH_WITNESS x9; PLAN_OPTIONAL x4; EVALUATION_SCOPED x2; PATTERN_SHAPE:Var x1; CONDITION_NAME x1; 
- LmdbNativeGoldenDecisionsTest: red 1, sealed 30, refused 0: 
- LmdbKeyedSubqueryJoinTest: red 1, sealed 26, refused 4: PLAN_OPTIONAL x2; EXTENSION_SHAPE x2; 
- LmdbNativeAliasJoinEncounterOrderTest: red 4, sealed 0, refused 20: EVALUATION_SCOPED x20; 
- LmdbNativeBoundaryFirstAssociationTest: red 14, sealed 0, refused 14: PATTERN_SHAPE:Var x9; EMPTY_ROW_RULE x2; SCOPE_CHANGE:Lateral x1; EVALUATION_SCOPED x1; CONDITION_NAME x1; 
- LmdbNativeExpressionSemanticsDivergenceTest: red 2, sealed 6, refused 2: CONDITION_NAME x2; 
- LmdbNativeFinalTupleResultOrderContractTest: red 8, sealed 7, refused 10: PLAN_NODE_CLASS:Carrier x7; PATTERN_SHAPE:Var x1; NODE_CLASS:Distinct x1; EVALUATION_SCOPED x1; 
- LmdbNativeGeneratedQueryCoverageTest: red 7, sealed 721, refused 5971: SCOPE_CHANGE:Graph x2747; CONDITION_NAME x1518; NODE_CLASS:Graph x407; NOT_ROOT x363; PLAN_NOT_ROWS x212; 
- LmdbNativeGenericCoreReadDependencyTest: red 4, sealed 0, refused 2: PATTERN_SHAPE:Var x1; NODE_CLASS:Distinct x1; 
- LmdbNativeHashScanFallbackBoundTest: red 2, sealed 4, refused 0: 
- LmdbNativeInteriorIslandTest: red 8, sealed 43, refused 41: PATTERN_SHAPE:Var x12; PLAN_NOT_ROWS x7; EVALUATION_SCOPED x7; PLAN_NODE_CLASS:Carrier x6; EXTENSION_SHAPE x6; 
- LmdbNativeLateralDifferentialTest: red 2, sealed 0, refused 32: SCOPE_CHANGE:Lateral x32; 
- LmdbNativeLexicalOptionalConditionTest: red 13, sealed 0, refused 28: PLAN_RECIPE x18; EXPRESSION_CLASS:Prepared x4; EXPRESSION_CLASS:Exists x2; EVALUATION_SCOPED x2; CONDITION_NAME x2; 
- LmdbNativePropertyPathTest: red 1, sealed 66, refused 5: PATH_SHAPE x3; NODE_CLASS:Graph x2; 
- LmdbNativeTrailingRegionDependencyTest: red 22, sealed 0, refused 17: PATTERN_SHAPE:Var x15; SCOPE_CHANGE:Lateral x1; EVALUATION_SCOPED x1; 
- LmdbNativeUnknownInteriorOrderTest: red 2, sealed 4, refused 4: PLAN_NODE_CLASS:Carrier x4; 
- LmdbNativeZeroEstimateHashQuoteTest: red 1, sealed 2, refused 0: 
- LmdbNativeAliasJoinWorkTest: red 6, sealed 36, refused 96: PLAN_NODE_CLASS:NativeAliasJoinPlan x58; EXTENSION_SHAPE x18; PATTERN_SHAPE:Var x8; NO_BRANCH_WITNESS x4; NODE_CLASS:Graph x4; 
- LmdbNativeQueryExplanationTest: red 4, sealed 7, refused 5: EVALUATION_SCOPED x2; SCOPE_CHANGE:ArbitraryLengthPath x1; PLAN_OPTIONAL x1; PLAN_NODE_CLASS:NativeSubqueryPlan x1; 
- LmdbNativeWildcardPredicateBatchTest: red 4, sealed 56, refused 2: PATTERN_SHAPE:Var x2; 
- LmdbNativeGeneralPathTest: red 5, sealed 33, refused 10: PATH_SHAPE x5; NODE_CLASS:Graph x3; SCOPE_CHANGE:ArbitraryLengthPath x1; PLAN_NOT_ROWS x1; 
- LmdbNativeIslandPostureTest: red 1, sealed 3, refused 7: EVALUATION_SCOPED x6; PATH_SHAPE x1; 
- LmdbNativeLeftJoinCursorTest: red 2, sealed 15, refused 3: PATTERN_SHAPE:Var x3; 
- LmdbNativeLeftJoinFilterRewriteTest: red 1, sealed 0, refused 0: 
- LmdbNativeScanBackedHashBuildParityTest: red 6, sealed 2, refused 0: 
- LmdbNativeWideQueryTest: red 2, sealed 0, refused 2: TOO_MANY_SLOTS x2; 
- LmdbNativeZeroLengthNodeIdsTest: red 5, sealed 63, refused 57: PATH_SHAPE x21; NODE_CLASS:Distinct x11; PLAN_NODE_CLASS:ZeroLengthPathPlan x9; NOT_ROOT x6; NODE_CLASS:Graph x6; 

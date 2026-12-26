# STATUS c (LMDB evaluation, 16 red cases)
Final run c-g8 (4 classes + 10 neighbour classes, 211 tests): 5 red, all in lw.sorted; no new reds.

- NativeNestedAggregateProjectionAuthorityTest.loweredGraphInput... (4): outdated test. Hand-lowered NAMED pattern with a runtime
  graph variable, no dataset, no GRAPH node: NativeContextSelection.supports (rule unchanged since 4b2a72bc4c/cce41a89a5)
  refuses it by design (alias needs two-branch guard). Test now compiles under a Dataset naming both graphs. Red c-g1, green c-g2.
- NativeNestedSelectInvocationScopeTest.aSuppliedPrivateGraph... (2): same, same fix. Red c-g1, green c-g2.
- NativeSubqueryNullWritebackTest.aNormallyScannedGraphSlot... (4): outdated test; DEFAULT scope + context var is no parser shape;
  compiled under NativeContextSelection.withGuardedSelectors({"marker"}). Red c-g1, green c-g2.
- NativeLexicalOptionalNullDomainTest (6): two test harness faults (same refusal; compiled.source is the compile-scoped carrier with
  no execution context -> use SyntheticValueSource.forEvaluation + initializeQueryBase) AND a production defect: LexicalLeftJoinCursor
  (LeftJoinPlan.java) did not carry the occupied null marker (id 0) through materializeRight (term(0) -> "unresolved: 0"), sharedKeyMatches,
  bindRight. Fixed in LeftJoinPlan.java; right-only null deliberately not installed (ordinary merge omits it). Red c-g4, green c-g6/c-g8.
- NativeNestedSelectInvocationScopeTest.realLateralInput... (2): undecided, not touched. Rows correct. LATERAL root compiles to
  NativeProjection(PreparedBlankNodeExecution lambda) = generic bridge, so Group has no nativeExecutionPath. lateralVisibilityExact is true
  (left=[s], right=[s,result], inputs=[s]); decline reason not found (look at compileLateral/containsUnsafeScopeChange/island path).

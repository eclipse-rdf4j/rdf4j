# STATUS agent b (memory request-binding cases)

Files changed (uncommitted, all production, core/queryalgebra):
- evaluation/.../iterator/ProjectionIterator.java  (parameterSources)
- evaluation/.../iterator/HashJoinIteration.java   (merge)
- model/.../helpers/QueryAlgebraBindingAnalysis.java (sub-SELECT input)

1. ParityTest[1] "empty projection": UNDECIDED / CONFLICT. SELECT ?x WHERE {} exports the hidden request parameter x
   through ProjectionIterator.parameterSources (SingletonSet child). Pinned the other way by
   OptimizationInputParameterAuthorityTest#optimizedNullableAndFailedProducersAreExcludedFromParameterOnlyProjection
   (parameterSources(SingletonSet,[o,free]) == {o,free}), #projectionAliasesExportValuesWithoutAcquiringRequestAuthority,
   and MemoryOptimizedInitialBindingScopeTest "parameter without producer" (SELECT ?o WHERE {VALUES ?seed {1}} -> {o=request}).
   Only difference to [1]: empty group vs VALUES ?seed. No fix made.
2. ParityTest[13] "UNION with UNDEF": defect, fixed. parameterSources ignored names a UNION arm declares (VALUES header
   with an all-UNDEF column is not a possible output). Now names mentioned inside a UNION or an OPTIONAL right side are not
   parameters. Evidence: b-hack2 / b-fix3 green; whole memory module b-fix4.
3. ScopedServiceValuesTest[3]: same defect (SERVICE selector var inside OPTIONAL right side exported on the fallback row);
   same fix. Transport query is "OPTIONAL { VALUES ?endpoint {<url>} SERVICE ?endpoint {...} }".
4. CorrelatedPathIdentityTest[18]: defect, fixed. QueryAlgebraBindingAnalysis.childInput (Projection case) let a value
   fixed outside an EXISTS (x=urn:missing) flow into a sub-SELECT that does not project x; BindingSetAssignmentInlinerOptimizer
   then folded it into the nested EXISTS path. New ReadOnlyContext.hideUnprojected drops non-projected, non-external fixed values.
   First version also hid request (external) values and turned 5 green tests red (DescribeBindingVerificationTest x3,
   BindingScopeReviewRegressionTest#sameTermConstantAndApiBindingsSelectOnlyTheirCallerGraph,
   MemoryQueryBindingRewriteTest#askAndConstructRetainTheirResults); refined with !externalValues.containsKey.
5. TupleFunctionApiInputPublicEntryTest[7]: defect, fixed. Parsed route is Projection over Lateral; LateralIterator.merge ->
   HashJoinIteration.merge copied only written values' origin, so a null contribution (local name without value) was lost.
   merge now also carries the candidate's local-but-unbound names.

Verification: memory module whole b-fix4 (1907 tests): red = f-mem minus the 4 fixed (left: version12, 3x QueryPlanRetrieval, [1]).
model module whole b-model: 272/0 red. evaluation module whole b-evalall: 5 red = f-eval 4 + OptimizerRuleCatalogTest
(missing papers2/ research input in the worktree, unrelated).

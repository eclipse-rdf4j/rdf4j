# Agent c status

Shared cause for 7 of 8 tests (defect), fixed in
`core/queryalgebra/model/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/federation/FederatedServiceIdentity.java`
(`runtimeAssignedInputs`).

Root cause: `runtimeAssignedInputs` recovered a runtime-assigned (valued, non-constant) Var only if
`outputs.fixedValues().get(name)` equalled the Var's value. Since commit 4b2a72bc4c (2026-11-04, "fixes"),
`QueryAlgebraBindingAnalysis` (statement-pattern facts, ~line 2071) deliberately reports a valued Var as a fixed output
only when the caller already has that name ("only a lookup restriction"). So the fixed value was always absent, nothing was
recovered, the SERVICE saw free variables (SELECT instead of ASK, valued Vars not sent / not returned).
Fix: collect candidate values from the valued Vars (drop names with conflicting values), re-run the output-facts analysis
with the candidates offered as input bindings, and accept a candidate only if it is a guaranteed output with that exact fixed
value (so a union arm without the restriction still disqualifies it). Same strictness as the old check, no analysis change.

Tests fixed (red in c-run1, green in c-run3):
- GraphScopeOptimizerTest#apiBindingIsForwardedToOrdinaryServicePattern - defect
- GraphScopeOptimizerTest#apiServiceEndpointAndPatternBindingsReachRemoteService - defect
- ServiceQueryEvaluationStepBindingScopeTest#askRestoresNamedRuntimeScopeAndCallerValuesWithoutPromotingConstants - defect
  (null iterator came from a mock select() because the ASK shortcut was not taken)
- ...#runtimeAssignedGroupKeyIsRecoveredButAggregateTargetIsNotAnInput - defect
- ...#selectProjectsVisibleAliasAndResultWithoutSubqueryOrNestedServiceLocals - defect
- ...#silentAskFailureReturnsOnlyCallerAndRuntimeVisibleBindings - defect
- ...#silentSelectFailureReturnsOnlyCallerAndRuntimeVisibleBindings - defect

- ServiceQueryEvaluationStepWireBindingsTest#trueApiInputConstrainsValuesUnionWithoutBeingOverwritten - outdated test
  Root cause: the test pinned that the second UNION arm keeps urn:b. Since 4b2a72bc4c (2026-11-04, "fixes", after the test was
  added in be1f4ad254) `QueryAlgebraBindingAnalysis.assignmentFacts` (~line 1635) lets a guaranteed caller input win over a
  conflicting VALUES column, so both arms fold urn:a. The test's end-to-end assertions (one request, rows equal to the
  independent evaluation of the source query) stay strict and pass. Changed only the expected assigned set to {FIRST}
  (+ comment) in the test file. Evidence: c-run4/c-run5 (green with the changed set), original red in c-run1/c-run3.

Regression run c-run6: 15 related classes (all Service* tests, GraphScopeOptimizerTest, BindingAssignerOptimizerTest, ...) = 102 tests, 0 red.
Not run: core/repository/sparql RepositoryCanonicalBatchAliasesTest (other module, uses FederatedServiceIdentity indirectly).
Files changed: FederatedServiceIdentity.java (model module), ServiceQueryEvaluationStepWireBindingsTest.java.

## Review follow-up: is the second analysis vacuous? (c-run7, c-run8)
New test class FederatedServiceIdentityRuntimeInputsTest (6 tests, all green, c-run7). Not vacuous: an input binding is
NOT reported as a fixed output of a pattern whose Var is unvalued, so the union arm without the restriction removes the
fixed fact. Results (x valued urn:a):
- a. UNION, right arm unvalued ?x: NOT recovered (correct: right arm may bind anything). Passes.
- b. UNION, right arm does not mention ?x: NOT recovered (x not a guaranteed output). Passes.
- c. OPTIONAL, ?x valued only in right side: NOT recovered (x not guaranteed). Passes.
- d. arms valued urn:a / urn:b: NOT recovered (conflict dropped). Passes.
- e. single pattern: recovered x=urn:a (positive control). Passes. Extra: same value in both union arms: recovered.
No surprises; no change to production code needed.
RepositoryCanonicalBatchAliasesTest (core/repository/sparql): 5 tests, 0 red (c-run8).

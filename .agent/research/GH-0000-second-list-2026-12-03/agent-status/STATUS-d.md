# Agent d status

Baseline: d-run1 (10 red in the four classes). After my changes: d-run5 (whole evaluation module, `*Test`):
8 of the 10 are green, 2 remain red (ScopedUnionFilterOptimizerTest, undecided). Compared with
n1-eval.sorted the only new red is OptimizerRuleCatalogTest#generatedDocumentationMatchesManifestAndResearchInputs,
which fails because the worktree has no untracked `papers/papers/docs/sparql_query_rewrite_catalog.md`
(file missing in the worktree, not related to my edits).
Diagnostics used scratch tests (DiagDTest, DiagD2Test); both are deleted again.

## SameTermFilterOptimizerScopeTest#innerVariableIsRenamedIntoCorrelatedVariableInsideExists
- classification: defect
- root cause: f7c9048da1 (2026-11-30, GH-6506) added an early return in SameTermFilterOptimizer when either sameTerm
  operand is an incoming variable (SameTermFilterOptimizer.java ~line 171). That is needed when a constant is bound into
  an incoming variable, but it also blocked the sound rename of the inner `?o` into the incoming `?x`, which the code
  below already handles through `outerVisibleNames`.
- change: SameTermFilterOptimizer.java: the incoming check now applies only to the variable that is bound to a
  constant or renamed away.
- evidence: d-run1 red, d-run2 green; d-run5 green.
  Not run: core/sail/memory CorrelatedExistsFilterTest (the GH-6506 test; all its cases bind a constant, which is still guarded).

## FilterOptimizerTest#preservesFilterValueAcrossNestedCompositeOverwrite and #preservesFilterValueWhenJoinSiblingExtensionOverwritesItsVariable
- classification: outdated test
- root cause: the binding analysis proves the sibling Extension fixes x to "new", so FilterConditionSimplifier
  (introduced 6cc97f2503) folds `x = "new"` into `"new" = "new"` before placement (printed tree in d-run2: Filter
  Compare(new,new) on the BSA). The filter no longer reads x, placing it on the old-value input is harmless and the results equal
  the unoptimized query.
- change: FilterOptimizerTest.assertJoinFilterObservesOverwrittenValue keeps the old "not directly on VALUES/SingletonSet"
  assertion when the condition still reads x, otherwise it requires the exact folded condition Compare("new" = "new").
- evidence: red d-run1, green d-run4/d-run5.

## FilterOptimizerTest#standardPipelineKeepsSameTermConstraintAfterRemovingRedundantFilter
- classification: outdated test
- root cause: 4b2a72bc4c (2026-11-04) changed QueryAlgebraBindingAnalysis.statementPatternFacts so that a valued
  pattern Var is only a lookup restriction and not an exact output fact (comment at ~line 2072). FilterOptimizer then
  cannot prove sameTerm(?label,"Eclipse") redundant and keeps it (correct, conservative).
- change: test now requires exactly one Filter, SameTerm(label,"Eclipse"), directly above the pattern whose
  object var carries the value; evaluation checks unchanged.
- evidence: red d-run1, green d-run4/d-run5.

## FilterOptimizerTest#standardPipelineIntersectsUserValuesWithSameVariableInFilter, #standardPipelinePreservesDuplicateUserValuesRowsWhenIntersectingFilter, FilterInValuesOptimizerTest#defaultPipelineKeepsCorrelatedNotExistsRepeatableAndAdmitsAdaptivePlacement, #notExistsFilterPlacementReducesUnionFanoutAndPreservesDuplicates
- classification: defect (one shared root cause)
- root cause: 4b2a72bc4c added `joinKindsForRelationalOutputs` (QueryAlgebraBindingAnalysis.java, ~line 2398). When both
  join sides produce a name and only one side knows its value kinds, the join output got no kind at all.
  For Join(VALUES ?label{...}, ?s :label ?label) the filter's source frame therefore had kinds {} while the VALUES
  destination frame had {label=[LITERAL]}; `bindingFactsEquivalent` compares kinds, so
  `canMoveIntoJoinChild` said no and the filter could not be placed on the left VALUES (printed in d-run3: src kinds={},
  dst kinds={label=[LITERAL]}, canMoveLeft=false). The filter then sank into the right child (pattern or UNION arms):
  FilterInValuesOptimizer could no longer intersect the user VALUES with the IN list, and the NOT EXISTS filter was
  statically copied into both UNION arms instead of staying at the join with adaptive alternatives.
- change (one method, shared module core/queryalgebra/model): QueryAlgebraBindingAnalysis.joinKindsForRelationalOutputs:
  if both sides produce the name and only one has kinds, and that side GUARANTEES the name, the join output has that
  side's kinds (every joined row carries a term equal to it). New private helper `guaranteedAfter(OutputFacts, String)`.
  Unchanged when both sides know kinds (union) or neither guarantees.
- evidence: red d-run1; green d-run5 (whole evaluation module, 8310 tests).
  Model-module run: see d-run6 below.
- risk note: this is a precision gain in a 3,200-line shared analysis; I judged it a local one-method correction
  because the new claim is implied by join compatibility. A reviewer who disagrees can instead relax the kinds comparison in
  `bindingFactsEquivalent` for the join-source case; I did not try that.

## ScopedUnionFilterOptimizerTest#projectedExistsSubqueriesKeepCorrelatedInputsDuringOptimization and #projectedCorrelationMatrixPreservesExistenceAcrossSubqueryOperators
- classification: undecided
- finding: this is NOT an optimizer defect. Both fail on the first assertion about the UNOPTIMIZED query ("raw query
  algebra"): evaluating the parsed algebra with DefaultEvaluationStrategy returns [] where the test expects a row.
  Failing queries are exactly the ones with `VERSION "1.2"` whose sub-select does not project the correlated variable:
  `FILTER EXISTS { SELECT ?z WHERE { VALUES ?z {1} FILTER(?x = 1) } }` with outer ?x=1 (test 1, query 4; test 2: the
  `contextSubquery` block, `SELECT ?z WHERE { ?z <urn:q> ?v FILTER(?x = 1) }`). Queries where the sub-select projects ?x pass.
  The parser ignores the VERSION declaration (no handling outside the grammar), so VERSION cannot change the semantics.
- conflicting evidence: the green core/sail/memory ExistsSubSelectScopeTest pins that a variable NOT projected by a sub-select
  inside EXISTS is fresh (not substituted, not pre-bound); FilterIterator.evaluateSubstitutedExists /
  BindingAssignerOptimizer.substituteInScope (since 0610031d4a, 2026-09-28) implement that. Under those semantics
  FILTER(?x = 1) is an error for the non-projected ?x and EXISTS is false, i.e. the current [] is the intended raw result.
  The two ScopedUnion tests (added in b0d46bdb11, 2026-10-22, never changed since) expect the opposite for 1.2.
- needed decision (not mine): is the intended SPARQL 1.2 / RDF4J semantics for a non-projected, correlated variable
  read by a FILTER inside an EXISTS sub-select "visible" (these tests) or "fresh" (ExistsSubSelectScopeTest)? If fresh, the
  VERSION 1.2 queries in the two tests must be rewritten with the hand-computed [] / complement results; if visible,
  ProjectionIterator/FilterIterator scope handling changed in 437fd596ea (ScopedUnionInput.projectionFallback) or
  9eab15f250 needs a fix. I did not bisect which commit turned the old result into [].
- model-module run d-run6 (*Test, 272 tests): 0 red.

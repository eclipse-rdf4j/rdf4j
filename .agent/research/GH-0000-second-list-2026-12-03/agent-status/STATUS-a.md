# Agent a status

All 8 tests were added on 2026-11-04 (cce41a89a5 "fixes") or are consequences of newer commits; no matching production code existed in history.
Evidence tags: a-run1 (before: all 8 red), a-run4 (after: 5 green), a-run7 (full module after final change).

## Fixed (defect)
- unvaluedConstantFlagDoesNotProveAStatementPatternMergeKey - defect.
  QueryJoinOptimizer chose a merge key for a statement-pattern var that is constant-flagged without a value (it never binds the name),
  so the merge saw no rows. Fix: new retainBoundMergeKeys() in QueryJoinOptimizer (both merge-selection sites): key must be in
  guaranteedOutput of both operands. Tag a-run1 red -> a-run2/a-run4 green.
- nullableDefaultContextIsNotACompleteMergeKeyAndBoundInputsRemainExact - defect, same helper (graph var only possibly bound
  because default-graph rows carry no g; they are compatible with everything, a sorted merge cannot reproduce that). a-run1 red -> a-run2 green.
- opaqueOrderedAssignmentInsideNestedJoinCannotCertifyOuterMergeKey - defect.
  JoinQueryEvaluationStep ran any pre-marked (cached plan / model) merge join as InnerMergeJoinIterator even if an operand is not a
  statement pattern or merge join. New usesMergeJoin()/isMergeJoinInput() in JoinQueryEvaluationStep (2 call sites). a-run1 red -> a-run2 green.
- recordsValueOrderAndPhysicalJoinRepresentatives - defect (QueryJoinOptimizer) + test contradiction.
  (1) QueryJoinOptimizer swapped two VALUES tables sharing x, changing which of "x"@EN/"x"@en a row keeps; the full pipeline then folded
  the LANG filter using fixed-value facts of the swapped order. Fix: keepRepresentativeSensitiveOrder() (stable topological pass after
  placeBindingSetAssignments): two BindingSetAssignments with overlapping names, or an assignment whose rows are not inspectable, keep source order.
  (2) HashJoinIteration probe row was the base of the joined row, so build-left returned the right row's term; now the left row's term wins
  (HashJoinIteration.merge). (3) Test line `assertThat(fullRows).hasSize(2)` contradicted the next assertion (representatives == the
  1-element filtered result); changed to hasSize(1) with a comment. a-run1 red -> a-run4 green.
- ValuedProducerFixedOutputFactsTest#aFixedRightJoinValueCannotReplaceDistinctLeftRepresentatives - defect, same join-order fix as above. a-run1 -> a-run4 green.
- Added test anAssignmentWhoseRowsWereNotInspectedKeepsItsSourcePositionInTheJoinOptimizer (covers the opaque clause of the order guard).

## Undecided (not fixed)
- recordsStatementPatternJoinRepresentativesAcrossNestedLoopHashAndMerge and mergeComparatorEqualityMustMatchRdfTermCompatibility - undecided (defect in InnerMergeJoinIterator, needs design).
  InnerMergeJoinIterator.loop() treats cmp==0 as RDF equality. Real bug for "01"^^int vs "1"^^int (cmp 0, not equal -> merge emits a row; nested loop
  gives none) and for "x"@EN vs "x"@en (equal, but ValueComparator orders EN < en, so the merge never pairs them).
  The tests demand the merge stays selected (isMergeJoin, "InnerMergeJoinIterator") and equals nested loop. A correct fix means group-wise
  tie handling in the iterator (buffer cmp-tied runs on both sides, emit equals-pairs) AND some answer for equal-but-not-comparator-equal terms,
  which a sort by ValueComparator cannot give in general (other lang tags sort between EN and en). Alternative: do not select merge for
  literal keys (but the tests assert merge). >150 lines and changes iterator semantics; needs owner decision.
  The hash part of the second test is fixed by the HashJoinIteration change (hash build-left now keeps left term).
- uninspectedRowsOnlyAssignmentPreservesTheRawRepresentativeAcrossNaturalReorder - undecided (probably outdated test).
  Via strategy.optimize the rows-only VALUES is first captured into a list by PreparedValuesSnapshot (c891b7257c / 65f86cc5d0, 2026-11-25/26,
  after the test), so it is a normal one-row VALUES and the optimizer places it first by cost, giving "lower@en". Preserving the raw
  representative would mean never moving a VALUES across a pattern that shares a variable, which contradicts the documented placement of VALUES
  (QueryJoinOptimizerValuesPlacementTest, placeBindingSetAssignments). Owner decision: relax the test (assert only the bag is equal under RDF equality) or constrain VALUES placement.

## Regression check
Final full-module run a-run8 (8383 tests, 60 red): no new red versus n1-eval.sorted except
OptimizerRuleCatalogTest#generatedDocumentationMatchesManifestAndResearchInputs, which fails with a missing untracked file
(papers/docs/sparql_query_rewrite_catalog.md, absent in the worktree and in the main checkout); none of my files are involved - treat as environment, not a regression.
5 baseline reds now green (the 5 tests marked fixed above). Earlier iterations of the HashJoinIteration change broke HashJoinIterationTest/NestedSubSelectScopeBoundaryTest
(a-run6, a-run7); final version only overrides when the left value is not the merely inherited ambient binding (a-run8 clean).
Files changed: StatementPattern.java (model; constant-flag orders, harmless extra guard), QueryJoinOptimizer.java, JoinQueryEvaluationStep.java, HashJoinIteration.java,
JoinRepresentativeRouteDiagnosticTest.java (hasSize(2)->hasSize(1) + one new test).
Note: the StatementPattern.getSupportedOrders change is not required by any test after retainBoundMergeKeys; it can be dropped if you want a smaller diff.

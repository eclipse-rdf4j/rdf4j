# Status (agent b)
## FilterInValuesRewriteRegressionTest#safeRewriteMatchesOriginalWithBagSemantics [1],[3],[4],[5],[6] (P1,P3-P6)
- classification: outdated test
- rows/multiplicities were already correct (the first two assertions passed); only the plan assertion "optimized plan contains BindingSetAssignment" failed.
- cause: commit b89b1fcca6 "query: preserve scoped binding observations" removed from
  core/queryalgebra/evaluation/.../optimizer/FilterInValuesOptimizer.java (Visitor.meet(Filter), ~line 90) the rewrite
  Filter(IN) -> Join(VALUES, arg), on purpose (a new leading VALUES row becomes a local binding and can replace the
  producer's representative, e.g. IRI split / language-tag case). Neighbouring green test
  FilterInValuesOptimizerTest#membershipFilterKeepsStatementIriSplitRepresentative asserts the opposite ("must retain the source FILTER", no assignments).
- changed: core/sail/memory/src/test/.../FilterInValuesRewriteRegressionTest.java: non-P2 cases now assert the plan keeps a Filter with
  ListMemberOperator/Compare(=)/SameTerm (single-element IN is normalised) and contains no BindingSetAssignment.
- evidence: b-m1 red 5, b-m3 green (25/25).

## TimedIterationExhaustionTest#timedExecutionIncludesPullThatExhaustsEmptyFilter [1],[2],[3]
- classification: outdated test (deterministic: red in b-m4, b-m5, b-m6)
- rows/time were fine: the Filter node has hasNextCalls>0 and hasNextTimeNanos>0, but the test found no "exhausted filter" because
  it selected by hasNextTrueCountActual()==0, and that counter is -1 (unset). NodeTelemetryAccumulator.publishTiming (lines 223-228,
  addNodeLong only publishes deltas > 0) never writes a 0, and DefaultEvaluationStrategy.resultSizeDecorator (~l.1272-1276) only
  zero-initialises hasNext/next counters when expr.isRuntimeTelemetryEnabled() (Explanation.Level.Telemetry only, Explanation.java:43).
  The test was written (d1cb888588, 2026-11-22, GH-6466) against the old TimedIterator that did setX(getX()+1) on every pull.
  Its last assertion total == hasNextTime also cannot hold: since 0d0c75a833 (2026-08-19) total = constructionNanos + hasNext + next + expression.
- changed: test only. Exhausted filter = Filter with hasNextCalls>0 and resultSizeActual==0 (exactly one per query, as before);
  next/hasNextTrue counters <= 0; hasNextTime > 0; total >= hasNextTime (still proves the terminal pull is included).
- evidence: b-m4 red 3/3 (values printed in b-m6: true=-1 next=-1, total 2657459 vs hasNext 329000), b-m71..m73 green.

## QueryPlanRetrievalTest
### testSpecificFilterScopeScenario: outdated test (fixed)
- UNION branch B (GRAPH ?g ...) never binds ?o2; the top-level `?o2 IN (...)` pushed into it can only reject. FilterOptimizer.simplify
  (FilterOptimizer.java ~l.470, FilterConditionSimplifier verdict ALWAYS_REJECTS, guarded by isRepeatable + canDiscardWithoutEvaluation)
  replaces the branch by an empty BindingSetAssignment(new scope). Introduced by 6cc97f2503 (GH-6189 "scope-aware FILTER pushdown and UNION pruning").
  No filter is lost that matters: the branch yields no rows. assertSpecificScopeResultBags (original algebra and optimized, with a
  matching named-graph row, plus duplicates variant) is green in the same test.
- Also PinnedFunctionCall -> Prepared (rendering rename, 437fd596ea moved the class to FunctionCall.Prepared).
- changed: QueryPlanRetrievalTest.java expected plan (branch B subtree -> `BindingSetAssignment ([]) (new scope)`, Prepared) + comment.
- evidence: b-m8 red, b-m13 green.
### constructQueryTest, testSubQuery2: undecided
- Diff vs expected is only (a) PinnedFunctionCall -> Prepared (intended, 437fd596ea) and (b) one StatementPattern
  `costEstimate=1.25` -> `2.80` (join `org registeredAddress orgaddress`, same join order/operators/algorithms, store is empty).
- origin/main expects 1.25 and passes. Experiment b-m14: swapping in origin/main's QueryJoinOptimizer.java gives 1.25 (and fixes
  multipleScopesAndFilters2). The same swap with QueryJoinOptimizer from 9eab15f250 (2026-11-28) still gives 2.80 (b-m10), so the change comes
  from the branch's QueryJoinOptimizer divergence from main made before Nov 28 (+~300 lines vs main), not from the Dec 1-3 commits
  (also tried reverting 4b6ccb1760: no effect, b-m11). Cannot name a single commit; needs owner decision whether 2.80 is the intended
  estimate. Not edited.
### multipleScopesAndFilters2: undecided
- Optimized plan: expected `Join (JoinIterator){Filter(new scope) left, BSA[S] right (costEstimate=6.00)}`; actual
  `Join (HashJoinIteration){BSA[S] left, Filter(new scope) right}`; same operators, no filter/condition lost, BSA no longer carries a cost.
  Result bags (assertIndependentBindResultBags) green. With origin/main's QueryJoinOptimizer the test is green (b-m14), so it is the same
  QJO divergence. Whether BSA-first + hash join is wanted (QJO documents "BSA binding a var used elsewhere is placed left") needs owner decision. Not edited.

## Final regression run b-m15 (5 classes): 6 red, all in v2-mem.sorted (constructQueryTest, multipleScopesAndFilters2, testSubQuery2,
MemoryCorrelatedSubqueryTest#version12..., MemoryInitialBindingBindingParityTest [1],[13]). No production files changed.

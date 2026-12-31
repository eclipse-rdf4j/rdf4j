# Agent e status

Baseline: agentrun tag `e-run1` (3 classes, 7 red). After changes: `e-run4` (1 red, the undecided one).

## Common root cause (5 tests): defect in QueryJoinOptimizer.hasUnsafeExtensionReorder

`QueryJoinOptimizer.java` `hasUnsafeExtensionReorder` (added in commit 4b2a72bc4c, 2026-11-04) refused to hoist a
BIND whenever a sibling join argument may produce, observe or retain a name the BIND writes. For
`VALUES ?a {..} BIND(?a AS ?b) ?x :cheap ?y . ?s :q ?b` the sibling `?s :q ?b` mentions `?b`, so the whole join group
kept its lexical order and the BIND output was never treated as bound (cheap pattern first, no cost opportunity).
Three over-approximations made it fire on every BIND that is later consumed:
1. the BIND's observation domain (`reads`) contains its own written name (ExtensionElem name);
2. the sibling's observation domain contains every Var, including `?b`;
3. a sibling that follows the BIND in the Join retains the BIND's own outputs as inputs (`retainedInputNames`).

Fix (one method, QueryJoinOptimizer.java ~line 967): for a sibling that lexically FOLLOWS the BIND and is not itself
an Extension, sharing a written name only means "joins on it" (the BIND stays first as a priority argument, so the
sibling gets the BIND output injected, exactly as in the original left-to-right order). For such siblings the written
names are removed from `reads`, the write/observation overlap checks are skipped, and the BIND's own possible outputs
are removed from the sibling's retained inputs. Siblings that PRECEDE the BIND, other Extensions, and any real read of
a sibling's output keep the old conservative refusal.

### computedBindOutputCanBeMissedAsAConnectedCostOpportunity [1], [2]
- classification: defect (the test asserts the good plan q-before-cheap and optimized work <= ideal work; the name
  "CanBeMissed" is historical, the assertion is strict)
- evidence: `e-run1` red (optimized > ideal), `e-run4` green. Test not modified.

### directBindOutputRemainsConnectedAsTheControlCase
- classification: defect, same root cause. Evidence: `e-run1` red (["urn:cheap","urn:q"]), `e-run4` green. Not modified.

### standardPipelineUsesStatementProducedIsIriAsTotalBindCostOpportunity
- classification: defect, same root cause. Evidence: `e-run1` red, `e-run4` green. Not modified.

### crossJoinMergeJoinDisabledWhenBindBoundVar (MergeJoinBoundVarsTest)
- classification: defect, same root cause (`BIND(<urn:t1> AS ?t)` + sibling `?t :q ?o`: the group was left unreordered so
  the q/r join the test looks for was never built). Evidence: `e-run1` red, `e-run4` green. Test not modified.

## positiveLengthPathExportsItsIntermediateBindingWhenTheEvaluatorDoes
- classification: outdated test
- cause: `QueryAlgebraBindingAnalysis.java` ~line 1377 (ArbitraryLengthPath): since commit 4b2a72bc4c (2026-11-04,
  "fixes") a positive-length path guarantees only its endpoints (inner variables stay in `mayOutput`), because
  PathIteration rewrites the path expression for each expansion step. The test (from a7eb18ba25, 2026-09-20) still
  asserted the earlier "all inner bindings guaranteed".
- change: test now asserts `guaranteedOutput == {start, end}` (exact) with a comment; `mayOutput` assertion and the
  evaluator assertions are unchanged. File: QueryJoinOptimizerAdversarialTest.java (~line 150).
- evidence: `e-run1` red, `e-run4` green. Caveat: I did not prove with a multi-hop run that an inner variable is
  really missing from some row; the evidence is the analysis code comment and the commit.

## queryJoinAlonePreservesMarkedExistsInputs
- classification: undecided
- finding: the join group is `Join(Filter[scope change](BSA, EXISTS{x=inside}), Extension(x=outside))`. The Extension
  writes `x`, and the Filter's observation domain (TupleExprs.bindingObservationDomain) contains `x` because it visits
  the Vars inside the EXISTS. The hoist is refused (hasUnsafeExtensionReorder, documented intent: "nor writes a name
  that the sibling may produce"), so the original order stays (Filter left, JoinIterator), which is correct but is not
  what the Sept 2026 test asserts (Extension left, HashJoinIteration). Results equal the raw results (that assertion
  passes).
- why not decided: whether hoisting is allowed depends on whether the scope-change mark on the Filter makes EXISTS
  immune to an injected `x` (the Sept test relied on it). Making the hoist happen again needs the observation domain in
  `TupleExprs` (core/queryalgebra/model) to skip variables inside scope-marked EXISTS, or a soundness argument in
  QJO; that is more than a local one-method change. Rewriting the test to pin the conservative order would pin a
  weakness (like the adversarial tests), so I did not do it.
- evidence: `e-run1`, `e-run4` red.

## Regression check
Tag `e-run5` ran 1469 tests (FilterOptimizerTest, QueryJoinOptimizer*Test, OptimizerBindingAnalysisConsumersTest,
OptimizerInputPreservationTest, StandardQueryOptimizerPipelineTest, UnionScopeChangeOptimizerTest, *Bind*Test,
*Extension*Test and other classes that mention QueryJoinOptimizer): 23 red, every one of them is in `n1-eval.sorted`
(22 pre-existing + the undecided ExistenceScope test). No new red. Not run: the whole module and other modules
(compliance/sparql suites) that exercise BIND reordering.

# Agent c, run c4 (module core/sail/lmdb, native join/path tests), status

Runs (tags): c4-r1 (ZeroLengthValuesOracle, GeneralPath, PropertyPath, ZeroLengthNodeIds), c4-r2..r6, r8 scratch probes
(scratch test deleted again), c4-r7 (LmdbNativeWideQueryTest after rewrite).

## Common root for most of the ~60 reds: the projection boundary preempts the native route
`LmdbNativeAggregateCompiler.compilePhysical` (line ~479) calls `NativeRootPipeline.projectionBoundary` BEFORE any
row-root / aggregate / demotion compile. `needsSemanticProjection` is true when the projected names are not all proved
bound by `NativeBGPOrigin` / `NativeProjectionAuthorityProof` (OPTIONAL names, paths, group blocks with scope change,
...). The root is then `ProjectionBoundary(Choice[sealed native step, semantic])`; when `NativeSealedProjection` refuses
(`nativeSealedProjectionRefusal=PATH_SHAPE | NODE_CLASS:Graph | PLAN_NOT_ROWS | CONDITION_NAME | TOO_MANY_SLOTS`) the
root runs in the ordinary evaluator over native leaves (`NativeProjection(arg=DefaultEvaluationStrategy$$Lambda...)`).
Everything that only the row-root compile reached is therefore never reached for such queries: GeneralPathPlan,
ZeroLengthPathPlan node-domain operator, wide-query capacity/demotion, native LeftJoin replay, wildcard batch on
OPTIONAL/GRAPH shapes. Rows are correct everywhere I looked (parity with generic holds); only the route changed.
Commit: 437fd596ea (NativeBGPOrigin / NativeSealedProjection / generalPathDomain are new there).

## Priority 1: wrong answers
- LmdbNativeZeroLengthValuesOracleTest [43..45] `compound-exists`
  (`VALUES ?s { :missing } FILTER EXISTS { ?s (:p?)+ ?o }`, expected `s=missing`, actual `[]`).
  classification: undecided (semantic decision, NOT an LMDB defect).
  Evidence (c4-r2): MemoryStore and LMDB with native off return `[]` too; `FILTER EXISTS { ?s :p* ?o }` and
  `{ ?s :p? ?o }` return the row; standalone `:missing (:p?)+ ?o` returns the row. So the oracle test is not wrong
  because of the native engine: the generic evaluator (core/queryalgebra, `PathIteration.firstStepContext`, line ~450,
  came in with merge 9c67e95a58, 2026-11-22) deliberately says "a binding captured by EXISTS ... cannot make the first
  nullable step witness a missing graph node". The green `CorrelatedPathIdentityTest` (memory sail) pins the same
  philosophy for `(p?/q?)+` (expects 0 rows for `VALUES ?x {missing} FILTER EXISTS { ?x (p?/q?)+ ?y }`), but has no
  case for `(p?)+` alone. SPARQL 1.1 18.4 (ZeroLengthPath of a term) reads as "match", i.e. the oracle's expectation.
  Needs the owner: either change PathIteration for the single nullable operand, or change the oracle to expect `[]`
  and document the deviation. I changed nothing.

## Priority 2: "forced strategy offered and declined"
- LmdbNativeInnerJoinSweepTest (2): outdated test premise, not a decline bug. classification: undecided/outdated.
  The test says the optimizers leave `Join(Pattern, MINUS-fragment)` and the correlated fragment is swept once.
  c4-r5: the packed planner now plans `Join(left=Minus(...), right=Pattern(outer seed))` (fragment drives, outer
  pattern is the probe side), unforced strategy is `irKernelInterpreted` (Decision 3 offers only irKernel and
  irKernelParallel*), so forcing `batch` at that decision correctly reports "offered and declined". The sweep
  (LEFTJOIN_SWEEP_BUILDS) is not engaged. To keep the test's purpose the fixture must make the planner keep the
  outer pattern first (e.g. make the outer side selective/small and the fragment large) and then assert the sweep
  count. Not done (needs a plan-shape experiment per candidate fixture).
- LmdbNativeExpressionSemanticsDivergenceTest (2):
  * numericComparisonsUseTheDatatypePromotionLattice: c4-r6 shows `?s p ?value FILTER(?value = 16777217)` is now planned as
    `MultiJoin(order=[Values(rows=1) -> Pattern])`, strategy factorizedRows (equality-with-constant folded into an exact
    probe); `batch` is not a candidate, hence the declined error. Not the "batch(hashJoin)" id change (437fd596ea
    keeps matching by base id). Rows are right (1 row). outdated test shape; undecided how to rewrite without losing
    the "native filter batch float promotion" intent (the folded probe does not evaluate the numeric filter natively).
  * nestedTripleComponentExpressionsMatchGenericWithNativeExecution: forced batch works, but
    `nativeSealedProjectionRefusal=CONDITION_NAME` (the condition reads the unbound `?missing` in COALESCE) so the plan is
    `NativeProjection(arg=Lambda)` over `NativeRows(arg=Pattern)` and the assertion
    `nativePhysicalPlan=(SealedProjection\()?NativeRows\(arg=Filter` fails. Boundary route (see top), rows correct.
    undecided (route pinned by the test is gone on purpose; the test then no longer exercises native expression
    evaluation for these filters).

## Per class
- LmdbNativeWideQueryTest (4): outdated test (boundary route), 2 fixed, 2 undecided.
  * genuinelyWideQueryStaysHostedUnderTheDocumentedPolicy, sixtyOneLiveSlotsUseOnlyCapacityOutcome: FIXED. The queries
    bound their names through OPTIONAL arms, which makes the projection a semantic boundary (ordinary evaluator, no
    native slot capacity consumed, `NativeProjection(Lambda)` in the explain). Rewrote `genuinelyWideQuery` /
    `boundaryQuery` to use required patterns (same number of live names) and added one resource with p0..p63 to the
    fixture so the result stays 1 row. Same assertions. Red before: c4 baseline lb-c*; green after: c4-r7
    (tests=5, failures=2, the two below).
  * internalHeavyQueryDemotesToNativeHybrid, internalHeavyQueryWithoutIslandsStaysHostedAndCorrect: undecided /
    probable defect-by-design. c4-r8: `?s` is guaranteed but the 24 scope-changing `{ ... FILTER }` blocks give
    `needsSemanticProjection` true, sealed refuses `TOO_MANY_SLOTS`, so the root is `ProjectionBoundary` over per-block
    native islands; WIDE_QUERY_DEMOTIONS / HOSTED_GENERIC are never reached. Test text (internal-only names must not cost
    the root) is still a sensible requirement; fix would be in `compilePhysical` (try demotion/hosted accounting before
    or when the boundary's sealed attempt refuses TOO_MANY_SLOTS): design decision, not done.
- LmdbNativeGeneralPathTest (5), LmdbNativePropertyPathTest (1), LmdbNativeZeroLengthNodeIdsTest (5): undecided, same
  root. Rows equal generic. c4-r4: `<a> ((p/q)+/r)+` with ORDER BY still engages GeneralPathPlan (sealed accepts), but
  `((p/q)?/r)+` (zero-or-one inside closure), `((p/q)+/!p)+` (NPS inside closure), `GRAPH <g> { ... }`
  (`NODE_CLASS:Graph`), and the sub-select wrapper (`PLAN_NOT_ROWS`) are refused by the sealed projection
  (`PATH_SHAPE` etc., NativeSealedProjection.generalPathDomain / pathDomain) and the boundary then evaluates the path
  with `PathIteration` over native leaves, so `GeneralPathPlan.ENGAGED` / `ZeroLengthPathPlan.NODE_DOMAIN_OPENS` do not
  move. NodeIds tests need the zero-length node-domain operator for `?s p? ?o FILTER(..)`, aggregates, alias projection:
  sealed deliberately refuses two-variable zero-length (comment in `pathDomain` cites LmdbNativeContextSelectionContractTest),
  and the row-root compile that could have run it is preempted. Decision needed: let the boundary fall through to the
  row-root compile when the sealed attempt refuses a path shape (restores these tests as written), or declare the
  ordinary route final and rewrite 11 tests to pin `ProjectionBoundary` (loses coverage of the native path operators).
  PropertyPath test: the GRAPH-constant query refuses `NODE_CLASS:Graph` and no bidirectional-search telemetry exists.
- LmdbNativeLeftJoinCursorTest (2): boundary again (OPTIONAL-nullable `?tag`); the replay-enabled run with IR tiers off
  never reaches the native LeftJoin cursor, `LEFTJOIN_REPLAY_MATERIALIZATIONS` stays flat. Also related to
  26f0bc9757 / default adjacency tiers. undecided (not reproduced further).
- LmdbNativeHashScanFallbackBoundTest (2): the message shows `ProjectionBoundary[arg=Choice[nativeStep=NativeRowsStep,
  semantic=NativeBindingSetProjectionStep]...` where the test's `measure` expects another step class: wrapper change from
  437fd596ea (known on purpose). outdated, not rewritten yet.
- LmdbNativeAliasJoinWorkTest (6), LmdbNativeAliasJoinEncounterOrderTest (4), LmdbNativeScanBackedHashBuildParityTest (6),
  LmdbNativeAndUnknownBindingContractTest (5), LmdbNativeInteriorIslandTest (8), LmdbNativeWildcardPredicateBatchTest (4),
  LmdbNativeHashJoinBatchTest (2), LmdbNativeLeftJoinFilterRewriteTest (1), LmdbNativeIslandPostureTest (1),
  LmdbNativeZeroLengthNodeIds (above): undecided, not investigated beyond reading the saved messages. Messages group into
  (a) `NativeProjection(arg=Lambda)` / `ProjectionBoundary[...]` renderings where a native plan is expected
  (AliasJoinWork directBoundObject, AliasJoinEncounterOrder volatile*, WideQuery, HashScan, IslandPosture),
  (b) counters that did not move because the boundary preempted the route (InteriorIsland hand-bag/hoist, LeftJoinFilterRewrite
  triangle seed, ScanBacked hash build refusal "real statistics retain the hash plan"),
  (c) one-per-input-row lookup counts / near-linear work (a08727c366, AliasJoinWork union) and WCOJ order (0b1b481833)
  candidates, (d) `native full ROW ==> expected 1.0 but was 0.x` in AndUnknownBindingContract (looks like a real numeric
  assertion; not looked at).

## Files changed
- core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeWideQueryTest.java (2 tests fixed)
No production files changed.

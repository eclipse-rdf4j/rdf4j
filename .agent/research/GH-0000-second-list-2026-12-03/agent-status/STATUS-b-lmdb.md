# Agent b: core/sail/lmdb evaluation, OPTIONAL "owner" tests (65 red)

## One shared mechanism

All five classes assert that an OPTIONAL under a Projection runs on a native physical plan (the sealed projection
`NativeSealedProjection`, plan text `SealedProjection(NativeRows(... LeftJoin(...)))`), not on the semantic projection
boundary (`NativeRootPipeline.projectionBoundary`, path `nativeProjectionBoundary`, plan
`NativeProjection(arg=<generic step>)`). The rows are right in every case (the tests compare with the ordinary
evaluator first). The sealed proof refuses the body, the boundary runs it on the generic evaluator, and the test's
`composedOwner` / `executedComposedOwner` / telemetry check finds no native owner. The refusal reason is published
as the planned metric `nativeSealedProjectionRefusal` (read it with `node.getStringMetricPlanned(
LmdbNativeExplain.SEALED_REFUSAL)`).

There is no single cause, there are four distinct refusals. History: these tests were already red on 2026-11-17
(`.agent/research/GH-0000-phase1-continuation-2026-11-09/postmerge-2026-11-17/other.txt`, same messages), so they
are not regressions of `437fd596ea` (2026-12-01) or of the 11-28 / 12-02 merges. The 11-16 boundary census
(`triage-families/a3-boundary-census/per_class_table.tsv`) shows `LmdbNativeLexicalOptionalConditionTest` 13 red with
the boundary on and 0 red with it off (boundary-caused); the other four classes are red both ways.
`.agent/execplans/GH-0000-native-engine-exact-origin.md` ("Validation and Acceptance" 2) lists
NativeCompositeOriginBoundaryTest, NativePureUnionVisibilityBoundaryTest, NativeProjectionOrderTieBoundaryTest as
contract classes that must be green.

## Per group

### 1. NativePureUnionVisibilityBoundaryTest (28) and NativeCompositeOriginBoundaryTest union shapes (8 of 12)
- classification: defect (admission gap), fixed in production, needs owner confirmation (one condition changed)
- root cause: `NativeSealedProjection.java` (plainBody, `scopeFreeNode`, ~line 1027): a node that carries the
  parser's group-scope flag (every `{ A } UNION { B }`, every group arm, plus the model "MARKED" cases) is refused with
  `SCOPE_CHANGE:Union|LeftJoin` unless `storeIds` is true. `storeIds` needs `source.idSpace() instanceof ValueStore`
  with canonical encodings. These tests use `LmdbNativeRepeatedStatementTermRoleTest.MemorySource` (idSpace is the
  source itself), so `storeIds` is false and exactly the marked/parsed shapes fail (cases 1-20, 25-28, 33-36 of
  PureUnion; the un-marked MODEL_IN / MODEL_OUT shapes were already green). Before `437fd596ea` every flagged node was
  refused; that commit lifted the refusal for real dictionaries only. The code's own comment gives no reason why the
  flag's harmlessness would depend on the dictionary (it argues from the per-condition name checks, which are
  dictionary independent; the object-only join-key rule that really needs canonical ids keeps its own `!storeIds`
  refusal).
- change: `scopeFreeNode` no longer requires `storeIds` (comment rewritten). File:
  `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeSealedProjection.java`.
- evidence: before: `lb-c*-reports` (28 + 12 red, message `actual nonfallback sealed OPTIONAL owner...`); probe run
  `b-x1` showed `refusal=SCOPE_CHANGE:Union` for union-inside-optional and optional-inside-union on the fixture
  source and `SealedProjection(NativeRows(arg=LeftJoin(...)))` for the plain OPTIONAL; after: run `b-x2` (and `b-x3`)
  PureUnion 0 red, Composite 4 red (only the full-q11 cases), no class outside `lb.fail` red (compared with
  `comm -23`). Because the tests compare the rows with the ordinary evaluator before asserting the owner, the 36 cases
  are also a row-equality differential for the newly admitted shapes. Risk to review: this widens sealed admission
  for production stores whose dictionary is not canonical (old format / non-canonical language tags), which keep the
  own-origin check and the join-key refusal but now accept flagged groups.

### 2. NativeCompositeOriginBoundaryTest full-catalog-q11 (4) and NativeProjectionOrderTieBoundaryTest (6)
- classification: undecided (feature gap; owner decision)
- root cause: the body has an `Order` node BELOW the Projection (q11's ORDER BY; the tie test's "inner order" cases:
  `Projection(Order(LeftJoin))`). The sealed proof refuses it with `NODE_CLASS:Order` (`b-x1` full-q11 probe:
  `refusal=NODE_CLASS:Order`); `NativeSealedProjection.absorbableModifiers` only handles an ORDER/slice ABOVE the
  Projection. `NativeSealedShapeMatrixTest` pins `order: by a variable the projection drops -> NODE_CLASS:Order`
  as the current contract, and the exec plan `native-composed-optional-projection-v3-2026-11-02.md` says
  "Raw full-q11/ORDER ... admission remains open". The tie test additionally asserts the tie order of the inner ORDER
  (full source mapping before Projection), which a sealed row step would have to reproduce.
- proposal: admit an Order directly below the Projection in the sealed body (keys = plain variables the body binds,
  sort in the row step with the ordinary comparator and the same tie rule as `RowProjection.compareTied`), then update
  the matrix rows 138-139 as appropriate. Estimate: 150-300 lines and a design decision on tie semantics. Not built.
- evidence: runs `b-x2`/`b-x3` show these 10 still red with the production change in place (same message).

### 3. LmdbNativeLexicalOptionalConditionTest (13)
- classification: undecided (defect: native route silently lost, boundary-caused; fix needs a proof)
- root cause: the right operand is a sub-select (or EXISTS / function condition), so the OPTIONAL compiles to a
  `LeftJoinPlan` with `lexicalSharedSlots` / `lexicalCondition` (renders `LexicalHashLeftJoin`). Under the
  semantic boundary that LeftJoin runs on `HashJoinIteration`. The sealed proof refuses it: `PLAN_OPTIONAL`
  (`NativeSealedProjection.java:1844`, "shared-input hide/restore protocol has no completed-cell/trail proof"),
  `PLAN_RECIPE` (line 1719: a lexical condition lives on the LeftJoinPlan, not as a right FilterPlan, so the
  condition count never matches), `EXPRESSION_CLASS:Prepared` (pinned FunctionCall in the condition, line 709) and
  `CONDITION_NAME` (condition reads a name neither operand produces). Telemetry in the saved failure message shows
  `nativeSealedProjectionRefusal=...`, `nativeExecutionPath=nativeProjectionBoundary`. `sealed-shape-matrix.tsv`
  rows 118, 124 (`subselect: inside an optional -> PLAN_OPTIONAL`) and 36 (`exists in an optional condition ->
  PLAN_RECIPE`) pin the refusals as the current state, but the 11-16 census shows these 13 were green with the
  boundary off, i.e. the boundary turned a native OPTIONAL into a generic one. Results stay correct.
- proposal: teach the sealed proof the independent-materialization LeftJoin (lexicalSharedSlots, no problem slots):
  count `lexicalCondition` as the condition in the recipe check, allow the node in the physical walk, and prove that
  `LexicalLeftJoinCursor` restores the entry mapping (it already has `row.view` restore marks). Plus condition
  admission for pinned function calls. Estimate 200+ lines with a correctness proof; not built.
- evidence: baseline lb-c2 xml (refusals per case: PLAN_RECIPE x9, EXPRESSION_CLASS:Prepared x2, CONDITION_NAME,
  EXPRESSION_CLASS:Exists).

### 4. NativeLexicalOptionalNullDomainTest (6)
- classification: undecided (likely outdated premise or missing feature; same census: red with the boundary on AND
  off, so not boundary-caused)
- root cause: `LmdbNativeAggregateCompiler.tryCompile(Group(LeftJoin(...)))` returns null (`assertInstanceOf
  NativeGroupStep`, test line 105) because `NativeContextSelection.supports` (`NativeContextSelection.java:193-199`)
  refuses a raw StatementPattern with a context variable (`marker`) when the context has no dataset selecting graphs
  ("a runtime value needs RDF membership before normalization ... aliases/absence need a two-branch selector"; only a
  guarded GRAPH selector is allowed). Probe `b-x1`: Group over a pattern with a context variable -> null, same shapes
  without context variable -> `NativeGroupStep` (also with LeftJoin pattern/Union(pattern, sub-select unit)).
  The fixture's premise (a raw default-scope pattern binding the default-graph marker) is exactly what that rule
  refuses on purpose, and GRAPH is now a `Graph` node. Rewriting the test needs a native-supported way to produce
  the null marker; not found in the time box.
- evidence: probe `b-x1` lines `PROBE left only ctx -> NULL`, `PROBE left only noctx -> NativeGroupStep`.

## Housekeeping
- The scratch probe test I used (`ScratchBProbeTest`) is deleted. Tags b-run1/b-run2 existed from an earlier agent b
  (stale `.count` files); mine are `b-x1`, `b-x2`, `b-x3`.
- Only production file changed: NativeSealedProjection.java (one boolean, one comment).

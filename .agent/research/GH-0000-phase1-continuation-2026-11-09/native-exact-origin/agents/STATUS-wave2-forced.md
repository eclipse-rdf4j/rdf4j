# Wave 2, package E: "no-fusion-opportunity" family

The brief's family of 70 reds is really two different things (counted from the surefire XML of my first run,
message text searched for `could not be forced` vs only `no-fusion-opportunity`):

- 45 cases THROW `LMDB execution strategy '...' could not be forced at row/join dispatch`: ServiceQueryCompleteness 36,
  ScopeAndValues 2, GeneratedQueryCoverage 2, ExpressionDivergence 1, plus MedicalQ0 1, PackedFtreeWitness 1, InnerJoinSweep 2.
- 30 cases (KeyedSubqueryJoin 9, QueryExplanation 4, InteriorIsland 4, ExpressionDivergence 3, AliasJoinWork 2, Lateral 2,
  TypeMatrixCensus 2, PackedSort 1, WideQuery 1, WildcardBatch 1, OrderedDistinct 1) do NOT throw: the words
  `no-fusion-opportunity` are only a decline note inside the explain text the assertion prints. They fail on an
  assertion about the plan (for example expected path `keyedSubqueryJoin(...)`, got `batch`).
  Their planned metric `nativeSealedProjectionRefusal` (quoted below) names the gate.

## Table

| class#case | cause | verdict | evidence |
|---|---|---|---|
| ServiceQueryCompleteness `rows-*` (34) and `*-service-*` (36 thrown in total) | C1 | ORIGIN-MACHINERY (error part: partly fixed by C2) | `DBGS refusal=NODE_CLASS:Service` for every SERVICE root; stack goes ServiceJoinIterator -> NativeRowsIteration; leaf expr = single `StatementPattern ?s :p ?k` |
| ScopeAndValues arbitraryLengthPath..., nestedUnionOptionalFilters... | C2 | REGRESSION (fixed) | thrown on single StatementPattern leaf; green after fix.patch |
| GeneratedQueryCoverage optionalPreservesMultiplicity... (+ one more) | C2 | REGRESSION (fixed) | same |
| ServiceQueryCompleteness rows-limit-zero (2) | C2 | fixed | |
| ExpressionDivergence numericComparisons... | C3 | UNKNOWN / different cause | forced `batch` declined `cursor-unavailable`, not fusion; not touched |
| AliasJoinWork (2), others thrown with `irKernelWildcard`/`batch` declines | C3 | different cause (declines are `No eligible wildcard-view input`, `cursor-unavailable`) | not touched |
| KeyedSubqueryJoin 8 + TypeMatrixCensus 2 | C4 | ORIGIN-MACHINERY | `nativeSealedProjectionRefusal=NODE_CLASS:Group` (aggregate sub-select) |
| KeyedSubqueryJoin 1, QueryExplanation 1, AliasJoinWork 2 | C4 | ORIGIN-MACHINERY | `SCOPE_CHANGE:Union` |
| LateralDifferential 2 | C4 | ORIGIN-MACHINERY | `SCOPE_CHANGE:Lateral` |
| InteriorIsland 2 / 2 | C4 | ORIGIN-MACHINERY | `NODE_CLASS:SingletonSet`, `PLAN_NODE_CLASS:Carrier` |
| WideQuery 1 | C4 | ORIGIN-MACHINERY | `TOO_MANY_SLOTS` |
| WildcardPredicateBatch 1 | C4 | ORIGIN-MACHINERY | `PLAN_OUTPUT` |
| ExpressionDivergence 1 | C4 | ORIGIN-MACHINERY | `CONDITION_NAME` |
| PackedSort 1, QueryExplanation 3, ExpressionDivergence 2, OrderedDistinct 1 | C5 | UNKNOWN | refusal metric `none` (not sealed-gate related); not investigated |
| GeneratedQueryCoverage everyLocalGeneratedTupleQuery... | - | FLAKY | passes 2 of 3 with fix (one fail = `QueryInterruptedException: Query evaluation was cancelled` at varying generated index) |

## C1 Root cause (ServiceQueryCompleteness `rows-*`)

Main compiles the root `SELECT ?s ?k ?v WHERE { ?s :p ?k . SERVICE <remote> { ... } }` as ONE native plan:
`LmdbNativeAggregatePlannerBase.island(...)` (l.1433) turns the SERVICE into a `GenericEvalPlan`, an unknown plan kind, and
`LmdbNativeKernelExecution.scanCount` (l.1432) counts an unknown plan kind as 2 ("assume it is worth fusing"), so
`hasFusionOpportunity` is true and the forced kernel binds (the test asserts `COMPILED_BINDS` grew).
On the branch such a root is a `Projection` with a non-trivial body, so `NativeRootPipeline.projectionBoundary`
(NativeRootPipeline.java:132) hosts the body in the ordinary evaluator over native leaves
(`EvaluationScopedSubtree` + `exactOriginView`). The sealed attempt (`NativeSealedProjection.tryCompile`, which would
give one native plan) refuses with `NODE_CLASS:Service` (printed for every `rows-*` query by a temporary print in
`tryCompile`; second refusal for the sheet is `NODE_CLASS:SingletonSet`, `PATTERN_SHAPE:LmdbValueVar` for an
arbitrary-length-path one). So the local left operand `?s :p ?k` is compiled as a lone `NativeRowsStep` leaf
(exception is raised on the LOCAL side: stack `ServiceJoinIterator.handleBindings -> NativeResultSteps$MappedBindings ->
NativeRowsIteration.initialize -> NativeRowsStep.openUnorderedInput(LmdbNativeRowStep.java:1781) ->
LmdbNativeDispatchLoop.forcedUnavailable`; the remote endpoint is a StrictEvaluationStrategy store, never native).
`aggregate=true` variants stay green because aggregate roots do not take the boundary.
Verified by experiment (debug print of expression and stack at `forcedUnavailable`, and of the sealed refusal). Main was
reasoned from its code, not run.

Why not fixed: making the kernel bind needs the sealed projection to admit a SERVICE island and publish the origin
facts of its rows (rule table row for SERVICE; the physical proof refuses `GenericEvalPlan` as a closed leaf,
NativeSealedProjection.java closedLeaf l.1362). That is origin-machinery work (new rule + `NativeSealedShapeMatrixTest`
shapes), not small. Until then the 34 rows-* cases cannot satisfy their own assertion "must actually bind the requested
kernel tier"; with fix C2 they now fail on that assertion with correct rows instead of throwing.

## C2 Fix (REGRESSION: one-scan interior leaf made a forced strategy fatal)

A strategy forced for the query names the ROOT plan's operator. An interior leaf hosted by the boundary
(`LmdbNativeEvaluationStrategy.requireExactOrigins` view) is not the root plan; before the boundary existed it was part of a
fusable root plan. Fix (fix.patch, +~30 lines, no origin-fact semantics touched):
- `LmdbNativeEvaluationStrategy.hostsInteriorLeaves()`;
- `LmdbNativeDispatchLoop.advisoryForcing(boolean)`: a ROW decision that declines the forced strategy returns null instead
  of throwing;
- `NativeRowsStep.openUnorderedInput`: when the step is an interior leaf and the forced strategy was declined, dispatch again
  under the engine's own selection. The forced strategy is still honoured whenever it is admitted.
Root plans keep the mandatory behaviour: `LmdbNativeAggregateDemandTest#physicalLengthConsumerCannotSilentlyIgnoreItsForcedRoute`
green before and after (both parameters).

Results (before -> after, red/total, same 14 classes, one run each):
Service 42->40, ScopeAndValues 3->1, GeneratedQueryCoverage 4->3 (2 green, 1 flaky red), all others unchanged.
Guard classes (AggregateDemand, VariablePredicateKernel, DeepOptionalStrategy, DistinctKernelArbitration, BatchExecution,
MergeJoin, PackedAlgebra, KernelExistsIntersect, PrefixRunQuery, ParallelPipelines, FactorizedTail, FactorizedAdjacencyMemo,
PrimitiveGrouping): 24 -> 20 reds, none turned red (PackedAlgebra -3 and KernelExistsIntersect -1 turned green; I did not
investigate whether that is the fix or timing).

## C4 gates (30 text-only cases)

Each is the sealed gate quoted in the table; none involves forcing. Main runs these as one native root; the branch hosts
them in the boundary. Required for a native plan: the sealed rule table would have to admit aggregate sub-select (Group),
UNION scope change, LATERAL, SingletonSet, Carrier plans, >60 slots, and prove their origin facts. Not attempted.

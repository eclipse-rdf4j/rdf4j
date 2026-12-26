# WP-C status (partial; machine load average was ~110 so runs took 3-10 min each)

No production or test change is proposed in fix.patch / tests.patch (both empty). All debugging edits were removed;
the worktree equals its starting state (only the pre-existing NativeSealedProjection changes remain).

| class#case | cause | verdict | evidence |
|---|---|---|---|
| QueryExplanation rowOrOfEquals, aggregateOrOfEquals, exactDomainDriveSurvivesNullRejectedOptionalJoin, exactValuesTelemetryExcludesMissingIds, telemetryExplanationCountsExactValuesMatches..., telemetryExplanationSeparatesExactValuesProbes... (6) | C1 | REGRESSION (cause is in core/queryalgebra, not fixable inside core/sail/lmdb) | experiment: all 6 flip green when the lmdb gate is relaxed (see below) |
| QueryExplanation exactDomainDriveSurvivesMinus | C2 | ORIGIN-MACHINERY (+C1) | DBGCP: root QueryRoot -> `projectionBoundary` returned a step (`needsSemanticProjection` true), Minus runs in the generic evaluator with native leaves; still red with C1 relaxed |
| LeftJoinFilterRewrite boundFilterCompilesAsInnerJoin, nameFilteredTriangleCompilesAsInnerJoin | C3 | OUTDATED-TEST | rewrite moved to the shared optimizer (see below) |
| LeftJoinFilterRewrite topLevelLiteralEqualityDisjunctionFoldsIntoExactProbes, triangleSeedsFromExactNameProbes | C1 + C3b | REGRESSION (C1) / counter is also stale (C3b) | the fold only runs through the exact-VALUES path, which does not increment FILTER_INTO_PATTERN_PUSHDOWNS; still red after relaxing the gate |
| ZeroLengthNodeIds selectProjection..., aggregates..., filtersAndSubqueries..., packedCount..., seededOverlappingGraphMatrix... ; ZeroLengthBindingMembership compoundBothBound... | C4 | UNKNOWN (partly ORIGIN-MACHINERY) | see below |
| AliasJoinWork (6), AliasJoinEncounterOrder (2), InteriorIsland (3), ValuesFilterFoldShapes (2), ServiceQueryCompleteness (8), GeneralPath, OrderedDistinct, PathPlanner, PropertyPath | - | NOT INVESTIGATED | baseline run only (251 tests: 39 failures, 1 error in those 8 classes) |

## C1 - planner-made finite VALUES loses the "exact values" marker
Root cause: `core/queryalgebra/.../FilterInValuesOptimizer.java` (branch) no longer introduces a leading VALUES anchor
(branch comment: "A new leading VALUES row would become a local binding ... The original FILTER remains
authoritative"), and `setLongMetricPlanned(OPTIMIZER_EXACT_VALUES, 1L)` was dropped with it (main: lines 190 and 253).
Nothing else on the branch sets that metric (grep over core/ main sources: only readers remain in lmdb:
`LmdbNativeAggregateValuesCompiler.java:399` (`firstOptimizerExactValuesLeaf`), `:1227`, `LmdbNativeAggregatePatternCompiler.java:839`).
The packed planner now turns `FILTER(?x = a || ?x = b)` into `Join(BindingSetAssignment{distinct rows}, pattern...)`
(rule `packed-finite-filter-values`, `PackedPlanMaterializer.bindingSetAssignment`, `PackedLogicalRuleProgram.finiteDomainTermIdentitySafe`),
but the materialised BSA carries no `optimizer.exactValues` metric (printed BSA metrics: only plannedCost*/plannedEstimateSource=finite-values).
So `compileJoinWithOptimizerExactValues` (which on main folds the VALUES into `MultiValuePatternPlan` = `ExactDomainDrive`,
and flags `SlotPlan.values(..., exact=true)` for the exact-VALUES telemetry) never fires; the native plan is
`MultiJoin(Values(rows=2) -> Pattern ...)`, i.e. still index probes, but with different plan text/telemetry.
Experiment: temporarily accepted any single-column BSA as exact in `firstOptimizerExactValuesLeaf`:
QueryExplanation 7 failures -> 5 (rowOr, aggregateOr, exactDomainDriveSurvivesNullRejectedOptionalJoin and the 3 exact-VALUES
telemetry cases green; `userAuthoredDuplicateValuesRetainMultiplicityWithoutExactFilterTelemetry` went red, as expected for such a blanket gate).
Proposed fix (NOT applied/verified, outside core/sail/lmdb): in `PackedPlanMaterializer.bindingSetAssignment`, when the source
relation carries `PackedRuleProofs.FINITE_FILTER_VALUES` and the rows are the planner's own distinct, term-identity-safe rows
(not `isOriginalBindingSetRelation`), call `assignment.setLongMetricPlanned(TelemetryMetricNames.OPTIMIZER_EXACT_VALUES, 1L)`.
An lmdb-only alternative would have to treat any distinct single-column BSA as exact, which is not distinguishable from user VALUES.

## C2 - MINUS under the projection boundary
`NativeRootPipeline.needsSemanticProjection` (NativeRootPipeline.java ~190-215) returns true for Projection(Difference(...)) because
`NativeBGPOrigin.of` / `NativeProjectionAuthorityProof.of` give no proof for a Difference, so `projectionBoundary` wraps the argument in
`EvaluationScopedSubtree` (generic evaluation of Minus, native leaves only). Native plan would need an authority proof for Difference
outputs (guaranteed outputs = left operand's).

## C3 - null-rejecting OPTIONAL is rewritten by the optimizer
`LmdbFilterSimplifierOptimizer.java:206` -> new `LmdbNullRejectingOptionalSupport.rewrite` (class does not exist on main;
metric `optimizer.nullRejectingOptionalRewrite`, proof OPTIONAL_NULL_REJECTING_TO_JOIN). The native compiler never sees
Filter(LeftJoin): DBGCT showed only `Filter(Bound(optName), StatementPattern)`; so `LmdbNativeAggregateFilterCompiler.compileLeftJoinFilterAsInnerJoin`
(counter LEFTJOIN_FILTER_INNER_JOIN_REWRITES) is dead for these queries. Result equality assertions in the tests pass; only the counter
assertions fail. Proposed test correction: assert the optimizer metric `optimizer.nullRejectingOptionalRewrite` on the explained
plan (or absence of LeftJoin in the Optimized explanation) instead of the compiler counter; for
`topLevelLiteralEqualityDisjunctionFoldsIntoExactProbes`/`triangleSeedsFromExactNameProbes` assert `ExactDomainDrive(` in the
explanation once C1 is fixed (counter FILTER_INTO_PATTERN_PUSHDOWNS is not incremented by the exact-VALUES fold). Not applied.

## C4 - ZeroLength node-domain service
Findings: (a) with the projection boundary forced off (temp env switch in `needsSemanticProjection`), NodeIds failures 8 -> 5
(earlyClose, graphAndDataset, inferredNodes become green, so those are ORIGIN-MACHINERY); `SELECT ?s ?o` shapes then pass.
(b) The 5 listed cases still fail with boundary off: the failing queries are the ones whose root is Extension/Filter/Group over
`Distinct(Projection(Union(ZeroLengthPath, StatementPattern)))` (e.g. `SELECT (?o AS ?renamed)`). `ZeroLengthPathPlan.open` is never
called for them (temp print absent) and the Telemetry explanation has no `strategy: nestedLoop` line (present for the passing shapes),
although the plan text is `NativeRows(arg=Extension(copies=1, arg=RowDistinctPlan))`. Disabling the factor algebra
(`LmdbNativeFactorAlgebra.enabled`) did not change this. Not root-caused; next hop: which executor runs `ExtensionPlan(RowDistinctPlan(UnionPlan))`
without calling `ZeroLengthPathPlan.open` and without the strategy decision (candidates: batch route via `RowDistinctPlan.openBatch`,
kernel lowering `LmdbNativeKernelLowering:2750`, `NativeSealedProjection`).

## Not done
Alias joins, ServiceQueryCompleteness, InteriorIsland, ValuesFilterFoldShapes and the single cases were only run as a baseline.

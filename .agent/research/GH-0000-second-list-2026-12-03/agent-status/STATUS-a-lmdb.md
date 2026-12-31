# Agent a: lmdb evaluation, five LmdbNative* region/order classes (50 red at start)

## Shared cause (41 cases): ProjectionBoundary wrapper = outdated tests, route retired on purpose
- `NativeRootPipeline.projectionBoundary` (called first in `LmdbNativeAggregateCompiler.compilePhysical`, line ~479) wraps
  a root Projection in `ProjectionBoundary(NativeBindingSetProjectionStep(<body prepared via exactOriginView>))` whenever
  `needsSemanticProjection` holds (NativeRootPipeline.java:207): the body is not a plain pattern join with every
  projected name proved bound. All five fixtures project `?c ?u` (generic VALUES/CONCAT subquery, UNDEF) so the proof fails.
- Introduced 2026-11-04 (`4b2a72bc4c fixes`), body prep extended 2026-12-01 (`437fd596ea`); the tests are unchanged since
  2026-10-23 (`628dc21272`). `main` has none of it. Design is documented and intended:
  `.agent/execplans/GH-0000-native-engine-exact-origin.md` ("Context and Orientation": boundary prepares the argument with
  exactOriginView, "joins, OPTIONAL and the rest run in the ordinary evaluator") and
  `.agent/designs/GH-0000-sealed-projection-rule-table-2026-11-19.md` lines 8-12.
- Rows are NOT wrong: the first agentrun (a-lm1/a-lm2) showed the tests failing only on shape assertions; the
  compiled-body runs (a-lm5) pass the "complete hand bag" row comparisons for 17 of the 25 row checks.
- Consequence for the tests: with a Projection root the body runs in the ordinary evaluator
  (`DefaultEvaluationStrategy$$Lambda` as the boundary argument, a-lm2), so NO NativeRowsStep exists to inspect.
- Fix applied (test-only): new `NativeRowsRootBody` (test package) compiles the body below the identity projection,
  asserts the projection is an identity over exactly the body's result names, and strips `_`-prefixed constant-var names
  from drained/read rows. Applied at the compile sites and in `drain`/`read` of the five classes.

## Result (agentrun a-lm5 / a-lm7)
Green after change (15): all of LmdbNativeUnknownInteriorOrderTest (2), plus in Trailing/Boundary the refusal tests
(aRealLateralFrame..., boundaryNameDependencies...Refuse..., volatile...BoundaryKeepsFullBindings..., alreadyContiguousPrefix...,
nativeDirections[4,6], nativeAssociations[7,8], ...) - see a-lm5.fail for the exact remaining set (35 red).

## Still red (35) - classification
1. `consumerRequest` / `hasAlternatives` / "shared selection" assertions (Trailing: nativeDirections[1,2,3,5],
   trailingContiguous..., sharedBoundaryDemands[1-4]; Boundary: nativeAssociations[1-6], sharedBoundaryDemands[1,2];
   GenericCore: independentGenericProducers[1,2]; Final: all 8): **undecided, needs owner decision.**
   The native alternatives machinery (lexical-vs-optimized graph, consumerRequest derived from the final consumer of the
   Projection) is only reachable through a Projection root that is compiled natively. Compiling the bare body gives
   `consumerRequest == null`; compiling the Projection gives the boundary (ordinary evaluator). So the behaviour these
   tests pin cannot be reached for any projection with an unproved name. Either (a) product decision that the region is
   retired for such roots (then these tests should be rewritten to pin the boundary + exact-origin native leaves, losing the
   alternative-selection coverage, or the coverage moves to a fixture whose names are proved), or (b) defect: needsSemanticProjection
   is too conservative for a generic island whose names are in fact guaranteed (VALUES 1 1, CONCAT). The gap audit
   (.agent/reviews/GH-0000-gap-audit-2026-11-22) lists the same loss ("fallback queries lose join optimisations"). Not decided here.
   Final class additionally reads metrics from the root (OPTIMIZED/LEXICAL) that the boundary route never records
   (assertLexicalNativeOpen -> -1).
2. 7 cases `Expecting Set: [] to contain "c"` (Trailing: completeCoreDependencies[1-5], sharedInnerCarrierSurvivesARefused...;
   GenericCore: leading/interior...MustStay...): **undecided, not LMDB.** The fixture assertion
   `filter.getRequiredInputBindingNames()).contains("c")` (Trailing:639, GenericCore:231) fails inside the test's own setup,
   after `new FilterOptimizer().optimize(root, ...)`: the filter is no longer given `c` as required input when pushed into the
   right arm of Join(boundary, q). Owner is `FilterOptimizer`/`FilterPlacementRules.staticPlacementIntoJoinChild` in
   core/queryalgebra/evaluation (not touched; another agent works there). Likely candidate: the rightPlacement branch in
   `FilterOptimizer.meet(Join)` returning null (bindingsStableAt) or `shouldKeepFilterAtJoin`. Not confirmed.

## Files changed
- NEW core/sail/lmdb/src/test/java/.../evaluation/NativeRowsRootBody.java
- MOD the five LmdbNative*Test classes (compile sites, drain/read name filtering). No production file changed.

## Evidence (tags in scratchpad)
a-lm1: Unknown 2 + GenericCore 4 red, original. a-lm2: ProjectionBoundary unwrapped -> boundary argument is a generic lambda.
a-lm3/a-lm4: body compile, then constant-var leak. a-lm5: 52 run, 35 red (was 50). a-lm7: final confirmation.

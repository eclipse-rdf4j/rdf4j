# Which planner and estimator files can leave PR #5826?

After retiring V8, the branch removed **12 PR-added files** whose last production consumers belonged to earlier planners. The review below identifies further files that lost their producers at the packed and mapped Frontier cutovers, changes to upstream files that have outlived their callers, and retirements that would change query explanations or persistent state. The current LMDB optimizer still enters through `CascadesPlanner`, and the native engine still uses physical planners at open time.

## Scope

The latest code reviewed is `f7f729379760c4462a23a13844254e9faf26a3cb`. GitHub lists 3,591 changed paths against the recorded `develop` base, `3f5ba76532`. The local diff with rename detection gives the same total. Of those paths, 1,016 have identical contents at the same path on upstream `main` at `ea5cd33409`. The original V8 review was at `311e34cfd9`. [PR #5826](https://github.com/eclipse-rdf4j/rdf4j/pull/5826)

This is a source and history review. It traces production entry points, resource loaders, registrations, benchmark controls and tests. The branch has since removed all four groups. The same 57 query-algebra and 47 LMDB cases passed on both sides of the final LEO removal. They cover packed planning, a selected and executed native index, completed-plan feedback, reopening the feedback store and recovery after an interrupted publication. [Implementation and verification](../execplans/GH-0000-retire-lmdb-quad-synopsis-v8.md#follow-up-after-v8-retirement)

## Retirements already on the branch

| Implementation | What happened |
| --- | --- |
| Original experimental sketch planner on main | All 11 production files under query-algebra `evaluation/sketch` are absent, including `SketchBasedJoinEstimator`, `SketchJoinOrderPlanner` and `ParetoJoinMemoPlanner`. The LMDB sketch join optimizer is gone too. [Legacy planner deletion](https://github.com/eclipse-rdf4j/rdf4j/commit/54275179ae) |
| Intermediate branch estimator | The first LMDB Omni implementation and its witness and sampling planner were superseded. [Estimator replacement](https://github.com/eclipse-rdf4j/rdf4j/commit/53cfbf72d0) |
| Object-memo Cascades search | The object memo, old rule loader, and search/costing implementation were removed at the packed cutover. [Packed cutover](https://github.com/eclipse-rdf4j/rdf4j/commit/577e0791cb) |
| First Frontier implementation | The former Frontier sessions, memo and 28 production files under `lmdb/frontier` were removed. The current generation has different readers and builders. [Frontier cleanup](https://github.com/eclipse-rdf4j/rdf4j/commit/d13767b49c) |
| Optional LMDB V8 quad synopsis | The store no longer builds or maintains V8. Existing estimator files stay in place and are ignored. The eight unused `lmdb-compat/v6-pre-domain-*` fixtures were removed. The separate V2 and V4 test resources exercise real store opens and writes in the presence of old files. [V8 retirement](https://github.com/eclipse-rdf4j/rdf4j/commit/311e34cfd9) |

## Twelve retired files and their former callers

All twelve are absent from both the PR base and the compared upstream main. Their retirement kept the packed planner and its actual learning paths in place.

| Group | Exact files | What was removed and what still runs |
| --- | --- | --- |
| Old declarative rules (3) | `join-associate-left.yaml`, `join-associate-right.yaml`, `join-commute.yaml` | The object planner's resource loader was their last consumer. Packed planning uses the Java rule catalog and proof guards. The packed join enumeration and guard tests still run. [Resource directory][rules] · [Packed guard validator][guards] |
| Per-query template cache (2) | `PlanTemplateCache.java`, `PlanTemplateCacheTest.java` | The old connected-join planner was the final user of template lookups. Removing the field and runtime accessor eliminated an allocation from each optimization scope. The cache-identity assertion was removed with the dedicated test. The independent scope-presence check, packed plan cache and pipeline plan cache remain live. [Scope allocation][scope] · [Runtime accessor][runtime] |
| LEO rule steering and candidate ranking (6) | `LeoLearnedEvidenceService.java`, `LeoMemoFeedback.java`, `LeoRuleHint.java`, `LeoPlanRankingAdvice.java`, `LeoPlanCandidate.java`, `LeoPlanRanking.java` | The packed planner had no entry into the old ranking delegates or memo rule hints. The delegates and their exclusive tests were removed. The planning-revision test now records a completed plan, reopens the sidecar and checks that observations accumulate. Physical feedback and the planning-revision cooldown still run. [Types][leo] · [Observation and ranking paths][feedback] · [Planning-revision test][revision-test] · [Failure recovery][failure-test] |
| Object cost-model adjustment (1) | `FeedbackCorrection.java` | Two direct tests were the final callers of `EstimateVector.applyFeedback`. The method and those cases were removed together. Other `EstimateVector` operations and mapped Frontier learning are in use. [EstimateVector][vector] |

**One additional file changes an explain contract.** `RejectedAlternative.java` has no in-tree construction site. The packed adapter passes an empty rejected-alternatives list into `PlanProvenance`. Remove this type with the public record component, formatter and empty explain field if that diagnostic is retired. Keep the populated packed search counters. [Packed adapter][adapter] · [Provenance annotator][annotator]

## Further candidates at the post-retirement head

**Remove the old RDF statistics adapter and its result type together.** `LmdbStatisticsEstimateAdapter.java` and `StatisticsEstimate.java` were added on this PR. The object cost model consumed the old `RdfStatisticsProvider` interface. That interface has since been deleted, but the package-private `LmdbEvaluationStatistics` class retains its three former entry points, `statementPattern`, `multiPatternJoin` and `filter`. No in-tree production call to those signatures was found. They call the adapter or convert its result back to a bag estimate. The packed cost model goes directly to its cost session and estimator runtime. The companion edits are those three methods and the reciprocal `EstimateVector.fromStatistics` and `toStatistics` conversions. Keep `estimateFactorCost`, `BagEstimate` and the packed and scalar costing paths. [Removed provider](https://github.com/eclipse-rdf4j/rdf4j/commit/2a576f28e1) · [Remaining methods][statistics-facade] · [Adapter][statistics-adapter] · [Result type][statistics-result] · [Packed costs][cost]

The affected tests still check real behavior. Port `LmdbEvaluationStatisticsMemoizationTest`, `LmdbFiniteValuesJoinSurfacePlanningTest` and `LmdbTemporalFiniteFilterCostingTest` to the retained estimate or packed-plan entry point. Preserve finite-domain and temporal filter selectivity, scaling with input rows, and provenance where consumed. In `CascadesEstimateVectorTest`, distinguish a round trip exclusive to the retired type from assertions about uncertainty and exact evidence on a live vector. [Finite-values test][finite-test] · [Temporal test][temporal-test] · [Vector tests][vector-test]

**Narrow the statistical part of `BindingProfile` separately.** The only in-tree production caller of `BindingProfile.fromBag` is the constructor of the above result type. It used to attach variables, finite domains, sketches and overlapping populations to an object-memo winner. `PhysicalProperties` still accepts a profile, compares endpoint orientation, and includes that orientation in its execution-contract hash. Its `Builder` and the experimental record also expose that contract. Preserve the property-path endpoint behavior when simplifying this file. `FiniteDomainFact` independently serves `InputBindingContext`. [Binding profile][binding-profile] · [Physical properties][physical-properties] · [Input bindings][input-bindings]

**Retire the first Frontier session's row payloads and calibration metadata.** The six PR-added files are `FrontierPayloadWriter.java`, `FrontierPayloadLease.java`, `FrontierPayloadBlock.java`, `FrontierPayloadStatus.java`, `FrontierPayloadSnapshot.java` and `FrontierExactPayloadSnapshot.java`. A seventh, `EvidenceCalibrationSummary.java`, carried the old session's per-state calibration. The last store producer, `LmdbFrontierPackedCostSession`, wrote rows into the arena, reopened them and supplied calibrations. Its replacement, `LmdbFrontierStatisticsCostSession`, calls `intern(key, summary)` and exports selected state IDs. No in-tree production provider writes row payloads or supplies these calibration objects. Together the seven files account for 1,408 lines before removing the associated methods and fields from the retained arena and bundle. [Former session removal](https://github.com/eclipse-rdf4j/rdf4j/commit/d13767b49c) · [Current export][mapped-session] · [Arena and payload files][arena-package]

Keep the detached summaries, evidence ordinals, guarantees and memory accounting used by packed planning, cache replay and explanations. `PackedOwnedEvidenceReplacementTest` supplies an artificial provider that still writes payloads through the experimental API. Move its cache ownership and invalidation assertions to a provider exporting summaries. `FrontierPayloadContractTest`, `FrontierPayloadStateTest` and `FrontierStateArenaTest` also exercise the old API. Preserve coverage for independently used mask layouts and retained summaries. Mapped LMDB learning has its own calibration path. [Cache ownership test][owned-evidence] · [Arena tests][arena-tests] · [Current store cost session][mapped-session]

**Restore two upstream files to their pre-PR contents.** In `JoinOrderPlanner.java` the only remaining delta is two private `trustedImmutable` constructor paths. Their callers always pass `false` after removal of the trusted factories. Upstream's ordinary defensive copies preserve the public constructors and their behavior. In `FilterConditionCostModel.java` the only delta is public visibility for the class and `conditionCostClass`, formerly needed by `StandardCascadesRules`. The surviving caller is `FilterOptimizer` in the same package. Restoring the original visibility withdraws an unpublished exposure and preserves filter ordering. These changes would take two files out of the PR diff without deleting either upstream file. [Join order API][join-order] · [Filter costs][filter-cost] · [Filter optimizer][filter-optimizer]

**How the review checked indirect uses.** The two built production JARs for LMDB and query-algebra evaluation contained 5,250 RDF4J class files mapped back to 1,600 tracked Java source files, including 548 added on the PR. Following `jdeps -verbose:class -filter:none` references between those sources from every source file that also existed at the PR base reached all but two of the 548. The exceptions were the executable `OptimizerCatalogRenderer` and the LEO package documentation. A class reference can come from a signature or an unused method, as the statistics adapter illustrates. For proposed retirements, the review also checked method calls in production bytecode, source references, tests and the history of the former caller. [Catalog renderer][catalog-renderer] · [Catalog CLI regression][catalog-test]

## Other leftovers inside retained files

- **Misleading benchmark controls.** The `connectedJoin.dphyp` benchmark parameter cannot select an algorithm. It can still partition cached plans because the pipeline includes optimizer properties in its cache key. Remove the parameter and its property round-trip test. Keep the packed DPhyp enumerator. The old connected-join trace reader in the AAS benchmark should read packed diagnostics. The benchmark's explicit strategy-factory comparison still selects real execution paths. [Theme benchmark][theme] · [Pipeline cache signature][pipeline] · [AAS benchmark][aas]
- **Tests targeting a retired planner.** Three methods in the disabled `LmdbThemeQueryRegressionIT` reflectively cast the store's statistics to `JoinOrderPlanner`. Port the Pharma Q2, Pharma Q10 and Library Q9 ordering checks to the packed plan and executed query. Four test setups set `cascades.standardPlanPolicy` with no production reader. A `standardPlanFullAnnotations` test repeats the preceding finite-prefix test once its unused property is removed. Preserve the OPTIONAL, UNION and prefix assertions and the separate exact-search switch. [Theme regression tests][theme-it] · [Optimizer tests][pipeline-test]
- **Runtime and script residue.** `LmdbCascadesOptimizer` always emits `false` for `optimizer.cascadesSkipSketchJoinOrder`. The `leo-shadow-benchmark.sh` wrapper now sends the two live settings, feedback tracking and estimate tracing, to the workload JVM. `NativeBindingSetProjectionStep.isOuterProjection` lost its last caller when the constructor switched to the shared projection helper. [Optimizer metrics][optimizer] · [Benchmark wrapper][wrapper] · [Projection step][projection]
- **Duplicate learning profile in the workload benchmark.** The script launches five named profiles. `shadow-explain` and `observe-only` differ solely in `LeoRolloutProfile.explainEnabled()`, which has no in-tree production reader. The eight accepted names therefore give four effective in-tree behaviors: disabled, observe, correct and enforce the plan lifecycle. Benchmark those four once each. The script tests prove JVM property propagation. They do not demonstrate an explanation difference. [Profile definition][leo-profile] · [Observation, correction and lifecycle consumers][feedback] · [Workload benchmark][workload-wrapper]
- **Older operator-feedback decoders.** `LmdbOperatorFeedbackStats` admits sidecar versions 24 and 25 before branches that handle version 17 and import legacy priors. The writer still emits both 24 and 25. Simplify the unreachable branches and exercise round trips for each emitted format. The separate `.leo` fanout APIs have no external production callers in this tree, but the store still opens and maintains that sidecar. Retiring it would change persistence. [Version admission and writer][feedback]
- **Older shard layout in current Frontier.** The current shard writer emits layout 3. Its reader also accepts layout 2, and a test exercises that path. The branch can drop the older layout under the policy for unpublished formats, but opening such a generation currently succeeds. Verify that an old generation falls back and can rebuild while RDF data remains readable. This concerns the current Frontier shard reader, independently of the retired V8 files. [Shard reader][shard] · [Shard test][shard-test]
- **Internal V8 parameters.** Twelve constructors on the package-private `LmdbSailStore` class and two internal factory methods on `LmdbStore` still take an ignored sketch-enable boolean. Remove it from the internal call chains and test overrides, and rename `beforeSketchProviderPublicationForTest` for the learned providers it now publishes. The public configuration setter for the old enable option predates the PR. The separately named `sketchEstimatorEvidenceMode` still controls whether live filter and operator feedback may use adaptive evidence. [Sail store][sail-store] · [Store factories][store]
- **Build configuration and documentation.** A follow-up removed the six properties for the deleted `sketch.SketchBasedJoinEstimator` from each of Surefire and Failsafe, and corrected the bulk loader’s cache-build description. The optimizer guide, query inventory, storage inventory and test map still describe removed planner classes. Update their descriptions and links. [LMDB POM][pom] · [Bulk loader][bulk] · [Optimizer guide][guide] · [Query inventory][inventory] · [Storage inventory][storage-inventory] · [Test map][test-map]

## Physical planning that still executes

The automatic LMDB pipeline calls `LmdbCascadesOptimizer`, then `CascadesPlanner` calls `PackedCascadesPlanner.optimize`. `LmdbPackedCostModel` opens a mapped Frontier cost session when the reader and statistics qualify. The scalar cost session handles unavailable evidence. The standard pipeline also serves callers that supply generic evaluation statistics. The current Frontier Omni, Count-Min and distinct-count structures participate in these paths. Generic query-algebra and aggregate code also uses sketch types. [Pipeline][pipeline] · [Packed adapter][adapter] · [Cost session selection][cost] · [Factory][factory]

Native execution still admits concrete row and group recipes against the reader, then opens the chosen producer. `LmdbNativeJoinPlans` can refine child order when an enclosing join or OPTIONAL supplies bindings first known during kernel lowering. A future planner unification needs to carry the selected order, legal alternatives and required bindings into lowering, with a fallback when a recipe cannot open. Preserve the correlated and selected-versus-executed tests before removing a native decision point. The existing `JoinOrderPlanner` and `JoinStatsProvider` interfaces also occur on upstream main. [Lowering with bindings][lowering] · [Native admission][native] · [Planner/executor tests][physical-tests]

## Benchmark files that affect PR size

| Files at the reviewed commit | Tracked bytes | Consequence of removal |
| --- | ---: | --- |
| `theme-query-benchmark-results/temp.txt` and `result-latests.txt` | 9,812,333 | No tracked script or test was found reading either dump. The history analyzer reads `results-*.md`. The two text files can be archived separately. [History analyzer][history] |
| 27 timestamped JSON captures under `testsuites/benchmark/src/main/resources/plan/cli/lmdb/` | 39,823,490 | The snapshot CLI discovers JSON dynamically for browse and compare. Archiving them elsewhere removes those runs from the default comparison history unless discovery moves with them. [Snapshot comparator][comparator] |

[rules]: https://github.com/eclipse-rdf4j/rdf4j/tree/311e34cfd9acf9733b594e02a1614d39a7786f07/core/queryalgebra/evaluation/src/main/resources/cascades/rules/standard
[guards]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/packed/PackedRuleGuardValidator.java
[scope]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbEstimatorOptimizationScope.java
[runtime]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbEstimatorRuntime.java
[leo]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/leo/
[feedback]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbOperatorFeedbackStats.java
[revision-test]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbPlanningRevisionVersionTest.java
[sail-store]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbSailStore.java
[store]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStore.java
[failure-test]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbLegacyFeedbackFailureRecoveryTest.java
[vector]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/EstimateVector.java
[adapter]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/CascadesPlanner.java
[annotator]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/CascadesPlanProvenanceAnnotator.java
[theme]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/benchmark/ThemeQueryPlanRunBenchmark.java
[aas]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/benchmark/AASQueriesBenchmark.java
[theme-it]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/benchmark/LmdbThemeQueryRegressionIT.java
[pipeline]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbQueryOptimizerPipeline.java
[pipeline-test]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbOptimizerPipelineTest.java
[optimizer]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbCascadesOptimizer.java
[wrapper]: ../../scripts/leo-shadow-benchmark.sh
[projection]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeBindingSetProjectionStep.java
[shard]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/frontier/FrontierStatisticsShard.java
[shard-test]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/frontier/FrontierStatisticsShardTest.java
[pom]: ../../core/sail/lmdb/pom.xml
[bulk]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/bulk/LmdbBulkLoader.java
[guide]: <../../docs/LMDB Native Query Engine and Adjacency Index/query-optimizer-and-statistics.md>
[inventory]: <../../docs/LMDB Native Query Engine and Adjacency Index/query-inventory.md>
[storage-inventory]: <../../docs/LMDB Native Query Engine and Adjacency Index/storage-inventory.md>
[test-map]: <../../docs/LMDB Native Query Engine and Adjacency Index/query-test-map.md>
[cost]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbPackedCostModel.java
[statistics-facade]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbEvaluationStatistics.java
[statistics-adapter]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStatisticsEstimateAdapter.java
[statistics-result]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/StatisticsEstimate.java
[finite-test]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbFiniteValuesJoinSurfacePlanningTest.java
[temporal-test]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbTemporalFiniteFilterCostingTest.java
[vector-test]: ../../core/queryalgebra/evaluation/src/test/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/CascadesEstimateVectorTest.java
[binding-profile]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/BindingProfile.java
[physical-properties]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/PhysicalProperties.java
[input-bindings]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/InputBindingContext.java
[catalog-renderer]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/OptimizerCatalogRenderer.java
[catalog-test]: ../../core/queryalgebra/evaluation/src/test/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/packed/OptimizerRuleCatalogTest.java
[mapped-session]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbFrontierStatisticsCostSession.java
[arena-package]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cost/
[arena-tests]: ../../core/queryalgebra/evaluation/src/test/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cost/
[owned-evidence]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/packed/PackedOwnedEvidenceReplacementTest.java
[join-order]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/JoinOrderPlanner.java
[filter-cost]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/FilterConditionCostModel.java
[filter-optimizer]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/FilterOptimizer.java
[leo-profile]: ../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/leo/LeoRolloutProfile.java
[workload-wrapper]: ../../scripts/leo-workload-benchmark.sh
[factory]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeEvaluationStrategyFactory.java
[lowering]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeJoinPlans.java
[native]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeEvaluationStrategy.java
[physical-tests]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbUnifiedPhysicalPlanningTest.java
[history]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/benchmark/theme-query-benchmark-results/analyze-theme-query-history.sh
[comparator]: ../../testsuites/benchmark/src/main/java/org/eclipse/rdf4j/benchmark/plan/QueryPlanSnapshotComparator.java

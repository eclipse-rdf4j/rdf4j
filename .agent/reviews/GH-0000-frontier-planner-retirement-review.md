# Which planner and estimator files can leave PR #5826?

At the V8 retirement commit, **12 PR-added files have lost their production purpose**. They belong to four small groups listed below. A thirteenth file can go with an intentional change to query explanations. The current LMDB optimizer still enters through `CascadesPlanner`, and the native engine still uses physical planners at open time.

## Scope

The reviewed tree is `311e34cfd9acf9733b594e02a1614d39a7786f07`. Its diff from the PR's recorded `develop` base, `3f5ba76532`, has 3,600 paths with rename detection enabled. Of those, 1,016 have identical contents at the same path on upstream `main` at `ea5cd33409`. The count is useful when sizing the PR. Identical contents alone say nothing about whether the branch needs a feature. [PR #5826](https://github.com/eclipse-rdf4j/rdf4j/pull/5826)

This is a source and history review. It traces production entry points, resource loaders, registrations, benchmark controls and tests. The branch has since removed the obsolete rule resources, per-query template cache, and object cost-model adjustment. The packed rule, estimate and LMDB execution checks passed. [Implementation and verification](../execplans/GH-0000-retire-lmdb-quad-synopsis-v8.md#follow-up-after-v8-retirement)

## Retirements already on the branch

| Implementation | What happened |
| --- | --- |
| Original experimental sketch planner on main | All 11 production files under query-algebra `evaluation/sketch` are absent, including `SketchBasedJoinEstimator`, `SketchJoinOrderPlanner` and `ParetoJoinMemoPlanner`. The LMDB sketch join optimizer is gone too. [Legacy planner deletion](https://github.com/eclipse-rdf4j/rdf4j/commit/54275179ae) |
| Intermediate branch estimator | The first LMDB Omni implementation and its witness and sampling planner were superseded. [Estimator replacement](https://github.com/eclipse-rdf4j/rdf4j/commit/53cfbf72d0) |
| Object-memo Cascades search | The object memo, old rule loader, and search/costing implementation were removed at the packed cutover. [Packed cutover](https://github.com/eclipse-rdf4j/rdf4j/commit/577e0791cb) |
| First Frontier implementation | The former Frontier sessions, memo and 28 production files under `lmdb/frontier` were removed. The current generation has different readers and builders. [Frontier cleanup](https://github.com/eclipse-rdf4j/rdf4j/commit/d13767b49c) |
| Optional LMDB V8 quad synopsis | The store no longer builds or maintains V8. Existing estimator files stay in place and are ignored. The eight unused `lmdb-compat/v6-pre-domain-*` fixtures were removed. The separate V2 and V4 test resources exercise real store opens and writes in the presence of old files. [V8 retirement](https://github.com/eclipse-rdf4j/rdf4j/commit/311e34cfd9) |

## Twelve files to delete with their remaining references

All twelve are absent from both the PR base and the compared upstream main. For each group, the remaining references identify the accompanying edits.

| Group | Exact files | Why they can go and what to change with them |
| --- | --- | --- |
| Old declarative rules (3) | `join-associate-left.yaml`, `join-associate-right.yaml`, `join-commute.yaml` | The object planner's resource loader was their last consumer. Packed planning uses the Java rule catalog and proof guards. Delete the three resources while preserving join enumeration and guard tests. [Resource directory][rules] · [Packed guard validator][guards] |
| Per-query template cache (2) | `PlanTemplateCache.java`, `PlanTemplateCacheTest.java` | The old connected-join planner was the final user of template lookups. Each optimization scope still allocates the cache. Remove the field, runtime accessor and cache-identity assertion. The independent scope-presence check, packed plan cache and pipeline plan cache remain live. [Scope allocation][scope] · [Runtime accessor][runtime] |
| LEO rule steering and candidate ranking (6) | `LeoLearnedEvidenceService.java`, `LeoMemoFeedback.java`, `LeoRuleHint.java`, `LeoPlanRankingAdvice.java`, `LeoPlanCandidate.java`, `LeoPlanRanking.java` | The remaining runtime methods delegate within this group. No current planner calls the ranking API or consumes the memo rule hints. Remove the delegates and direct API tests. Change the planning-revision test that calls `observePlanCandidate` to use actual selected-plan observation. Preserve the persisted candidate-outcome map, physical feedback, the planning-revision cooldown and the failure-recovery test that exercises that cooldown. [Types][leo] · [Observation and ranking paths][feedback] · [Planning-revision test][revision-test] · [Failure recovery][failure-test] |
| Object cost-model adjustment (1) | `FeedbackCorrection.java` | After the old cost model disappeared, only two cases in `CascadesEstimateVectorTest` invoke `EstimateVector.applyFeedback`. Remove that method and those cases together. Other `EstimateVector` operations and mapped Frontier learning are in use. [EstimateVector][vector] |

**One additional file changes an explain contract.** `RejectedAlternative.java` has no in-tree construction site. The packed adapter passes an empty rejected-alternatives list into `PlanProvenance`. Remove this type with the public record component, formatter and empty explain field if that diagnostic is retired. Keep the populated packed search counters. [Packed adapter][adapter] · [Provenance annotator][annotator]

## Other leftovers inside retained files

- **Misleading benchmark controls.** The `connectedJoin.dphyp` benchmark parameter cannot select an algorithm. It can still partition cached plans because the pipeline includes optimizer properties in its cache key. Remove the parameter and its property round-trip test. Keep the packed DPhyp enumerator. The old connected-join trace reader in the AAS benchmark should read packed diagnostics. The benchmark's explicit strategy-factory comparison still selects real execution paths. [Theme benchmark][theme] · [Pipeline cache signature][pipeline] · [AAS benchmark][aas]
- **Tests targeting a retired planner.** Three methods in the disabled `LmdbThemeQueryRegressionIT` reflectively cast the store's statistics to `JoinOrderPlanner`. Port the Pharma Q2, Pharma Q10 and Library Q9 ordering checks to the packed plan and executed query. Four test setups set `cascades.standardPlanPolicy` with no production reader. A `standardPlanFullAnnotations` test repeats the preceding finite-prefix test once its unused property is removed. Preserve the OPTIONAL, UNION and prefix assertions and the separate exact-search switch. [Theme regression tests][theme-it] · [Optimizer tests][pipeline-test]
- **Runtime and script residue.** `LmdbCascadesOptimizer` always emits `false` for `optimizer.cascadesSkipSketchJoinOrder`. The `leo-shadow-benchmark.sh` wrapper now sends the two live settings, feedback tracking and estimate tracing, to the workload JVM. `NativeBindingSetProjectionStep.isOuterProjection` lost its last caller when the constructor switched to the shared projection helper. [Optimizer metrics][optimizer] · [Benchmark wrapper][wrapper] · [Projection step][projection]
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
[factory]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeEvaluationStrategyFactory.java
[lowering]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeJoinPlans.java
[native]: ../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeEvaluationStrategy.java
[physical-tests]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbUnifiedPhysicalPlanningTest.java
[history]: ../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/benchmark/theme-query-benchmark-results/analyze-theme-query-history.sh
[comparator]: ../../testsuites/benchmark/src/main/java/org/eclipse/rdf4j/benchmark/plan/QueryPlanSnapshotComparator.java

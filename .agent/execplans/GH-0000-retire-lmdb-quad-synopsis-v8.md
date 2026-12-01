# Retire the optional LMDB V8 quad synopsis

Maintain this ExecPlan under .agent/PLANS.md. The starting revision is 437fd596ea on GH-0000-lmdb-predicate-guarantees.

## Purpose and observable behavior

LMDB currently has two statistical populations. Frontier V2 is the admitted, mapped statistics provider for query planning. The optional V8 quad synopsis separately walks statements, persists witnesses and supports some additional estimates. A user opening or writing a store with the old sketch option enabled should now get the normal Frontier planning and storage fallback paths without allocating, building, or persisting a V8 synopsis. Ordinary RDF data, upstream configuration files and independent learned query feedback must remain usable after reopening.

## Progress

- [x] Read the source inventory and identify eight unused v6-pre-domain fixture files.
- [x] Reproduced real V8 construction, configuration activation and template exposure.
- [x] Removed V8 storage, rebuild, query evidence and exclusive cold-filter sampling.
- [x] Migrated retained tests and authenticated benchmark manifests, and removed the eight unused fixture files.
- [x] Verified that old estimator files stay untouched and that retained query behavior is exercised on the final build.
- [x] 2026-12-01. Verified the baseline for the remaining planner retirements.
- [x] 2026-12-01. Removed unused rules, template cache and feedback correction.
- [x] 2026-12-01. Retired disconnected ranking and verified feedback.
- [x] 2026-12-01. Verified rollout profiles and benchmark selections.
- [x] 2026-12-01. Restored the two upstream planner files.
- [x] 2026-12-01. Retired fanout persistence and verified old-file preservation.
- [x] 2026-12-01. Replaced row-payload fixtures with detached summaries.
- [x] 2026-12-01. Removed the object-planner statistics bridge.
- [x] 2026-12-01. Verified combined build and compared individual failures.

## Context and orientation

In core/sail/lmdb, LmdbStore selects whether LmdbSailStore constructs sketch/SketchBasedJoinEstimator, which wraps estimation/LmdbQuadSynopsisService. The store wires mutation notifications, storage ownership, background rebuilds and a filter-sampling observer into this service. Planning consumes its evidence in LmdbStorageEstimatorEvidence, LmdbGraphDistinctAccess and LmdbPropertyPathEstimator. Separate scalar, physical and mapped Frontier sources are used when evidence is absent. The native indexes need the subject, predicate, object and context component identities independently of sketches. EstimatorSidecar and EstimatorPersistenceLocation also serve independent learned evidence.

## Plan of work

First exercise a real store with the upstream opt-in flag and Frontier OFF, verify a successful RDF write and reopen, and show that the old writer still produces V8 state. Also exercise legacy Java and RDF configuration and all eight Workbench repository templates. After the red tests, remove V8-only producers, rebuild work, query hooks, persisted write paths and their dedicated tests. Preserve mainline data ownership, the ordinary source of filter sampling and feedback, and all read/commit/rollback guarantees for these retained systems. Use current mapped evidence or physical/index bounds for dependent estimates. Remove unused options from templates and transfer benchmark setup to the actual Frontier lifecycle. Remove only the eight identified obsolete format-6 test resources, retaining genuine upstream store fixtures that still have consumers.

## Surprises and discoveries

Seven wrapped repository templates offer sketch enablement first. Supplying the old Java or RDF opt-in therefore needs an explicit compatibility behavior. Cold filter samples have one production builder, the optional V8 statement scan. The separate learned filter and budgeted store sampling paths are still active.

The first implementation archived old manifests. The user specified that these experimental files should be ignored on every open and write. Removed that upgrade path and its format-specific assumptions. The acceptance test uses authentic prior bytes so that it exposes any attempt to relocate them.

During the planner follow-up, the existing feedback failure-recovery test failed both its normal and interrupted publications on the starting revision. Its fixture supplies a numeric snapshot epoch, while store-backed statistics require the read source that owns that snapshot. Exercise the original success and failure assertions with a real reader. A direct Java workload also reproduced a missing feedback-tracking setting from the benchmark wrapper, which configured only Maven's launcher.

## Decision log

- Preserve upstream Java configuration signatures which callers may already use. Accept old RDF configuration without enabling or re-exporting V8. New repository forms expose live options.
- Remove unpublished V8 capacity, memory-budget, diagnostic and force-flush APIs. Preserve the upstream readiness signature and its unavailable result. Apply the existing Workbench template field-parity contract to the live Frontier and predicate-guarantee controls on all eight forms.
- Retire the branch-private V8 cold-filter population alongside its sole builder. Avoid a second full statement scan for a removed feature. Preserve runtime-observed and independently sampled filter evidence and its persistence.
- Ignore retired estimator files regardless of their layout or contents. Preserve RDF store data, independent live feedback and its write ownership. No legacy cache migration is needed.

## Concrete steps and acceptance

Use the checkout-local Maven repository. An offline root quick install with formatting skipped and frontend packaging disabled checks Java builds. A focused LMDB verify runs LmdbV8RetirementTest and LmdbStoreConfigFrontierTest. Verify the Workbench templates, store reopening, graph and path estimates, learned filter behavior and existing focused theme regression coverage; run the affected module suites. Run equivalent benchmark cases for EXPLORATION Q6, ANALYTICS Q7/Q8/Q9, and SOCIAL_MEDIA Q7 when representative fixtures are available. Keep raw reports under logs and record failures or discrepancies here.

## Idempotence, interfaces and recovery

The changes are scoped to the current checkout; preserve pre-existing unrelated edits. Open and reopen the same old configuration, check old store bytes remain valid, and ensure a second close/open has identical query results. Keep public upstream signatures where withdrawing them would break existing clients. No new dependencies are required.

## Artifacts and outcomes

Use initial-evidence.txt and logs/v8-retirement/ for validation. The pre-change audit and its path inventory are in logs/pr-5826-retirement-review/. The baseline store and configuration selections each failed because V8 was still active. The eight Workbench template cases all failed before migration. The revised ignore-only test uses a supported native store with an authentic old cache. See red.log and templates-red.log for the original opt-in and templates.


The offline root quick install passed. The final LMDB selection passed all 383 tests in 41 classes, with no skips. It includes rollback, commit, reopen, language-tag rewrites, direct and alternate learned feedback persistence, and the portable partial-write retry case. The 91 Workbench tests, five benchmark-manifest tests, and five Python benchmark-path tests passed. A genuine 98,665,533-byte V8 file retained its pathname, exact modification time and SHA-256 across a real commit and reopen on the final packaged LMDB JAR. The five historical query comparisons matched result bags, order and native execution paths. The broader, earlier comparison had known failures on both revisions. See `logs/v8-retirement/verification.md` for scope and attribution.

## Follow-up after V8 retirement

The December 1 review found twelve files introduced on this branch whose last production consumers belonged to earlier planners. This follow-up starts at `ffb6deff64`. It removes an allocation made for each optimization and the old ways of steering search. The current planner must still enumerate legal joins, cost them, and learn from a completed query. The inventory names the files and their callers. [Retirement review](../reviews/GH-0000-frontier-planner-retirement-review.md)

First remove the three unused YAML resources from `core/queryalgebra/evaluation/src/main/resources/cascades/rules/standard/`. Remove `FeedbackCorrection` and its sole consuming method on `EstimateVector`, along with tests exclusive to the method. In `core/sail/lmdb`, remove `PlanTemplateCache`, its per-query field and accessor, and its dedicated test. Exercise the packed rule catalog and the retained estimate operations. Open and close the LMDB optimization scope and verify that its remaining caches share work within a query and release it afterward.

Next retire the six query-algebra LEO types used to rank hypothetical candidates or prioritize rules in the old search. Trace their delegates and delete the corresponding ranking-only tests and claims in the benchmark wrapper. Migrate the planning-revision test to record a completed plan through the ordinary statistics entry point. Keep selected-plan observations, persistence and the cooldown used by the existing publication-failure regression. Exercise learning before and after reopening the feedback store. Preserve the public shape of query explanations, including the separate rejected-alternative field.

From the repository root, use `python3 .codex/skills/mvnf/scripts/mvnf.py --workspace planner-retirement OptimizerRuleCatalogTest --retain-logs` for packed rules. Use the same runner with `LmdbEvaluationStatisticsMemoizationTest#optimizationScopeOwnsAndReleasesRuntimeCaches`, `CascadesEstimateVectorTest`, `LmdbPlanningRevisionVersionTest` and `LmdbLegacyFeedbackFailureRecoveryTest` for their respective contracts. Keep baseline and final reports in distinct run directories. After the changes, inspect the built query-algebra JAR for the retired resources and classes and run the focused feedback tests against the freshly installed artifacts.

The first follow-up milestone passed the matched 57-test query-algebra selection and the LMDB scope and native result checks. The clean evaluation JAR contains the packed guard and estimate vector and excludes the three old rule resources and the feedback-correction class. The corrected read-authority fixture passed both recovery tests before retiring the ranking API.

The six LEO types and their ranking methods were removed after a second clean 125-module build and matched 57-test query-algebra and 47-test LMDB runs. The separately committed regression at `d9e6f70648` observes completed-plan counts and row/work totals on both sides of a sidecar reopen. Both original failure-recovery assertions passed. The companion change removed two unused capability flags from the rollout profiles. All eight configuration names retained their previous flag values. The ten rollout-profile cases passed and two script tests checked property propagation into real JVMs for the five benchmark selections. A subsequent source review found four effective in-tree behaviors. The optimizer has no reader for the flag that distinguishes `shadow-explain` from `observe-only`. [Profile consumer review](../reviews/GH-0000-frontier-planner-retirement-review.md#other-leftovers-inside-retained-files)

## Post-review planner retirements

Start at `1befe70f25`. Publish each independently verified change to PR #5826. Use isolated checkouts for parallel preparation so that a test run always has a stable source tree. Merge the completed changes into one clean checkout and verify them together. The [retirement review](../reviews/GH-0000-frontier-planner-retirement-review.md#further-candidates-at-the-post-retirement-head) records the former consumers and the active paths that each change must preserve.

1. Restore upstream's defensive copies in `JoinOrderPlanner` and package visibility in `FilterConditionCostModel`. Compare both files with the PR base. In the LMDB and query-algebra modules, port the old statistics-adapter assertions to the scalar and packed estimator entry points, then remove the adapter, its result record and the conversions that served them. Verify finite VALUES, temporal filters, estimate scaling and query-local memoization.
2. In query-algebra's `optimizer/cost` package, remove the six row-payload classes and the calibration summary used by the retired Frontier session. Carry detached summary evidence across cache replacement. Verify state identity, memory limits, ordinals, guarantees and explanation output using the retained representation. Test both a cache hit and invalidation.
3. Retire the standalone LMDB version-7 fanout store and its query-algebra evidence types. Exercise a real store opening, committing and reopening in direct and alternate storage layouts. Demonstrate the old behavior first. Verify that existing fanout files remain untouched, that new stores create none and that live operator and filter feedback persist through ownership and recovery paths.

Build the root with `mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -DskipFrontend=true -Pquick clean install`. Exercise each group with the module's focused tests, then check the installed LMDB and query-algebra JARs for retired classes and the Git diff for the upstream files. Record commands and any failures alongside the outcomes below.

### Implementation and focused results

- `4b6ccb1760` restored `JoinOrderPlanner.java` and `FilterConditionCostModel.java` byte for byte to the PR base. A defensive-copy test mutates the inputs to both public constructors and checks that the plan retains the original data.
- `edb3df532a` removed the five fanout files. All three original regressions failed on the starting build and passed after retirement. They exercise an owned v7 payload in the direct slot, a valid v7 envelope in the alternate slot, and a foreign occupant in the retired slot. The focused suites passed 94 LMDB and 76 query-algebra cases. Five other feedback lifecycle and recovery cases reproduced their original failures on both revisions. `6bba45cb62` added two passing fresh-store tests with a real commit, operator feedback flush and shutdown.
- `cf6a651658` removed the seven row-payload and calibration files. The cache fixture now exports a lineage of summaries. Its budget uses measured admission and publication costs so retaining a second complete bundle evicts evidence from the first. The tests check the stripped plan remains reusable, a warm family hit binds the current query, and the cache can evict and retain entries again. The two cache tests passed with the same fixture on both revisions. The focused suites passed 37 query-algebra and 13 LMDB cases.
- `e59d74be3b` removed the two statistics bridge files and redirected their tests to the live estimator runtime, bag estimates and vector intervals. Eleven query-algebra and three memoization cases passed. Five migrated finite or temporal assertions produced the same failure on the frozen and modified builds. Their expected cardinalities and provenance remain explicit.

### Combined verification

The offline clean Java build passed all 125 modules on `1befe70f25` and `e59d74be3b` with frontend packaging disabled. The starting LMDB and query-algebra JARs contained all 14 targeted classes. The final JARs contained none of them and retained the active packed planner, mapped LMDB cost session, summary evidence bundle, operator feedback and filter statistics. Comparing the two upstream source files with `3f5ba76532` produced an empty diff. The PR shrank from 3,591 to 3,572 changed paths against that base.

| Unit test selection | Baseline | Combined | Result |
| --- | ---: | ---: | --- |
| Full query-algebra evaluation module | 8,363 | 8,313 | The same 104 failures and 66 errors occurred on both revisions. Two messages differed only in the printed order of set elements or object identity hashes. |
| Seventeen LMDB classes covering planning, cache, estimates and feedback, plus the new sidecar regressions on the combined build | 295 | 299 | The same 14 cases failed with identical exception types and messages. The five new sidecar cases passed. One passing fanout-only case retired. |

Both runs used `mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -DskipFrontend=true -Dformatter.skip=true -Dimpsort.skip=true -DskipITs verify` with the appropriate `-pl` and LMDB `-Dtest` selections. The query-algebra catalog test read its two research inputs with the digests recorded in the generated catalog. No failing test disappeared from either selection. Local case comparisons are under `logs/pr-5826-retirement-review/post-review-implementation/`.

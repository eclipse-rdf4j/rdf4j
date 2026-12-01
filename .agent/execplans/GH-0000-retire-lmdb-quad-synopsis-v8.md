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

## Context and orientation

In core/sail/lmdb, LmdbStore selects whether LmdbSailStore constructs sketch/SketchBasedJoinEstimator, which wraps estimation/LmdbQuadSynopsisService. The store wires mutation notifications, storage ownership, background rebuilds and a filter-sampling observer into this service. Planning consumes its evidence in LmdbStorageEstimatorEvidence, LmdbGraphDistinctAccess and LmdbPropertyPathEstimator. Separate scalar, physical and mapped Frontier sources are used when evidence is absent. The native indexes need the subject, predicate, object and context component identities independently of sketches. EstimatorSidecar and EstimatorPersistenceLocation also serve independent learned evidence.

## Plan of work

First exercise a real store with the upstream opt-in flag and Frontier OFF, verify a successful RDF write and reopen, and show that the old writer still produces V8 state. Also exercise legacy Java and RDF configuration and all eight Workbench repository templates. After the red tests, remove V8-only producers, rebuild work, query hooks, persisted write paths and their dedicated tests. Preserve mainline data ownership, the ordinary source of filter sampling and feedback, and all read/commit/rollback guarantees for these retained systems. Use current mapped evidence or physical/index bounds for dependent estimates. Remove unused options from templates and transfer benchmark setup to the actual Frontier lifecycle. Remove only the eight identified obsolete format-6 test resources, retaining genuine upstream store fixtures that still have consumers.

## Surprises and discoveries

Seven wrapped repository templates offer sketch enablement first. Supplying the old Java or RDF opt-in therefore needs an explicit compatibility behavior. Cold filter samples have one production builder, the optional V8 statement scan. The separate learned filter and budgeted store sampling paths are still active.

The first implementation archived old manifests. The user specified that these experimental files should be ignored on every open and write. Removed that upgrade path and its format-specific assumptions. The acceptance test uses authentic prior bytes so that it exposes any attempt to relocate them.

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

# Agent b, task b3 (core/sail/lmdb, store life cycle). All edits are test-only, uncommitted. No production file changed (debug prints removed).

## Fixed: outdated tests (23 cases green; runs b3-r1, b3-r3; red before in b3-g1 / baseline)

Cause 1: async value cleanup became the default on 2026-10-30 (08f1369ea3). Retired ids are then spooled by the async coordinator
instead of the durable queue, and the coordinator opens a publication after a delete commit. That same commit pinned the durable
policy with `setAsyncValueCleanup(false)` in sibling tests (LmdbSnapshotLifetimeTest, LmdbValueGcRetirementTest, ...), but not in these
classes (last touched 2026-10-28). Fix: the same `setAsyncValueCleanup(false)` in the config.
- LmdbRetirementPinnedExplicitRecoveryTest (1), LmdbRetirementSingleCallDrainTest (2), LmdbParentExplicitNestedDrainTest (2),
  LmdbPostCommitRetirementPressureTest (3), LmdbRetirementPairedReaderAdmissionTest (5, both configs),
  LmdbPostReadyUnusedReaderPressureTest (2): green in b3-r1.
- LmdbPredicateObjectDomainIndexTest (2): `getKnownRdfTermDomain` right after a delete returned empty because
  `LmdbSailStore.tryOpenDirectDomainReadView` (non-blocking, LmdbSailStore.java:12052) saw an odd `publicationVersion`
  (async cleanup publication running; verified by temporary print). First session of the two tests now uses
  `baseConfig().setAsyncValueCleanup(false)`. Green in b3-r1.

Cause 2: learned services (filter/operator stats) are created by post-ready initialization (52992a2ee8), not by `init()`.
- LmdbPostCommitLearnedStateFailureTest (2): added `LmdbTestUtil.awaitPostReadyInitialization` before reading the fields. Green in b3-r3.

Cause 3: legacy-writer store, derived domain marker.
- LmdbLegacyPreparedBulkCompatibilityTest (4): `RdfTermDomainQualification.beginPairedWriter` (RdfTermDomainQualification.java:126, de7d35f97b,
  2026-10-24) withdraws `predicate-object-domains-version` at every open of a store without a close-certified qualification, and
  `TripleStore.beginBulkOwnership` keeps it withheld. The expectation after the reopens now removes that one key from the otherwise
  exact property map. Green in b3-r3 (stack traces of the withdrawal in b3-r2 reports, TMPDBG4).

## Undecided / not resolved

- LmdbNestedRetirementLivenessTest (2), LmdbRetirementLivenessRegressionTest (3): with async off they now get past the first assertion and
  fail at "last snapshot release must drain without another write" (queueDrained latch, 10 s). In durable mode no production code drains on
  the release of the last pinned snapshot (TxnManager.readerRetirementListener only feeds index rebuild and term maintenance
  listeners: TripleStore.java:983, ValueStore.java:4159). With async on, the durable queue is empty after the delete (hint spooled),
  so the tests' first assertion cannot hold. The two assertions only fit together if a wake-up on release exists; I found no commit
  that removed one. Needs owner decision (add wake-up vs rewrite tests for the async coordinator). Kept the async-off edit.
- LmdbBackupMetadataTest (4): restore opens the restored store to replay deltas (LmdbBackupServiceImpl.applyDeltaLogs:704); the open withdraws the
  domain marker (same cause as above) and its `store.properties` save rewrites the file (new timestamp, keys sorted). Legacy format keeps
  the owner comment trailer, format 7 loses it. I tried "equal after removing the two domain keys + trailer kept"; legacy passed, format 7
  failed (trailer dropped), so I reverted the edit. Decision needed: must restore keep owner comments verbatim (then a production defect in the save
  path of a restored format-7 store) or only the properties (then rewrite test). Snapshot and backup stages are still byte-identical.
- LmdbLegacyPredicateDomainFreshnessTest (6): `domain.orElseThrow()` empty. Awaiting post-ready (as in the bulk test) did not help (b3-r3), so
  the legacy/equal-version rebuild is really not published after open: likely defect, not investigated further (reverted my await edit).
  Related: LmdbLegacyFrontierOldWriterTest ("A complete current-owner base is required for legacy native data"), LmdbLegacyPersistedFilterFreshnessTest,
  LmdbLegacyPersistedOperatorFreshnessTest (not opened).
- Provider / filter evidence family: LmdbProviderPublicationCacheTest, LmdbProviderCommittedFailureRegressionTest, LmdbProviderClosePersistenceRegressionTest,
  LmdbLegacyFileLifecycleTest (2), probably LmdbProviderRecoveryRegression/BehaviorTest (the latter report 0.25 vs 0.3 and 200 vs 100).
  Cause for the first four: they call `statistics.bindExecutionSnapshot(OptionalLong.of(..))`; since a9b477c32a (2026-10-28)
  `feedbackPublicationAllowed = !requiresReadAuthority && ...` (LmdbEvaluationStatistics.java:174) and store-backed statistics require
  a real paired source (`bindExecutionSource`, recipe in green LmdbLegacyFilterReentrantCommitTest:157-173). So `recordFilterOutcome` is dropped and the
  source stays HEURISTIC. Outdated tests, but the rewrite needs a pinned paired source per test (not small); not done.
- LmdbPostCommitLearnedStateRecoveryTest (3): after an observer throws a fatal error for the first receipt, the second service never sees receipt 1
  (`[1,2]` expected, `[2]` found), and a failing operator is not reset (0 instead of 1). This is post-commit settlement order (completeLearnedStateAfterCommit),
  the test lost its third (V8 sketch) service in 311e34cfd9. Rule: no change to commit/recovery sequence. Undecided.
- LmdbRetirementForeignWriterWindowTest (4: lines 707, 1452, 2236 empty-message failures, 166 expected RepositoryException not thrown):
  concurrency/close ordering with a foreign writer; the store subclass already forces async cleanup off (line 3420). Not investigated.
- LmdbMaintenanceCleanupFailureIsolationTest (1): original IOException replaced by "foreign standalone writer did not admit and publish its uncommitted
  mapping". Same area as the previous item. Not investigated.
- LmdbCommitMutationExtentTest#joinEstimatorFailure... (1): reflects on `LmdbSailSink.recoverEstimatorAfterFailure`, deleted in 311e34cfd9 (V8 synopsis
  retirement); the scenario no longer exists. Outdated; needs a decision whether to delete the test or build a frontier-journal failure scenario.
- LmdbCommitAtomicityTest: a different test of this class was red in b3-r2 and b3-r3 (autogrowCommitFailureBeforeTheFirstPhysicalCommit...) than in the baseline
  (autogrowCommitWithCacheReplay...). Not rerun alone three times; treat as unstable, not investigated.
- LmdbDataRevisionRestartTest, LmdbLazyNamespaceTest: not opened. LmdbLazyNamespaceTest baseline message is "Unable to store properties to .../wt-premerge/..." (environment path of
  the baseline run, probably not a code problem; rerun in a worktree to know).

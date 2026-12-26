# STATUS d (core/sail/lmdb, four Legacy*Freshness/OldWriter classes)

## LmdbLegacyPredicateDomainFreshnessTest (6 red -> 8/8 green, d-l4)
- classification: outdated test (not a production defect; the earlier "rebuild not published" guess is wrong)
- root cause: the test calls `TripleStore.getKnownRdfTermDomain` / `getPersistedRdfTermDomain` with no pinned planning view.
  For a paired owner (every LmdbStore opener) `rdfTermDomainSnapshotQualified(null)` returns false
  (TripleStore.java:1592-1604: `triples == null` -> false), so the answer is `Optional.empty()` by contract.
  Domains are served only inside `runtime.pinPlanningReads(tripleTxn, valueSnapshot)` of one paired snapshot, and only after the
  post-ready worker published them (initializeDeferredRdfTermDomains, LmdbSailStore.java:7667, 7854; activate at TripleStore.java:2015-2023).
  Green neighbour that states the contract: LmdbHistoricalBulkDomainCompatibilityTest.assertSafeDomains ("served only inside a pinned
  planning view of one paired snapshot"); LmdbDeferredDomainPinnedSnapshotRegressionTest does the same.
  The test is unchanged since de7d35f97b (domain completeness bound to native writer generations).
- change: LmdbLegacyPredicateDomainFreshnessTest.java: wait with `LmdbTestUtil.awaitPostReadyInitialization` after each `init()`;
  new helper `inPinnedView(store, callable)` (same recipe as the green neighbour) used for `known(...)` and for the two reads in
  verifyLegacy. All assertions unchanged (including the legacy "unreadable" / empty expectations).
- evidence: d-l1 red (`No value present` at :185 / :271), d-l4 8 tests, 0 red.
- note: `awaitBackgroundMaintenance` times out on these legacy stores (referenceCountVerificationPending stays true; format-2
  reclamation deferred by design), so only the post-ready wait is usable here.

## LmdbLegacyFrontierOldWriterTest#currentOnlyReopenRetainsAnExactFrontierPredicateProbe
- classification: undecided (memory-governance mismatch; probably a production defect in FrontierStatisticsBuildConfig.forBudgets)
- different cause from the domain test. Failure is at the REOPEN (:72): status `GENERATION_TOO_STALE, buildPhase=FAILED,
  lastFailure=A complete current-owner base is required for legacy native data`; log (d-l1 report) repeats every second
  `FrontierStatisticsException: Frontier statistics pass workspace exceeds the global heap governor`
  (FrontierStatisticsBuilder.java:102, called from LmdbSailStore.rebuildFrontierStatisticsV2:11925).
- sequence: every open of a format-2 store calls `requireCurrentOwnerBase()` (LmdbSailStore.java:8490), so the generation that was
  loaded from disk is untrusted and a full rebuild is required. The loaded generation holds 20,774,912 bytes of MAPPED_METADATA
  (status heapBytesByPurpose; ~80 shards x 256 KiB, FrontierStatisticsGeneration.java:28-33). The test's heap budget is 32 MiB
  (open(), :365). `forBudgets` (FrontierStatisticsBuildConfig.java:100-109) sizes the builder assuming the mapped generation costs at
  most heapBudget/3 = 10.7 MiB; the real charge is 2x that, so the builder lease (BUILDER) is refused every time.
- experiment (reverted): open(...) with 128 MiB heap -> 3 tests, 0 red (d-l5). Test file restored to original.
- why not fixed: either forBudgets must account for the shard count of the profile it picks (production, memory governance), or the
  untrusted predecessor's mapped metadata must be released/not charged while its replacement builds, or the test budget is simply too
  small for a 32 MiB disk profile. That is a design decision.

## LmdbLegacyPersistedFilterFreshnessTest[1] / LmdbLegacyPersistedOperatorFreshnessTest[1] ([2] skipped: no 6.1.0 classpath)
- classification: undecided, NOT the predicate-domain cause and NOT the heap-budget cause (both use a 128 MiB heap; Frontier is READY).
- filter test fails at :171 (`fresh` null) after reopen -> `rebuildFrontierStatistics()` (READY, generation 9) -> compile -> evaluate.
  Debug run d-l7 (debug removed again): feedbackPublicationAllowed=true, filter completed=true, contract.dataEpoch=catalogEpoch=
  runtime.snapshotVersion=8, descriptor is LmdbFilterOutcomeFeedbackDescriptor. So admission gates pass; the observation is not
  visible in `filters().estimateLearnedSurface` (legacy surface cells). With that descriptor type the legacy cells are no longer
  resolved at plan time (LmdbEvaluationFilterServices.java:317-320 skips `filterStatistics.resolveRuntimeFeedbackTarget` for it) and are
  fed only through `recordNativeLegacyOutcome` (:168-178) after the qualified `LmdbLearnedFilterSelectivity.bindOutcome`
  (:122-129, requires descriptor.epoch == triples.getDataRevision and owner tokens). The first (fresh) open of the same test
  passes the same assertion, so the difference is the reopened legacy owner (fenced prior-owner sidecar,
  `loadPriorOwnerLearnedEvidence=false`, LmdbSailStore.java:8180-8188). Not traced further.
- operator test fails at :132 (`contract` null after the same rebuild); same state, different symptom.
- next step proposed: one debug run that prints, after the evaluate, LmdbLearnedFilterSelectivity.recordBound's guard terms
  (enabled(), adaptiveAllowed, epoch vs qualifiedEpoch) and whether `recordNativeLegacyOutcome` is reached on the ordinary
  (non-native) strategy. No code changed for these two.

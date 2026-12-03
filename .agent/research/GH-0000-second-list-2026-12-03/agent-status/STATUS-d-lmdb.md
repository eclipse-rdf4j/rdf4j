# Agent d status (core/sail/lmdb, runtime-feedback tests)

Shared root cause for most reds: store-backed LmdbEvaluationStatistics (providers != null) deliberately refuse
feedback from a numeric epoch (`bindExecutionSnapshot(OptionalLong)` leaves `feedbackPublicationAllowed` false;
only `bindExecutionSource` with a live paired read authorizes). Evidence: sibling tests
`LmdbDeferredFrontierFeedbackTest#numericSnapshotCannotAuthorizeFrontierFeedback` and
`LmdbLegacyFilterReentrantCommitTest#numericSnapshotCannotAuthorizeFilterFeedback` assert exactly that and are green;
`LmdbLegacyFilterReentrantCommitTest` was already migrated to a paired-read fixture, these were not
(LmdbEvaluationStatistics.java:171-197, comment at :55-62; code unchanged since 2026-09/11-04).
Fix = test migration to a new shared fixture `LmdbPairedPlanningRead` (test dir). No production file changed.

## Outdated tests, rewritten (green, tag d-run1 = 7/7, d-q4 / d-final1)
- LmdbLegacyFeedbackReentrantCommitTest (2), LmdbLegacyFeedbackCommitRaceTest (2), LmdbLegacySemiAntiReentrantCommitTest (3):
  outdated test; now open a paired read, record inside it, assert the old/new snapshot outcome via a fresh paired read. d-run1.
- LmdbDeferredLegacyFeedbackTest#completedLegacyObservationAfterPublicationStillLearns, LmdbDeferredSemiAntiFeedbackTest
  #readySemiAntiObservationStillLearns (+ commit variant), LmdbDeferredLearnedFeedbackRegressionTest#freshFacadeLearnsAfterPublication,
  LmdbDeferredProviderFeedbackLifecycleTest#typedOperatorCreatedAfterPublicationRemainsUsable /
  #directOutcomeFromOldSnapshotCannotTrainAfterCommit, LmdbFilterReinvocableLearningTest (3; also awaits post-ready so the
  filter provider exists): outdated test, migrated. d-final1.
- LmdbDeferredProviderFeedbackLifecycleTest#readyQueryCrossingCommitCannotTrainNewSnapshot and
  LmdbDeferredProviderRealQueryRegressionTest#realQueryCompiledAfterPublicationLearns: outdated assertion. They compared the
  contract's `dataEpoch()` (= data revision of the pinned snapshot, LmdbFilterOutcomeFeedbackDescriptor.java:222-238) with
  `source.getSnapshotEpoch()` (= native LMDB txn id). Post-ready maintenance commits advance the txn id (3 -> 4) but not the
  data revision, so they only matched when publication had not happened yet. Now compare with `dataRevision()` at query start.

## Undecided (design question, not patched)
Family "observation recorded/query opened BEFORE the optional providers are published, learning must still land afterward":
- LmdbDeferredFrontierFeedbackTest#earlyFrontierObservationIsRetained
- LmdbDeferredLegacyFeedbackTest#completedLegacyObservationBeforePublicationIsRetained
- LmdbDeferredSemiAntiFeedbackTest#earlySemiAntiObservationIsRetained
- LmdbDeferredLearnedFeedbackRegressionTest#statisticsCreatedBeforePublicationCanLearnAfterPublication
- LmdbDeferredProviderFeedbackLifecycleTest#directOutcomeBeforePublicationIsVisibleAfterward, #typedOperatorFinishedBeforePublicationRetainsItsObservation, #typedOperatorCrossingPublicationRetainsItsObservation
- LmdbDeferredProviderRealQueryRegressionTest#realQueryCompiledBeforePublicationLearnsAfterward
Findings (diagnostic run d-diag2, since reverted): (a) `recordOperatorOutcome` skips when `runtime.feedback() == null`
(LmdbEvaluationStatistics.java:~512) - there is no buffer for observations made before publication, only the learned-filter
store learner covers "finishes before publication" (that lifecycle test is green). (b) A paired read opened before
publication is no longer current afterwards: `LmdbFeedbackReadAuthority.isCurrent` fails on
`owner.isCurrentForPhysicalCost()` -> `ReadView.isCurrentForStatistics` (LmdbSailStore.java:4937) because
`capturedPublicationVersion != publicationVersion` after the post-ready maintenance publication, while data revision is unchanged.
So either a pre-publication buffer is a missing feature (publication ordering/commit stamping = concurrency semantics) or the
stricter currentness is intended and these tests are outdated. Needs owner decision; typed-target tests additionally fail at
`resolveRuntimeFeedbackTarget` (target.active() false) for the same reason.

- LmdbDeferredDelegateCloseTest (3 baseline; 2 in d-final1, different cases each run): flaky/undecided. Failing child JVM logs
  `ClosedByInterruptException` in StoreProperties.save from post-ready maintenance and
  `LmdbTransactionRetryException: capacity recovery cannot replace another admitted writer's continuation`; not a feedback
  issue, no test or production change made. Shutdown/interrupt-ordering = concurrency; not touched.
- LmdbRolledBackFeedbackTest#learningResumesAfterTheTransactionCommits: not investigated (plan strings identical after commit:
  frontier exact-projected-distinct estimate unchanged; possibly stale estimate = real defect or needs rebuild).
- LmdbLearnedFilterResidualWiringTest (2): not investigated (planner "finite subject-independent value anchor" plan empty).
- NativeQueryRootFeedbackLifecycleTest (15) and LmdbNativeQualifiedFilterFeedbackTest (3): not fixed. Common symptom: the
  nested Group/aggregate is compiled by the generic DefaultEvaluationStrategy lambda instead of NativeGroupStep
  (`precompileRuntimeSubtree(group)` in prepareNestedGroup), "native typed Group execution is witnessed" false,
  i.e. a route/admission change (LmdbNativeAggregatePlanner / NativeExactOrigin area, 437fd596ea) not a feedback-publication
  problem. Query: COUNT(*) over `?s <p> ?v FILTER(REGEX(STR(?v),"^hit:"))`. Needs a refusal-reason trace first.

## Files changed (tests only)
New: LmdbPairedPlanningRead.java. Edited: LmdbLegacyFeedbackReentrantCommitTest, LmdbLegacyFeedbackCommitRaceTest,
LmdbLegacySemiAntiReentrantCommitTest, LmdbDeferredLegacyFeedbackTest, LmdbDeferredSemiAntiFeedbackTest,
LmdbDeferredLearnedFeedbackRegressionTest, LmdbDeferredProviderFeedbackLifecycleTest,
LmdbDeferredProviderRealQueryRegressionTest, LmdbFilterReinvocableLearningTest (all in core/sail/lmdb/src/test/.../sail/lmdb).
Evidence tags: baseline lb-c*; d-run1, d-q4, d-final1 (final: all non-undecided cases above green).

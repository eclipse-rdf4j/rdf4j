# WP-D triage status (second wave)

First run of the 8 non-timing classes (before any change): RunCountHistogram 7/7 green, QueryResultCache 4 red,
Memoization 5 red, OptimizerPipeline 4 red, ContextCountAccess 2 red, ValueResolutionScope 2 red,
TxnManager 4 red, ValueStoreAsyncCleanup 2 red. (Backup 4 + LegacyPreparedBulk 4 red from wave 1.)

| class#case | cause | verdict | evidence |
|---|---|---|---|
| LmdbRunCountHistogramTest (all 7) | - | green now (fixed by wave-1 merge, not red in this run) | 7/7 |
| LmdbBackupMetadataTest (4) | C2 | REGRESSION (fixed) | 4/4 green after RdfTermDomainQualification.withdraw change |
| LmdbLegacyPreparedBulkCompatibilityTest (4) | C2 | REGRESSION (fixed) | 4/4 green |
| LmdbContextCountAccessTest soleExplicitPlane...[1],[2] | C4 | REGRESSION (fixed) | 4/4 green |
| LmdbQueryResultCacheTest aSecondHintedEvaluationIsServedFromTheCache, bindingsAndDatasetsAreDifferentQueries, queriesInsideATransactionSeeTheirOwnChangesAndAreNotCached (on main), hintedSimpleResultsRetainAGenuineCacheHit (new) | C5 | REGRESSION (fixed) | 15/15 green; related classes 30/30 |
| ValueStoreAsyncCleanupTest cleanupOfALargeLiteralDoesNotCopyItsLexicalRecord, boundedCleanupRetiresOptionalOverlayWithoutCopyingLargePayloads | C6 | REGRESSION (fixed) | 17/17 green |
| TxnManagerTest immediateScopedAdmissionRejectsInterruptAndClosedManager[1,2] (on main) | C7 | REGRESSION (fixed) | 47/47 green |
| TxnManagerTest idleReaderStaysResetUntilReuseAfterDeactivation[1,2] (new on branch) | C8 | REGRESSION vs the branch's own new test (fixed) | 47/47 green |
| LmdbValueResolutionScopeTest oldTransactionAndStandaloneResultsNeverAcquireTheNextTransactionsScope, foregroundGettersRetainOneReaderUntilTransactionEnds (both on main) | C9 | UNKNOWN (not closed) | see section |
| LmdbOptimizerPipelineTest x4, LmdbEvaluationStatisticsMemoizationTest x5 | C10 | UNKNOWN / not closed | see section |

## C2: store.properties rewritten on open (BackupMetadata 4, LegacyPreparedBulk 4)
The first-wave attribution (interrupted post-ready publication -> abandonDeferredRdfTermDomainPublication) is NOT the
cause. Temporary stack print in StoreProperties.save (removed) shows the rewrite of the restored store comes from
`RdfTermDomainQualification.beginPairedWriter:126 -> withdraw -> StoreProperties.save`, run in the LmdbSailStore
constructor of the staging store that `LmdbBackupServiceImpl.applyDeltaLogs:704` opens, and afterwards again from
`LmdbStore.initializeInternal:572` (dirty because withdraw nulled the in-memory version).
Why the withdraw fires: a live store publishes `predicate-object-domains-version` in the post-ready thread but the
qualification witness (`rdf-term-domain-qualification`) only at close (`publishClosed`). A snapshot/backup of a live store
therefore carries version-without-witness; the restored copy opens with `rdfTermDomainQualifiedAtOpen=false`
(TripleStore.rdfTermDomainStartup:1609) and starts REBUILD_ALL, which calls withdraw(null) and rewrites the file
(losing comments/unknown-key order; the test appends a comment and `external-owner.setting`).
Is withdrawing necessary? Only when a witness exists: all readers (TripleStore.rdfTermDomainStartup:1609,
RdfTermDomainQualification.matches/reconcileDiscovery) require witness AND version AND native transaction ids; a bare
version is inert at the next open, and in-process readability is gated by predicateGuaranteeIndexReadable (set false
by withholdRdfTermDomains before withdraw). So with no stored witness and no marker to publish there is nothing durable
to retract.
Fix (RdfTermDomainQualification.java +9, StoreProperties.java +5): in `withdraw`, when `getRdfTermDomainQualification()==null &&
durableVersion==null`, drop the live version marker with the new `StoreProperties.withdrawRdfTermDomainsVersionInMemory()`
(no markDirty, no save) and return. The in-memory null still keeps publishClosed from publishing a witness for withdrawn
domains (a first variant that left the in-memory version alone published a witness; the second variant is the one in
fix.patch). The disabled-profile marker path (`durableVersion != null`) and every witness retraction still save.
Before/after: BackupMetadata 0/4 -> 4/4, LegacyPreparedBulk 0/4 -> 4/4 (same selection, before = this wave's first run).
Neighbour classes with this change: RdfTermDomainQualificationTest, StorePropertiesTest, LmdbPreparedDomainStartupTest/CompositionTest,
LmdbSailStoreTest, LmdbStoreTest, LmdbBackupServiceTest, LmdbBackupRecoveryTest, LmdbStoreConnectionTest, LmdbSailStoreEstimatorPersistenceTest
all green (704 cases in the first neighbour run; failures there: see "Flaky" below).
Note: the test-side waits for post-ready (`LmdbTestUtil.awaitPostReadyInitialization`) from wave 1 are kept; they are
still needed so the test's own appended bytes are not replaced by the background version publication on the source store.

## C4: context-only size() sweeps the statements (ContextCountAccess [1],[2])
Root cause: `LmdbSailStore.countStatementIterator(ReadView, LmdbSailDataset source, StatementPattern, cache, ...)` (private,
~13146) replaced the main-line dataset path (`countStatementIterator(LmdbSailDataset, ...)` -> `source.count(...)`, which
first asks `TripleStore.countContextIfAuthoritative`, then adjacency `tryCount`, then `countTriples`). The new path only has
the fully-bound `exactStatementCount` shortcut and otherwise iterates all records through `statementRecords(...)`
(that is the "mdb_cursor_get=1025" and the adjacency lookupHits in the failure message).
Fix (LmdbSailStore.java, +17): when s/p/o are all unbound, no value-id filter and the pattern is not a distinct-prefix
access, sum `source.count(...)` per context id (metric optimizer.countRuntime = "source-count").
Before/after: ContextCountAccess 2/4 -> 4/4.


## C5: result cache never stores (QueryResultCache 4)
Root cause: every row of a native result now carries `PreparedLmdbValue$PreparedIRI/PreparedLiteral` (query-owned semantic values,
PreparedLmdbValue.java), and `LmdbQueryValueIdentity.Capture.of` (called from `Recording.captureConsumedRow` ->
`LmdbPipelinePlanCache.BindingIdentity.of(row, true)`) rejects every `LmdbValue` that is not exactly LmdbIRI/LmdbLiteral/LmdbBNode,
so `rows = null` for the first row and nothing is ever stored (stores=0 in the failure messages). Confirmed with temporary prints
("DBGRC row identity null: type PreparedIRI init=true, PreparedLiteral init=true dt=PreparedIRI"); removed.
Fix (LmdbQueryValueIdentity.java, +~25 lines): `Capture.unwrap` replaces an initialised Prepared value (and a Prepared child, e.g.
the datatype of a literal) with its immutable payload when `allowLoadedNative` (consumed results only, never a retained query
input); the payload then goes through the existing loaded-native checks unchanged. Prepared values hold no store/reader/source
reference (PreparedLmdbValue.Owner comment).
Before/after: 0/4 -> 4/4 (class 15/15); LmdbValueIdentityTest 9/9, LmdbPackedCacheValueOwnershipTest 2/2,
LmdbPipelinePlanCacheDatasetIdentityTest 4/4 unchanged green.

## C6: cleanup copies large literals (ValueStoreAsyncCleanup 2)
Root cause: the branch's canonical-language-tag support makes `ValueStore.hasActiveValueMapping` (called from `deleteValueToIdMappings`) and
the `dataLength > MAX_KEY_SIZE` hash branch of `deleteValueToIdMappings` copy the whole record (`new byte[value.remaining()]`)
for every literal in CANONICAL mode, even when the language tag is already lower case or absent (the canonical key equals the
record). Allocation measured by the test: 16.8 MB for an 8 MB literal (2 copies).
Fix (ValueStore.java, ~+20 lines): copy only when `hasUpperCaseLanguageTag` (or legacy format); otherwise check in place / CRC32 over the
native buffer exactly like main. Same hash function (ValueStoreRecordCodec.hash is CRC32).
Before/after 15/17 -> 17/17.

## C7: pre-set interrupt on immediate scoped admission (TxnManager 2)
Root cause: the branch added `checkReaderInterrupted()` as the first statement of `TxnManager.tryAcquireReaderPermit(boolean, boolean)`
(TxnManager ~1195). It throws `IOException("Interrupted while waiting for a free LMDB reader slot")` with NO cause, while the
main-line contract (test on main) is the IOException with an `InterruptedException` cause that the timed zero-wait
`Semaphore.tryAcquire` produces (and the interrupt flag restored). Fix: remove that check (the semaphore call reports a pending
interrupt). The new activation-path test (`failedReactivationKeepsReader...`) uses a different call site and stays green.
Before/after 2 red -> green (class 47/47).

## C8: reuse advances the version twice for an idle pooled reader (TxnManager 2, tests new on the branch)
Root cause: `Txn.setActive(false)` advances `version` once (documented "exactly once per lost snapshot") and `Txn.reuse` advanced it again
(version+2), while the new test pins version+1 for an idle reader that was deactivated while pooled. Fix: remember in
`deactivationAdvancedVersion` that an IDLE reader's deactivation already advanced the version and skip the `version++` in `reuse`
(a reader deactivated while in use still gets the reuse bump: `reusedPinnedReaderDoesNotRetainInvalidationOrDictionaryView` pins that).
Before/after: 2 red -> 47/47 green.

## Flaky: LmdbPredicateObjectDomainIndexTest (not in the list, appeared in neighbour runs)
`rebuildsDegradedGuaranteeOnRestartAfterPotentiallyRestoringDelete` and `rebuildsBroadenedResourceGuaranteeOnRestart...` fail
with "Expected UNRESTRICTED to contain ..." at lines 303/345 (first session, right after a delete). With the ORIGINAL
`RdfTermDomainQualification` (my change removed): class run 1: Broadened red; class run 2: Degraded+Broadened red; a third
class run earlier: only Degraded red. With my change: class run red twice for both; Broadened alone green. So these are
order/timing dependent on the unmodified tree, not caused by C2. Not analysed further.
`LmdbRdfTermDomainStartupCapacityTest.publicationCloseFailureRetainsOperationCapacityAndNeverInventsRetry[2]` red once in the first
neighbour run, green in the second and third: timing.

## C9 (not closed): LmdbValueResolutionScopeTest x2 (both tests exist on main, formatting-only diff)
foregroundGettersRetainOneReaderUntilTransactionEnds:820 expects the SNAPSHOT transaction to hold one ordinary reader slot after a cold
getter (`beforeGetter-1`), observes none (127 = no change). oldTransactionAndStandaloneResults...:1119 expects the standalone result's
original scope to still be open (`assertEquals(standalone, original.isOpen())` -> expected true, was false). `ValueStore.tryRetainValueReader`
and `canRetainValueReader` are textually identical to main; the divergence is therefore in what the branch's scope/revision
hands to them (revision.isTracked()/scope.protects) - the test file's own comment ("Public output is now recursively eager")
shows the foreground-retention design was reworked. Not confirmed; verdict UNKNOWN (likely scope-ownership change, needs owner).

## C10 (not closed): LmdbOptimizerPipelineTest x4, LmdbEvaluationStatisticsMemoizationTest x5
New on the branch: narrowingProjectionSurvivesPrepasses..., lmdbPipelineKeepsConservativeFilterWithoutFiniteAccessProfile,
rawGraphAndMissingPairedSourceCannotAuthorizeAFilterSample, recordsLearnedFilterPassRatioForSelectedNativePlanWithExecutionSummary.
On main: pageOnlyPipelineKeepsExistsAfterSelectiveJoinBeforeOptional, lmdbSketchPipelineHonorsSharedExactValuesDistinctLimitOnColdAndWarmPlans
(32 distinct IN constants: filter retained, expected replaced by VALUES), samplesPatternLocalFilterAcrossAnOrderIndependent...,
recordsLearnedFilterPassRatioForExternalBoundPatternLocalFilter, backgroundCycleSamplesQueuedFilterWhenForegroundSamplingDisabled
(SAMPLED expected, HEURISTIC observed). Planner/feedback-learning family named flaky in the addendum; not analysed, not run 3x.

## Other single-case classes (one run, current tree, none analysed to root cause except noted)
Red: GeneratedValueKeysIntegrationTest x3 (generated-key path not activated), LmdbFilterSimplifierOptimizerTest x3 (keepsLiteralAnchorOutsideVolatileOptionalRightArg:1599,
mergingAdjacentFiltersRetainsEveryPhysicalInput:120, rewritesNullRejectingOptionalConjunctWithNestedExistsToMandatoryJoin:822), LmdbFrozenSpillReplayTest x2
(constrained 128 MB child JVM probe; environment-sensitive), LmdbMaintenanceCleanupFailureIsolationTest x1 (original post-commit IOException not preserved),
LmdbQueryReadyBulkLoadTest.mapGrowthReleasesPreparedIndexArenas (expected 3 was 4), LmdbZeroFractionDateTimeTest.preparedAssignmentHonorsDateCapabilityAndNestedIdentity x2
(startFreshValueSessionIfEmpty() returns null: legacy=false, freeIds=false, trusted=true, so the dictionary of a brand-new ValueStore already has ID records on the branch;
test is textually identical to main -> REGRESSION candidate in ValueStore bootstrap, cause not located),
LmdbStoreConnectionValueMaterializationTest.connectionInitializesForeignDictionaryValuesBeforeReturningRows x2 ("Unknown value type":
the test's fake `RecordingLmdbValue implements LmdbValue` is no RDF value; the branch's ValuePreparer/captureSnapshotLookup call Value.getType() on foreign values.
Making the fake an IRI gets further but then needs valid IRI strings for every fixture name, so the test must be rewritten with real foreign values - OUTDATED-TEST, no patch proposed).
Green: LmdbStartupNamespaceGrowthTest. Not run: LmdbStatsLoggingTest, LmdbStoreFlushReproductionTest, LmdbWorkbenchAccessCensusTest, ThreeTierEngagementCensusTest,
ExactFilterPipelineBenchmarkTest, LmdbAdjacencyStartupConcurrencyTest, ValueStoreCompressedOverlayTest.

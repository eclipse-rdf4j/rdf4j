# WP-D triage status (partial; machine load average ~90 made each run 3-10 min)

| class#case | cause | verdict | evidence |
|---|---|---|---|
| LmdbStatementPatternIdNormalizationTest (all 12) | C1 | OUTDATED-TEST | 17/17 green with tests.patch (was 12 red) |
| LmdbBackupMetadataTest (4) | C2 | UNKNOWN / design conflict (partly test race) | await post-ready fixes snapshot/backup asserts; restore assert (line 112) still red 4/4 |
| LmdbLegacyPreparedBulkCompatibilityTest (4) | C2 + C3 | OUTDATED-TEST (partial) + C2 | first assert fixed by await + dropping language-tag-key; reopen assert (line 266) still red 4/4 |
| everything else in wp-D.tsv | - | NOT ANALYSED | see below |

## C1: statement-pattern IDs (12 cases)
Root cause: the branch resolves constants at planning time (LmdbValueLookupOptimizer.resolve:186, estimators
LmdbStatementPatternCardinalitySource.resolveId:530, LmdbFiniteJoinSurfaceEstimator.storedId) under
ValueStore.pinQueryPlanningReads (ValueStore.java ~7571). The id is carried by LmdbValueVar.knownValue, not written into the
caller's value. The test probe only treated ValueStore.pinPlanningReads as "planning", so planning-time role-aware lookups were
checked as if they were execution consumers: "expected <642> but was <-1>" (value identity id stays -1).
Experiment: stack printed from ProbeValueStore.getStatementId(snapshot,value,positions): every failing entry came from the optimizer/estimators.
Test fix: override pinQueryPlanningReads too, tag role-aware inputs with a planning flag, skip retention check for planning ones.
Second cause (computedGraphLocalValueIsResolvedOnceAcrossUnion): the join order probes the fully bound pattern via
getStatementCount (StatementPatternQueryEvaluationStep:516) instead of getStatements, so no "iterator" is observed; the probe now
also records count requests as statement routes. Before 5/17... after 0 failures of 17.

## C2: store.properties rewritten by background/post-ready domain publication
LmdbSailStore.initializeDeferredRdfTermDomains (post-ready thread "LmdbStore-PostReady") calls StoreProperties.save() / on
interruption TripleStore.abandonDeferredRdfTermDomainPublication -> withholdRdfTermDomains -> RdfTermDomainQualification.withdraw
(RdfTermDomainQualification.java:160) -> save(). Properties.store drops comments and removes predicate-object-domains-version.
Confirmed by a temporary stack print in StoreProperties.save (removed).
(a) Test race: BackupMetadataTest/LegacyPreparedBulk read `original` right after init -> fixed by
LmdbTestUtil.awaitPostReadyInitialization (snapshot, source, backup asserts then green).
(b) Remaining: LmdbBackupServiceImpl.applyDeltaLogs:703 opens the restored staging dir as a normal LmdbStore and shuts it down;
the interrupted deferred domain publication withdraws the version and rewrites the file (comments lost) -> restored store.properties
no longer byte-identical (test contract from commit afa5067396). Same mechanism in the Legacy test reopen (line 266: domain version gone
after a reopen that is closed quickly). Needs an owner decision: either restore re-copies the original store.properties bytes after replay,
or a quick close must not withdraw valid persisted evidence. Not fixed.

## C3: language-tag-key (Legacy test)
ValueStore.adoptLegacyCanonicalLanguageLookup comment: a legacy owner's no-op inspection must NOT add language-tag-key to the sidecar.
Test expected it -> OUTDATED-TEST; patched.

## Not done
LmdbRunCountHistogramTest(4), LmdbQueryResultCacheTest(3), LmdbEvaluationStatisticsMemoizationTest(3) were run once (red: run-count
asserts at lines 112/122/169/221; cache asserts 104/166/190; memoization HEURISTIC instead of SAMPLED) but not analysed. Timing group
3x runs, singletons: not started.

# Agent e status (core/sail/lmdb, statement read path)

Final state: 36 of the ~44 reds in my seven classes fixed; 8 left (4 DistinctCursorSkip + 4 ResourceDatasetComposition
are undecided and NOT caused by the merge). Evidence runs: baseline reds = lb-c*-reports; final = e-run19.

## DONE

### LmdbDatasetStatementCursorReuseTest (13 red) -- defect (branch lost main's cursor retention)
- Cause: LmdbSailStore.LmdbSailDataset.statementRecords(StatementPattern,...) (added by branch commit 437fd596ea,
  2026-12-01) routes ordinary generic scans through statementsInEncounterOrder(...), which calls statementsArbitrated
  with ordinaryStatements=false, so retainOnExhaustion (main de74f2d5ed) is never true: no retained cursor, no reuse.
  Encounter order = TripleIndex.getBestIndex = the index getTriples/getTriplesRetained pick, so retention is
  order-compatible.
- Change: LmdbSailStore.java statementRecords(...): call statementsArbitrated(..., ordinaryStatements=true,
  encounterOrder=true) for the no-selected-index case.
- Evidence: e-run1 (13 red) -> e-run2/e-run6/e-run19 (green).

### LmdbGenericStatementDispatchTest (9 red) -- outdated test
- Branch contract (cce41a89a5 2026-11-04 LmdbContextRequests.distinct; pinned by LmdbRepeatedContextRequestSemanticsTest
  against MemoryStore and by LmdbStatementMatchesTest; written down in
  .agent/execplans/GH-0000-frontier-estimator-cost-model-roadmap.md "Surprises": "This branch requests a repeated graph
  name once") is that repeated graph requests are set-valued. The test expected a bag (graph G twice -> rows twice).
- Change: oracle helpers use distinct requests (first occurrence order); the three multiplicity asserts now expect
  2 rows / count 2 / one row; test names say "repeated graph once".
- Evidence: lb-c5 red -> e-run2/e-run6/e-run19 green.

### LmdbNativeEncounterOrderSourceTest (8 red; class is in package ...sail.lmdb, not .evaluation) -- outdated test
- Same repeated-graph contract: request {H, null, G, G}; oracle and the raw native loop iterated G twice while the
  generic scan is set-valued. They now iterate distinct requests; the generic scan still receives the repeated array.
- Evidence: lb-c5 red -> e-run6/e-run19 green.

### LmdbRepositoryObservedReadTest (5 red) -- defect (buffered-row count lost through two branch wrappers)
- Upstream (e58743dccb, GH-6512) reads ahead copied rows when the producer chain certifies a buffered-row count
  (BufferedIteration.bufferedRowsSource). Instrumented walk of the real chain (temporary, removed) showed the chain breaks
  at two branch-added 1:1 wrappers: LmdbSailStore.LmdbSailDataset.ReplaySafepointIndexIteration and
  core/queryalgebra/evaluation BindingSetOrigin.ProducedIteration (IndexedProducedIteration).
- Change: both implement BufferedIteration and forward BufferedIteration.bufferedRowsSource(wrappedIter).
  NOTE: touches core/queryalgebra/evaluation BindingSetOrigin.java (+2 imports, +1 method, 1:1 mapper).
- Evidence: e-run2 (still 5 red, chain unfixed) -> e-run6 / e-run19 green.

### LmdbRepeatedContextRequestSemanticsTest#selectedDatasetNilAliasesRequestNativePhysicalDefaultOnce (1 red)
  -- defect (feature never finished; test and production contradicted each other since cce41a89a5)
- Results were already right; the native route declined: NativeContextSelection.supports refused a selected set with
  more than one default-graph alias (`++physicalDefaults > 1`) because the lowering would scan the one physical default
  graph once per alias. The test asks for the native route requesting it once.
- Change: LmdbNativeAggregatePlannerBase.compileContextConstraint adds a context id only once (aliases and null map
  to the same physical id); NativeContextSelection.supports lets StatementPattern (not paths, not DESCRIBE, whose
  lowerings I did not read) accept several aliases.
- Evidence: lb-c6 red -> e-run16 / e-run19 green; e-run16 also ran 15 neighbouring graph/context/census classes: no
  new red (reds there are baseline: GeneratedQueryCoverage x6, VariableGraphPoint x1, Resource x4).

## UNDECIDED (not fixed)

### LmdbDistinctCursorSkipTest (4 red) -- undecided; not caused by the merge
- Plan says plannedIndexAccessMode=distinctCursorSkip on SP [statementOrder: P][index: posc]; actual scan reads 512 rows
  instead of 4 prefixes (sourceRowsScannedActual=512). Hypothesis tried and DISPROVED: ordered path
  (createOrderedStatementIterator ignores the distinct plan). I implemented a distinct-aware ordered path, instrumented
  getStatements/getOrderedStatements (temporary prints): neither is called at all in this test, so the SP executes through a
  route I did not identify (not LmdbSailDataset.getStatements, not getOrderedStatements). The change was reverted.
  Next hop: print the stack at LmdbRecordIterator construction for this test; the route may be NativeLmdbQuerySource
  .statementsUsingIndex (PatternPlan.openIterator) which never looks at the distinct access mode.
  Test file last touched 311e34cfd9 (2026-12-01); statementsUsingIndex/ordered path were added by 437fd596ea (same day).

### LmdbResourceDatasetCompositionTest (4 red: packedDatasetContext... , packedBindingContext...[2],[3], resourceAndExplicitEmpty...[1]) -- undecided
- packedDatasetContext...(1) and packedBindingContext...[2] (canonical-copy): two trusted RemoteBNodes from different
  allocation scopes with the same canonical identity are expected to give equal packed contexts;
  RemoteBNode.CacheSnapshot.equals demands an equal alias (code unchanged since 2026-10-19/23), and the alias comes from
  BlankNodeAllocationScope.getOrCreateRemoteAlias (prefix of the allocation). Owner decision: alias in identity or not.
- packedBindingContext...[3] (nested-forgery): LmdbCascadesOptimizer.cacheContext returns null for any triple-term binding
  (LmdbQueryValueIdentity.supportsFlatSemanticObservation, since 2026-10-23), so assertNotEquals(null, null) fails.
- resourceAndExplicitEmptyQueriesKeepTheirDomainAfterCacheRefresh[1]/[2]: FLAKY / order-dependent, not mine. It is red in a
  pure-baseline class run (e-run18: no change of mine in the module) and green when the method runs alone (e-run9,
  e-run13) or in the earlier baseline batch (lb-c6). First plan-cache lookup after the first evaluate misses (planner
  publication timing); probe showed the next lookup hits.

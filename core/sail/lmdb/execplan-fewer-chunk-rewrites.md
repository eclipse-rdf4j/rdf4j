# Rewrite each chunk once per update: removals inside the chunk insert writer

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.

It supersedes the paused plan `core/sail/lmdb/execplan-single-merge-pass.md` (checked in). That plan had the same goal and stopped after its Milestone 0 because the gain looked too small for its design: a third chunk writer, `ChunkMerger`, which would have duplicated the insert writer's placement and splitting rules. This plan reaches the same goal by teaching the existing insert writer, `ChunkUpdater`, to apply removals, and by leaving every chunk that receives no addition to the existing remove writer, `ChunkRemover`. The paused plan's research into the transaction journal, the sink's call order and the sink's drain points is still correct and is repeated below where this plan needs it. Two other checked-in plans in the same directory describe the writers this plan builds on: `execplan-batched-chunk-deletes.md` (`ChunkRemover`, `removeQuadsBatched`) and `execplan-batched-deprecate-all.md` (the sink's `deprecateAll`).


## Purpose / Big Picture

The LMDB store (module `core/sail/lmdb`, branch `lmdb-chunks`, issue GH-6364) keeps statements in sorted indexes such as `spoc` and `posc`. Each index packs its entries into "chunks" of up to 32 entries per LMDB record. Changing one statement means finding its chunk, decoding it, re-encoding it and writing it back.

A typical update replaces a value: in one transaction it removes `(s, p, o)` and adds `(s, p, o')`. The commit first applies all removals of the transaction, then all additions, in two separate passes. In the `spoc` index the old and new statement share subject and predicate, so they almost always sit in the same chunk, and that chunk is located, decoded, encoded and written twice. Measured in the update harness (described below), one update rewrites 3.7 chunks: 1.90 by the remove pass and 1.81 by the add pass. Chunk work is about 29% of update time.

After this change each touched chunk is rewritten once per transaction. For the harness, chunk rewrites per update should fall from about 3.7 to about 2.8, chunk loads (locate plus decode) likewise, and update time by about 5 to 8%. Results, counts and callbacks seen by users do not change. Workloads where removals and additions share chunks in every index (for example moving a statement to another graph, which keeps its position in `spoc` and `posc`) gain more.

To see it working: the new test `TripleStoreMergedUpdateTest` replaces the objects of statements that fill whole chunks and asserts that each touched chunk is loaded and written once per index. The update harness prints the time per update, and a JFR method-timing recording of it shows the number of chunk writes per update before and after.


## Progress

- [x] (2026-12-15 07:34Z) Research and design (this document).
- [x] (2026-12-15 07:42Z) Milestone 0: baseline on 4c97d2e7a1. Update 36.19, 37.01 and 43.92 µs; per update 1.90 `ChunkRemover` loads and writes, 1.78 `ChunkUpdater` loads and 1.81 writes; chunk loads and writes together are 31% of the instrumented update time. Evidence in `fewer-chunk-rewrites-evidence.txt` (untracked, repository root).
- [x] (2026-12-15 08:08Z) Milestone 1: `ChunkUpdater.remove`, `REMOVAL_DEFERRED` and `removedRows()`; `ChunkUpdaterRemovalTest` (8 tests) failed to compile first, then passed. A probe that skipped deleting the old key failed 3 of them. The selection of chunk and `TripleStore` tests (369 tests) passes. Evidence appended to `fewer-chunk-rewrites-evidence.txt`.
- [x] (2026-12-15 08:35Z) Milestone 2: `TripleStore.storeTriplesAlignedWithRemovals`. `TripleStoreMergedUpdateTest` (5 tests) failed to compile first, then passed; with the entry point forced to remove first and add afterwards, the chunk-count test fails (the remover decodes the 200 `spoc` chunks too). A selection of 66 test classes (1,266 tests: `TripleStore`, chunk, growth, replay, prepared-batch, store and connection tests) passes. Evidence appended to `fewer-chunk-rewrites-evidence.txt`.
- [x] (2026-12-15 10:05Z) Milestone 3: the LMDB sink keeps the last removal round of `deprecateAll` pending and hands it to the first add batch (`BulkAddQuadsOperation.mergedRemovals`); every other sink method applies it first, `close` drops it. The merged pass also runs without a replay journal, which is the normal case in a sail. `LmdbMergedUpdateSinkTest` (6 tests) failed first on the merged-pass check; 2 new `TripleStoreMergedUpdateTest` tests (7 in all) failed first on the journal fallback. A probe that never hands the round over fails 2 sink tests. The broad selection of 67 classes (1,274 tests) passes. Evidence appended to `fewer-chunk-rewrites-evidence.txt`.
- [x] (2026-12-15 15:40Z) Milestone 4: end-to-end measurement and module run. Harness A/B against 02d38d08c2: chunk writes per update 3.71 to 2.69, chunk decodes 3.68 to 2.66; update time unchanged within noise. The first module run found `QueryBenchmarkTest` losing statements; fixed in 85a76ee1ef (see Surprises). The module rerun (15,281 tests) shows only the known failures plus one flake that passes alone 3 of 3. Evidence appended to `fewer-chunk-rewrites-evidence.txt`.


## Surprises & Discoveries

- Observation (design, from the faster-encoder work): in the update harness, JFR method timing over 300,000 updates counted 1,112,903 `ChunkOutput.write` calls, 542,752 from `ChunkUpdater.writeChunk` and 570,151 from `ChunkRemover.put`. That is 1.81 add-side and 1.90 remove-side chunk writes per update.
  Evidence: `chunk-encoder-analysis.txt` (untracked, repository root).
- Observation (design, from the paused plan): only chunks touched by both a removal and an addition can be saved. In `posc` the old and new object sort to different places, so those chunks are touched once anyway. In `spoc` they share the chunk. The saving is therefore about one of the 3.7 rewrites per update.


- Observation (Milestone 0): baseline on 4c97d2e7a1, three plain harness runs (200,000 statements, 300,000 updates, transactions of 1000):

      insert 20.30, 20.18, 21.63 µs/stmt   update 37.01, 36.19, 43.92 µs/update   remove 15.90, 15.17, 15.27 µs/stmt

  A fourth run with JFR method timing (update 52.92 µs, inflated by the instrumentation) counted:

      ChunkRemover.load        570,422 calls  2.45 µs avg   (1.90 per update)
      ChunkRemover.put         570,151 calls  2.11 µs avg   (1.90 per update)
      ChunkUpdater.loadAnchor  535,198 calls  2.24 µs avg   (1.78 per update)
      ChunkUpdater.writeChunk  542,752 calls  2.09 µs avg   (1.81 per update)
      ChunkOutput.write      1,112,903 calls  1.44 µs avg

  Loads and writes take 4.93 s of the 15.9 s update phase (31%). A merged pass would save about one `ChunkRemover` load and write per update (the `spoc` removal), about 4.4 µs of the instrumented 52.9 µs, so about 8%, which matches the 5 to 8% expected in `Purpose / Big Picture`.
- Observation (Milestone 0): the method-timing filter must separate methods with `;`. A comma-separated filter matches nothing and the recording silently contains no `jdk.MethodTiming` events; the first attempt lost its counts this way. `Concrete Steps` now uses `;`.

- Observation (Milestone 1): inside one pass, a range that receives an addition can never end empty. Every removal in it precedes an addition that lands in it, and an addition is only rejected as a duplicate of a row that is not removed. Emptying happens only when an automatic flush (the 4096-pending or 64-range limit) writes a range between a removal and its addition. `flush` handles that case by deleting the record, and `anAutomaticFlushBetweenARemovalAndItsAdditionDeletesAnEmptiedChunk` covers it with a pending limit of 1.
- Observation (Milestone 1): when the removed tuple is itself a chunk's anchor, the `MDB_SET_RANGE` search lands on that chunk instead of after it. `locateStored` then reads the successor with `MDB_NEXT` for the upper bound and searches again to reposition. `loadAnchor` keeps its own behaviour: for an addition, an equal anchor means a duplicate.

- Observation (Milestone 2): a removal that the updater defers still costs one cursor search to find its chunk's bounds, and `ChunkRemover` searches again when it applies it. In the test, about 1,550 `posc` removals fall into chunks that get no addition, so each pays that extra search. If Milestone 4 shows this matters, remember the bounds of the last deferred chunk in `ChunkUpdater` and defer later removals in the same bounds without searching.
- Observation (Milestone 2): removals in a merged batch are journaled ahead of the batch's stores. Replay therefore reports store results at an offset; `writeLogicalAlignedBatch` sizes the replay result array as removals plus additions and copies the additions' part back. Removal statistics are never captured during replay, because `removeQuadDirect` records none. So the merged path records them directly after the native work, ahead of the additions' captured events, in the same order as removing first and adding afterwards.

- Observation (Milestone 3): the merged pass never ran in a real store. `usesReplayJournal()` is false whenever `TxnReplayPolicy.shouldTrack` sees enough headroom in the map, which is the normal case; the Milestone 2 tests passed because a bare `TripleStore` without a replay policy always tracks. A trace in the sink test showed the round handed over and `storeTriplesAlignedWithRemovals` falling back with `replay=false`. Without a journal, a full map ends in `growForTransactionRetry`, which aborts the native transaction and throws `LmdbTransactionRetryException`, so the whole transaction is retried. That is safe for the merged pass, because its callbacks run only after the native work succeeded. The fallback for stores without a journal was removed (see the revised Milestone 2 decision).
- Observation (Milestone 3): a probe that never handed the round over also failed `aRemovedStatementAddedAgainInTheSameFlushStays`. A first draft applied a round left pending at the end of `approveAllBulk`, after the add batches had been submitted, so it removed a statement the same flush had added again. Removals must be applied before any addition that does not carry them; a round still pending after an approval without rows is applied by the next sink call, and no addition has been reordered.
- Observation (Milestone 4): the module run found `QueryBenchmarkTest.simpleUpdateQueryIsolationNone` and `...ReadCommitted` losing 15 statements; they pass on the Milestone 2 sources. Cause: `ChunkUpdater.flush` returned early when no addition was pending (`pendingCount == 0`), so a cached range holding rows marked removed was never written. That happens when every addition that lands in a removal's chunk is already stored (`MDB_KEYEXIST`), for example when a transaction removes all `rdf:type` rows and adds back the original ones: `Changeset` drops a removal that is added again, so the sink receives the removals that are not re-added plus additions of which half are already stored. The removal was still reported as done, so counts and the secondary indexes dropped the row while `spoc` kept it; a later addition of the same statement then found it in `spoc` (`MDB_KEYEXIST`) and never reached the secondary indexes. Fix: `flush` also counts the rows marked removed since the last flush (`markedRemovals`) and only returns early when both are zero. `ChunkUpdaterRemovalTest.aRemovalWhoseChunkOnlyGetsStoredAdditionsIsWritten`, `TripleStoreMergedUpdateTest.removalsAreWrittenWhenEveryAdditionIsAlreadyStored`, and a duplicate-only batch in `randomMixedBatchesMatchASortedSet` (every fifth batch) failed before the fix. The model test missed it because its batches always had new additions in the same flush.
- Observation (Milestone 4): `LmdbLegacySemanticStoreTest.pendingRetirementDoesNotWaitForFinishedAsyncWriter` failed in the module run and in some single runs, also on the Milestone 2 sources, and passed in one run on 02d38d08c2. It does not hang: thread dumps of its child JVM (the test's `main` in "pending" mode) show `main` busy for about 7 s of CPU in 2,000 single-statement `approve` calls (value lookups in `ValueStore`), then waiting for the asynchronous removal of `deprecateByQuery`. Alone, the child takes 8.4 to 10.8 s with the pre-plan classes and with HEAD's (8 alternating pairs, both medians about 8.75 s), against the test's 15 s limit, so it fails whenever the machine is loaded. The pre-plan child shows the same profile. Not caused by this plan; not changed.

## Decision Log

- Decision: extend `ChunkUpdater` with removals instead of writing a new `ChunkMerger`.
  Rationale: `ChunkUpdater` already caches decoded chunks ("anchor ranges"), places additions that sort before a prefix's first chunk or into an empty prefix, and splits overflowing ranges into evenly filled chunks. A merged writer needs all of that, and reusing it removes the largest risk of the paused plan. A removal only needs a "removed" mark on a cached row and three extra cases when the range is written: an emptied range, a removed first row (the chunk's key), and the rule below for under-full chunks.
  Date/Author: 2026-12-15 / Claude.
- Decision: a removal goes through `ChunkUpdater` only when its chunk also receives an addition in the same pass. Every other removal is applied afterwards by `ChunkRemover`, exactly as today.
  Rationale: `ChunkRemover` keeps chunks well filled. It merges a chunk left with fewer than 8 entries into a neighbour, and `ChunkUpdater` has no such rule. Removal-heavy transactions therefore behave exactly as today. A chunk that gets both kinds of edits usually keeps its size, and if it does end under-full it is still a valid chunk. Deciding needs only the chunk's bounds, from a cursor search, and the next addition in sort order. So no chunk is decoded just to find out that it gets no addition.
  Date/Author: 2026-12-15 / Claude.
- Decision: keep the pending removals in the LMDB sink, not in `TripleStore`; only the last, partial removal round (at most `DEPRECATE_ROUND_SIZE`, 16384 statements) is kept pending; it is merged only into the first add batch that reaches `TripleStore.storeTriplesAligned`; every other sink entry point applies the pending removals first ("drains" them).
  Rationale (carried over from the paused plan, still valid): a removal that is not yet applied is invisible to anything that reads the native write transaction. In the sink the window between `deprecateAll` and `approveAll` is small and bounded by the sink's own methods. Inside `TripleStore`, every read (pattern selections, existence checks, counts, writer iterators) would have to drain first. That is many more places and easy to miss. A removal round can come from a changeset spilled to disk, so only the last partial round is held. All bulk add routes (prepared batches, `BulkAddQuadsOperation`, the buffered `pendingBulkAdd`) end in the private `storeTriplesAligned`, so one change there covers them.
  Date/Author: 2026-12-15 / Claude.
- Decision (Milestone 1): `anchorLoads()` keeps counting every `loadAnchor` call as before (including calls that find the tuple already stored as an anchor) and also counts each chunk that `remove` decodes. A removal that is deferred or not found decodes nothing and is not counted.
  Rationale: existing tests and the `TripleStore` test hook `chunkAnchorLoads()` rely on the old count for additions. "Loads" in the merged path means decoded chunks.
  Date/Author: 2026-12-15 / Claude.
- Decision (Milestone 2, revised in Milestone 3): the merged path is used with and without a replay journal. Only partial-index maintenance and a batch without additions make `storeTriplesAlignedWithRemovals` call `removeQuads` and then the aligned add path.
  Rationale: Milestone 2 kept stores without a journal on the old paths, assuming they are rare. They are the normal case (see Surprises), so that rule disabled the whole change. With a journal, map-full replays the batch's records, removals first. Without one, map-full fails the transaction for a retry, exactly as on the add path, and nothing has been reported. `mapFullWithoutReplayJournalFailsTheTransactionForRetryAndReportsNothing` covers it.
  Date/Author: 2026-12-15 / Claude.
- Decision (Milestone 3): `deprecateAll` keeps its last round pending even when that round is full, not only when it is partial. Each round is applied when the next statement needs room, so the last one is never applied inside `deprecateAll`.
  Rationale: a transaction of exactly `DEPRECATE_ROUND_SIZE` removals should merge like a smaller one, and the rule needs no special case.
  Date/Author: 2026-12-15 / Claude.
- Decision (Milestone 3): the handoff is a field on `BulkAddQuadsOperation` (`mergedRemovals`), set by `attachPendingRemovals` just before `submitOperation`. That covers both the statement path of `approveAllBulk` and the prepared path of `storePreparedStatements`, which also builds `BulkAddQuadsOperation`s. The fresh-value prepared path (`storeFreshPreparedStatements`), the single-row shortcut, and the operation's own scalar and legacy paths apply the removals on their own first.
  Rationale: one carrier for every aligned add route. The operation runs on the writer thread when multithreading is active, like `removeRound` through `runRemoval`, so the removal callbacks run on the same thread as before.
  Date/Author: 2026-12-15 / Claude.
- Decision (Milestone 3): after a merged call the operation removes its value IDs from `mutationUnusedIds()` again.
  Rationale: removing first marks the removed rows' value IDs as possible garbage, and the add batch then clears its own IDs. In the merged call the removal callback runs after the batch has cleared them, so clearing again keeps the set identical to removing first.
  Date/Author: 2026-12-15 / Claude.
- Decision (Milestone 3): `prepare` and `flush` drain after `checkWriteAttemptAdmission`; `close` drops the pending round.
  Rationale: a revoked write attempt must not write. `close` after `flush` finds nothing pending; `close` without `flush` rolls the transaction back, so the round must not be written.
  Date/Author: 2026-12-15 / Claude.
- Decision (Milestone 2): secondary indexes are fed only the removals the main index actually removed, in each index's order, through the same feed (`MergedRemovalFeed`). Context decrements run after the batch's increments.
  Rationale: this is what `removeQuadsBatched` does for removals. Decrementing after incrementing means a context that loses and gains statements in one batch never reaches zero, so its count record is never deleted and written again.
  Date/Author: 2026-12-15 / Claude.
- Decision: when a removal and an addition carry the same tuple, the removal is applied first, so the tuple ends up stored.
  Rationale: the journal replays removals before additions (Milestone 2), so the merged pass must give the same result. A `Changeset` keeps its removed and added sets disjoint, so this is not expected; the rule only makes the outcome well defined.
  Date/Author: 2026-12-15 / Claude.
- Decision: stores with partial-index maintenance (`TripleStore.hasPartialIndexMaintenance()`) do not merge.
  Rationale: their add path already writes one statement at a time, so there is no batch to merge with. Their pending removals are drained before the batch.
  Date/Author: 2026-12-15 / Claude.


## Outcomes & Retrospective

Each chunk touched by both a removal and an addition in one transaction is now rewritten once per index. In the update harness (200,000 statements, 300,000 single-object replacements in transactions of 1,000, indexes `spoc,posc`), chunk writes per update fell from 3.71 to 2.69 and chunk decodes from 3.68 to 2.66, measured with JFR method timing against 02d38d08c2. `ChunkRemover` now handles 0.88 chunks per update instead of 1.90. That is below the about 2.8 writes the purpose estimated.

Update time did not improve measurably. In the four undisturbed alternating pairs the median update time fell from 37.6 to 33.4 µs, but the insert phase, which this change does not touch, fell by a similar 10% in the same runs; corrected for that, the gain is about 0 to 4%, inside this machine's noise. Two costs eat most of the saved work. A removal whose chunk gets no addition now pays a cursor search in `ChunkUpdater.remove` (`locateStored`) before `ChunkRemover` searches again; in the harness that is about 0.9 removals per update, nearly all in `posc`. And `ChunkUpdater.writeChunk` takes 2.29 µs per call instead of 1.86 µs. The follow-up plan `core/sail/lmdb/execplan-cheaper-deferred-removals.md` addresses both.

Two mistakes were caught late, both because a narrower test passed. First, the merged path was restricted to stores with a replay journal (Milestone 2), but a sail's transactions normally keep none, so the change did nothing end to end until Milestone 3's sink test traced it. Second, `ChunkUpdater.flush` dropped removals when a flush had no new additions; the random model test never produced such a flush, and only the module run's `QueryBenchmarkTest` (a DELETE/INSERT round trip on 613,157 statements) found it. Lessons: drive new low-level paths from the public API at least once before trusting their unit tests, and give model tests degenerate batches (only duplicates, only removals) on purpose.

The module run with the fix (15,281 tests) fails only in `LmdbReflexivePathTest` (known, pre-existing) and the untracked `ScratchFlatVocabLayoutTest`; `LmdbIndexAwareJoinOrderPlanningTest.plannerPrefersFeedsBeforeFilteredNameWithoutPosc` failed once and passed alone three times. `LmdbLegacySemanticStoreTest.pendingRetirementDoesNotWaitForFinishedAsyncWriter`, which failed in the first module run, was shown to be a pre-existing timing flake.


## Context and Orientation

All paths are relative to the repository root. Sources are in `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/`, tests in `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/`.

A "quad" is one statement as four numeric IDs: subject, predicate, object and context (0 is the default graph). An "index" (`TripleIndex`) stores all quads sorted by a field order such as `spoc`. `TripleStore.indexes` holds the indexes, and the first one is the "main index". `TripleIndex.toEntry(tuple, s, p, o, c)` writes a quad into a `long[4]` "tuple" in that index's order. Each index has two LMDB databases, one for explicit and one for inferred statements (`index.getDB(explicit)`).

A "chunk" is one LMDB record of an index. Its key is its first tuple (the "anchor") as four unsigned varints. Its value holds the remaining tuples, delta- and bit-packed per column, followed by a footer with the count. A chunk holds at most `Chunks.MAX_CHUNK_SIZE` (32) tuples; below `Chunks.MIN_CHUNK_SIZE` (8) it is "under-full". Under-full chunks are valid, only less compact. Every tuple of a chunk sorts at or after its anchor and before the next chunk's anchor. An index may have a "split point" (0 or 1): a chunk never holds tuples whose first `splitPoint` fields differ. `util/ChunkInput` decodes a chunk and `util/ChunkOutput` encodes one. `ChunkOutputGoldenTest` guarantees the byte format.

`ChunkUpdater` (`ChunkUpdater.java`, about 515 lines; read it all before Milestone 1) is the insert writer. `add(cursor, keyVal, dataVal, tuple)` finds or loads the "anchor range" that contains the tuple:
- `findAnchor` searches the cached ranges.
- `loadAnchor` does one `MDB_SET_RANGE` cursor search, then `MDB_PREV` or `MDB_LAST`, and decodes the chunk found. Its `lower` bound is the chunk's anchor, or the split prefix followed by zeros for a "gap" range before a prefix's first chunk. Its `upper` bound is the next anchor in the same prefix.
- It records the tuple as pending and returns `MDB_SUCCESS`, or `MDB_KEYEXIST` for a stored or pending duplicate.

Each `AnchorState` holds `existingTuples` (decoded rows, stride 4), `existingCount`, `lower`, `upper`, `hasUpper`, and `pendingIndexes` (offsets into the flat `pendingTuples`). `flush(cursor, keyVal, dataVal)` walks the ranges in order and merges each range's existing rows with its sorted pending tuples into a `ChunkOutput`:
- `append` starts a new output chunk whenever the current one reaches `chunkTarget`.
- `writeChunk` encodes it and calls `mdb_cursor_put(cursor, key, value, 0)`, which inserts or overwrites the record with that key.
- A range whose additions all sort after its existing rows ("append-only") fills chunks completely, and a full existing chunk is left untouched.
- Other ranges are "balanced": spread evenly over the fewest chunks.

`add` flushes automatically when 64 ranges (`DEFAULT_MAX_ANCHORS`) or 4096 pending tuples are cached. `anchorLoads()` counts loads, for tests. `TripleStore` keeps one shared instance in the field `updater` (around line 5588), exposed for tests as `chunkAnchorLoads()` just below it.

`ChunkRemover` (`ChunkRemover.java`) is the streaming remove writer. It is fed tuples in index order through `remove(cursor, keyVal, dataVal, tuple)`, which returns `MDB_SUCCESS` or `MDB_NOTFOUND`. It holds one current chunk at a time and writes it in `finish`:
- it deletes an emptied chunk;
- it overwrites a chunk in place with `MDB_CURRENT`;
- it re-keys a chunk whose anchor was removed (deletes the old key and writes the new one);
- it merges an under-full survivor into its successor or predecessor when the union fits and shares the split prefix.

`chunkLoads()` counts loads. `TripleStore` keeps one instance in `chunkRemover`, exposed as `chunkRemoverLoads()`.

The removal path in `TripleStore.java`:
- `removeQuads(subj[], pred[], obj[], context[], count, explicit, handler)` first keeps only stored quads (`storedQuadsInInputOrder`, one read-only pass over the main index), then calls `removeSelectedBatch`.
- `removeSelectedBatch` journals every quad and runs `removeQuadsBatched`: the main index with `ChunkRemover`, then each secondary index in its own order, then partial or staging indexes and per-context counts.
- On map-full it calls `resizeAndReplay`, and at the end it calls `recordFanOutRemoved` and `handler.accept(quad)` per quad.

The add path in `TripleStore.java` runs through three methods:
- The private `storeTriplesAligned(subject, predicate, object, context, count, explicit, mayHaveInferred, addedConsumer, SortedIndexEntries main, PreparedSecondaryIndexesSupplier secondary)` wraps `writeLogicalAlignedBatch`.
- `writeLogicalAlignedBatch` estimates and reserves map space (`prepareForMutation`), journals one store record per quad when `usesReplayJournal()`, and runs the physical write. On `MapFullException` it calls `resizeAndReplay(firstRecord, added)`.
- The physical write, `storeTriplesAlignedOptimized` (around line 7186), feeds the main index to `updater` and records which quads were new. It removes "promoted" quads from the inferred plane when an explicit quad replaces an inferred one (`promotedFromImplicit`), and adjusts statement and context counts. Then it feeds each secondary index, either from prepared sorted entries (`SortedIndexEntries`) or by sorting the added positions with `sortStatementIndicesByLeadingFields`.

The journal: `mutationJournal.mark()` returns the number of the next record, and records are numbered consecutively. `resizeAndReplay(captureStart, replayResults)` aborts the native transaction, grows the map, and re-applies every journal record of the transaction in order: removals through `removeQuadDirect`, stores through `storeTripleDirect`. The result of each store at or after `captureStart` goes to `replayResults[record - captureStart]`. A merged pass must therefore journal its removals and stores in one consecutive run and pass the mark taken before the first removal.

The sink (`LmdbSailStore.java`, private inner class `LmdbSailSink`): at the default isolation, a commit calls `deprecateAll(Set<Statement>)` (around line 12677), then `approveAll(Set<Statement>, Set<Resource>)` (around line 11507), then `flush()`. These calls come from `Changeset.sinkDeprecated`/`sinkApproved` in `core/sail/base`, invoked by `SailSourceBranch.flush`.
- `deprecateAll` resolves statements to IDs in rounds of `DEPRECATE_ROUND_SIZE` (16384) and calls `removeRound` (around line 12756) for each. `removeRound` runs `tripleStore.removeQuads`, either directly or, when `multiThreadingActive`, on the native writer thread. The removal callback is `removedQuadHandler(explicit, counter)`.
- `approveAll` goes through `approveAllBulk`. That builds either a `PreparedStatementBatch` (explicit sink, at least 1024 statements) for `storePreparedStatements`, or `BulkAddQuadsOperation`s (class around line 3491). Both end in `TripleStore.storeTriplesAligned` on the writer thread.
- Single `approve` calls may be buffered in `pendingBulkAdd` or `pendingPreparedApprovals` and written by `flushPendingBulkAdd()`.

NONE isolation with native checkpoints (`nativeCheckpoints`) uses a different protocol and is out of scope: it never holds removals pending.

The update harness is the untracked scratch test `ScratchChunkFillTest#batchedTransactions` in the test directory (never commit it). With indexes `spoc,posc` it:
1. seeds 20,000 subjects;
2. inserts 200,000 random statements over 8 predicates with integer literal objects;
3. runs updates: in transactions of `scratch.txn` statements it removes a random statement `(s, p, o)` and adds `(s, p, o')` with a fresh literal.

It prints lines such as:

    SCRATCH txn=1000 update: 300000 updates in 9695.4 ms (32.32 us/update)

`-Dscratch.update.jfr=<file>` records the update phase with JFR. `-Dscratch.methodTiming=<filter>` also enables the JDK 25 event `jdk.MethodTiming` for the methods in the filter, a semicolon-separated list (commas silently match nothing) such as `org.eclipse.rdf4j.sail.lmdb.ChunkUpdater::writeChunk`. If the harness is missing, recreate it as described in Milestone 0 of `execplan-single-merge-pass.md`.

The environment: JDK 25 (`export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 PATH=$JAVA_HOME/bin:$PATH`). Every Maven command uses `-o -Dmaven.repo.local=.m2_repo`. Never pass `-am` or `-q` to a test run, and never delete untracked files.


## Plan of Work

### Milestone 0: baseline

Record the numbers the end result is judged against, on the current HEAD. Run the harness three times with 300,000 updates and transactions of 1000. In one of the runs, add method timing for:
- `ChunkUpdater::writeChunk` and `ChunkUpdater::loadAnchor`;
- `ChunkRemover::put` and `ChunkRemover::load`;
- `ChunkOutput::write`.

Print the recording with `jfr print --events jdk.MethodTiming <file>` and read each method's `invocations`. Divide by 300,000 to get chunk writes and chunk loads per update, per writer. Record the three update times and these counts in `Surprises & Discoveries`, and save the raw output in an untracked `fewer-chunk-rewrites-evidence.txt` at the repository root. The expected baseline is about 1.8 writes per update for `ChunkUpdater` and 1.9 for `ChunkRemover`.

### Milestone 1: removals in ChunkUpdater

Teach `ChunkUpdater` to apply a removal to a range that also receives an addition. Add to `ChunkUpdater`:

    static final int REMOVAL_DEFERRED = ...;   // a value distinct from every LMDB return code, e.g. Integer.MIN_VALUE
    int remove(long cursor, MDBVal keyVal, MDBVal dataVal, long[] tuple, long[] nextAddition) throws IOException
    long removedRows()                         // for tests: rows marked removed since creation

`remove` is called by a caller that feeds removals and additions together in strictly ascending tuple order, removals before additions on equal tuples. `nextAddition` is the next addition that caller has not yet fed, or `null` if none is left. It does the following:

1. If a cached range contains `tuple` (`findAnchor`), mark the matching existing row as removed and return `MDB_SUCCESS`. If no unremoved row matches, return `MDB_NOTFOUND`. A pending tuple equal to `tuple` cannot occur under the ordering rule; assert it.
2. Otherwise locate the chunk's bounds without decoding: the same cursor steps as `loadAnchor` (`MDB_SET_RANGE`, then `MDB_PREV` or `MDB_LAST`). Split `loadAnchor` into a locate step and a decode step to share that code.
   - If the located range is a gap range (no stored chunk in the prefix), return `MDB_NOTFOUND`.
   - If `nextAddition` is `null` or falls outside the range's bounds (use `inRange` on the located bounds), return `REMOVAL_DEFERRED` without decoding. The caller removes the tuple later with `ChunkRemover`.
   - Otherwise decode the range as `loadAnchor` does, cache it, then apply step 1.
3. The automatic flush limits apply as in `add`: flush before caching a new range when 64 are cached.

Represent removal marks as one `long removedBits` per `AnchorState` (an existing chunk has at most 32 rows), cleared when the range is loaded. `containsExisting` must ignore removed rows, so a removed tuple can be added again. `flush` changes in these ways:
- A range with removed rows but no pending tuples is no longer skipped.
- The merge loop skips removed existing rows.
- `rangeRemaining` counts only surviving rows plus pending tuples.
- The append-only shortcut (leaving a full existing chunk untouched) applies only when no row is removed.
- If the range's first existing row (its key) is removed, delete that record before writing the range: position the cursor on the old key with `MDB_SET` and call `mdb_cursor_del`. The first output chunk then gets the new first tuple as its key. It cannot sort before the old key, because every tuple of the range is at or after `lower`.
- If nothing survives and nothing is pending, delete the record and write nothing.
- Under-full results are written as they are (see the `Decision Log`).

Tests first, in a new `ChunkUpdaterRemovalTest`. Set it up like `ChunkRemoverTest`: an LMDB environment in a `@TempDir`, one database, one write transaction and one cursor. Fill the database through `ChunkUpdater.add` plus `flush`. The test cases:
- A removal and an addition in the same chunk load it once (`anchorLoads()` grows by 1) and give the expected rows.
- A removal with no addition in its chunk returns `REMOVAL_DEFERRED` and decodes nothing (`anchorLoads()` unchanged).
- Removing a chunk's first row while adding a larger tuple re-keys the chunk. Decoding the whole database shows no stale record.
- Removing every row of a chunk while adding into the neighbouring range deletes the emptied record.
- Removing and then adding the same tuple leaves it stored. Adding a stored tuple returns `MDB_KEYEXIST`.
- Additions that overflow a chunk with removals still split it into evenly filled chunks of at most 32, never across the split prefix (split points 0 and 1).
- A random test for split points 0 and 1: fill 20,000 tuples, then apply 60 random batches that mix removals and additions. Each batch is fed in sorted order through `remove`/`add`, deferred removals afterwards through a `ChunkRemover`, then `flush`/`finish`. After each batch, compare the decoded database with a `TreeSet<long[]>` model, check that no chunk holds more than 32 tuples, and check that every chunk's key equals its first tuple.

`remove` does not exist yet, so the test first fails to compile; record that as the failing evidence. Then implement and make the test pass. Run `ChunkUpdaterTest`, `ChunkRemoverTest`, `ChunkOutputGoldenTest` and `ChunkInputRoundTripTest` as well: add-only behaviour must not change.

### Milestone 2: TripleStore merged entry point

Add one package-private entry point to `TripleStore`, for the sink and the tests:

    void storeTriplesAlignedWithRemovals(long[] removeSubj, long[] removePred, long[] removeObj,
            long[] removeContext, int removeCount, Consumer<long[]> removedHandler,
            long[] subj, long[] pred, long[] obj, long[] context, int count, boolean explicit,
            boolean mayHaveInferred, IntConsumer addedIndexConsumer, SortedIndexEntries preparedMainIndex,
            PreparedSecondaryIndexesSupplier preparedSecondaryIndexesSupplier) throws IOException

Removals and additions use the same plane (`explicit`). Its steps:

1. If `removeCount == 0`, call the existing `storeTriplesAligned`. If `hasPartialIndexMaintenance()`, call `removeQuads` and then the existing add path.
2. Keep only stored removals with `storedQuadsInInputOrder`.
3. Journal and reserve space, extending `writeLogicalAlignedBatch` or writing a sibling of it. Include the removals in the map-space estimate. Journal every kept removal and then every addition in one consecutive run. Remember the mark before the first removal (`removeStart`).
4. Physical pass, per index (main index first, then each secondary index in its own order):
   - Sort the kept removals into the index's order, and the additions as `storeTriplesAlignedOptimized` does today (prepared readers or `sortStatementIndicesByLeadingFields`).
   - Feed both streams to `updater` in one ascending merge, removals first on equal tuples. Pass the next unfed addition as `nextAddition`, and collect the removals that return `REMOVAL_DEFERRED`.
   - Call `updater.flush`, then apply the deferred removals in order with `chunkRemover` (`reset`, `remove` per tuple, `finish`).
   - On the main index, an addition that returns `MDB_SUCCESS` is handled exactly as in `storeTriplesAlignedOptimized`: promotion from the inferred plane, staging synchronization, fan-out statistics and context increments. A removal counts as removed when either writer returned `MDB_SUCCESS`.
   - Then call `addStatementCount(explicit, added - removed)` once.
   - Secondary indexes use the main index's results: only removals that removed something and additions that added something are fed.
   - Finally apply staging synchronization and per-context decrements for the removed quads, as `removeQuadsBatched` does.
5. On `MapFullException`: under `isFrozenReplay()` throw `frozenCapacity(...)` as the existing path does. Otherwise call `resizeAndReplay(removeStart, results)` with `results` sized removals plus additions, and read the additions' results from offset `keptRemovals`. Replay applies removals and then stores, record by record. That gives the same final state as the merged pass, because removals precede additions on equal tuples.
6. After the native work, for every kept removal in input order, call `recordFanOutRemoved` and `removedHandler.accept`. Then call the added consumer for every added quad, as today.

Tests first, in a new `TripleStoreMergedUpdateTest`. Seed the data like `TripleStoreBatchedRemoveTest.seed`: 200 subjects with 24 kept and 8 removed statements each, so each subject fills one `spoc` chunk. The test cases:
- `updateRewritesEachTouchedChunkOncePerIndex`: remove the 8 statements of every subject and add 8 new ones with the same subject and predicate. Assert that `chunkAnchorLoads()` grew by at most the number of touched chunks over both indexes, and that `chunkRemoverLoads()` grew only by the `posc` chunks that get no addition. Assert contents, `countTriples` and context counts against a model.
- Removals of absent quads are ignored and not reported. The removed handler and added consumer are called once per actual change, in input order.
- An explicit addition of a previously inferred quad still promotes it (assert the inferred plane).
- Map-full injected on the first chunk write of the merged pass, using the Mockito `mockStatic(LMDB.class)` pattern of `TripleStoreBatchedRemoveTest.mapFullInTheMiddleOfABatchReplaysItAndReportsEveryQuadOnce`. The map grows, every change is reported once, and a reopened store has the expected contents.

### Milestone 3: the sink hands the last removal round to the first add batch

In `LmdbSailSink`:

1. Add fields for one pending removal round: four `long[]` arrays and a count. The values are already resolved to IDs, so nothing in them can go stale within the transaction.
2. In `deprecateAll`, apply every full round as today, but keep the last partial round in the pending fields instead of calling `removeRound`. The single-statement shortcut (`deprecated.size() == 1`) and any path that resolves statements differently (read `deprecateAll` in full) stay immediate.
3. Pass the pending round to the first add batch: the prepared path (`storePreparedStatements` and the operation that calls `tripleStore.storePreparedTriples`) and `BulkAddQuadsOperation`.
   - Give the arrays to the operation object when it is created, so asynchronous execution on the writer thread sees a stable copy, and clear the sink fields at that moment.
   - The operation calls `storeTriplesAlignedWithRemovals` with `removedQuadHandler(explicit, new long[1])` as the removal callback. The prepared path needs a sibling of `storePreparedTriples` that takes the removal arrays.
   - The scalar path (`storeTriple` for a single statement) drains first instead.
4. Drain (call `removeRound` with the pending arrays, then clear them) at the start of every other `LmdbSailSink` method that writes or reads the store: `approve`, `deprecate`, `deprecateAll` itself (before resolving a new round), `clear`, `deprecateByQuery`, `observe`/`observeAll`, the namespace methods, `flush`, `prepare`, and the paths that start or end the native transaction. List the sink's methods with `grep -n "public .*(" core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbSailStore.java` and check each one inside `LmdbSailSink`. `close` without `flush`, and rollback, clear the pending fields without writing.

As built (Milestone 3): the tests are `connectionUpdatesRemoveInTheSamePassAsTheyAdd`, which asserts growth of the new test hook `TripleStore.chunkUpdaterRemovedRows()` (rows the insert writer removed) instead of comparing load counts, `pendingRemovalsAreWrittenByFlushWithoutAdditions`, `pendingRemovalsAreDroppedOnRollback`, `aQueryRemovalAfterPendingRemovalsSeesThemApplied` (the drain before `deprecateByQuery`), `pendingRemovalsBeforeASingleAdditionAreApplied` (the single-row shortcut) and `aRemovedStatementAddedAgainInTheSameFlushStays` (the order of removals and additions).

Tests first, in a new `LmdbMergedUpdateSinkTest`:
- `connectionUpdatesRewriteSharedChunksOnce`: through a repository connection, replace the objects of 1000 committed statements in one transaction. Assert that `chunkAnchorLoads()` grew by fewer than additions plus removals per index would need without merging, and that the contents are right before and after reopening the store.
- `pendingRemovalsAreWrittenByFlushWithoutAdditions`: a transaction that only removes still removes.
- `pendingRemovalsAreDroppedOnRollback`: remove, then roll back. Nothing is removed and the next transaction is unaffected.
- One test per drain point that the public API can reach, for example `clear(graph)` after `remove(...)` in the same transaction, a removal followed by a single `add`, and a removal followed by a query in the same transaction.

### Milestone 4: measurement and module run

Run the harness three times on the commit before Milestone 1 and three times on the final commit, alternating, with JFR method timing on one run of each, as in Milestone 0. Record per update:
- time;
- chunk writes per writer;
- chunk loads.

Record also the `insert` and `remove` lines; they must not get worse. Then run the full module (`python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs`) and compare its failures against the known ones:
- `LmdbReflexivePathTest`;
- the untracked `ScratchFlatVocabLayoutTest` and `ScratchRefCountFormatTest`; the latter does not compile, so move it out of the test tree during runs and put it back afterwards;
- the flaky `LmdbOverlayDatatypeSummaryMemoryTest` and `LmdbDirectAdjacencyRecoveryTest`, which pass when run alone.

Rerun any other failure alone three times before judging it. Write `Outcomes & Retrospective`.


## Concrete Steps

Run everything from the repository root `/home/ken/Projects/rdf4j-ws/rdf4j` with JDK 25 on the path.

Harness (Milestones 0 and 4); the `grep` keeps the result lines:

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs \
        -Dtest=ScratchChunkFillTest#batchedTransactions -Dscratch.statements=200000 -Dscratch.updates=300000 \
        -Dscratch.txn=1000 -Dscratch.update.jfr=<scratch dir>/update.jfr \
        '-Dscratch.methodTiming=org.eclipse.rdf4j.sail.lmdb.ChunkUpdater::writeChunk;org.eclipse.rdf4j.sail.lmdb.ChunkUpdater::loadAnchor;org.eclipse.rdf4j.sail.lmdb.ChunkRemover::put;org.eclipse.rdf4j.sail.lmdb.ChunkRemover::load;org.eclipse.rdf4j.sail.lmdb.util.ChunkOutput::write' \
        verify | grep SCRATCH
    jfr print --events jdk.MethodTiming <scratch dir>/update.jfr | grep -E "method|invocations"

After Milestone 1 splits `loadAnchor`, time the new decode method instead and note the name here.

Focused tests (each milestone):

    python3 .codex/skills/mvnf/scripts/mvnf.py ChunkUpdaterRemovalTest
    python3 .codex/skills/mvnf/scripts/mvnf.py TripleStoreMergedUpdateTest
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbMergedUpdateSinkTest

Neighbouring tests that must stay green: `ChunkUpdaterTest`, `ChunkRemoverTest`, `TripleStoreBatchedRemoveTest`, `LmdbBatchedDeprecateAllTest`, `ChunkOutputGoldenTest`.

Format and headers before each commit:

    mvn -o -Dmaven.repo.local=.m2_repo -T 2C process-test-resources -pl core/sail/lmdb
    (cd scripts && ./checkCopyrightPresent.sh)

New Java files start with the repository's EDL header for 2026 (copy it from `ChunkUpdater.java`, changing nothing but the year if needed), followed by `// Some portions generated by Claude Code`. Commit messages start with `GH-6364`. Commit at the end of each milestone.


## Validation and Acceptance

The work is accepted when all of the following hold:
- `ChunkUpdaterRemovalTest`'s random model test passes for split points 0 and 1.
- `TripleStoreMergedUpdateTest` shows each touched chunk loaded once per index, and correct contents, counts, callbacks and map-full recovery.
- `LmdbMergedUpdateSinkTest` shows pending removals applied at every drain point and dropped on rollback.
- In the harness, chunk writes per update fall from about 3.7 to 3.0 or fewer, update time does not get worse, and insert and removal times are unchanged. An update-time gain of 5 to 8% is expected but lies within this machine's run-to-run noise, so it is reported, not required.
- The module run shows no failures beyond the known list.


## Idempotence and Recovery

All steps can be repeated. The tests use temporary directories, and the harness writes its store under `target`. If a milestone's change breaks neighbouring tests and cannot be fixed quickly, revert only the files of that milestone, for example `git show HEAD:<path> > <path>`. Never use `git checkout --`, and never delete untracked files. Record why in the `Decision Log`. The merged path is used only through the new entry point, so reverting Milestone 3's sink changes alone restores today's behaviour while keeping Milestones 1 and 2 testable.


## Artifacts and Notes

Chunk-writer counts that motivate the plan (300,000 updates, transactions of 1000, `chunk-encoder-analysis.txt`):

    method = org.eclipse.rdf4j.sail.lmdb.ChunkUpdater.writeChunk(long, MDBVal, MDBVal)
    invocations = 542752
    method = org.eclipse.rdf4j.sail.lmdb.ChunkRemover.put(long, MDBVal, MDBVal, ChunkOutput, int)
    invocations = 570151

Update time after the faster chunk encoder (`chunk-encoder-benchmark.txt`, three runs): 32.32, 39.14 and 32.09 µs per update.


## Interfaces and Dependencies

No new dependencies. New or changed package-private API:

- In `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/ChunkUpdater.java`: `static final int REMOVAL_DEFERRED`, `int remove(long cursor, MDBVal keyVal, MDBVal dataVal, long[] tuple, long[] nextAddition)`, and `long removedRows()`.
- In `TripleStore.java`: `void storeTriplesAlignedWithRemovals(...)` with the signature given in Milestone 2, and a sibling of `storePreparedTriples` that takes removal arrays.
- In `LmdbSailStore.java`: the private pending-round fields and drain method of `LmdbSailSink`.

Nothing becomes public; the narrowest visibility is used throughout.

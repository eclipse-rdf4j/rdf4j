# Batched chunk deletes: rewrite each touched chunk once when removing many statements

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and
`Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with
`.agent/PLANS.md` at the repository root.

## Purpose / Big Picture

The LMDB store (module `core/sail/lmdb`) keeps every statement in several sorted indexes, for example `spoc` and
`posc`. On this branch (`lmdb-chunks`, issue GH-6364) each LMDB entry of such an index is a "chunk" holding up to 32
statements. Removing many statements at once, such as `connection.remove(null, p, null)`, `connection.clear(graph)`
or `connection.clear()`, currently deletes them one at a time. Every single statement first checks that it exists,
then for each index opens a new cursor, searches the tree, decodes the chunk, re-encodes it without that one
statement and writes it back. If 32 removed statements sit in the same chunk, that chunk is decoded, rewritten and
written 32 times per index.

After this change a pattern removal deletes its statements in batches. Each index sees the batch in its own sort
order, and each touched chunk is loaded once and written once (or deleted, if nothing survives). Users see the same
results, the same callbacks and the same counts, only faster. To see it working, run the new test
`TripleStoreBatchedRemoveTest`. It removes one predicate's statements and asserts that each index loads each touched
chunk once. A timing harness (Milestone 4) shows removal by pattern getting faster per statement; the baseline is
about 30–34 µs per statement for 200k statements in transactions of 1000.

Removing single statements through the API (`connection.remove(s, p, o)` with everything bound) is not expected to
get faster. Measurements on this branch showed that time is spent mostly before the chunk code, in
`SailSourceConnection.remove` looking the statement up; chunk deletion was only about 13% of it.

## Progress

- [x] (2026-12-13 21:30Z) Research and design (this document).
- [x] (2026-12-13 23:05Z) Milestone 1: `ChunkRemover` streaming remover; `ChunkRemoverTest` 8/8, including 60 random
  batches per split point against a `TreeSet` model.
- [x] (2026-12-13 23:20Z) Milestone 2: `removeSelectedBatch` + `removeQuadsBatched` wired into
  `removeTriplesByContext` for rounds of more than one quad. `TripleStoreBatchedRemoveTest`: the load test failed with
  the batched path disabled (0 loads) and passes with it (450 loads, see Surprises); 6/6. Regression set 310/310.
- [x] (2026-12-13 23:45Z) Milestone 3: `mapFullInTheMiddleOfABatchReplaysItAndReportsEveryQuadOnce` injects
  `MDB_MAP_FULL` on the batch's first chunk write; it fails when `resizeAndReplay` is dropped from
  `removeSelectedBatch` and passes with it. Recovery suites 134/134.
- [x] (2026-12-14 00:10Z) Milestone 4 (measurement): `clear()` 2.0–2.4× faster; `remove(null, p, null)` through a
  repository connection unchanged, because it does not reach the batched path (see Surprises).
- [x] (2026-12-14 01:00Z) Milestone 4 (full module run): 15,155 tests, the two known failures, plus
  `LmdbDirectAdjacencyRecoveryTest.aCommitRightAfterTheBuildSnapshotIsReplayedOrRecoveredFrom` (adjacency still
  CONSOLIDATING after 0.09 s). That test adds one statement and removes none; it passed in four earlier full runs
  and 3/3 when run alone afterwards, so it is a timing race unrelated to this change.
- [ ] Follow-up, not started: batch `LmdbSailStore` sink `deprecateAll` (see Decision Log).

## Surprises & Discoveries

- Observation: the existence check before each removal is redundant for the main index. `removeQuadDirect` calls
  `tripleExistsInMainIndex` (one cursor open, one tree search, one chunk decode) and then deletes from every index.
  The main-index delete itself already reports whether the statement was there.
  Evidence: `TripleStore.removeQuadDirect` and `TripleStore.deleteIndexEntry`, which returns `MDB_NOTFOUND` when
  `Chunks.deleteFromChunk` finds nothing.
- Observation: a missing tuple in a secondary index is silently tolerated today. `checkMutationResult` only throws for
  `MDB_MAP_FULL` and real errors, and `LmdbUtil.E` returns `MDB_NOTFOUND` without throwing. The batched path must
  keep that tolerance (see Decision Log).

- Observation: a chunk can be loaded once per selection round, not once per removal. `removeTriplesByContext`
  selects at most 1024 quads per round, in the order of the index that answers the pattern. Removing one predicate
  (1600 statements over 200 subjects, scanned through `posc`, so by object) touches every subject's `spoc` chunk
  in both rounds: 2 × 200 + 50 `posc` chunks = 450 loads. The per-statement path decoded a chunk for each
  of the 1600 statements in each index, plus one existence check per statement.
  Evidence: `TripleStoreBatchedRemoveTest.patternRemovalLoadsEachTouchedChunkOncePerIndex` first asserted at most
  260 loads and saw 450; the bound now includes the rounds.

- Observation: a real map-full in the middle of a removal batch is hard to provoke, because `prepareForMutation` grows
  the map before each selection round when it nears its limit. The test therefore injects `MDB_MAP_FULL` with
  Mockito's `mockStatic(LMDB.class)`, as other tests in this module intercept LMDB. Recovery after it is real:
  the native transaction is aborted, the map grows (10 MiB before) and the journal is replayed.
  Evidence: with `resizeAndReplay` removed, the test fails at "map grew during replay ... 10485760L".

- Observation: at the default isolation level, `RepositoryConnection.remove(null, p, null)` and single removals do not
  reach the batched path. `SailSourceConnection` collects them in a `Changeset` (in `core/sail/base`), whose flush
  calls `sink.deprecateAll(Set<Statement>)`. The LMDB sink in `LmdbSailStore` does not override it, so `SailSink`'s
  default calls `deprecate(statement)` once per statement, and each becomes a one-quad round of
  `removeTriplesByContext`, which keeps the per-quad path. Only `clear()` and `clear(graph)` (sink `clear` →
  `removeStatements(null, null, null, ...)`), and `deprecateByQuery` (sinks without a `Changeset` and without
  connection listeners) reach it.
  Evidence: a JFR profile of the scratch harness's removal phase on the batched branch: 106 of 230 samples are in
  `TripleStore.removeTriplesByContext`, all of them called from `LmdbSailStore$...deprecate` and through
  `removeQuadDirect`; none in `removeSelectedBatch`.

## Decision Log

- Decision: the plan's predecessor-merge and successor-absorb rules hold for a whole range, but the random test only
  asserts chunk sizes of 1..32 and a mean fill above 14, not "only the last chunk of a prefix is under 8".
  Rationale: random inserts through `Chunks.mergeChunk` leave small chunks by themselves (an append past a full
  chunk starts a singleton), so that stricter invariant does not hold even before any removal.
  Date/Author: 2026-12-13, Claude Code.

- Decision: implement a new, separate streaming class `ChunkRemover` rather than adding a delete mode to
  `ChunkUpdater`.
  Rationale: `ChunkUpdater` is built for inserts arriving in any order: a hash table of pending tuples, a cache of 64
  loaded chunk ranges, and even re-chunking on flush. Batched removal always has sorted input per index (we sort it),
  so a simple merge over the index needs only the current chunk and the tuples that survive from it. Mixing both
  modes in one class would complicate the insert path that was just tuned.
  Date/Author: 2026-12-13, Claude Code.
- Decision: always decode a touched chunk, even when the number of removals in its range equals its tuple count.
  Rationale: equal counts do not prove that every removed tuple is in the chunk; a missing tuple would leave a
  survivor. Decoding is cheap next to the LMDB tree searches and writes this change removes. The saving that matters
  is not re-encoding or writing a chunk that becomes empty: it is deleted with `mdb_cursor_del`.
  Date/Author: 2026-12-13, Claude Code.
- Decision: batch only `TripleStore.removeTriplesByContext`, which already collects up to 1024 statements before
  mutating. Leave `removeNativeChunkQuads` (the NONE-isolation path) and journal replay inside `resizeAndReplay`
  per statement for now.
  Rationale: `removeNativeChunkQuads` reports map-full per chunk of quads through `LmdbNativeChunkFullException`,
  with recovery owned by `LmdbSailStore`; changing it means redesigning that protocol. Replay is rare. Both can be
  follow-ups once the batched primitive exists.
  Date/Author: 2026-12-13, Claude Code.
- Decision: stop after Milestone 4 and propose batching `deprecateAll` as a separate step instead of folding it into
  this plan.
  Rationale: it changes `LmdbSailStore`'s sink (value-ID resolution, multithreaded stateful operations, legacy
  language semantics, NONE isolation), which this plan did not research. Its callback contract also differs:
  removal counts and backup/estimator callbacks must follow actual removals.
  Date/Author: 2026-12-14, Claude Code.
- Decision: a batch of size 1 keeps using `removeQuadDirect`.
  Rationale: a fully bound `remove(s, p, o, c)` produces a selection of one statement; sorting and building the
  remover state would add cost with nothing to share.
  Date/Author: 2026-12-13, Claude Code.
- Decision: keep the existing callback order and timing as seen by callers. `handler.accept(quad)` and
  `recordFanOutRemoved` run once per selected statement, in the order the statements were selected, after the native
  batch has been applied.
  Rationale: callers (backup publication, estimator updates and unused-ID tracking in `LmdbSailStore`) do not care
  about the order relative to native writes inside one transaction, but they rely on exactly one callback per
  selected statement. Today the handler is also called for a selected statement that turned out to be missing;
  keep that.
  Date/Author: 2026-12-13, Claude Code.

## Outcomes & Retrospective

(2026-12-14) Milestones 1–3 are done: `ChunkRemover`, batched `removeTriplesByContext` and map-full recovery, each with
tests that fail without the change. Measured with the scratch harness (200k random statements over 50 predicates,
transactions of 1000, two alternated runs each; "before" is commit `b82c732341`):

    clear() of the remaining 107,427 statements   before 7.36 / 8.80 us/stmt   after 3.74 / 3.67 us/stmt
    remove(null, p0, null), 12,482 statements      before 29.07 / 31.39         after 35.33 / 33.45
    remove(s, p, o) x 100,000 in txns of 1000      before 52.36 / 52.00         after 55.18 / 58.70

`clear()` gets about 2× faster. The two `remove` rows do not use the batched path at all (see Surprises), so their
differences are run-to-run noise in this harness, not an effect of this change. The purpose stated at the top is
therefore met for clears, and for pattern removals that reach `deprecateByQuery`, but not yet for pattern removals
through a repository connection at the default isolation level.

Lesson: the plan assumed the user-facing pattern removal reached `removeTriplesByContext` as a pattern; it should
have been checked with a profile before writing the plan. The follow-up is to override `deprecateAll` in the LMDB
sink so that a committed `Changeset`'s removals go through `removeQuadsBatched` in rounds. That needs the per-quad
callbacks to run only for quads that were actually removed (a `Changeset` may deprecate statements that are not
stored), the legacy-format language path (`LegacySemanticScope`) to stay per statement, and NONE-isolation
(`nativeCheckpoints`) to keep its own path.

## Context and Orientation

All paths below are relative to the repository root. The module is `core/sail/lmdb`, sources in
`core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/`, tests in
`core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/`.

Terms used in this plan:

A "quad" is one statement as four numeric IDs: subject, predicate, object, context. Context 0 is the default graph.

An "index" (`TripleIndex`) stores all quads sorted by a field order such as `spoc` or `posc`. `TripleStore.indexes`
holds them; `indexes.getFirst()` is the "main index". `TripleIndex.toEntry(tuple, s, p, o, c)` writes a quad into a
4-element `long[]` in that index's field order; that array is called a "tuple". Each index has two LMDB databases,
one for explicit and one for inferred statements: `index.getDB(explicit)`.

A "chunk" is one LMDB entry of an index. Its key is the chunk's first tuple, the "anchor", written as four unsigned
varints. Its value encodes the remaining tuples (delta- and bit-packed) and ends with a footer holding the tuple
count. A chunk holds at most `Chunks.MAX_CHUNK_SIZE` (32) tuples. Tuples are sorted across chunks: every tuple of a
chunk sorts at or after its anchor and before the next chunk's anchor. Some indexes have a "split position"
(`index.getIndexSplitPosition()`, 0 or 1): a chunk never holds tuples whose first `splitPosition` fields differ. A
singleton chunk (one tuple) has an empty value.

`Chunks` (file `Chunks.java`) has the per-tuple operations. `Chunks.deleteFromChunk(cursor, 4, splitPoint, keyVal,
dataVal, tuple, false, keyScratch, valueScratch)` removes one tuple: it finds the chunk with one `MDB_SET_RANGE`
search (plus a step back with `MDB_PREV` or a jump to the end with `MDB_LAST`) and rewrites it through the private
`rewriteWithout`. That method keeps chunks reasonably full. If fewer than `Chunks.MIN_CHUNK_SIZE` (8) tuples remain,
it merges them into the successor chunk, or failing that the predecessor, provided the result fits into 32 tuples
and both share the split prefix. `Chunks.tupleCount(value, elements, splitPoint)` reads the count from the footer.
`ChunkInput` (in `util/ChunkInput.java`) decodes a chunk: construct it with duplicates of the key and value buffers
(it consumes their positions) and call `next()` until it returns null. Note that `next()` reuses its array, so clone
any tuple you keep. `ChunkOutput` (in `util/ChunkOutput.java`) encodes one: `addTuple` in sorted order, then
`write(keyScratch, valueScratch)`. `Chunks.getChunk` and `Chunks.chunkPool` pool `ChunkOutput` instances.

`ChunkUpdater` (file `ChunkUpdater.java`) is the batched insert writer. It is not changed here, but its
`loadAnchor` method is a good model for seeking a chunk range: `MDB_SET_RANGE`, then `MDB_PREV` (or `MDB_LAST` when
the search ran past the end), then check the split prefix.

The removal path in `TripleStore.java`:

`removeTriplesByContext(subj, pred, obj, context, explicit, handler)` is called by `LmdbSailStore` for
pattern removals and clears. Each round of its loop does the following:

1. calls `prepareForMutation()` when the map may grow;
2. scans up to 1024 matching quads into `selected`, closing the iterator before mutating;
3. for each quad, in order:
   - appends a journal record when `usesReplayJournal()`, keeping its position from `mutationJournal.mark()`;
   - calls `removeQuadDirect`;
   - calls `recordFanOutRemoved` and `handler.accept(quad)`.

On `MapFullException` it calls `resizeAndReplay(mapFullRecord, null)` and then finishes the callbacks for the quad
that failed. Replay aborts the native LMDB transaction, grows the map and re-applies the whole journal, including
records appended after the given mark.

`removeQuadDirect(s, p, o, c, explicit)` does the following:

1. returns false if `tripleExistsInMainIndex` is false;
2. for every index, `deleteIndexEntry`. Each call opens a cursor and calls `Chunks.deleteFromChunk`; for the main
   index it also decrements the statement count through `addStatementCount(explicit, -1)`;
3. `updatePartialIndexes(..., false)` keeps "partial indexes" in step. These are optional projections of the
   statements kept in `partialIndexes` and `stagingPartialIndexes`;
4. `synchronizeStagingQuad` keeps "staging indexes" in step. These are indexes that are being built while writes
   continue, kept in `stagingIndexes`;
5. `decrementContext(stack, context)` lowers the per-graph statement count in `contextsDbi`. An overload
   `decrementContext(stack, context, amount)` exists.

`sortStatementIndicesByLeadingFields(int[] indices, int length, TripleIndex index, long[] subj, long[] pred, long[]
obj, long[] context)` sorts statement positions of parallel arrays into an index's order (stable radix sort). The
insert path (`storeTriplesAlignedOptimized`) uses it per secondary index, and reuses the main-index order when that
saves work (`TripleIndex.shouldResetToMainIndexOrder`).

Existing tests to know: `ChunksTest` (per-tuple chunk operations against LMDB in a temp directory, with a 20k-step
random comparison against a `TreeSet`), `ChunkUpdaterTest`, `TripleStoreMainBatchOrderTest` (a model for counting
chunk loads), `LmdbReplayableRemoveTest`, `RemoveAddTest`, `LmdbCrashRecoveryTest` and `LmdbSailStoreTest`.

## Plan of Work

### Milestone 1: the streaming remover

Create `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/ChunkRemover.java`, a package-private final class
used by one writer thread. It removes a sorted run of tuples from one index database through one cursor.

It holds the following state:

- the tuple length (always 4 here) and the split point;
- the cursor and `MDBVal` handles, passed per call, like `ChunkUpdater`;
- the current chunk: its anchor as a `long[]`, its decoded tuples as a growable `long[]`, and whether it has been
  loaded;
- the anchor of the following chunk, so we know when a removal tuple leaves the current chunk's range;
- a `ChunkOutput` for writing;
- a counter `chunkLoads()` for tests.

`int remove(long cursor, MDBVal keyVal, MDBVal dataVal, long[] tuple)` returns `MDB_SUCCESS` when the tuple was found
and removed and `MDB_NOTFOUND` otherwise. Tuples must arrive in strictly ascending index order (assert this; equal
neighbours count as not found the second time). If the tuple sorts at or after the next anchor, or the current
chunk is not loaded, first `finish` the current chunk, then seek the tuple's chunk:

1. `MDB_SET_RANGE` with the encoded tuple. If the key found equals the tuple, that chunk starts with it.
2. Otherwise step back with `MDB_PREV`; if the search ran past the end, use `MDB_LAST`.
3. If the found chunk does not share the split prefix, or its anchor sorts after the tuple, the tuple is absent.
4. Otherwise decode the chunk into the current-chunk buffer and remember its anchor. Read the next anchor with
   `MDB_NEXT` and step back, or leave it unbounded at the end.

Then binary-search the tuple in the decoded buffer and mark it removed (a compacting copy at finish time is simpler
than shifting).

`void finish(long cursor, MDBVal keyVal, MDBVal dataVal)` writes the current chunk back if anything was removed from
it:

- If nothing survives, position the cursor on the old anchor (`MDB_SET`) and `mdb_cursor_del`.
- If survivors remain and the anchor survived, overwrite in place: position on the old anchor and put with
  `MDB_CURRENT`.
- If the anchor was removed, delete the old key and put the survivors under their new first tuple with flags 0.
- If fewer than `Chunks.MIN_CHUNK_SIZE` survive, apply the same merge rule as `Chunks.rewriteWithout`: absorb the
  successor chunk if it shares the split prefix and the union fits in 32. Because removals arrive in order, the
  absorbed successor may still have pending removals. Treat the union as the new current chunk: decode the
  successor into the buffer, delete its key, and keep the old anchor as the union's anchor. Removals in the
  successor's range then apply to the union.
- If there is no successor to absorb and a predecessor fits, merge into the predecessor as `rewriteWithout` does.

`void close()` frees native buffers, like `ChunkUpdater.close`. The caller must call `finish` after the last tuple.

Reuse, rather than copy, the varint helpers in `Chunks`. Where a private helper is needed from `ChunkRemover`
(`fitsWith`, `readAnchor`, `positionAt`), make it package-private in `Chunks`, not public.

Tests: create `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ChunkRemoverTest.java`, using the setup
pattern of `ChunksTest`: an LMDB environment in a `@TempDir`, one database, one write transaction and one cursor.
Cases:

- removing every tuple of a chunk deletes its key without writing a new one;
- removing the anchor re-keys the chunk under its next tuple;
- removing tuples from two neighbouring chunks loads each once (`chunkLoads() == 2`);
- an under-full survivor merges with its successor, and also when that successor has pending removals;
- a tuple not present returns `MDB_NOTFOUND` and changes nothing;
- chunks never merge across the split prefix (split point 1);
- a random test: fill 20k tuples with random inserts through `Chunks.mergeChunk`, then remove random sorted batches
  through `ChunkRemover`. After each batch compare the decoded database with a `TreeSet<long[]>` model, and check
  that no chunk holds more than 32 tuples and that only the last chunk of each split prefix holds fewer than 8.

### Milestone 2: batched removal in TripleStore

In `TripleStore.java` add a private method `removeQuadsBatched(List<long[]> quads, boolean explicit, boolean[]
removed)` that applies the native part of removing all quads:

1. **Main index.** Build parallel `long[]` arrays of subject, predicate, object and context from the list. Sort
   positions with `sortStatementIndicesByLeadingFields` for the main index. Open one cursor on
   `mainIndex.getDB(explicit)` and feed `ChunkRemover` in that order, then call `finish`. A position counts as
   removed when the remover returns `MDB_SUCCESS`; set `removed[position]` and count it. Skip later duplicates
   (equal tuples arrive adjacent) as not removed. Call `addStatementCount(explicit, -removedCount)` once.
2. **Secondary indexes.** For every other index, sort only the removed positions into that index's order. Reuse
   the main-index order when `TripleIndex.shouldResetToMainIndexOrder` says so, as `storeTriplesAlignedOptimized`
   does. Feed them through a fresh `finish` cycle on a cursor for that index. A secondary `MDB_NOTFOUND` is
   tolerated, as today.
3. **Per-quad work.** For each removed position, in selection order:
   - `updatePartialIndexes(..., false)` when `hasPartialIndexMaintenance()`;
   - `synchronizeStagingQuad` when `stagingIndexes` is not empty;
   - aggregate a per-context decrement in a primitive map (`LongIntHashMap`, already used in this file);
   - afterwards, call `decrementContext(stack, context, amount)` once per context.

Close cursors in `finally`. Translate `MDB_MAP_FULL` from any LMDB call into `MapFullException`, as
`checkMutationResult` does.

Change `removeTriplesByContext` so that a round with more than one selected quad does the following:

1. appends all journal records first, remembering the mark before the first one;
2. calls `removeQuadsBatched` once;
3. sets `nativeMutation` and `tripleMutation`;
4. calls `recordFanOutRemoved` and `handler.accept` for every selected quad, in selection order.

A round with exactly one quad keeps the existing per-quad code.

Tests: create `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/TripleStoreBatchedRemoveTest.java` (model:
`TripleStoreMainBatchOrderTest`, which builds a `TripleStore` on `new LmdbStoreConfig("spoc,posc")` in a temp
directory). Expose a package-private counter on `TripleStore` that sums `ChunkRemover.chunkLoads()`.

1. **Write it first and see it fail:** seed 200 subjects with full chunks; remove one predicate's statements by
   pattern; assert that the chunk loads for the main index are at most the number of touched chunks. With the
   current per-statement path the counter stays 0, because the remover isn't used. Then assert the results:
   counts per pattern before and after, `countTriples` and per-context counts from `contextsDbi`.
2. The handler sees each selected quad exactly once, in selection order.
3. Inferred statements (`explicit=false`) are removed from the inferred databases only.
4. With partial indexes configured (see `TripleStorePartialIndexesTest` for setup), the partial index matches a
   rebuild afterwards.

### Milestone 3: recovery

On `MapFullException` from `removeQuadsBatched`:

1. If `isFrozenReplay()`, throw `frozenCapacity(mapFull)` as today.
2. Otherwise call `resizeAndReplay(markBeforeBatch, null)`. Replay re-applies every journal record, including the
   whole batch, through `removeQuadDirect`.
3. Then run the callbacks for every selected quad of the round and `continue` the scan loop.

The handler must not have run for any quad of the batch before the failure, which holds because callbacks run
only after `removeQuadsBatched` returns.

Tests: extend `TripleStoreBatchedRemoveTest` with a store whose map is small, and `setAutoGrow(true)` in the config
(see `LmdbCrashRecoveryTest` and `TripleStoreAutoGrowTest` for how existing tests force growth). Remove a pattern
large enough to fill the map in the middle of a batch, then assert:

- all matching quads are gone;
- the handler ran exactly once per quad;
- a reopened store has the same contents.

Run `LmdbReplayableRemoveTest`, `LmdbCrashRecoveryTest` and `TripleStoreAutoGrowTest` unchanged.

### Milestone 4: measure and finish

Measure removal before and after. If the untracked scratch harness
`core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchChunkFillTest.java` exists, run its
`batchedTransactions` test as shown below. It prints lines like:

    SCRATCH txn=1000 remove: 100000 stmts in 6240.3 ms (62.40 us/stmt)
    SCRATCH txn=1000 remove(null,p0,null): 12482 stmts in 427.8 ms (34.27 us/stmt)

If it does not exist, write an equivalent temporary test, and remove it afterwards:

1. create an `LmdbStore` on `spoc,posc` in a temp directory;
2. add 200k random statements over 50 predicates in transactions of 1000;
3. time `connection.remove(null, predicate0, null)` and `connection.clear()`.

Expect `remove(null,p0,null)` and `clear()` to drop clearly per statement, with the decode/re-encode share falling in
a JFR profile. Record numbers in `Outcomes & Retrospective`. Then run the whole module.

## Concrete Steps

Every Maven command runs from the repository root `/home/ken/Projects/rdf4j-ws/rdf4j`. Use JDK 25 by prefixing
`export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 PATH=/usr/lib/jvm/java-25-openjdk-amd64/bin:$PATH;`. Never pass
`-am` or `-q` when running tests. Always use `-o -Dmaven.repo.local=.m2_repo`.

If the untracked file `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchRefCountFormatTest.java`
exists and does not compile, move it to a scratch directory before running tests and put it back afterwards. It is
someone's untracked work; never delete it.

Run one test class or method (example for Milestone 1):

    python3 .codex/skills/mvnf/scripts/mvnf.py ChunkRemoverTest --module core/sail/lmdb

Expected on success:

    [mvnf] Summary: tests=<n>, failures=0, errors=0, skipped=0

Run the regression set after Milestones 2 and 3:

    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb -- -DskipITs \
        '-Dtest=ChunkRemoverTest,TripleStoreBatchedRemoveTest,ChunksTest,ChunkUpdaterTest,LmdbReplayableRemoveTest,RemoveAddTest,LmdbCrashRecoveryTest,TripleStoreAutoGrowTest,LmdbSailStoreTest,TripleStorePartialIndexesTest,LmdbStorePartialIndexesTest'

Measure (Milestone 4, before and after; alternate the runs):

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs \
        -Dtest='ScratchChunkFillTest#batchedTransactions' -Dscratch.statements=200000 verify

Full module, about 65 minutes:

    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs

Format and check headers before committing:

    mvn -o -Dmaven.repo.local=.m2_repo -T 2C process-test-resources -pl core/sail/lmdb
    (cd scripts && ./checkCopyrightPresent.sh)

Commit at the end of each milestone with a message starting with `GH-6364`.

## Validation and Acceptance

Milestone 1 is accepted when `ChunkRemoverTest` passes, including the random comparison against the `TreeSet` model.

Milestone 2 is accepted in three steps:

1. the first `TripleStoreBatchedRemoveTest` case fails before `removeTriplesByContext` uses the batched path
   (`chunk loads` is 0) and passes afterwards, with loads at most the number of touched chunks per index;
2. all other cases in that class pass;
3. the regression set above passes.

Milestone 3 is accepted when the map-full case passes and `LmdbReplayableRemoveTest`, `LmdbCrashRecoveryTest` and
`TripleStoreAutoGrowTest` pass unchanged.

Milestone 4 is accepted when:

- the removal timings are recorded before and after;
- the full module run shows no new failures. On this branch `LmdbReflexivePathTest` fails before this work, and
  the untracked `ScratchFlatVocabLayoutTest` errors with "Unsupported LmdbStore version: 8"; both are known and
  unrelated.

## Idempotence and Recovery

All steps are additive until `removeTriplesByContext` switches to the batched path, and that switch is one call site.
Reverting it restores the per-statement path while keeping `ChunkRemover` and its tests. Tests use temporary
directories and leave nothing behind. If a test run is interrupted, rerun it; `mvnf` cleans the module's test
reports first. Do not delete untracked files in the working tree; they belong to other work.

## Artifacts and Notes

Baseline numbers on this branch (commit `8efe853c18` plus the option-4 lookup change; 200k random statements in
transactions of 1000):

    remove: 100000 stmts ... 55.75–62.40 us/stmt
    remove(null,p0,null): 12482 stmts ... 29.80–34.27 us/stmt

LMDB cursor work for 10,000 single-statement deletes through `Chunks.deleteFromChunk`, after the option-4 change:

    mdb_cursor_get(SET_RANGE)=10000, mdb_cursor_get(PREV)=9384, mdb_cursor_put(CURRENT)=9287,
    mdb_cursor_put(0)=705, mdb_cursor_del=722

The batched path should replace roughly one search and one rewrite per statement per index with one per touched chunk.

## Interfaces and Dependencies

No new dependencies. Use LWJGL's LMDB bindings (`org.lwjgl.util.lmdb.LMDB`), which the module already uses, and
Eclipse Collections primitive maps, already used in `TripleStore`.

At the end of Milestone 1, `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/ChunkRemover.java` defines:

    final class ChunkRemover implements AutoCloseable {
        ChunkRemover();
        void reset(int tupleLength, int splitPoint);
        int remove(long cursor, MDBVal keyVal, MDBVal dataVal, long[] tuple) throws IOException;
        void finish(long cursor, MDBVal keyVal, MDBVal dataVal) throws IOException;
        long chunkLoads();
        @Override public void close();
    }

At the end of Milestone 2, `TripleStore` has:

    private void removeQuadsBatched(List<long[]> quads, boolean explicit, boolean[] removed) throws IOException;
    long chunkRemoverLoads();   // package-private, for tests

All new declarations are private or package-private; nothing public changes.

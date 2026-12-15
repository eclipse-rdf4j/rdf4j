# Single merge pass: apply a transaction's removals and additions to each chunk at once

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and
`Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with
`.agent/PLANS.md` at the repository root. It builds on two checked-in plans in the same directory:
`execplan-batched-chunk-deletes.md` (the streaming `ChunkRemover`, batched `removeQuadsBatched`) and
`execplan-batched-deprecate-all.md` (the LMDB sink's `deprecateAll` override and `TripleStore.removeQuads`). Read
their "Context and Orientation" sections for the chunk layout; the essentials are repeated below.

## Purpose / Big Picture

The LMDB store (module `core/sail/lmdb`, branch `lmdb-chunks`, issue GH-6364) keeps statements in sorted indexes
such as `spoc` and `posc`, packed into "chunks" of up to 32 statements per LMDB entry. Changing one statement in a
chunk means decoding the whole chunk, re-encoding it and writing it back. A profile of the current branch shows this
decode/encode work at about a quarter of all insert and removal time.

When a transaction both removes and adds statements, the commit currently applies all removals first and all
additions afterwards, in two separate passes over every index. A typical update ("replace the object of these
subject/predicate pairs") removes and adds statements that sit in the same chunks, so each such chunk is located,
decoded, re-encoded and written twice per index. After this change the additions of the commit's first add batch and
the pending removals are applied together: every index is walked once in its sort order, and each touched chunk is
loaded once, edited for both removals and additions, and written once.

Users see the same data, counts and callbacks. Update-heavy transactions get faster. To see it working, run the new
test `TripleStoreMergedUpdateTest`: it applies removals and additions to the same chunks and asserts that each touched
chunk is loaded once per index. The scratch harness (Milestone 0 adds an update phase) shows the per-update time
before and after.

## Progress

- [x] (2026-12-14 11:30Z) Research and design (this document).
- [x] (2026-12-14 12:40Z) Milestone 0: update phase in the scratch harness; baseline numbers; add path confirmed
  (`BulkAddQuadsOperation`). The baseline shows the expected gain is small for this workload; work is paused before
  Milestone 1 until the direction is decided (see Surprises and Decision Log).
- [x] (2026-12-14 15:47Z) Milestone 0 repeated after the direction-switch flush fix (`core/sail/lmdb/execplan-no-direction-switch-flush.md`, commits ec8c99935b and following). An update now costs 48 to 60 µs, about one insert plus one removal; the chunk writers are 29% of it and the merge would save roughly 7%, at most about 15% (see Surprises). Still paused; see Decision Log.
- [ ] Milestone 1: `ChunkMerger`, a streaming writer that applies sorted removals and additions in one pass.
- [ ] Milestone 2: `TripleStore` merged entry point with journaling and map-full recovery.
- [ ] Milestone 3: the LMDB sink keeps the last removal round pending and hands it to the first add batch.
- [ ] Milestone 4: measurement and full module run.

## Surprises & Discoveries

- Observation: an update (remove `(s, p, o)` and add `(s, p, o')` in the same transaction of 1000) costs 278–354 µs,
  about three times an insert plus a removal measured in the same runs (insert 54–69 µs, remove 56–69 µs; the machine
  was noisy, earlier quiet runs gave 32 and 29 µs).
  Evidence: `merge-pass-m0-baseline.txt` at the repository root (two plain runs and one with JFR on the update
  phase).
- Observation: most of the update time is outside the store. Of 1711 main-thread samples, the connection-side
  `SailSourceConnection.remove` takes 712 (42%): 207 in `acquireMutationDataset`/`withDatasetAcquisition`, 293 in
  iterating the matching statements through the branch overlay (`DatasetLifetime$RetainedCursor.hasNext`), 143 in
  `RetainedSailDataset.getStatements`. The whole commit takes 395 (23%), of which `deprecateAll` 193 and `approveAll`
  153; `ChunkRemover` and `ChunkUpdater` together 241 (14%). Additions arrive as `BulkAddQuadsOperation`, not as a
  prepared batch, because 1000 statements are below `PREPARED_BATCH_MIN_STATEMENTS` (1024).
- Observation: the merge saves little here. Only chunks touched by both a removal and an addition benefit. In `spoc`
  the old and new statement share subject and predicate and usually the chunk; in `posc` the old and new object sort
  to different places, so those chunks are touched once anyway. The saving is therefore at most about one quarter of
  the 14% chunk share, roughly 3–4% of update time, far below the 25–35% of store-side work estimated in the design.

- Observation (re-baseline after the direction-switch flush fix): with the connection no longer flushing between each removal and addition, an alternating update costs 48 to 60 µs, against 278 to 354 µs in the first baseline and 151 to 162 µs on a quiet machine before the fix. It is now about the sum of one insert (19 to 29 µs) and one removal (16 to 19 µs) measured in the same runs.
  Evidence: `merge-pass-m0-rebaseline.txt` at the repository root (untracked):

      SCRATCH txn=1000 update: 100000 updates in 5170.5 ms (51.70 us/update)
      SCRATCH txn=1000 update: 100000 updates in 4787.7 ms (47.88 us/update)
      SCRATCH txn=1000 update: 100000 updates in 6018.8 ms (60.19 us/update)   (with JFR)

- Observation (re-baseline): the chunk writers' share doubled. Of 409 main-thread samples in the update phase, the commit takes 186 (45%), the connection-side `SailSourceConnection.remove` 147 (36%), `ChunkRemover` 61 and `ChunkUpdater` 58 (together 119, 29%, up from 14%). `AbstractSailConnection.flush` and `acquireMutationDataset` no longer appear; the new removal pass over the write buffer (`Changeset.getApprovedStatements`) costs 8 samples (2%). Value lookups (`ValueStore`) appear in 98 samples (24%) spread over both sides. The connection-side remove has no dominant leaf; it is spread over value resolution, iterator setup and one chunk decode per lookup.
- Observation (re-baseline): the estimate of what the merge can save keeps its shape but grows with the chunk share. Only chunks touched by both a removal and an addition benefit. In `spoc` the old and new statement share subject and predicate and usually the chunk; in `posc` the old and new objects sort to different places, so those chunks are visited once anyway. With `spoc` and `posc` taking about equal shares, the merge removes about half of the `spoc` work, a quarter of 29%: roughly 7% of update time, about 3.5 µs per update. Even if one complete pass over every touched chunk disappeared, the gain would stay below about 15%.

## Decision Log

- Decision: keep the pending removals in the LMDB sink (`LmdbSailSink`), not in `TripleStore`.
  Rationale: a removal that is not yet applied is invisible to anything reading the native write transaction. In the
  sink the window is small and its boundaries are the `SailSink` methods, which this plan drains one by one. Inside
  `TripleStore` every read of the write transaction (selections for pattern removals, existence checks, counts,
  writer iterators used by `LmdbSailStore`) would have to drain first, which is many more places and easy to miss.
  Date/Author: 2026-12-14, Claude Code.
- Decision: only the last, partial removal round (at most `DEPRECATE_ROUND_SIZE`, 16384 statements) is kept
  pending; earlier full rounds are applied immediately as today.
  Rationale: a changeset's deprecated set can be spilled to disk and be larger than memory should hold as ID arrays.
  Typical update transactions fit into one round, so they still get the full benefit.
  Date/Author: 2026-12-14, Claude Code.
- Decision: merge the pending removals only into the first add batch that reaches
  `TripleStore.storeTriplesAligned` (both the prepared and the plain aligned path end there). Every other sink entry
  point drains the pending removals first with the existing `removeQuads` path.
  Rationale: the add side has several entry routes (prepared batches, `BulkAddQuadsOperation`, the buffered
  `pendingBulkAdd`, scalar `storeTriple`), but all bulk routes funnel into the private
  `TripleStore.storeTriplesAligned(..., SortedIndexEntries, PreparedSecondaryIndexesSupplier)`. Adding removal input
  there covers them with one change. Batch capacities are selected from the heap (up to 64k statements), so the first
  batch usually holds all additions of an ordinary transaction.
  Date/Author: 2026-12-14, Claude Code.
- Decision: a new streaming class `ChunkMerger` applies both kinds of edits; `ChunkUpdater` and `ChunkRemover` stay
  as they are for add-only and remove-only work in this plan.
  Rationale: replacing the tuned insert path is a separate risk. `ChunkMerger` starts from `ChunkRemover`'s
  structure (sorted input, one current chunk, absorb/merge rules) and adds insertion and splitting. If it proves as
  fast as `ChunkUpdater` for add-only input, replacing `ChunkUpdater` can be a follow-up.
  Date/Author: 2026-12-14, Claude Code.
- Decision: when a removal and an addition have the same tuple, the removal is applied first.
  Rationale: the journal replays removals before additions (see Milestone 2), so the physical pass must give the
  same result. A `Changeset` keeps its deprecated and approved sets disjoint, so this case is not expected; the rule
  only makes the outcome well defined.
  Date/Author: 2026-12-14, Claude Code.
- Decision: pause before Milestone 1 and ask whether to continue.
  Rationale: Milestone 0 measured that the merge targets about 14% of update time and can remove at most a quarter of
  that, while the connection layer takes about 42%.
  Date/Author: 2026-12-14, Claude Code.
- Decision (2026-12-14, after the re-baseline): stay paused; do not start Milestone 1.
  Rationale: the expected gain rose from 3 to 4% to about 7% of update time (upper bound about 15%), for a new streaming writer, a new merged `TripleStore` entry point with journaling and map-full recovery, and a pending-removal window in the sink whose every boundary must drain correctly. The cost and risk are unchanged while the gain is still single-digit. Larger shares now sit in the commit's non-chunk work (`deprecateAll` and `approveAll` outside the chunk writers, value lookups) and in the connection-side removal lookup; those are the better next targets. Resume this plan only for a workload where removals and additions share chunks in every index, or once the other costs have shrunk enough that 29% chunk work dominates.
  Date/Author: 2026-12-14, Claude Code.
- Decision: stores with partial-index maintenance (`TripleStore.hasPartialIndexMaintenance()`) do not merge.
  Rationale: their add path already falls back to one statement at a time, so there is no batch to merge with. The
  pending removals are drained before the batch instead.
  Date/Author: 2026-12-14, Claude Code.

- Decision (2026-12-15): superseded by `core/sail/lmdb/execplan-fewer-chunk-rewrites.md`, which pursues the same goal by adding removals to `ChunkUpdater` instead of writing `ChunkMerger`, and keeps this plan's journal and sink design. Do not resume this plan.
  Date/Author: 2026-12-15, Claude Code.

## Outcomes & Retrospective

(2026-12-14, after Milestone 0) Paused. For the measured update workload, the single merge pass would save about
3–4% of update time. The dominant cost is the connection layer's per-`remove` dataset acquisition and overlay scan
once a transaction already holds additions (about 42%). Either redirect the effort there (in `core/sail/base`), or
continue this plan only for workloads where removals and additions share chunks in every index (for example
removing and re-adding statements with the same object in another graph, which shares chunks in `spoc` and
`posc`).

(2026-12-14, after the re-baseline) Still paused. With the direction-switch flush removed, an update costs about an insert plus a removal (48 to 60 µs), and the chunk writers are 29% of it. The merge would save about 7% (at most about 15%), which does not yet justify its complexity. See the re-baseline entries in `Surprises & Discoveries` and the latest `Decision Log` entry.

## Context and Orientation

All paths are relative to the repository root. Sources are in
`core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/`, tests in
`core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/`.

A "quad" is one statement as four numeric IDs: subject, predicate, object and context; context 0 is the default
graph. An "index" (`TripleIndex`) stores all quads sorted by a field order such as `spoc`; `TripleStore.indexes`
holds them and the first is the "main index". `TripleIndex.toEntry(tuple, s, p, o, c)` writes a quad into a
`long[4]` "tuple" in that index's order. Each index has one LMDB database for explicit statements and one for
inferred statements (`index.getDB(explicit)`); the two are called "planes" below.

A "chunk" is one LMDB entry of an index. Its key is its first tuple (the "anchor") as four unsigned varints; its
value holds the remaining tuples, delta- and bit-packed per column, with a footer holding the count. A chunk has at
most `Chunks.MAX_CHUNK_SIZE` (32) tuples; under `Chunks.MIN_CHUNK_SIZE` (8) it is "under-full". Every tuple of a
chunk sorts at or after its anchor and before the next chunk's anchor. Some indexes have a "split position" (0 or 1):
a chunk never holds tuples whose first `splitPosition` fields differ. `util/ChunkInput` decodes a chunk and
`util/ChunkOutput` encodes one.

Today's writers:

`ChunkUpdater` (file `ChunkUpdater.java`) is the insert writer. In sorted mode (`setSortedInsertion(true)`) it is fed
tuples in index order through `add(cursor, keyVal, dataVal, tuple)`, which returns `MDB_SUCCESS` for a new tuple and
`MDB_KEYEXIST` for one already stored, and `flush(...)` writes the touched chunks. A chunk that grows past 32 tuples
is split into evenly filled chunks. Read `ChunkUpdater.loadAnchor`, `flush` and `writeChunk` for the exact rules,
including where a tuple goes that sorts before the first anchor of its split prefix or into an empty prefix.

`ChunkRemover` (file `ChunkRemover.java`) is the streaming remove writer from the previous plan:
`reset(tupleLength, splitPoint)`, `remove(cursor, keyVal, dataVal, tuple)` returning `MDB_SUCCESS` or
`MDB_NOTFOUND`, `finish(...)`, `chunkLoads()`. It loads the chunk containing a tuple with one `MDB_SET_RANGE` search
plus `MDB_PREV`/`MDB_LAST`, remembers the next anchor as the range's upper bound, and on `finish` deletes an emptied
chunk, overwrites in place (`MDB_CURRENT`), re-keys a chunk whose anchor was removed, or merges an under-full
survivor into its successor or predecessor when the union fits into 32 tuples and shares the split prefix.

The removal path (`TripleStore.java`): `removeQuads(subj[], pred[], obj[], context[], count, explicit, handler)` first
keeps only stored quads (`storedQuadsInInputOrder`, one read-only pass over the main index), then calls
`removeSelectedBatch`. That method journals every quad, runs `removeQuadsBatched` (main index with `ChunkRemover`,
then each secondary index in its own order, then partial/staging indexes and per-context counts), handles map-full
through `resizeAndReplay`, and finally calls `recordFanOutRemoved` and `handler.accept(quad)` per quad.

The add path (`TripleStore.java`): the private
`storeTriplesAligned(subject, predicate, object, context, count, explicit, mayHaveInferred, addedConsumer,
SortedIndexEntries main, PreparedSecondaryIndexesSupplier secondary)` wraps `writeLogicalAlignedBatch`, which
estimates and reserves map space (`prepareForMutation`), journals one store record per quad when
`usesReplayJournal()`, runs the physical write, and on `MapFullException` calls `resizeAndReplay(firstRecord,
added)`. The physical write is `storeTriplesAlignedOptimized`. It feeds the main index in its order to the shared
`updater` (a `ChunkUpdater`), records which quads were new, removes "promoted" quads from the inferred plane when an
explicit quad is added that was inferred before (`promotedFromImplicit`), adjusts statement and context counts, and
then feeds each secondary index either from prepared sorted entries (`SortedIndexEntries` readers, computed in
the background for prepared batches) or by sorting the added positions with `sortStatementIndicesByLeadingFields`.

The journal and replay: `mutationJournal.mark()` returns the position of the next record and records are numbered
consecutively. `resizeAndReplay(captureStart, replayResults)` aborts the native transaction, grows the map, and
re-applies every journal record of the transaction in order (removals through `removeQuadDirect`, stores through
`storeTripleDirect`). For records at or after `captureStart`, the result of each store is written to
`replayResults[record - captureStart]`, and derived mutations (fan-out statistics) are captured only for those
records. This is why the merged path must journal its removals and stores in one consecutive run and pass the mark
before the first removal.

The sink (`LmdbSailStore.java`, private inner class `LmdbSailSink`): a commit of a `SailSourceConnection` at the
default isolation calls, per sink, `deprecateAll(Set<Statement>)`, then `approveAll(Set<Statement>, Set<Resource>)`,
then `flush()` (see `Changeset.sinkDeprecated`/`sinkApproved` in `core/sail/base`, called from
`SailSourceBranch.flush`). `deprecateAll` resolves statements to IDs in rounds of `DEPRECATE_ROUND_SIZE` and calls
`removeRound`, which runs `tripleStore.removeQuads` directly or, when `multiThreadingActive`, as a
`StatefulOperation` on the native writer thread through `runRemoval`. The removal callback is
`removedQuadHandler(explicit, counter)`. `approveAll` goes through `approveAllBulk`, which either builds a
`PreparedStatementBatch` (explicit sink, at least 1024 statements) and calls `storePreparedStatements`, or fills
`BulkAddQuadsOperation`s. Both end in the private `TripleStore.storeTriplesAligned` (through `storePreparedTriples`
or `storeTriplesAligned`) on the writer thread. Single `approve` calls may be buffered in `pendingBulkAdd` /
`pendingPreparedApprovals` and are written by `flushPendingBulkAdd()`. NONE isolation with native checkpoints
(`nativeCheckpoints`) uses a different protocol and is out of scope.

## Plan of Work

### Milestone 0: baseline

Add an update phase to the untracked scratch harness
`core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchChunkFillTest.java`, after the random inserts and
before the removals. In transactions of `scratch.txn` (default 1000) statements, take random inserted statements
`(s, p, o)`, call `conn.remove(s, p, o)` and `conn.add(s, p, o')` with a fresh literal `o'`, and print

    SCRATCH txn=1000 update: 100000 updates in <ms> ms (<us> us/update)

If the harness is missing, create it as a new untracked scratch test with the same seed data (20k subjects, 200k
random statements over 8 predicates with integer literal objects, indexes `spoc,posc`). Run it twice on the current
HEAD and record the numbers in `Surprises & Discoveries`. In one run, add a temporary breakpoint or log line (do not
commit it) to confirm whether the commit's additions arrive as a prepared batch or a `BulkAddQuadsOperation`, and
note it here.

### Milestone 1: ChunkMerger

Create `ChunkMerger.java`, a package-private final class used by one writer thread. It edits one index database
through one cursor, fed with tuples in strictly ascending index order, each tagged as removal or addition:

    void reset(int tupleLength, int splitPoint)
    int remove(long cursor, MDBVal keyVal, MDBVal dataVal, long[] tuple)   // MDB_SUCCESS or MDB_NOTFOUND
    int add(long cursor, MDBVal keyVal, MDBVal dataVal, long[] tuple)      // MDB_SUCCESS or MDB_KEYEXIST
    void finish(long cursor, MDBVal keyVal, MDBVal dataVal)
    long chunkLoads()
    void close()

Equal tuples may arrive as a removal followed by an addition; any other repeat is a caller error (assert it). Start
from a copy of `ChunkRemover`'s structure: a current chunk with its anchor, its decoded rows in a growable `long[]`
(it can now exceed 32 rows before `finish`), a removed flag per row, and the next chunk's anchor as upper bound.
`remove` marks a row; `add` inserts a row in sorted position, or returns `MDB_KEYEXIST` if an unremoved equal row
exists (an equal removed row is revived as a new row). `finish` writes the survivors: if more than 32 remain, split
them evenly into `ceil(n / 32)` chunks exactly as `ChunkUpdater` does; if under 8 remain, apply `ChunkRemover`'s
absorb/merge rules; if none remain, delete the key. Use `MDB_CURRENT` when the first chunk keeps the old anchor, as
`ChunkRemover` does.

Additions need the placement rules that removals never needed. A tuple that sorts before every anchor of its split
prefix, or whose prefix has no chunk at all, has no containing chunk. Follow `ChunkUpdater`'s rule (read
`loadAnchor` and its callers before writing this): either prepend to the first chunk of the prefix (re-keying it) or
start a new chunk. Additions that fall after the current chunk's last row but before the next anchor belong to the
current chunk.

Tests first, in `ChunkMergerTest` (setup like `ChunkRemoverTest`: an LMDB environment in a `@TempDir`, one database,
one write transaction, one cursor):

- removal and addition in the same chunk load it once (`chunkLoads() == 1`) and write the expected rows;
- additions overflowing a chunk split it into evenly filled chunks of at most 32;
- an addition before the first anchor of a prefix and into an empty prefix;
- removing a chunk's anchor while adding a smaller tuple re-keys the chunk correctly;
- removal followed by addition of the same tuple leaves it stored, and `add` of a stored tuple returns
  `MDB_KEYEXIST`;
- chunks never cross the split prefix (split point 1);
- a random test: for split points 0 and 1, fill 20k tuples, then apply 60 random sorted batches mixing removals and
  additions; after each batch compare the decoded database with a `TreeSet<long[]>` model and check that no chunk
  holds more than 32 tuples.

The class does not exist yet, so the test first fails to compile; record that as the failing evidence.

### Milestone 2: TripleStore merged entry point

Extend the private `storeTriplesAligned(...)` in `TripleStore.java` with an optional removal input: parallel arrays
`removeSubj`, `removePred`, `removeObj`, `removeContext`, a count, and a `Consumer<long[]> removedHandler`. Add a
package-private entry point for the sink and the tests:

    void storeTriplesAlignedWithRemovals(long[] removeSubj, long[] removePred, long[] removeObj,
            long[] removeContext, int removeCount, Consumer<long[]> removedHandler,
            long[] subj, long[] pred, long[] obj, long[] context, int count, boolean explicit,
            boolean mayHaveInferred, IntConsumer addedIndexConsumer, SortedIndexEntries preparedMainIndex,
            PreparedSecondaryIndexesSupplier preparedSecondaryIndexesSupplier) throws IOException

with the same plane for removals and additions. Its steps:

1. If `removeCount == 0`, behave exactly as today. If `hasPartialIndexMaintenance()`, call `removeQuads` for the
   removals and then the existing add path (no merge).
2. Keep only stored removals with `storedQuadsInInputOrder` (already exists).
3. In `writeLogicalAlignedBatch` (or a sibling of it), include the removals in the map-space estimate, then journal
   every kept removal and then every addition in one consecutive run, remembering the mark before the first
   removal (`removeStart`) and before the first addition.
4. Physical pass. Main index: sort the kept removals and the additions into main-index order (two position arrays,
   `sortStatementIndicesByLeadingFields`, or the prepared `SortedIndexEntries` reader for additions) and merge the
   two sorted streams into one `ChunkMerger`, removals before additions on equal tuples. A removal that returns
   `MDB_SUCCESS` is removed; an addition that returns `MDB_SUCCESS` is added, with promotion from the inferred plane,
   staging synchronization, fan-out statistics and context increments exactly as in
   `storeTriplesAlignedOptimized`. Then `addStatementCount(explicit, added - removed)`. Secondary indexes: merge the
   removed positions and the added positions in that index's order into one `ChunkMerger` pass per index; promoted
   quads are still deleted from the inferred plane per quad, as today. Finally apply staging synchronization for
   removed quads and the per-context decrements (`decrementContext(stack, context, amount)`), as
   `removeQuadsBatched` does.
5. On `MapFullException`: unless `isFrozenReplay()` (then `throw frozenCapacity(...)`), call
   `resizeAndReplay(removeStart, results)` with `results` sized removals + additions, and take the additions'
   results from the offset `keptRemovals`. Replay applies the removals and then the stores record by record, which
   gives the same final state as the merged pass because removals precede additions on equal tuples.
6. After the native work: for every kept removal, in input order, `recordFanOutRemoved` and `removedHandler.accept`;
   then the added consumer for every added quad, as today.

Keep the shared field `updater` untouched; give `TripleStore` its own `ChunkMerger` field, closed next to
`chunkRemover`, and a package-private `chunkMergerLoads()` for tests.

Tests first, in a new `TripleStoreMergedUpdateTest` (seed helper like `TripleStoreBatchedRemoveTest.seed`: 200
subjects with 24 KEPT and 8 REMOVED statements each, so each subject fills one `spoc` chunk):

- `updateLoadsEachTouchedChunkOncePerIndex`: remove the 8 REMOVED statements of every subject and add 8 new
  statements per subject with the same subject and predicate; assert `chunkMergerLoads()` is at most the number of
  touched chunks over both indexes, and that the contents, `countTriples` and context counts match a model;
- removals of absent quads are ignored and not reported; the removed handler and added consumer are called once
  per actual change, in input order;
- explicit additions of previously inferred quads still promote them (assert the inferred plane);
- map-full injected on the first chunk write of the merged pass (the Mockito `mockStatic(LMDB.class)` pattern of
  `TripleStoreBatchedRemoveTest.mapFullInTheMiddleOfABatchReplaysItAndReportsEveryQuadOnce`): the map grows,
  every change is reported once, and a reopened store has the expected contents.

### Milestone 3: the sink keeps the last removal round pending

In `LmdbSailSink`:

1. Add fields for one pending removal round: four `long[]` arrays, a count, and nothing else. Values are already
   resolved to IDs, so nothing in them can go stale within the transaction.
2. In `deprecateAll`, apply every full round as today, but store the last partial round in the pending fields
   instead of calling `removeRound`, unless `hasPartialIndexMaintenance`-style fallbacks or the legacy-language
   path apply (those stay immediate). The single-statement shortcut (`deprecated.size() == 1`) stays immediate.
3. Hand the pending round to the first add batch: the prepared path (`storePreparedStatements` and the operation
   that calls `tripleStore.storePreparedTriples`) and `BulkAddQuadsOperation.execute`. Pass the arrays into the
   operation object when it is created (so asynchronous execution on the writer thread sees a stable copy), clear
   the sink fields at that moment, and call `storeTriplesAlignedWithRemovals` with `removedQuadHandler(explicit,
   new long[1])` as the removal callback. The scalar path (`size == 1`, `storeTriple`) drains first instead.
4. Drain (call `removeRound` with the pending arrays, then clear them) at the start of every other `LmdbSailSink`
   method that writes or reads the store: `approve`, `deprecate`, `deprecateAll` itself (before resolving a new
   round), `clear`, `deprecateByQuery`, `observe`/`observeAll`, `setNamespace`/`removeNamespace`/`clearNamespaces`,
   `flush`, `prepare`, and the paths that start or end the native transaction. List the sink's methods with
   `grep -n "public .*(" ` on the class body and check each one. `close` without `flush`, and rollback, clear the
   pending fields without writing.

Tests first, in `LmdbBatchedDeprecateAllTest` (exists) or a new `LmdbMergedUpdateSinkTest`:

- `connectionUpdatesUseOneMergePass`: through a repository connection, replace the object of 1000 committed
  statements in one transaction; assert `chunkMergerLoads()` grew, `chunkRemoverLoads()` did not, and the contents
  are right before and after reopening;
- `pendingRemovalsAreWrittenByFlushWithoutAdditions`: `deprecateAll` then `flush` on a sink removes the statements;
- `pendingRemovalsAreDroppedOnRollback`: `deprecateAll` then rollback (close the connection's transaction with
  `rollback()`); the next transaction must not remove anything;
- one test per drain point that is reachable through the public API (for example `clear(graph)` after
  `remove(...)` in the same transaction, and a removal followed by a single `add`).

### Milestone 4: measurement and module run

Run the harness from Milestone 0 alternately on the previous commit and the new one, twice each, and record the
`update`, `insert` and `remove` lines in `Outcomes & Retrospective`. Expect `update` to improve clearly and
`insert`/`remove` to be unchanged. Then run the full module and compare against the known failures
(`LmdbReflexivePathTest`, `ScratchFlatVocabLayoutTest`) and the known flaky tests
(`LmdbDirectAdjacencyRecoveryTest.aCommitRightAfterTheBuildSnapshotIsReplayedOrRecoveredFrom`,
`LmdbOverlayDatatypeSummaryMemoryTest`); rerun any other failure alone three times before judging it.

## Concrete Steps

Every command runs from the repository root `/home/ken/Projects/rdf4j-ws/rdf4j` with JDK 25:

    export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 PATH=/usr/lib/jvm/java-25-openjdk-amd64/bin:$PATH

Never pass `-am` or `-q` to test runs; always `-o -Dmaven.repo.local=.m2_repo`. Before running lmdb tests, move the
untracked, non-compiling `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchRefCountFormatTest.java`
to a scratch directory and restore it afterwards; never delete it or any other untracked file.

    python3 .codex/skills/mvnf/scripts/mvnf.py ChunkMergerTest --module core/sail/lmdb
    python3 .codex/skills/mvnf/scripts/mvnf.py TripleStoreMergedUpdateTest --module core/sail/lmdb

Expected on success:

    [mvnf] Summary: tests=<n>, failures=0, errors=0, skipped=0

Regression set after Milestones 2 and 3:

    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb -- -DskipITs \
        '-Dtest=ChunkMergerTest,TripleStoreMergedUpdateTest,LmdbBatchedDeprecateAllTest,TripleStoreBatchedRemoveTest,ChunkRemoverTest,ChunkUpdaterTest,ChunksTest,LmdbReplayableRemoveTest,RemoveAddTest,LmdbCrashRecoveryTest,TripleStoreAutoGrowTest,LmdbSailStoreTest,LmdbStorePartialIndexesTest,LmdbSmallNoneTransactionTest'

Measurement:

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs \
        -Dtest='ScratchChunkFillTest#batchedTransactions' -Dscratch.statements=200000 verify

Format before each commit:

    mvn -o -Dmaven.repo.local=.m2_repo -T 2C process-test-resources -pl core/sail/lmdb
    (cd scripts && ./checkCopyrightPresent.sh)

New Java files start with the repository's EDL header (copy it from `ChunkRemover.java`) followed by
`// Some portions generated by Claude Code`. Commit each milestone with a `GH-6364 ...` message; do not push.

## Validation and Acceptance

The change is accepted when: `ChunkMergerTest` and `TripleStoreMergedUpdateTest` fail before their production code
exists and pass afterwards; `connectionUpdatesUseOneMergePass` shows the merged path is used through a repository
connection; the rollback test shows pending removals never leak into a later transaction; the regression set passes;
the full module shows only the known failures; and the harness's `update` line is clearly faster than the
Milestone 0 baseline while `insert` and `remove` do not regress.

## Idempotence and Recovery

All steps are additive and can be repeated. Tests use temporary directories. The merged path is entered only when
removals are pending, so reverting Milestone 3 alone restores today's behaviour while keeping the tested
`ChunkMerger` and `TripleStore` code. If a milestone has to be abandoned, revert only its own files, guided by
`git diff`; never touch untracked files.

## Artifacts and Notes

The profile that motivated this plan (insert and removal shares, codec cost) is in the untracked file
`chunk-optimization-spike.txt` at the repository root and summarized in a comment on GitHub issue 6364.

## Interfaces and Dependencies

No new dependencies. New package-private class `org.eclipse.rdf4j.sail.lmdb.ChunkMerger` with the methods listed in
Milestone 1. New package-private `TripleStore.storeTriplesAlignedWithRemovals(...)` and `TripleStore.chunkMergerLoads()`.
`LmdbSailSink` gains private pending-round fields and private drain logic; no public or protected API changes.

Revision note (2026-12-14): Milestone 0 results added to Progress, Surprises, Decision Log and Outcomes; the plan is
paused before Milestone 1 because the measured gain is much smaller than the design estimate.

Revision note (2026-12-14, later): Milestone 0 repeated after the direction-switch flush fix; results added to Progress, Surprises, Decision Log and Outcomes; the plan stays paused.

# Batched deprecateAll: remove a committed changeset's statements through the chunk remover

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and
`Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with
`.agent/PLANS.md` at the repository root. It follows `core/sail/lmdb/execplan-batched-chunk-deletes.md`, which built
the batched removal primitive this plan reuses; read its "Context and Orientation" for the chunk layout.

## Purpose / Big Picture

The LMDB store (module `core/sail/lmdb`, branch `lmdb-chunks`, issue GH-6364) keeps statements in chunks of up to 32
per LMDB entry. The previous plan made `connection.clear()` about twice as fast by removing statements in batches,
editing each touched chunk once per index. Ordinary removals through a repository connection did not get faster:
at the default isolation level, `connection.remove(...)` only records the removal in a `Changeset` (in
`core/sail/base`). At commit, the changeset hands all removed statements to the LMDB sink in one call,
`SailSink.deprecateAll(Set<Statement>)`. The LMDB sink does not override that call, so the interface's default splits
the set into one `deprecate(statement)` per statement, and every statement is removed alone: one existence check plus
one tree search, chunk decode, re-encode and write per index.

After this change the LMDB sink overrides `deprecateAll`. It resolves the statements to numeric IDs in rounds and
hands each round to a new `TripleStore` method that removes the round with the existing batched machinery. Users see
the same data and counts; removing many statements in one transaction gets faster. To see it working, run the new
test `LmdbBatchedDeprecateAllTest`: it removes statements through a repository connection and asserts that the chunk
remover was used. The timing harness (Milestone 4) shows `remove(s, p, o)` and `remove(null, p, null)` through a
connection getting faster per statement; the baselines are about 52–59 µs and 29–35 µs per statement.

## Progress

- [x] (2026-12-14 09:00Z) Research and design (this document).
- [x] (2026-12-14 09:40Z) Milestone 1: `TripleStore.removeQuads` for fully bound quads that may be missing. The two
  new `TripleStoreBatchedRemoveTest` tests failed to compile without the method (`cannot find symbol` at
  `store.removeQuads`) and pass with it; the class is 9/9.
- [x] (2026-12-14 06:05Z) Milestone 2: `LmdbSailSink.deprecateAll` override. `LmdbBatchedDeprecateAllTest`: the two
  batching tests failed at "chunk remover used" before the override and pass after; the inferred-only guard passed
  before and after. Regression set 136/136.
- [x] (2026-12-14 08:20Z) Milestone 3: round size 16384; `remove(s, p, o)` 49.7 → 29–31 µs per statement,
  `remove(null, p0, null)` 24–27 → 6–10 µs. Full module: 15,160 tests, the two known failures, plus
  `LmdbOverlayDatatypeSummaryMemoryTest.oneChangedRootUsesBoundedMemoryAcrossUntouchedDatatypeDomains`
  (allocation counter 76,912 vs 2,608 bytes); it does not remove statements and passed 3/3 alone.

## Surprises & Discoveries

- Observation: the round size hardly matters for transactions of 1000 statements, since every commit's set fits in
  one round of any size tried. It matters for one large transaction: `remove(null, p0, null)` removes 12,482
  statements at once and was fastest with one round (16384: 5.9/6.6 µs) against 4096 (8.6/10.4) and 1024 (8.3/7.7).
  Evidence: `deprecate-all-measurements.txt` at the repository root.
- Observation: a memory-allocation test unrelated to removals failed once in the full module run and passed 3/3 alone;
  it measures allocated bytes on the test thread and is sensitive to concurrent work in the same JVM.
  Evidence: `deprecate-all-module-evidence.txt`.

## Decision Log

- Decision: check existence of the round's quads in the main index before journaling, and hand only the existing ones
  to the existing `removeSelectedBatch`.
  Rationale: `removeSelectedBatch` journals every quad it gets and reports every one of them to the handler after the
  native batch, also after a map-full replay. That contract is right for `removeTriplesByContext`, whose quads were
  just read from the index. A changeset may deprecate statements that are not stored (for example an explicit removal
  of a statement that exists only as inferred), and the sink's handler counts removals, publishes backup removals,
  updates the estimator and marks value IDs as possibly unused, so it must only see quads that were removed. After a
  map-full replay the removal flags of the interrupted batch are lost, so they cannot come from the remover itself.
  A read-only existence pass in main-index order costs one cursor and one search per quad, the same as the
  per-statement path's `tripleExistsInMainIndex`, and leaves the tested journal/replay code unchanged.
  Date/Author: 2026-12-14, Claude Code.
- Decision: keep three cases on the per-statement path: NONE isolation with native checkpoints (`nativeCheckpoints`),
  statements whose object needs legacy language matching (`valueStore.getFormat().isLegacy()` and
  `LegacySemanticScope.containsLanguage(object)`), and deprecated sets of exactly one statement.
  Rationale: NONE isolation has its own write protocol (`removeNoneStatements`) and recovery; legacy language
  matching removes by a filtered scan (`matchingWriterRecords`), not by ID; a single statement has nothing to share.
  Date/Author: 2026-12-14, Claude Code.
- Decision: resolve and remove in rounds of a fixed number of statements, not the whole set at once.
  Rationale: a changeset may spill its deprecated set to disk, so the set can be larger than memory should hold as
  ID arrays. The set's order is a hash order, so a round shares chunks only by chance; larger rounds share more.
  The round size is chosen by measurement in Milestone 3 (start with 4096).
  Date/Author: 2026-12-14, Claude Code.
- Decision: round size 16384 (four `long[16384]` arrays, 512 KiB per round).
  Rationale: best for the one large transaction measured, equal for small ones, and still bounded memory.
  Date/Author: 2026-12-14, Claude Code.

## Outcomes & Retrospective

(2026-12-14) Done. Removals through a repository connection at the default isolation level now go through the batched
remover. Scratch harness, 200k random statements over 50 predicates on `spoc,posc`, alternated runs in one build
(round size 0 meant the old per-statement path for the measurement only):

    remove(s, p, o) x 100,000 in txns of 1000   before 49.71 / 49.78 us/stmt   after 28.25–31.29
    remove(null, p0, null), 12,482 statements   before 24.33 / 27.49           after 5.85 / 6.56 (16384)
    clear()                                     unchanged (2.3–2.9; already batched)

Single removals get about 40% faster, a predicate removal about 4×. The remaining cost of single removals is mostly
the `Changeset` and value lookups before the store; the existence pass costs one search per quad. A possible
follow-up is folding the existence check into `ChunkRemover`'s main-index pass, which needs a journal protocol that
records only removed quads; not needed now.

## Context and Orientation

All paths are relative to the repository root. Sources are in
`core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/`, tests in
`core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/`.

A "quad" is a statement as four numeric IDs (subject, predicate, object, context); context `ValueIds.NULL_CONTEXT`
(0) is the default graph. `LmdbValue.UNKNOWN_ID` means a value is not in the value store, so no stored statement
can use it.

`LmdbSailStore.java` contains the private inner class `LmdbSailSink`, one per sail source (explicit and inferred,
field `explicit`). Its `deprecate(Statement)` calls `removeStatements(Resource, IRI, Value, boolean, Resource...)`,
which:

1. takes `sinkStoreAccessLock` through `acquireMutationStoreAccess()` and opens a `beginNativeContinuation()` scope;
2. delegates to `removeNoneStatements` when `nativeCheckpoints` is set;
3. otherwise calls `startTransaction(false)`, `flushPendingBulkAdd()` and `invalidateFreshValueSession()`;
4. resolves each bound value with `valueStore.getId`, returning 0 when one is unknown; an unknown context becomes
   `Long.MAX_VALUE`, which matches nothing;
5. runs `removeStatements(long, long, long, Value, boolean, long[])` directly, or, when `multiThreadingActive`, inside
   a `StatefulOperation` handed to the native writer thread with `enqueueAsync` and awaited with
   `awaitStatefulOperation`;
6. on failure calls `rollbackAfterMutationFailure` and `reportMutationFailure`.

The ID-based `removeStatements` builds a `Consumer<long[]>` "removed" handler that counts, captures the statement for
backup publication and the join estimator (`queueBackupRemove`, `queueEstimatorRemove`), and adds the quad's
non-inlined IDs to `mutationUnusedIds()`. It passes the handler to `TripleStore.removeTriplesByContext`, or for
legacy language objects to `TripleStore.removeTriples(matchingWriterRecords(...))`.

`TripleStore.java`: `removeTriplesByContext` selects up to 1024 quads matching a pattern and, for more than one,
calls `removeSelectedBatch(selected, explicit, handler)`, which journals every quad, calls `removeQuadsBatched`,
handles `MapFullException` through `resizeAndReplay`, and then calls `recordFanOutRemoved` and the handler per quad.
`tripleExistsInMainIndex` and the lower-level `statementExists(tuple, splitPoint, cursor, keyVal, dataVal,
keyScratch)` check one tuple. `sortStatementIndicesByLeadingFields` sorts positions of parallel ID arrays into an
index's order. `chunkRemoverLoads()` counts chunk loads of the batched remover (package-private, for tests).

The `Changeset` flushes `sinkDeprecated` before `sinkApproved` (`SailSourceBranch.flush`), so within one commit the
removals reach the sink before the additions.

## Plan of Work

### Milestone 1: TripleStore.removeQuads

Add to `TripleStore` a package-private method

    void removeQuads(long[] subj, long[] pred, long[] obj, long[] context, int count, boolean explicit,
            Consumer<long[]> handler) throws IOException

that removes the given fully bound quads, any of which may be missing or repeated:

1. `checkReplayFailure()`, require an active `writeTxn`, and call `prepareForMutation()` when `autoGrow`, as
   `removeTriplesByContext` does per round.
2. Sort positions into main-index order; with one cursor on the main index's database, check each distinct tuple
   with `statementExists`. Collect existing positions, then restore input order (sort the kept positions).
3. If none exist, return. Otherwise build `List<long[]>` quads in input order and call `removeSelectedBatch`.

Test first in `TripleStoreBatchedRemoveTest` (it seeds 200 subjects, 32 statements each):

- `removeQuadsRemovesOnlyStoredQuadsAndReportsThemInInputOrder`: pass the REMOVED quads of every subject, shuffled,
  plus some never-stored quads and an inferred-only quad with `explicit=true`; assert the handler saw exactly the
  stored explicit ones in input order, the store holds the KEPT statements and the inferred one, counts and context
  counts are right, and `chunkRemoverLoads()` grew. Before the method exists the test does not compile; record that
  as the failing evidence.
- `removeQuadsAfterMapFullReportsEachRemovedQuadOnce`: same injection as
  `mapFullInTheMiddleOfABatchReplaysItAndReportsEveryQuadOnce`, with missing quads mixed in.

### Milestone 2: the sink override

In `LmdbSailSink` override `deprecateAll(Set<Statement> deprecated)`:

1. Empty set: return. `nativeCheckpoints` or a set of size 1: call `SailSink.super.deprecateAll` (per statement).
2. Take the lock and continuation scope as `removeStatements` does; `startTransaction(false)`,
   `flushPendingBulkAdd()`, `invalidateFreshValueSession()`.
3. Iterate the set. Statements needing legacy language matching go to a list handled per statement after the lock is
   released (call `deprecate`). For the rest resolve IDs with `valueStore.getId`, using small per-round caches for
   predicates and contexts; skip the statement if any ID is unknown. Fill parallel arrays up to the round size.
4. Each full round and the final partial one: run `tripleStore.removeQuads(..., removedHandler)` directly or as a
   `StatefulOperation` when `multiThreadingActive`, exactly as `removeStatements` does. Extract the handler built in
   the ID-based `removeStatements` into a private method so both paths share it.
5. Same failure handling as `removeStatements`.

Test first: create `LmdbBatchedDeprecateAllTest`:

- `connectionRemovalsUseTheChunkRemover`: an `LmdbStore` (`spoc,posc`); add 2000 statements; in a second transaction
  remove 1000 of them with fully bound `remove(s, p, o)` and also remove a statement that does not exist; commit.
  Assert `getBackingStore().getTripleStore().chunkRemoverLoads()` grew (it stays unchanged today, so the test fails),
  the remaining statements and `size()` are right, and after reopening they still are.
- `removalsInATransactionWithThreadedAddsAreBatched`: drive the explicit sink directly: `approveAll` of a large set
  (starts the threaded writer) and `deprecateAll` of part of the committed data in the same transaction, then flush;
  assert contents.
- `removedStatementsAreNotReportedWhenOnlyInferred`: an inferred statement deprecated through the explicit sink stays.

Run the regression set (see Concrete Steps).

### Milestone 3: round size, measurement, module run

With `ScratchChunkFillTest#batchedTransactions` (untracked scratch harness; prints `SCRATCH ... us/stmt` lines),
measure `remove` and `remove(null,p0,null)` before (commit `0b62e1aef5`) and after, alternating runs, with round sizes
1024, 4096 and 16384. Keep the best that does not regress; record numbers. Then run the full module and compare
against the known failures (`LmdbReflexivePathTest`, `ScratchFlatVocabLayoutTest`, and the flaky
`LmdbDirectAdjacencyRecoveryTest.aCommitRightAfterTheBuildSnapshotIsReplayedOrRecoveredFrom`).

## Concrete Steps

From `/home/ken/Projects/rdf4j-ws/rdf4j`, with JDK 25:
`export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 PATH=/usr/lib/jvm/java-25-openjdk-amd64/bin:$PATH;`. Never pass
`-am` or `-q` to test runs. Before running lmdb tests, move the untracked, non-compiling
`ScratchRefCountFormatTest.java` to the session scratchpad and restore it afterwards; never delete it.

    python3 .codex/skills/mvnf/scripts/mvnf.py TripleStoreBatchedRemoveTest --module core/sail/lmdb
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbBatchedDeprecateAllTest --module core/sail/lmdb

Regression set:

    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb -- -DskipITs \
        '-Dtest=LmdbBatchedDeprecateAllTest,TripleStoreBatchedRemoveTest,ChunkRemoverTest,LmdbReplayableRemoveTest,RemoveAddTest,LmdbCrashRecoveryTest,TripleStoreAutoGrowTest,LmdbSailStoreTest,LmdbStorePartialIndexesTest,LmdbSmallNoneTransactionTest'

Measurement:

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs \
        -Dtest='ScratchChunkFillTest#batchedTransactions' -Dscratch.statements=200000 verify

Commit each milestone with a `GH-6364` message; do not push.

## Validation and Acceptance

- `LmdbBatchedDeprecateAllTest.connectionRemovalsUseTheChunkRemover` fails before Milestone 2 and passes after.
- The regression set passes; the full module shows only the known failures.
- The measurement shows `remove(s, p, o)` in transactions of 1000 clearly faster per statement than 52–59 µs.

## Idempotence and Recovery

All steps are additive and can be re-run. Tests use temporary directories. If a milestone fails, revert only that
milestone's files with `git diff`-guided edits; never touch untracked files.

## Interfaces and Dependencies

No new dependencies. New package-private `TripleStore.removeQuads(long[], long[], long[], long[], int, boolean,
Consumer<long[]>)`; `LmdbSailSink.deprecateAll(Set<Statement>)` overrides the existing `SailSink` default method.

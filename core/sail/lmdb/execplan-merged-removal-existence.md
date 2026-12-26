# Let the merged pass find its own removals: drop the existence pre-check

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.

It follows the completed plans `core/sail/lmdb/execplan-fewer-chunk-rewrites.md` and `core/sail/lmdb/execplan-cheaper-deferred-removals.md` (both checked in), which built and tuned the "merged pass" this plan changes. The terms this plan needs are defined again below.


## Purpose / Big Picture

The LMDB store (module `core/sail/lmdb`, branch `lmdb-chunks`, issue GH-6364) keeps statements in sorted indexes such as `spoc` and `posc`. A transaction that removes and adds statements (an "update", for example replacing the object of `(s, p, o)` with `o'`) is written in one "merged pass" per index: removals and additions are fed together, in index order, to the chunk writers, and the first index (the "main index", usually `spoc`) decides which removals really happened; the other ("secondary") indexes then remove only those.

Before that pass starts, `TripleStore.storeTriplesAlignedWithRemovals` looks up every removal in the main index once more (`storedQuadsInInputOrder`, which calls `statementExists` per quad) and passes on only the stored ones. A CPU profile of the update harness (`update-profile-spike.txt` at the repository root, untracked) shows this pre-check costs 5.6% of the update phase's CPU time, about 1.5 µs per update, although the main index's own pass finds each removal again moments later.

After this change the merged pass takes the removals as given. Absent and repeated removals are recognised by the main index's pass itself, which already records which rows it removed, and only those are counted and reported. Results, counts and callbacks seen by users do not change. To see it working: a new test counts the existence lookups of a merged update and expects none; the existing test `absentRemovalsAreIgnoredAndCallbacksFollowInputOrder` and a new randomized model test show that absent and repeated removals are still ignored and reported correctly, also after a map-full replay; and the update harness shows the pre-check gone from its profile.


## Progress

- [x] (2026-12-16) Research and design (this document).
- [x] (2026-12-16 12:40Z) Milestone 0: baseline at 893e619cb5. Per update: 1.000 `statementExists` calls (299,927 for 300,000 removals through the API; the 73 missing ones were not traced, see `Surprises & Discoveries`), one `storedQuadsInInputOrder` call per transaction of 1,000 at 3.05 ms, against 23.1 ms for the whole `storeTriplesAlignedWithRemovals` call (13%, inflated by method timing). Plain update times 44.6, 34.2, 33.8 µs while the load rose to 3.75; not usable. Evidence in `merged-removal-existence-evidence.txt` (untracked, repository root).
- [x] (2026-12-16 13:35Z) Milestone 1: replay reports which removals it applied. `ReplayAction.remove` now receives the record number and returns whether it removed the quad; the map-full replay stores that in `replayResults`, and `removeTriples` returns whether its handler saw a removal. Red: 8 compile errors in `TxnMutationJournalTest` at the new signature; green: that class 13/13 and 220 tests in `TxnMutationJournalTest`, `TripleStore*Test`, `LmdbMergedUpdateSinkTest`. The new `replayResults` entries are not read yet; Milestone 2's map-full tests cover them.
- [x] (2026-12-16 14:30Z) Milestone 2: the merged pass takes removals as given. Red: `aMergedUpdateLooksUpNoRemovalBeforeItsPass` saw 1,600 lookups; the two guard tests passed before and after. Green: `TripleStoreMergedUpdateTest` 11/11, and 293 tests in the journal, `TripleStore*`, sink, chunk, `QueryBenchmarkTest` and `ScratchQuery3LossTest` selection.
- [x] (2026-12-16 15:25Z) Milestone 3: measurement and module run. Sixteen harness runs in balanced order (four old-new-new-old blocks, two of them after the module run) and one timed run per side; the module run (15,288 tests) fails only in known tests.


## Surprises & Discoveries

- Observation (design): the pre-check is not only a lookup. Its comment says "The batch journals and reports what it is given, so it must only see quads that are there", and the reason is the map-full path: when LMDB's map is full, the batch is undone and replayed from the replay journal, and the replay's `remove` callback (`TxnMutationJournal.ReplayAction.remove`) returns nothing. After a replay, therefore, only the pre-check knows which removals existed. Milestone 1 closes that gap first.

- Observation (Milestone 0): `statementExists` runs 299,927 times for 300,000 removals through the API. Not traced; the likely cause is a statement picked twice in one transaction, whose second removal targets the replacement added earlier in that transaction and only cancels that addition, so it never reaches the store. If so, the harness does not exercise repeated removals at the store level, and the unit tests must.
- Observation (Milestone 2): the counter for the test went into the lookup loop of `storedQuadsInInputOrder`, not into `statementExists`, because `statementExists` has a second caller (an existence query) that the test must not count.
- Observation (Milestone 2): `reportMergedRemovals` used to set the store's "changed" flags (`nativeMutation`, `tripleMutation`) for every merged batch with removals; it now sets them only when a removal was applied. That matches `removeQuads`, which sets them in `removeSelectedBatch` and calls it only when its pre-check found a stored quad. A batch whose removals were all absent and whose additions were all stored no longer marks the transaction as changed.
- Observation (Milestone 3): 725 of the 299,927 removals that reach the store per harness run are absent; the pre-check used to filter them out, now the main index's pass finds them, so `ChunkUpdater.remove` runs 599,129 instead of 598,404 times. Why the harness produces absent removals was not traced.
- Observation (Milestone 3): the harness keeps this machine's load average near 2.5 by itself (forked test JVM and Maven), so a "calm" machine still shows that load during runs.

## Decision Log

- Decision: `removeTriples`'s replay action (the other implementer of `ReplayAction`) returns whether `removeTriplesByContext` called its handler, by wrapping the handler; every caller passes a non-null handler, and `removeTriplesByContext` already calls it unconditionally.
  Rationale: the return value should mean the same in every implementation; returning a constant would be wrong.
  Date/Author: 2026-12-16 / Claude.
- Decision: keep the pre-check's other caller, `removeQuads` (removals without additions, and the partial-index-maintenance fallback), unchanged.
  Rationale: that path deletes per index from a list it must know in advance; the profile shows only the merged path in the update workload. Changing it would widen the blast radius for no measured gain.
  Date/Author: 2026-12-16 / Claude.
- Decision: report removals from the main pass's `removedRows`, in input order, the first of repeated removals winning.
  Rationale: the main pass already computes `removedRows` and already uses it for the statement count and for the secondary indexes; the stable sort into main-index order processes the first of equal removals first, so it is the one marked removed, matching the pre-check's "each once, in input order".
  Date/Author: 2026-12-16 / Claude.
- Decision: after a map-full replay, take the removal results from the replay itself (extend `ReplayAction.remove` like `store`: it receives the record number and returns whether it removed the quad), instead of re-checking existence before the replay.
  Rationale: the replay re-applies the batch on a fresh transaction, so its own results are the truth; a check before the replay would need its own transaction state and duplicate the pre-check this plan removes.
  Date/Author: 2026-12-16 / Claude.


## Outcomes & Retrospective

The merged pass no longer looks up every removal in the main index before it starts. In the update harness (200,000 statements, 300,000 single-object replacements in transactions of 1,000, indexes `spoc,posc`) `statementExists` calls fell from 1.0 per update to none, and `storedQuadsInInputOrder` is no longer called from the merged path. The main index's pass, which already recorded which removals it applied, now reports them, and after a map-full replay the replay itself says which removals it applied (Milestone 1). Results, counts and callbacks are unchanged; the new randomized model test (30 batches with absent, repeated and re-added quads, every fifth one replayed after a forced map-full) checks that against a model, and the module run (15,288 tests) fails only in `LmdbReflexivePathTest` and the untracked `ScratchFlatVocabLayoutTest`.

The time saved is not measurable on this machine. The profile gave the pre-check 5.6% of the update phase's CPU time, and method timing put it at 2.03 ms per transaction of 1,000; the timed pair showed the merged write call falling from 14.9 to 14.2 ms per transaction. Over sixteen order-balanced plain runs the update median fell from 34.54 to 33.42 µs (−3.2%), but the insert phase, which this change does not touch, fell by 2.8% as well, and the paired differences range from −0.8 to +0.6 µs apart from one outlier. So the gain is at most about 1 µs per update and within noise.

What went well: closing the replay gap first (Milestone 1) made the change itself small, and the guard tests written before the change passed unchanged after it. Lesson: a share of CPU time from a profile is an upper bound for what removing the work saves in wall time; the 5.6% did not show up as a measurable gain, so the next candidates from the profile (the transaction's statement bookkeeping, about 12%, and the write-size estimate, about 4%) should be weighed with that in mind.


## Context and Orientation

All files are under `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/` unless stated otherwise.

`TripleStore.java` holds the write paths. The ones that matter here:

- `storeTriplesAlignedWithRemovals(...)` is the merged entry point. Today it falls back to `removeQuads` when there are no additions or when partial-index maintenance is active; otherwise it calls `storedQuadsInInputOrder` on the removals, falls back to the plain add path (`storeTriplesAligned`) when none is stored, and otherwise wraps the stored ones in a `MergedRemovals` record and calls `writeLogicalAlignedBatch`.
- `storedQuadsInInputOrder(...)` sorts the quads into main-index order, skips repeats, calls `statementExists` for each (a cursor search plus a chunk seek), and returns the stored ones in input order.
- `writeLogicalAlignedBatch(input, count, explicit, addedConsumer, removals, physical)` estimates the bytes the batch may need (`prepareForMutation`), appends every removal and then every addition to the replay journal (`mutationJournal.appendRemove` / `appendStore`) when the transaction keeps one (`usesReplayJournal()`), runs the physical write (`physical.execute(added)`), and on `MapFullException` calls `resizeAndReplay(firstRecord, replayResults)`. Afterwards it reports: `reportMergedRemovals(removals, explicit)` records statistics (`recordFanOutRemoved`) and calls the removal handler for every quad in `removals`, in input order; then it reports the added rows.
- `replayResults` already has room for `removalCount + count` entries, one per journal record of the batch, but replay fills in only the additions' entries, because `ReplayAction.remove` returns `void`.
- `storeTriplesAlignedOptimized(..., removals)` is the physical write. For the main index it feeds removals through a `MergedRemovalFeed` that sets `removedRows[row]` for each removal it applied (directly in `ChunkUpdater` or deferred to `ChunkRemover`); it then subtracts the number of removed rows from the statement count and builds `removedMainOrder` from the removed rows only, which the secondary indexes' feeds use. So the main pass already knows exactly which removals happened.
- `removeQuadDirect(...)` (used by replay) returns whether it removed the quad.

`TxnMutationJournal.java` holds the replay journal; its package-private interface `ReplayAction` has `boolean store(..., long record)` and `void remove(...)`.

The removals come from `LmdbSailStore`'s sink (`BulkAddQuadsOperation.mergedRemovals`, set from the transaction's deprecations). They are normally stored, because the transaction read them from the store, so absent ones are rare; but they must be handled, and repeated ones too.

Tests: `src/test/java/org/eclipse/rdf4j/sail/lmdb/TripleStoreMergedUpdateTest.java` drives `storeTriplesAlignedWithRemovals` directly; `absentRemovalsAreIgnoredAndCallbacksFollowInputOrder` and `mapFullInTheMergedPassReplaysItAndReportsEveryChangeOnce` pin the reporting rules; `LmdbMergedUpdateSinkTest` covers the sail path; `TxnMutationJournalTest` covers the journal.


## Plan of Work

### Milestone 0: baseline

At the current HEAD, run the update harness once with method timing on `TripleStore::storedQuadsInInputOrder` and `TripleStore::statementExists` (to count the calls per update; expected 1.0 `statementExists` per update and one `storedQuadsInInputOrder` per index pass batch) and three plain runs. Record the numbers in `merged-removal-existence-evidence.txt` (untracked, repository root) and in `Progress`. Commit the plan.

### Milestone 1: replay reports which removals it applied

Change `TxnMutationJournal.ReplayAction.remove` to `boolean remove(long subj, long pred, long obj, long context, boolean explicit, long record)`, pass the record number from `TxnMutationJournal.replay`, and in `TripleStore`'s replay action store `removeQuadDirect`'s result into `replayResults[record - captureStart]` exactly as `store` does. Adjust the other implementers (search for `ReplayAction` in main and test code).

Tests first: in `TxnMutationJournalTest`, a replay of a remove record passes its record number (fails to compile before, then passes); in `TripleStoreMergedUpdateTest`, nothing changes yet, because the merged path still pre-checks. Run `TxnMutationJournalTest`, `TripleStoreMergedUpdateTest` and `TripleStore*Test`.

### Milestone 2: the merged pass takes removals as given

Tests first, in `TripleStoreMergedUpdateTest`:

- `aMergedUpdateLooksUpNoRemovalBeforeItsPass`: a package-private counter `long removalExistenceChecks()` on `TripleStore`, incremented in `statementExists`; a merged update of 100 removals and 100 additions must leave it unchanged. Fails before the change (100).
- `mapFullReplayReportsOnlyStoredRemovalsOnce`: like `mapFullInTheMergedPassReplaysItAndReportsEveryChangeOnce`, but the removals include absent and repeated quads; the handler must see each stored removal once, in input order, and the count must drop by the number of stored removals. Passes before (the pre-check filters), and must keep passing.
- `randomMergedUpdatesMatchAModel`: seeded random batches over a small value space (so absent, repeated, and re-added quads are common), each applied with `storeTriplesAlignedWithRemovals` and compared with a sorted-set model: stored rows in every index, `countTriples`, the reported removals (in input order, each stored one once) and the added indexes. Every fifth batch forces a map-full replay the way the existing map-full test does: inside the transaction it mocks `LMDB` statically (Mockito `mockStatic`) so that the first `mdb_cursor_put` of the pass returns `MDB_MAP_FULL`. Passes before; it guards the change.

Then the change in `TripleStore`:

1. In `storeTriplesAlignedWithRemovals`, drop the `storedQuadsInInputOrder` call and the `stored.isEmpty()` fallback: build `MergedRemovals` from all removals as given.
2. Let the physical write hand `removedRows` back to `writeLogicalAlignedBatch`: give `PhysicalAlignedWrite.execute` a second array `boolean[] removed` (null when there are no removals) and have `storeTriplesAlignedOptimized` fill it instead of a local array.
3. In `writeLogicalAlignedBatch`, after a replay copy `replayResults[0 .. removalCount)` into `removed`; then `reportMergedRemovals` reports only rows with `removed[row]`, in input order.
4. Keep `statementExists` and `storedQuadsInInputOrder` for `removeQuads`.

The byte estimate keeps counting every removal: absent ones only over-estimate, and they are rare. Run the three new tests, the whole of `TripleStoreMergedUpdateTest`, `LmdbMergedUpdateSinkTest`, `TxnMutationJournalTest`, `TripleStore*Test`, `QueryBenchmarkTest`, and the untracked `ScratchQuery3LossTest`.

### Milestone 3: measurement and module run

Run the harness against Milestone 0's commit in an order-balanced way (old-new-new-old, twice) because the second run of a pair is about 2 µs per update faster on this machine (see the previous plan); use the insert phase as the control and judge the update phase from the paired differences. Record `statementExists` calls per update (expected 0 from the merged path) and the time. Then run the full module (`python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs`) and compare with the known failures (`LmdbReflexivePathTest`, the untracked `ScratchFlatVocabLayoutTest`, and the flaky `LmdbOverlayDatatypeSummaryMemoryTest`, `LmdbDirectAdjacencyRecoveryTest`, `LmdbLegacySemanticStoreTest`, `LmdbDirectAdjacencyCommitTest`, `BranchQueryAsyncCloseReviewTest`, `LmdbIndexAwareJoinOrderPlanningTest`); rerun any other failure alone three times. Write `Outcomes & Retrospective`.


## Concrete Steps

Run everything from the repository root `/home/ken/Projects/rdf4j-ws/rdf4j` with JDK 25 on the path:

    export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 PATH=/usr/lib/jvm/java-25-openjdk-amd64/bin:$PATH

Harness:

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs \
        -Dtest=ScratchChunkFillTest#batchedTransactions -Dscratch.statements=200000 -Dscratch.updates=300000 \
        -Dscratch.txn=1000 -Dscratch.update.jfr=core/sail/lmdb/target/update.jfr \
        '-Dscratch.methodTiming=org.eclipse.rdf4j.sail.lmdb.TripleStore::storedQuadsInInputOrder;org.eclipse.rdf4j.sail.lmdb.TripleStore::statementExists' \
        verify | grep SCRATCH
    jfr print --events jdk.MethodTiming core/sail/lmdb/target/update.jfr | grep -E "method|invocations|average"

A CPU profile of the update phase: add `-Dscratch.cpuThrottle=1ms` (enables `jdk.CPUTimeSample`, which also samples native LMDB frames) and read it with `jfr print --json --stack-depth 2048 --events jdk.CPUTimeSample`; `jfr print` shows only 5 frames per stack unless `--stack-depth` is given.

For an old/new comparison, replace only the changed production files with `git show <commit>:<path> > <path>`, move test classes that do not compile against the old code out of the test tree for the old runs, and restore everything afterwards; check `git status --short --untracked-files=no`.

Focused tests:

    python3 .codex/skills/mvnf/scripts/mvnf.py TripleStoreMergedUpdateTest
    python3 .codex/skills/mvnf/scripts/mvnf.py TxnMutationJournalTest

Format and headers before each commit:

    mvn -o -Dmaven.repo.local=.m2_repo -T 2C process-test-resources -pl core/sail/lmdb
    (cd scripts && ./checkCopyrightPresent.sh)

Commit messages start with `GH-6364`. Commit at the end of each milestone.


## Validation and Acceptance

- `aMergedUpdateLooksUpNoRemovalBeforeItsPass` fails before Milestone 2's change and passes after it; `mapFullReplayReportsOnlyStoredRemovalsOnce`, `randomMergedUpdatesMatchAModel` and every existing test of `TripleStoreMergedUpdateTest`, `LmdbMergedUpdateSinkTest` and `TxnMutationJournalTest` pass before and after.
- In the harness, `statementExists` is no longer called from the merged path, and update time improves by about 1 to 1.5 µs (the profile's 5.6% share) or at least does not get worse, judged from order-balanced pairs with insert time as the control.
- The module run shows no failures beyond the known list.


## Idempotence and Recovery

All steps can be repeated; tests use temporary directories and the harness writes under `target`. If Milestone 2 breaks reporting in a way that cannot be fixed quickly, revert only its files with `git show HEAD:<path> > <path>` (never `git checkout --`, never delete untracked files) and record why in the `Decision Log`. Milestone 1 is useful on its own (replay results for removals) and can stay.


## Artifacts and Notes

Profile of the update phase at 4555cc44fd (shares of main-thread CPU, from `update-profile-spike.txt`):

    commit                                                      61.4%
      merged index pass                                         35.8%
      existence pre-check (storedQuadsInInputOrder)              5.6%
      LMDB txn commit                                            4.4%
    RepositoryConnection.remove (finding statements to remove)  29.9%
    RepositoryConnection.add                                     6.1%


## Interfaces and Dependencies

No new dependencies. Changes, none of them public:

- `TxnMutationJournal.ReplayAction.remove` becomes `boolean remove(long subj, long pred, long obj, long context, boolean explicit, long record)`.
- The private interface `TripleStore.PhysicalAlignedWrite.execute` gains a `boolean[] removed` parameter (five places in `TripleStore` implement or call it).
- `TxnMutationJournal.ReplayAction` stays package-private; the new test hook below is package-private.
- New test hook `long TripleStore.removalExistenceChecks()`.

The signature of `TripleStore.storeTriplesAlignedWithRemovals` does not change.

# Make deferred removals cheaper: stop searching for chunks that will not be shared

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.

It follows the completed plan `core/sail/lmdb/execplan-fewer-chunk-rewrites.md` (checked in), which built the "merged pass" this plan tunes. Read that plan's `Context and Orientation` if a term below is unclear; the terms this plan needs are defined again here.


## Purpose / Big Picture

The LMDB store (module `core/sail/lmdb`, branch `lmdb-chunks`, issue GH-6364) keeps statements in sorted indexes such as `spoc` and `posc`. Each index packs its entries into "chunks" of up to 32 entries; one chunk is one LMDB record whose key is its first entry (the "anchor"). Changing a statement means finding its chunk with a cursor search, decoding it, re-encoding it and writing it back.

Since the previous plan, a transaction that removes and adds statements (an "update", for example replacing the object of `(s, p, o)` with `o'`) is written in one pass per index. Removals and additions are fed to the insert writer `ChunkUpdater` together, in index order. A removal whose chunk also receives an addition is applied there, so that chunk is rewritten once. A removal whose chunk receives no addition is "deferred": it is collected and applied after the pass by the remove writer `ChunkRemover`, as before the change.

That plan cut chunk writes per update in the update harness from 3.71 to 2.69, but update time improved by only about 0 to 4%, within this machine's noise. The main reason found in its Milestone 4: to decide that a removal must be deferred, `ChunkUpdater.remove` performs a cursor search (`locateStored`) to learn the chunk's bounds, and `ChunkRemover` then searches again to apply it. In the harness about 0.88 removals per update are deferred, nearly all in `posc`, where the old and the new statement sort far apart (`(p, o, s, c)` versus `(p, o', s, c)`). Those searches are new costs that offset what `spoc` saves.

After this change a pass stops searching for removals in an index whose removals have turned out not to share chunks with additions, and sends them straight to `ChunkRemover`. Indexes where sharing does happen keep the merged behaviour. Results, counts and callbacks seen by users do not change. In the harness, cursor searches made by `ChunkUpdater.remove` should fall from about 1.6 to about 0.8 per update, chunk writes should stay at about 2.7 per update, and update time should not get worse; a gain of a few percent is expected but may lie within noise.

To see it working: a new test in `ChunkUpdaterRemovalTest` feeds a batch whose removals never share chunks with additions and asserts, through a new counter, that only the first few removals are located. A second test feeds a batch whose removals always share chunks and asserts that every one is merged. The harness's method-timing recording shows fewer `locateStored` calls per update.


## Progress

- [x] (2026-12-15 13:05Z) Research and design (this document).
- [x] (2026-12-15 19:15Z) Milestone 0: baseline at f243c6f05f. Per update: 1.68 `locateStored` searches, 1.99 `ChunkUpdater.remove` calls, 1.78 chunk decodes, 2.69 chunk writes, 0.88 `ChunkRemover` loads and writes. Times not usable (machine loaded). Evidence in `cheaper-deferred-removals-evidence.txt` (untracked, repository root).
- [x] (2026-12-15 19:35Z) Milestone 1: adaptive deferral in `ChunkUpdater.remove`. Four new tests (two red before the change: 1,000 searches against a limit of 95, and 993 against 248); 77 neighbouring tests and `QueryBenchmarkTest` (15) pass. Timed harness run, per update: `locateStored` 1.68 to 0.82, `ChunkRemover` loads 0.88 to 0.92, chunk writes 2.69 to 2.73, decodes unchanged at 1.78.
- [x] (2026-12-15 20:20Z) Milestone 2: spike on the slower `ChunkUpdater.writeChunk`. Cause, most likely: the per-call increase is LMDB's page copying on first write in a transaction, which moved from `ChunkRemover` to `ChunkUpdater` when the merged pass reversed their order. No production change. See `Surprises & Discoveries`.
- [x] (2026-12-15 22:40Z) Milestone 3: end-to-end measurement and module run. Seven alternating harness pairs (three with the old code first, four with the new code first) and one timed run per side; the module run (15,285 tests) fails only in known tests.


## Surprises & Discoveries

- Observation (from the previous plan's Milestone 4): per update in the harness, `ChunkUpdater.remove` runs 1.99 times at 3.3 µs on average under method timing; `cacheAnchor` (chunk decodes) runs 1.78 times, of which about 0.76 come from `remove`; `ChunkRemover.load` runs 0.88 times. So about 0.76 + 0.88 = 1.64 removals per update pay a `locateStored` search, and about 0.35 find their chunk already cached. `ChunkUpdater.writeChunk` takes 2.29 µs per call against 1.86 µs before the merged pass, for the same number of calls (1.81 per update); Milestone 2 looks into that.

- Observation (Milestone 0): the counts at f243c6f05f equal those of the previous plan's Milestone 4 run exactly (the harness is deterministic), and `locateStored` runs 503,601 times, 1.68 per update. At least 263,958 of those searches (0.88 per update, the `ChunkRemover` loads) end in a deferral that `ChunkRemover` locates again. Under the load during this run (load average 3.7), method-timing averages were about 1.7 times those of the previous plan's run and plain update times varied from 36.8 to 52.6 µs, so Milestone 3 must judge time only from alternating pairs and use the counts as the primary result.
- Observation (Milestone 1): `ChunkUpdater.flush` ended with `reset(tupleLength, splitPoint)`, and the updater flushes on its own at 64 cached ranges or 4,096 pending tuples. Keeping the locate decision in `reset` would have restarted the warm-up at every automatic flush, so buffer clearing moved to a private `clearBuffers()` that `flush` uses, and `reset` alone starts a pass.
- Observation (Milestone 1): skipping searches costs a little: about 13,000 removals (0.04 per update) that the old rule merged are now deferred: removals skipped while locating was off whose chunk did get an addition. So `ChunkRemover` loads and chunk writes rise by 0.04 per update while searches fall by 0.86.
- Observation (Milestone 2): the slower `ChunkUpdater.writeChunk` is not caused by the write path or by `deleteChunk`. Instrumented copies of the old (02d38d08c2) and current `ChunkUpdater` split each write into encoding and `mdb_cursor_put` and sorted it by path, in two alternating harness pairs plus an insert-only run per side. In the update phase both sides write about 542,800 chunks of 22.8 tuples. Encoding takes the same time (0.92 to 1.08 µs per write, within run-to-run noise), but the put takes 0.61 to 0.64 µs instead of 0.39 to 0.41 µs. The increase also appears in balanced writes of ranges without removals (0.57 µs), and `deleteChunk` adds only 0.017 µs per write. Meanwhile `ChunkRemover.put` became cheaper by almost the same amount in the previous plan's measurement (1.86 to 1.47 µs per call). Likely explanation (consistent with these numbers, not measured directly): LMDB copies a page the first time a write transaction changes it. Before the merged pass, `ChunkRemover` ran first and paid those copies; now `ChunkUpdater` touches the pages first. The total is unchanged, so there is nothing to fix here.
  Evidence: `cheaper-deferred-removals-evidence.txt`, section "Milestone 2".
- Observation (Milestone 3): the harness favours whichever side runs second by about 2 µs per update, in the insert and remove phases as well as the update phase. With the old code first, the new code was faster by 3.0 µs on average; with the new code first, slower by 0.95 µs (one old run at 37.6 µs, slow in its remove phase too, left out). Earlier A/B comparisons in this branch ran the old code first throughout, so their gains are likely overstated by a similar amount.

## Decision Log

- Decision: decide per index and per pass whether locating is worth it, from the share of located removals that turned out to be merged. Keep locating while the share is high; once it is low, defer without searching, but keep locating a sample so that the decision can change back within a long pass.
  Rationale: any removal may be deferred without changing the result (see `Context and Orientation`), so the decision is purely about cost. Whether removals share chunks depends on the index and the workload: in the harness `spoc` shares almost always and `posc` almost never; moving statements to another graph shares in every index. A fixed rule per index would be wrong for some workload; the observed share in the current pass is cheap to keep and adapts.
  Date/Author: 2026-12-15 / Claude.
- Decision: do not hand the located chunk position to `ChunkRemover` (the alternative considered first).
  Rationale: deferred removals are applied after the updater's flush, and `ChunkRemover` itself rewrites keys while it works (it moves the survivors of an under-full chunk into its predecessor, absorbs successors, and re-keys a chunk whose anchor it removes). A remembered key can be stale by the time it is used and would need checking, which is again a search. Saving one B-tree descent per deferred removal is also less than skipping the locate entirely.
  Date/Author: 2026-12-15 / Claude.
- Decision: keep the starting thresholds: a warm-up of 32 located removals per pass, locating stays on while at least 1 in 8 of the last 64 located removals were merged, and 1 in 16 skipped removals is located as a sample.
  Rationale: with them, searches per update fall from 1.68 to 0.82 while `ChunkRemover` loads rise only from 0.88 to 0.92; the remaining searches are mostly in `spoc`, where removals share chunks. Tuning them further is not worth it at a gain of about 1 µs per update.
  Date/Author: 2026-12-15 / Claude.
- Decision: no `TripleStore.chunkUpdaterRemovalLocates()` hook (deviation from `Interfaces and Dependencies`). The `ChunkUpdater` tests cover the rule directly and the harness counts searches with method timing, so nothing would call it.
  Date/Author: 2026-12-15 / Claude.
- Decision: added a fourth test, `locatingResumesWhenRemovalsShareChunksAgain` (100 removals without additions, then 300 removals that share chunks), so that an implementation which never turns locating back on fails.
  Date/Author: 2026-12-15 / Claude.
- Decision: a removal with no further addition in the pass (`nextAddition == null`) is deferred without searching.
  Rationale: no addition can land in its chunk, so the search can only confirm the deferral. Today it searches first.
  Date/Author: 2026-12-15 / Claude.


## Outcomes & Retrospective

Removals that do not share a chunk with an addition no longer pay a cursor search in `ChunkUpdater.remove`. In the update harness (200,000 statements, 300,000 single-object replacements in transactions of 1,000, indexes `spoc,posc`) searches per update fell from 1.68 to 0.82, meeting the target of 1.0 or fewer, and `ChunkUpdater.remove` takes 1.82 instead of 2.38 µs per call under method timing. The price is small: about 0.04 removals per update that the old rule merged are now deferred, so `ChunkRemover` loads and puts rise from 0.88 to 0.92 and chunk writes from 2.69 to 2.73 per update. That is slightly above the purpose's "about 2.7 or fewer", which was accepted.

Update time improves by about 1 µs per update (about 3.5%), estimated from seven alternating pairs after correcting for a run-order effect of about 2 µs; that is small against this machine's noise. Insert and remove times are unchanged. The module run (15,285 tests) fails only in `LmdbReflexivePathTest`, the untracked `ScratchFlatVocabLayoutTest` and the known-flaky `LmdbOverlayDatatypeSummaryMemoryTest`.

Milestone 2 found that the slower `ChunkUpdater.writeChunk` was not a regression: the extra time is in `mdb_cursor_put`, for every kind of write, and the previous plan's measurement shows `ChunkRemover`'s puts got cheaper by about the same amount. The likely reason is LMDB's copy of a page on its first change in a transaction, which the merged pass moved from `ChunkRemover` to `ChunkUpdater`.

Lessons: an A/B measurement on this machine must alternate the order of the sides, because the second run is consistently faster; and the counts from method timing, which are deterministic, are the reliable result. Where the remaining update time (about 27 µs) goes was not profiled in this plan; the chunk methods timed here (`ChunkUpdater.remove` and `writeChunk`, `ChunkRemover.load` and `put`) add up to about 8.5 µs per update under method timing, so a further gain needs a profile of the whole update first.


## Context and Orientation

All files are under `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/` unless stated otherwise.

A "tuple" is one index entry: four numbers (value IDs) in the index's field order, for example subject, predicate, object, context for `spoc`. An index may have a "split point" (prefix length): chunks never mix tuples with different values in the first split-point fields. `Chunks.MAX_CHUNK_SIZE` is 32; a chunk with fewer than `Chunks.MIN_CHUNK_SIZE` (8) tuples is "under-full".

`ChunkUpdater.java` is the insert writer. It keeps a small cache of decoded chunks, called "anchor ranges" (`AnchorState`; at most 64 ranges and 4,096 pending tuples before it flushes on its own). `add` puts a tuple into the cached range that covers it, loading that range with `loadAnchor` (a cursor search plus a decode in `cacheAnchor`) when none does. `flush` writes every changed range back, splitting ranges that overflow.

`ChunkUpdater.remove(cursor, keyVal, dataVal, tuple, nextAddition)` (added by the previous plan) applies a removal to the cached range that holds `tuple` (`findAnchor`, no search). Otherwise it calls `locateStored`, which finds the stored chunk whose range holds `tuple` with `MDB_SET_RANGE` and `MDB_PREV` (and `MDB_NEXT` plus another `MDB_SET_RANGE` when `tuple` is itself an anchor) and leaves the chunk's anchor in `lowerScratch` and the next anchor in `upperScratch`. If `nextAddition` (the smallest addition of the pass not fed yet) is null or lies outside that range, `remove` returns `REMOVAL_DEFERRED`. Otherwise it decodes the chunk into the cache (`anchorLoads++`, `cacheAnchor`) and marks the row removed in `AnchorState.removedBits`. It returns `MDB_NOTFOUND` if the tuple is not stored. A counter `removedRows()` counts rows marked removed.

`TripleStore.java` drives the pass. `storeTriplesAlignedWithRemovals` is the entry point; for each index a `MergedRemovalFeed` (private inner class) feeds the removals that sort at or before each addition (`feedUpTo`), collects the rows `remove` defers, and after the updater's flush applies them with `ChunkRemover` (`removeDeferred`). `ChunkRemover.java` streams removals through one chunk at a time, merging under-full chunks into neighbours; its counter is `TripleStore.chunkRemoverLoads()`. Other test hooks on `TripleStore`: `chunkAnchorLoads()` (the updater's `anchorLoads`), `chunkUpdaterRemovedRows()`.

Why any removal may be deferred: a deferred removal is applied by `ChunkRemover` after the updater has written its ranges, so it removes the tuple from wherever the tuple now is. The result is the same as removing first and adding afterwards, which is what the store did before the merged pass, with one exception: a removal and an addition of the same tuple. The rule is "removal first, so the tuple stays stored"; if such a removal were deferred, it would run after the addition and delete the tuple. Because removals are fed before an addition that sorts equal, an equal addition is always `nextAddition` at the moment the removal is fed. So the rule for this plan is: a removal whose tuple equals `nextAddition` is never deferred without locating (today `locatedRangeContains(nextAddition)` keeps it from being deferred). Deferring a removal whose chunk does get an addition costs a second rewrite of that chunk, never a wrong result.

The update harness is the untracked scratch test `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchChunkFillTest.java`, method `batchedTransactions`. Through a repository connection it inserts 200,000 statements, then runs 300,000 updates (replace the object of a random statement, 1,000 per transaction), then removes 100,000 statements, and prints `SCRATCH txn=1000 insert|update|remove: ... us/...` lines. With `-Dscratch.update.jfr=<file>` and `-Dscratch.methodTiming=<methods>` (separated by `;`) it records a JFR `jdk.MethodTiming` event per method for the update phase: invocations and average time. The store uses the indexes `spoc,posc`. Wall-clock time on this machine varies by about 10% between identical runs, so runs alternate old and new code and the insert phase serves as a control.


## Plan of Work


### Milestone 0: baseline

At the commit that completes the previous plan, record per update in the harness the invocations and average time of `ChunkUpdater::remove`, `ChunkUpdater::locateStored`, `ChunkUpdater::cacheAnchor`, `ChunkUpdater::writeChunk`, `ChunkRemover::load`, `ChunkRemover::put` and `ChunkOutput::write`, from one timed run, and update/insert/remove times from three plain runs. Append the numbers to `cheaper-deferred-removals-evidence.txt` (untracked, repository root) and to `Surprises & Discoveries`. Commit the plan update.


### Milestone 1: adaptive deferral in ChunkUpdater.remove

In `ChunkUpdater`, add per-pass counters `locateSearches` (searches made by `remove`), `mergedLocates` (located removals that were then merged) and `skippedLocates` (removals deferred without a search), plus a cumulative accessor `long removalLocates()` for tests, mirrored as `TripleStore.chunkUpdaterRemovalLocates()`. Reset the per-pass counters in `reset(...)`, which starts a pass for one index.

Change `remove` after the `findAnchor` miss as follows:

1. If `nextAddition` is null, return `REMOVAL_DEFERRED` without searching.
2. If `nextAddition` equals `tuple`, locate as today (the equal-tuple rule).
3. Otherwise, if locating is "off" for this pass, return `REMOVAL_DEFERRED` without searching (count it in `skippedLocates`), except for every 16th such removal, which is located as a sample.
4. After every located removal, update the counters and decide: locating turns off once at least 32 removals have been located in this pass and fewer than one in eight of them were merged; it turns back on when, among the removals located while it was off (the samples), at least one in eight was merged. Use a window that only counts the most recent 64 located removals, so that a pass that changes character adapts.

The constants (32, 1 in 8, 16, 64) are starting points; write them as named `static final int` fields with a comment and record the final values in the `Decision Log` after Milestone 3.

Tests first, added to `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ChunkUpdaterRemovalTest.java`:
- `removalsThatNeverShareChunksStopBeingLocated`: store 64 chunks of tuples; feed 1,000 removals and 1,000 additions that always fall into different chunks. Assert that `removalLocates()` is well below 1,000 (at most the warm-up plus one sample in 16), and that the stored contents equal a sorted-set model afterwards (after the caller applies deferred removals with `ChunkRemover`, as the existing tests do).
- `removalsThatShareChunksKeepBeingMerged`: removals and additions always in the same chunk; assert that `removedRows()` grows by every removal and that `ChunkRemover` is not needed.
- `aRemovalEqualToTheNextAdditionIsNeverDeferred`: with locating off (after a long non-sharing prefix), feed a removal and an addition of the same tuple; assert the tuple stays stored.
- `randomMixedBatchesMatchASortedSet` (existing) keeps passing for split points 0 and 1.

Then run the neighbouring tests: `ChunkUpdaterTest`, `ChunkRemoverTest`, `TripleStoreMergedUpdateTest`, `TripleStoreBatchedRemoveTest`, `LmdbMergedUpdateSinkTest`, `LmdbBatchedDeprecateAllTest`. `TripleStoreMergedUpdateTest.updateRewritesEachTouchedChunkOncePerIndex` asserts updater loads between 200 and 210 and remover loads between 1 and 50; if the new rule changes those, understand why before adjusting a bound, and record it.


### Milestone 2: spike on the slower writeChunk

Since the merged pass, `ChunkUpdater.writeChunk` takes about 2.29 µs per call instead of 1.86 µs, for the same number of calls. Possible causes, in the order to check: chunks that now carry removed rows are written by the balanced (even split) path instead of the append path; deleting and re-keying a chunk whose anchor was removed (`deleteChunk`); or measurement noise. Check with one timed run that adds `ChunkUpdater::deleteChunk` to the method-timing filter, and with a scratch counter (in a scratch copy, not committed) of writes per path. No production change in this milestone unless the cause is clear and the fix small; otherwise record the finding and move on. Record the outcome in `Surprises & Discoveries`.


### Milestone 3: measurement and module run

Run the harness alternating the code of Milestone 0's commit and the final commit: three plain pairs, then five more if the first three are noisy, plus one timed run of each. Use the insert phase as the control. Record per update: time, `locateStored` calls, `ChunkRemover` loads and puts, chunk writes. Then run the full module (`python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs`) and compare its failures with the known list in the previous plan's Milestone 4 (`LmdbReflexivePathTest`; the untracked `ScratchFlatVocabLayoutTest`; the flaky `LmdbOverlayDatatypeSummaryMemoryTest` and `LmdbDirectAdjacencyRecoveryTest`, which pass when run alone; and whatever the previous plan's module run recorded). Rerun any other failure alone three times before judging it. Write `Outcomes & Retrospective`.


## Concrete Steps

Run everything from the repository root `/home/ken/Projects/rdf4j-ws/rdf4j` with JDK 25 on the path:

    export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 PATH=/usr/lib/jvm/java-25-openjdk-amd64/bin:$PATH

Harness (Milestones 0 and 3):

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs \
        -Dtest=ScratchChunkFillTest#batchedTransactions -Dscratch.statements=200000 -Dscratch.updates=300000 \
        -Dscratch.txn=1000 -Dscratch.update.jfr=<scratch dir>/update.jfr \
        '-Dscratch.methodTiming=org.eclipse.rdf4j.sail.lmdb.ChunkUpdater::remove;org.eclipse.rdf4j.sail.lmdb.ChunkUpdater::locateStored;org.eclipse.rdf4j.sail.lmdb.ChunkUpdater::cacheAnchor;org.eclipse.rdf4j.sail.lmdb.ChunkUpdater::writeChunk;org.eclipse.rdf4j.sail.lmdb.ChunkRemover::put;org.eclipse.rdf4j.sail.lmdb.ChunkRemover::load;org.eclipse.rdf4j.sail.lmdb.util.ChunkOutput::write' \
        verify | grep SCRATCH
    jfr print --events jdk.MethodTiming <scratch dir>/update.jfr | grep -E "method|invocations|average"

For an old/new comparison, replace only the changed production files with `git show <commit>:<path> > <path>` and move test classes that do not compile against the old code out of the test tree for the old runs; restore everything afterwards and check `git status --short --untracked-files=no`.

Focused tests:

    python3 .codex/skills/mvnf/scripts/mvnf.py ChunkUpdaterRemovalTest
    python3 .codex/skills/mvnf/scripts/mvnf.py TripleStoreMergedUpdateTest

Format and headers before each commit:

    mvn -o -Dmaven.repo.local=.m2_repo -T 2C process-test-resources -pl core/sail/lmdb
    (cd scripts && ./checkCopyrightPresent.sh)

Commit messages start with `GH-6364`. Commit at the end of each milestone.


## Validation and Acceptance

The work is accepted when all of the following hold:
- The three new `ChunkUpdaterRemovalTest` tests fail before Milestone 1's change and pass after it, and the random model test passes for split points 0 and 1.
- In the harness, `locateStored` calls per update fall from about 1.6 to 1.0 or fewer, chunk writes stay at about 2.7 or fewer, and `ChunkRemover` loads do not rise above about 0.9 per update.
- Update time does not get worse against Milestone 0's commit, with insert time as the control; insert and remove times are unchanged.
- The module run shows no failures beyond the known list.


## Idempotence and Recovery

All steps can be repeated. The tests use temporary directories, and the harness writes its store under `target`. If Milestone 1 breaks neighbouring tests and cannot be fixed quickly, revert only its files with `git show HEAD:<path> > <path>`; never use `git checkout --`, and never delete untracked files. Record why in the `Decision Log`. Because deferring is always correct apart from the equal-tuple rule, setting the "locating off" threshold so that it never triggers restores today's behaviour exactly.


## Artifacts and Notes

Previous plan, Milestone 4, timed run, per update (300,000 updates), new code:

    ChunkOutput.write          2.69/update  avg 1.26 µs
    ChunkUpdater.writeChunk    1.81/update  avg 2.29 µs
    ChunkUpdater.remove        1.99/update  avg 3.30 µs
    ChunkUpdater.loadAnchor    1.03/update  avg 1.96 µs
    ChunkUpdater.cacheAnchor   1.78/update  avg 1.44 µs
    ChunkRemover.put           0.88/update  avg 1.47 µs
    ChunkRemover.load          0.88/update  avg 2.11 µs


## Interfaces and Dependencies

No new dependencies. New package-private members only: in `ChunkUpdater`, `long removalLocates()` for tests, plus private state, private constants for the thresholds and the private `clearBuffers()`. (The planned `TripleStore.chunkUpdaterRemovalLocates()` was not added; see the `Decision Log`.) The signature of `ChunkUpdater.remove` and of `TripleStore.storeTriplesAlignedWithRemovals` does not change.

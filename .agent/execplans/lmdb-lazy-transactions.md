# Make LmdbStore transactions do their write-side and per-row work only when it is needed

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds.

The rules for ExecPlans are checked in at `.agent/PLANS.md` (repository root relative). This document must be maintained in accordance with that file. The repository's general agent rules are in `CLAUDE.md` at the repository root.


## Purpose / Big Picture

LmdbStore is the on-disk RDF4J store built on LMDB memory-mapped files. A transaction at isolation level SNAPSHOT or SERIALIZABLE that only reads is today many times slower than in release 6.1.0: one read of one statement costs about 15 microseconds at SNAPSHOT and 25 at SERIALIZABLE, against 1.5 and 2.4 in 6.1.0, and reading 128 rows through one iteration costs about 86 microseconds against 17.

Profiling (async-profiler, CPU at 1 ms, and allocation) showed that the time goes into work done eagerly for cases that almost never happen: the write-publication pipeline runs at commit although nothing was written, every `hasNext()` and `next()` builds a fresh scope so that a concurrent resize of the LMDB map could find the read, every returned value is registered in a synchronized set of weak references, and every read opens and closes its own dataset.

After this change that work is done lazily: only when there is something to publish, only when a map resize is actually in progress, and once per iteration or transaction instead of once per row or read. A user sees faster read transactions and queries on LmdbStore with unchanged results and unchanged isolation behaviour. To see it working, run the benchmarks `TransactionOverheadBenchmark` (methods `readOnly`, `readManyPatterns`, `readManyRows`) in `core/sail/lmdb` before and after, and run the tests named in `Validation and Acceptance`.


## Progress

- [x] (2026-12-08 08:40Z) Profiled LmdbStore at SNAPSHOT and SERIALIZABLE, ranked seven candidates, prototyped the first two in a scratch worktree, and proved the safety conditions that are about isolation in Lean (`.agent/analysis/lmdb-laziness/`). No production code changed.
- [x] (2026-12-08 10:00Z) Item 1: a transaction with nothing to publish skips freezing, preflight, publication and the retirement of the store's shared snapshots at commit. New test `LmdbReadOnlyCommitTest` (5 of 9 failing before, green after; before the change 300 empty commits opened about 1,200 publications). LMDB gate of 39 transaction, replay and map-growth classes: 1,124 tests green.
- [x] (2026-12-08 10:20Z) Item 2: `SailSource.hasOnlyObservations()` and `validateObservations()`; `LmdbStoreConnection.prepareInternal` calls `prepareTransactionWithoutPublication()`. A read-only SERIALIZABLE transaction still fails with `SailConflictException` when something it read has changed. New test `SerializableReadOnlyValidationTest` (7 tests) and three cases in `LmdbReadOnlyCommitTest`.
- [x] (2026-12-08 10:35Z) Item 3: `ReaderObservations` is now a shared package-private class used by both branch classes; `CoordinatedSailSourceBranch` adds a closed reader's patterns to its newest generation and readers skip generations without write changes. New capability `SailSource.consumesObservations()`; LmdbStore answers `false`, so its root branch no longer records, flushes and publishes the same observations to store sinks that ignore them.
- [x] (2026-12-08 10:45Z) Item 4: a result opened inside a SNAPSHOT transaction is marked observed when it hands out its first row, so its later calls use the existing observed-read activation instead of a full read-exposure scope; the activation object is reused per result. Gate green (1,127).
- [x] (2026-12-08 10:50Z) Item 6, first half: `ReplayableIteration.growthViews` is allocated when a growth request names views.
- [x] (2026-12-08 10:55Z) Item 5: `TrackedValues.addOnce` (weak array, no identity lookup, no reference queue) for values that carry the externally-owned mark; `ValueStore.protectExternalValue` handles a scalar of this store without a work queue. Gate, now with the value-lifetime classes, green (1,238).
- [x] (2026-12-08 11:35Z) Item 6, second half: `SailSourceConnection` shares one read dataset per include-inferred selection among the statement reads of a transaction at SNAPSHOT or higher that has not opened a sink (`sharesTransactionReadDatasets()`, enabled by `LmdbStoreConnection` only). Each read still takes its own dataset admission and the shared dataset is checked against that admission's read view. New guard test `LmdbSharedReadDatasetTest` (10 tests, green before and after); gate 1,248 tests green.
- [x] (2026-12-08 12:10Z) Final measurements against a build of the baseline commit, formatter, header check, and targeted tests: LMDB gate 1,248, `core/sail/base` selection 936, MemoryStore 596 and NativeStore 601 (isolation, optimistic isolation, concurrency, connection and GH-6568 classes), all green.

- [x] (2026-12-08 14:30Z) Review of the branch and its fixes: `SailSourceConnection.commitInternal` retires shared read datasets itself; the plain branch drops the observations of a reader that closes after the branch (new test in `SerializableReadObservationTest`, failing before); a transaction that attempted a write keeps the ordinary prepare path; `LmdbReadOnlyCommitTest` measures publications in rounds instead of against a threshold; new `LmdbMapGrowthReplayLifecycleTest.partlyReadTransactionResultIsNeverRestartedByMapGrowth`.
- [x] (2026-12-08 16:30Z) Second review, of the two branch classes and the test changes. It found a gap that `main` has too: at SERIALIZABLE, what a transaction read through a result that is still open at commit was never validated. Fixed for both branch classes with `SailSource.publishReaderObservations()`, which preparation calls first. Three new cases in the shared `SailIsolationLevelTest` (failing before on MemoryStore and NativeStore, and for queries on LmdbStore). New `SharedTransactionReadDatasetTest` proves that an opted-in connection really shares its read dataset.

## Surprises & Discoveries

- Observation: LmdbStore never reaches the "nothing to publish" fast path that `CoordinatedUnionSailSource.prepare()` and `flush()` already have. `LmdbStoreConnection.prepareTransaction` calls `source.freezeForFlush()` before `prepare()`, and a frozen source reports that it has something to publish.
  Evidence: in the single-read SNAPSHOT profile `AbstractSailConnection.commit` is 64.5 percent of CPU and 78 percent of allocation; `StreamingWritePreflight.identitySet` alone is 34 percent of allocation. A scratch prototype that checks `hasNothingToPublish()` first measured 15.1 to 6.1 microseconds and 61.5 to 15.7 kB.

- Observation: a read-only commit takes the store's writer lease. `LmdbSailStore.beginPublicationScope` calls `acquireWriterLease(owner)` and increments `publicationVersion` for every commit, including one that wrote nothing.
  Evidence: `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbSailStore.java`, method `beginPublicationScope`.

- Observation: at SNAPSHOT and above a reader's commit can still wait for a prepared writer, at the release of the snapshot it shares through the store's root source (`SnapshotObserver.release` takes the root's lock). That wait is older than this work and is not removed by it; at READ_COMMITTED and SNAPSHOT_READ the wait is gone.
  Evidence: the stack recorded by `LmdbReadOnlyCommitTest.readOnlyCommitDoesNotWaitForThePreparedWriter` before it was restricted to those two levels.

- Observation: at SERIALIZABLE every read was observed twice, once by the transaction's branch and once by the store's root branch, and the root flushed its copy to the LMDB sink through an automatic publication although `LmdbSailSink.observe` does nothing. After items 1 and 2 this was the only publication left for a read-only SERIALIZABLE transaction (two per transaction).
  Evidence: a temporary stack trace at the publication counter showed `CoordinatedSailSourceBranch.autoFlush` called from `SnapshotObserver.release`.

- Observation: LmdbStore already had the cheap per-call protocol item 4 was looking for. `ObservedRead` serves results that have handed out a row ("can never be replayed"), but a result opened inside a SNAPSHOT transaction was never marked observed: the transaction was (`transactionObserved`), which makes `requestReplayForMapGrowth` refuse every later growth request, yet each `hasNext()` and `next()` kept building a full `ReadExposureScope`.
  Evidence: `LmdbStoreConnection.executeTrackedRead`, the branch `operationAttempt == null && isActive() && isTransactionSnapshot()`; many-rows allocation went from 160 kB to 67 kB per transaction with the one-line change and the reused activation.

- Observation: after item 4 the registration of returned values was 45 percent of the many-rows CPU: `ValueStore.sharedLazyValues`, a store-wide synchronized `HashSet` of weak references with a reference queue, receives every lazy value a read hands out.
  Evidence: async-profiler, `TrackedValues.add` 45.4 percent inclusive, of which `removeCollectedValues` 19.5 and `ValueReference.<init>` (identity hash) 15.5.

- Observation: a reader's observations reach its branch only when its dataset closes, on `main` as well as here, so a SERIALIZABLE transaction whose result was still open at commit committed although what it read had changed.
  Evidence: the same scenario run against a build of `main` and against this branch: MemoryStore committed for statement reads and for queries; LmdbStore committed for queries. With the result closed first, every case raised `SailConflictException`.

- Observation: two existing tests require a read-only SERIALIZABLE transaction to fail at commit when something it read has changed: `LmdbStreamingPreflightTest.readOnlySerializableNegativeReadConflictsWithLaterPublication` and `FrozenFlushBatchTest.frozenReadOnlySerializableCarrierDetectsConflictWithNoLocalChanges`. The Lean model shows that the transaction would be serializable without the check, but the check is existing behaviour.


## Decision Log

- Decision: `StreamingWritePreflightOwnershipTest.delayedSerializableObservationTransfersInsideCoveredPublication` no longer asserts that a reader has a `Changeset` sink of its own while it is open.
  Rationale: that was the mechanism item 3 removes. The assertions about behaviour are unchanged and pass: the buffered row is applied exactly once and the delayed observation is forwarded to the terminal sink.
  Date/Author: 2026-12-08, Claude.

- Decision: the publication counter is asserted in bulk (300 commits must open fewer than 100 publications), not per commit.
  Rationale: the store's own background maintenance opens a publication now and then, which made an exact per-commit assertion fail about one run in four.
  Date/Author: 2026-12-08, Claude.

- Decision: item 2 keeps the conflict for read-only SERIALIZABLE transactions and only makes the validation cheaper.
  Rationale: dropping the conflict is provably still serializable (`TxnLaziness.readOnly_serializable`), but it changes behaviour that two tests pin and that callers may rely on ("what I read was still current when I committed"). The repository owner asked for item 2 without choosing; the variant that preserves behaviour was taken. Dropping the conflict remains a one-line follow-up if wanted.
  Date/Author: 2026-12-08, Claude.

- Decision: the order of work was planned as 1, 2, 3, 6, 5, 4 and carried out as 1, 2, 3, 4, first half of 6, 5, second half of 6.
  Rationale: item 4 turned out to be a one-line use of a protocol the store already had, so it moved forward; sharing the read dataset touches dataset lifetime and was left for last, on top of everything else being green.
  Date/Author: 2026-12-08, Claude.

- Decision: the shared read dataset is limited to statement reads (`readIteration`: `getStatements`, `getContextIDs`, `getNamespaces`), to transactions that have not opened a sink, and to stores that opt in.
  Rationale: a query evaluation declares that its cursors close before its dataset (`TreeOwnedDataset.cursorsCloseBeforeDataset`), which must not be said about a dataset other reads share. After the first sink a later read has to see the transaction's own writes, and an idle dataset would keep the branch from merging its generations. MemoryStore and NativeStore keep their behaviour: nothing was measured or tested for them.
  Date/Author: 2026-12-08, Claude.

- Decision: retiring a shared dataset never waits for a reader. A read enters the dataset before it opens its cursor and leaves afterwards; retiring closes the dataset at once if no read is inside, otherwise the last read that leaves closes it.
  Rationale: a lock held across the opening of a cursor could be waited for by the transaction's own writer thread while the reader waits for LMDB map growth. Open cursors retain the dataset (`DatasetLifetime`), so closing the owner under them is safe.
  Date/Author: 2026-12-08, Claude.


- Decision: the shortcut for a transaction with nothing to publish is not taken once the transaction has attempted a write.
  Rationale: `hasOnlyObservations()` is also true when writes cancelled each other out. Such a transaction is rare, and keeping it on the ordinary path keeps its change notification and post-commit handling as they were.
  Date/Author: 2026-12-08, Claude.

- Decision: marking a transaction's result observed at its first row (item 4) stays as it is.
  Rationale: the review asked whether this takes a replay away from such a result. It does not: with the change reverted, a partly read result that map growth invalidates fails with the same `MapResizeConflictException`, and it must, because a replay starts from the first row on another read view. The new lifecycle test pins this at SNAPSHOT and SERIALIZABLE.
  Date/Author: 2026-12-08, Claude.

- Decision: the observations of open readers are published through a hook of its own, `SailSource.publishReaderObservations()`, and not from inside `prepare()` alone.
  Rationale: a union returns from `prepare()` when neither side has anything to publish, and LmdbStore asks `hasNothingToPublish()` and freezes the branch before it prepares. Both have to hear the open readers first. A frozen coordinating branch ignores the call: what a reader observes after the freeze comes too late to be validated. A branch counts its open buffering readers and takes its guard for the call only when there is one, and then never by waiting while the thread retains another guard: a first version waited unconditionally and deadlocked two prepared owners of a union (`StreamingWritePreflightOwnershipTest`).
  Date/Author: 2026-12-08, Claude.

## Outcomes & Retrospective

All six items are implemented. A read-only LmdbStore transaction is about three times faster than on the baseline commit, a transaction that reads many rows through one result also about three times, and a SERIALIZABLE transaction of many small reads two and a half times; allocation fell by 60 to 80 percent. The acceptance figures are met (`readOnly` 5.0 and 7.4 microseconds against targets of 7 and 13).

What is left of the gap to release 6.1.0: `readOnly` 5.0 against 1.5 microseconds, many small reads 209 against 150, one read of 128 rows 36 against 17. The remaining cost is the per-read admission and replay bookkeeping (`executeTrackedRead`, `beginDatasetAcquisition`), the `SailBaseIteration` and `CleanerIteration` wrappers in `core/sail/api`, and the snapshot release that takes the root branch's lock at commit. None of these was in scope.

Behaviour is unchanged except in one place that no caller can observe directly: a read-only commit no longer takes the store's writer lease, so at READ_COMMITTED and SNAPSHOT_READ it no longer waits for a prepared writer. A read-only SERIALIZABLE transaction still fails at commit when what it read has changed.

Lessons: the largest gains came from reusing fast paths the code already had but LmdbStore never reached (the "nothing to publish" check, the observed-read activation), not from new mechanisms. The Lean proofs covered what is about isolation (observations, read-only serializability, skipping empty generations); the hazards that are about LMDB map growth and dataset lifetime were covered by the existing replay and lifetime tests, which is why the gate was run after every item.


## Context and Orientation

The shared transaction layer is the Maven module `core/sail/base` (package `org.eclipse.rdf4j.sail.base`). A transaction owns two branches (explicit and inferred statements) forked from the store's root branches, joined by a union. LmdbStore uses the coordinating classes `CoordinatedSailSourceBranch` and `CoordinatedUnionSailSource`; MemoryStore and NativeStore use the plain `SailSourceBranch` and `UnionSailSource`. A branch holds generations: instances of `Changeset` that buffer added and removed statements and, at SERIALIZABLE, the statement patterns the transaction has read ("observations"). At commit the branch is prepared (observations are validated against what other transactions committed since the snapshot) and flushed (published to the root and from there to the store).

The LMDB side is `core/sail/lmdb` (package `org.eclipse.rdf4j.sail.lmdb`). `LmdbStoreConnection` extends `SailSourceConnection` and adds: a frozen flush batch so that a commit can be replayed if the LMDB map must grow (`prepareTransaction`, `flushTransaction`, `flushAndCommitWithRetry`, `commitTransaction`); a wrapper around every result iteration, `ReplayableIteration`, whose `hasNext()` and `next()` run inside `executeTrackedRead`, which creates a `ReadExposureScope`; and protection of every returned value (`protectValueTree`, `ValueStore.protectExternalValue`, `ValueStoreRevision.Snapshot.TrackedValues`) so that lazily decoded values can still be decoded after the read snapshot is released.

"Map growth" means enlarging the LMDB memory map. It cannot happen while a reader holds a native read transaction on the old map, so the store asks readers to release and replay.


## Plan of Work

Item 1. In `LmdbStoreConnection.prepareTransaction`, return before freezing when no batch is frozen and `source.hasNothingToPublish()`. In `commitTransaction`, decide once whether the attached transaction has nothing to publish (new `@InternalUseOnly protected final boolean transactionHasNothingToPublish()` on `SailSourceConnection`) and, if so, close the branches through `super.commitInternal()` without opening a publication; `flushTransaction` returns immediately for that commit. The rest of `commitTransaction` (releasing the read view, the transaction lock and admission, notifying listeners) is unchanged.

Item 2. A branch whose generations hold observations but no statement, namespace or clear changes validates them against its retained conflict history directly and drops them; it then has nothing to publish, and item 1's path applies.

Item 3. Port `ReaderObservations` and the filtered `datasetChanges()` from `SailSourceBranch` (commit `8fef59e970`) to `CoordinatedSailSourceBranch`.

Item 6. `SailSourceConnection` keeps one read dataset per (transaction, include-inferred) and reuses it for statement reads until the transaction opens its first sink, prepares, is replayed, or ends. A store connection opts in through `sharesTransactionReadDatasets()`. `ReplayableIteration.growthViews` is allocated when growth is first requested.

Item 5. `ValueStore.protectExternalValue` takes a branch-free path for scalar values that are already externally owned or have no children, without allocating a work queue; `TrackedValues` stores references without hashing.

Item 4. `ReplayableIteration` owns one reusable `ReadExposureScope`; per call only the counters that map growth waits on are updated, and the thread-local bindings are installed once per call from the reusable scope without allocation.

Each item is implemented test-first where it changes something a test can observe, and measured with the benchmark after it.


## Concrete Steps

Run from the repository root. Maven is used offline with the workspace-local repository.

    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick install
    python3 .codex/skills/mvnf/scripts/mvnf.py <TestClass>
    mvn -o -B -ntp -T 2C -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -am -P benchmarks,quick package
    java -jar core/sail/lmdb/target/jmh-benchmarks.jar 'org.eclipse.rdf4j.sail.lmdb.benchmark.TransactionOverheadBenchmark' -prof gc

Never use `-am` or `-q` when running tests.


## Validation and Acceptance

Each item names its own test in `Progress` when it lands. The existing classes that must stay green are, at least: in `core/sail/base` `SailSourcePublicationOverheadTest`, `FrozenFlushBatchTest`, `SnapshotSailStoreTest`, `CoordinatedSnapshotSailStoreTest`, `SerializableReadObservationTest`, `AutomaticFlushContentionTest`; in `core/sail/lmdb` `LmdbStreamingPreflightTest`, `LmdbStoreWriteCoordinationTest`, `GH6568LmdbStoreAdversarialTest`, `LmdbStoreIsolationLevelTest`, `LmdbStoreConnectionTest` and the map-growth replay tests (class names containing `MapGrowth` or `Replay`). Whole-module runs are left to the pull request's CI unless the repository owner asks for them.

Acceptance by measurement, LmdbStore, `TransactionOverheadBenchmark`: `readOnly` at SNAPSHOT at or below 7 microseconds and at SERIALIZABLE at or below 13; `readManyRows` (one read of 128 rows) clearly below its starting value, with the figure recorded here.


## Idempotence and Recovery

Every step is an ordinary source edit and can be repeated. Nothing is committed or pushed unless the repository owner asks. If an item cannot be made safe, it is reverted on its own and recorded in `Decision Log`; the items do not depend on each other except that item 2 relies on item 1's commit path.


## Artifacts and Notes

LmdbStore, `TransactionOverheadBenchmark`, microseconds per transaction (allocation per transaction). Baseline is commit `8fef59e970` built with the same benchmark class and measured in the same session as the final code.

                                    baseline            final
    readOnly          SNAPSHOT      14.9 (61.6 kB)      5.0  (14.2 kB)
    readOnly          SERIALIZABLE  24.9 (91.6 kB)      7.4  (18.7 kB)
    readManyPatterns  SNAPSHOT      300  (605 kB)       209  (386 kB)
    readManyPatterns  SERIALIZABLE  564  (1163 kB)      223  (414 kB)
    readManyRows      SNAPSHOT      115  (207 kB)       35.6 (49.8 kB)
    readManyRows      SERIALIZABLE  123  (238 kB)       37.7 (52.8 kB)

After each item (SNAPSHOT / SERIALIZABLE):

    items 1 to 3   readOnly 5.96 / 8.09   readManyPatterns 293 / 334   readManyRows 124 / 118
    item 4, 6a     readOnly 5.42 / 7.84   readManyPatterns 288 / 314   readManyRows  99 /  95
    item 5         readOnly 5.06 / 7.27   readManyPatterns 227 / 270   readManyRows  36 /  39
    item 6b        readOnly 4.97 / 7.40   readManyPatterns 209 / 223   readManyRows  36 /  38

Release 6.1.0, same workload shapes: 1.5 / 2.4, 150 / 194 to 228, 17 / 19.

The profiles and benchmark logs were kept in session scratch space and are not part of the repository; the figures above are what was taken from them. Lean proofs: `.agent/analysis/lmdb-laziness/`.


## Interfaces and Dependencies

No new dependencies. New declarations are private or package-private, with these exceptions, all annotated `@InternalUseOnly` and all needed because `LmdbStoreConnection` and `LmdbSailStore` live in another module than the base classes they extend or implement:

- `SailSource.hasOnlyObservations()`, `SailSource.validateObservations()`, `SailSource.consumesObservations()` and `SailSource.publishReaderObservations()`: default methods on the existing interface (public, as interface methods are). The defaults keep every other implementation's behaviour: `false`, unsupported, `true`, and nothing to do. `LmdbSailStore`'s source answers `false` to `consumesObservations()` because its sink ignores observations.
- `SailSourceConnection.prepareTransactionWithoutPublication()` and `SailSourceConnection.transactionHasNothingToPublish()`: `protected final`, called by `LmdbStoreConnection`. They expose no state beyond the existing `SailSource.hasNothingToPublish()`.
- `SailSourceConnection.sharesTransactionReadDatasets()`: `protected`, default `false`, overridden to `true` by `LmdbStoreConnection`.

None of them is meant for callers outside RDF4J, and none carries a compatibility promise.

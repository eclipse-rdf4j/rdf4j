# Give MemoryStore and NativeStore a lean transaction branch and move LMDB's write coordination into the LMDB module

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds.

The rules for ExecPlans are checked in at `.agent/PLANS.md` (repository root relative). This document must be maintained in accordance with that file. The repository's general agent rules are in `CLAUDE.md` and `AGENTS.md` at the repository root; the ones that matter here are repeated in `Concrete Steps`.


## Purpose / Big Picture

RDF4J ships three transactional stores that share one transaction layer: MemoryStore (in memory), NativeStore (on disk, B-tree files) and LmdbStore (on disk, LMDB memory-mapped files). The shared layer lives in the Maven module `core/sail/base`. Since release 6.1.0 that layer has grown several times over, almost entirely to serve one need that only LmdbStore has: an LMDB file has a fixed mapped size, so before a transaction writes, LmdbStore must estimate how much space the write needs, warn readers, and coordinate a resize. Today every MemoryStore and NativeStore transaction runs through that coordination code even though those stores answer every coordination question with "nothing to do".

After this change, a MemoryStore or NativeStore transaction runs through a small transaction branch that contains no LMDB coordination at all, and the coordination code is owned by the LMDB module, where a bug in it cannot affect the other stores. A user sees this as faster and lighter transactions on MemoryStore and NativeStore (a read-only MemoryStore transaction costs about 1.15 microseconds and 6.6 kB of allocation today, against 0.40 microseconds and 2.0 kB in 6.1.0), with LmdbStore behaving exactly as before. A maintainer sees it as `core/sail/base` returning to a size a person can review.

To see it working: run the benchmark `TransactionOverheadBenchmark.readOnly` described in Milestone 0 before and after; run the new test `LeanBranchCoordinationIsolationTest`, which fails before Milestone 2 and passes after; and run the existing isolation and concurrency tests of all three stores, which must stay green throughout.


## Progress

- [x] (2026-12-07 15:03Z) Researched the current code and wrote this plan. No production code has been changed for this plan.
- [x] (2026-12-07 15:55Z) Milestone 0: added `TransactionOverheadBenchmark` to `core/sail/memory` and `core/sail/nativerdf`, enabled the JMH annotation processor in both poms, recorded baselines in `Artifacts and Notes`.
- [x] (2026-12-07 16:00Z) Milestone 1: added `LeanBranchCoordinationIsolationTest` (fails, 4 of 4, on `beginDatasetAcquisition`), `SailSource.requiresWriteCoordination()` and the `SailBranches` factory; routed `BackingSailSource.fork()`, both `SnapshotSailStore` roots and the six `SailSourceConnection` unions through it. Five targeted classes (273 tests) green before and after. Nothing is committed.
- [x] (2026-12-07 16:15Z) Milestone 2: renamed the existing classes to `CoordinatedSailSourceBranch` and `CoordinatedUnionSailSource`; generated the lean `SailSourceBranch` (1,790 lines against 3,249) by dead-hook elimination; MemoryStore used it; `LeanBranchCoordinationIsolationTest` green. The gate failed on the first measurement (allocation down 19 percent) and passed after sizing the lean branch's identity maps (down 52 percent); see `Surprises & Discoveries` and `Decision Log`.
- [x] (2026-12-07 16:24Z) Milestone 3, code: lean `UnionSailSource` (220 lines against 727); `requiresWriteCoordination()` now defaults to `false` and only `LmdbSailSource` returns `true`; `SnapshotSailStore` roots are chosen by `SailBranches` through the new package-private `RootBranch` interface and its own reader-admission calls are skipped for an uncoordinated store; `SailSourceConnection` no longer wraps the transaction branches of a plain uncoordinated store in a `SailDatasetSnapshot`. Tests: three snapshot-store cases added to the goal test (red first, now green); four test fixtures that exercise coordination declare it; seven branch test classes run against both kinds through `PlainBranchBehaviourTest` (46 tests on the plain branch). Base module 711 tests green before the 46 were added; targeted Memory, Native and LMDB classes green.
- [x] (2026-12-07 16:56Z) Milestone 3, whole modules: nativerdf 1,099, memory 1,806, inferencer 1,426 and extensible-store 851 tests green. The first memory run failed ten tests in `MemoryFrozenFlushTest` and the first lmdb run failed two of 13,956 (`LmdbMixedPlaneSnapshotTest`, `LmdbBackupServiceTest`); both causes are in `Surprises & Discoveries`, both are fixed, and the tests pass.
- [x] (2026-12-07 16:25Z) Milestone 4 gate measured in a scratch copy: NOT passed. The coordinated classes stay in `core/sail/base`; see `Decision Log`. Nothing was moved.
- [x] (2026-12-07 16:32Z) Milestone 5, code: removed `SailSource.requiresWritePreflight()` with every override and use (the coordinated classes are back to their original preflight conditions; the Memory and Native store sources no longer differ from the starting commit); `SailSourcePublicationOverheadTest` reduced to the cases that still mean something for a coordinating source; `MemoryStoreWritePreflightTest` and `NativeStoreWritePreflightTest` became `MemoryStoreWriteCoordinationTest` and `NativeStoreWriteCoordinationTest`. Base module 755 tests green.
- [x] (2026-12-07 17:05Z) Milestone 5: the flag's default was made fail-safe (see `Decision Log`), `LmdbStoreWriteCoordinationTest` added, final benchmarks recorded in `Artifacts and Notes`, retrospective written.
- [x] (2026-12-07 17:10Z) Final local whole-module run: stopped at the repository owner's request while the lmdb module was running, in favour of the pull request's CI. On the final code, base (755 tests) and memory (1,806 tests) had completed green. The lmdb module's last complete local run (13,956 tests, 2 errors) predates the fail-safe default; the two failing classes were re-run on the final code and pass, the rest of the module was not.
- [x] (2026-12-07 17:15Z) Committed as `898515c917` and opened as pull request 6579 on `eclipse-rdf4j/rdf4j`.
- [x] (2026-12-07 18:02Z) Pull request 6579's CI on commit `898515c917`: 25 checks passed, 1 skipped, 1 failed. Passed include `unit-tests (25)`, `lmdb-unit-tests (25)`, `integration-tests`, `LMDB recovery and power cuts (QEMU KVM)`, `formatting-and-quick-compile` and `copyright-check`, which is the verification of the lmdb, nativerdf, inferencer and extensible-store modules on the final code. The failure is `slow-tests`: six cases of `GraphExplorerNativeVariantsTest.fixedBlankGraphUnionPreservesIndependentBag` in the workbench module ("generic scans need witnessed bound index lookups"). The same six cases fail in the `main` branch's own run on the commit this work is based on (`3ff563507c`, run 47816198272) and in an unrelated pull request based on it (6578), so the failure is not caused by this change and is not addressed here.

- [x] (2026-12-07 19:10Z) A review of pull request 6579 reported two regressions in the lean branch's automatic flush and one gap in test coverage. All three were reproduced: `AutomaticFlushContentionTest` failed 4 of 4 on `898515c917`, and on the parent commit `3ff563507c` only for a source without streaming preflight, which MemoryStore and NativeStore are not.
- [x] (2026-12-07 19:35Z) Fixed in the lean `SailSourceBranch` only: one publication attempt per branch at a time, and no waiting for an ancestor during an automatic flush. `SailSourceBranchSnapshotLeaseTest` now creates every branch through `kind()`, and `CoordinatedSnapshotSailStoreTest` runs the 211 snapshot-store tests on the coordinating branch as well. See `Surprises & Discoveries` and `Decision Log`. Verified with targeted classes only: base 627 tests, memory 140, nativerdf 140, all green. MemoryStore `readOnly` after the fix: SNAPSHOT 2,536 B/op (unchanged), SERIALIZABLE 7,440 to 7,520 B/op over three builds of the fix against 7,272 in the one run before it; whether that 2 to 3 percent is the fix or build-to-build JIT variation was not isolated.
- [x] (2026-12-07 21:20Z) Issue 6568 (SERIALIZABLE read-then-write transactions lose committed increments on NativeStore and LmdbStore) was still present on this branch: a scratch copy of the issue's reproducer (8 threads, 50 increments each, three runs per scenario) ended at 309 to 380 of 400 on NativeStore and 331 to 383 on LmdbStore. The fix from pull request 6572 (head `d5dd447c48`) was ported onto this branch, to both branch classes. Afterwards every scenario ended at 400 on all three stores; `GH6568*AdversarialTest` went from 1 failure of 5 to green on NativeStore and LmdbStore; targeted classes green: base 759, memory 146, nativerdf 146, lmdb 197. Allocation was not re-measured after this port.
- [x] (2026-12-07 23:40Z) Per-read overhead against release 6.1.0 profiled and reduced. `TransactionOverheadBenchmark.readManyPatterns` (one transaction, 128 single-statement reads) was added to both benchmark classes, profiled with async-profiler (CPU, 1 ms interval) on the host and with JFR CPU-time sampling in Docker, and compared with the same benchmark built from the `6.1.0` tag. SERIALIZABLE went from 233 to 104 microseconds on NativeStore (6.1.0: 95) and from 186 to 75 on MemoryStore (6.1.0: 89). SNAPSHOT went from 71 to 65 on NativeStore (6.1.0: 44) and from 37 to 32 on MemoryStore (6.1.0: 24). In Docker (Linux, JFR CPU-time sampling on) the NativeStore SERIALIZABLE figure went from 265 to 117. Verified with targeted classes only, the same selection before and after each change: base 551, memory 145, nativerdf 145, all green. See `Surprises & Discoveries` and `Decision Log`.

## Surprises & Discoveries

- Observation: the coordination is not attached to the branch at a few call points; it is woven through every lifecycle method. `SailSourceBranch.sink()` builds an anonymous `Changeset` subclass whose `prepare()` nests a model-cleanup scope, a streaming-preflight scope, a prepared-write reservation and a publication scope; `SailSourceBranch.flush()` nests the same scopes plus a write continuation.
  Evidence: `core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/SailSourceBranch.java`, methods `sink` (starts near line 413, about 290 lines) and `flush` (starts near line 2183).

- Observation: of the hooks that `SailSource` has gained since 6.1.0, MemoryStore and NativeStore implement almost none, and LmdbStore implements almost all.
  Evidence: a search of the three store classes for each default method name declared in `SailSource.java`. Only LmdbStore implements `abandonUnobserved`, `beginDatasetAcquisition`, `beginDatasetPublication`, `beginPreparedWrite`, `beginPublication`, `tryBeginPublication`, `beginWriteIntent`, `beginWritePreflight`, `beginWriteWarning`, `datasetsRetainOwnSnapshot`, `estimateWritePreflight`, `hasPendingWriteChanges`, `isSnapshotCurrent`, `retainWriteOwner`, `shouldPreflightWrite`, `tracksWriteIntent`, `writeIntentOwner` and `writePreflightGroup`. NativeStore shares only `datasetForRead` with it. `freezeForFlush`, `retireIdleSnapshot` and `retireSnapshotsPreservingBorrowers` are called only from `LmdbStoreConnection`.

- Observation: the helper types added to `core/sail/base` for coordination have no user outside that module except LMDB.
  Evidence: outside `core/sail/base`, `SailWriteContinuation`, `StreamingWritePreflight`, `FrozenReplayCoverage` and `StatementInput` are referenced only from `core/sail/lmdb` (`LmdbSailStore`, `LmdbStoreConnection`, `ValueStore`). `FrozenFlush`, `SailModelCleanup`, `DatasetLifetime` and `SailDatasetSnapshot` are referenced only from inside `core/sail/base`.


- Observation: the benchmark jars of `core/sail/memory` and `core/sail/nativerdf` contained no JMH benchmark list, so no benchmark in those modules could be run with `scripts/run-single-benchmark.sh` on JDK 25. Since JDK 23 the compiler no longer runs annotation processors found on the class path; `core/sail/lmdb/pom.xml` names the JMH processor explicitly and the other two poms did not.
  Evidence: `java.lang.RuntimeException: ERROR: Unable to find the resource: /META-INF/BenchmarkList`. Fixed in Milestone 0 by copying the `maven-compiler-plugin` `annotationProcessorPaths` block from the LMDB pom into both poms.

- Observation: no store's `fork()` override constructs a branch. `NativeSailSource.fork()` and `LmdbSailSource.fork()` throw `UnsupportedOperationException` (those sources are only ever reached through `SnapshotSailStore` roots), and `ExtensibleSailSource.fork()` returns another `ExtensibleSailSource`. For NativeStore and LmdbStore the kind of branch is therefore decided once, at the two roots in `SnapshotSailStore`, and inherited by nested forks. The `BackingSailSource.fork(ModelFactory)` method first planned for Milestone 3 is not needed and has been removed from this plan.
  Evidence: the three overrides, read on 2026-12-07.

- Observation: the first coordination hook a transaction reaches is `beginDatasetAcquisition`, on the first read, not `beginPublication` on flush.
  Evidence: `LeanBranchCoordinationIsolationTest` fails with `coordination hook called: beginDatasetAcquisition` at its first `dataset(level)` call.

- Observation: `SailDatasetSnapshot` is not specific to stores wrapped in `SnapshotSailStore`. `SailSourceConnection` forks the transaction branches through `new SailDatasetSnapshot()` for every store whenever the isolation level is SNAPSHOT or stronger (near line 864), so MemoryStore pays for it too. Milestone 3's examination of this wrapper applies to all three stores.
  Evidence: `SailSourceConnection.java`, the block starting `if (level.isCompatibleWith(IsolationLevels.SNAPSHOT))`.

- Observation: `readModifyWrite` timings are noisy (the error is as large as the score on NativeStore, where a commit waits on the disk), so only its allocation figure is usable as a gate. `readOnly` is stable.
  Evidence: the Milestone 0 baseline in `Artifacts and Notes`.


- Observation: after dead-hook elimination the lean branch still allocated most of what the coordinated one did, because the cost was not in the coordination code but in six eagerly created identity collections per branch (three `IdentityHashMap`s of the default 32-entry size at construction, one more in every `close()`), each a 272-byte array, on two branches per transaction.
  Evidence: a JFR allocation profile of `TransactionOverheadBenchmark.readOnly` attributed 72 percent of sampled allocation to `IdentityHashMap.init`. Sizing those maps for a small transaction and skipping the cleanup of empty ones took the read-only MemoryStore transaction from 5,288 to 3,152 bytes.

- Observation: `SailSourceBranch.sink()`, `prepare()` and `flush()` never needed their `StreamingWritePreflight` calls for an uncoordinated store: every static helper there (`validate`, `failed`, `covers`, `isNonblocking`, `canCompress`, `apply`, `mutate`, `removed`) returns at once or just runs its action when the source is not part of the calling thread's current preflight frame, and an uncoordinated source is never entered into one.
  Evidence: `StreamingWritePreflight.java`, the guard `frame == null || !frame.graph.sources.contains(source)` at the top of each helper.
  Correction (2026-12-07, after review): the last clause is wrong, and two regressions followed from it. Before this plan, `flush()`, `prepare()` and `autoFlush()` entered a preflight frame for every source that answers `supportsStreamingWritePreflight() == true`, and MemoryStore's and NativeStore's sources do. The frame delivered no estimates for them, but it did two other things: its per-branch `running` flag admitted one publication attempt at a time, and a frame entered by an automatic flush made sink admission on every ancestor non-blocking. See the next observation.

- Observation: deleting the preflight frame from the lean branch removed mutual exclusion between publication attempts and removed non-blocking ancestor admission. (1) An attempt prepares the backing sink outside the branch lock, so a second automatic flush, started by an unrelated reader closing, reached `Preparation.begin()` on the same carrier and threw `SailConflictException: The validation carrier is already preparing or retired` out of a read-only dataset's `close()`. (2) An automatic flush on a branch stacked on another branch waited in the ancestor's `sink()` or `preparedChangeset()` for a prepared ancestor sink, while holding its own branch lock.
  Evidence: `AutomaticFlushContentionTest` on `898515c917`: `Tests run: 4, Failures: 4`; on `3ff563507c`: `Tests run: 4, Failures: 2` (only the two cases whose source declines streaming preflight). After the fix, with the cases added since: `Tests run: 9, Failures: 0`.

- Observation: five of the six tests in `SailSourceBranchSnapshotLeaseTest` took their branch from `backing.fork()`, which always builds the lean class, so the "both kinds" run exercised the lean class twice and the coordinating class not at all. More generally, every test that reaches a branch through a `SnapshotSailStore` over a plain test source moved to the lean class when the default changed, `SnapshotSailStoreTest` (211 tests) among them.
  Evidence: `SailSourceBranchSnapshotLeaseTest` lines 48, 65, 92, 172 and 203 before the fix.

- Observation: the one piece of control flow the lean branch keeps from the streaming code is the "busy" signal: an opportunistic automatic flush that cannot take its own branch lock without waiting gives up silently. The coordinated class uses `StreamingWritePreflight.Unavailable` for it; the lean class has its own private `Busy` exception with the same handling.
  Evidence: `SailSourceBranch.lockBranch(boolean)` and `autoFlush()`.

- Observation: sixteen of the 711 base-module tests depended on coordination being the default. All of them use test sources that implement a coordination hook (reader admission, self-retained snapshots, publication counting, retained flush batches); none is a test of general branch behaviour. They now declare `requiresWriteCoordination()` as `true`.
  Evidence: `SnapshotSailStoreAcquisitionFailureTest`, `SnapshotSailStoreUnobservedReadTest`, `SailSourcePublicationOverheadTest`, and one test in `SnapshotSailStoreTest`.

- Observation: `core/sail/base` has no dependency on `junit-jupiter-params`, so a class-level parameterised test was not available without adding one. Running a test class against the second branch kind is done by inheritance instead: each class has an overridable `kind()` and `PlainBranchBehaviourTest` holds one `@Nested` subclass per class.
  Evidence: `core/sail/base/src/test/java/org/eclipse/rdf4j/sail/base/PlainBranchBehaviourTest.java`.

- Observation (Milestone 4 gate): compiling the seven coordination classes as if they were in package `org.eclipse.rdf4j.sail.lmdb` produced 235 errors. Twenty-eight distinct package-private or protected members were reported directly, twenty-six of them on `Changeset` and including ones that change its internal state (`freezeModel`, `sealModel`, `setChangeset`, `removePrepend`, `takeWriteIntent`); further ones were hidden behind unresolved package-private types (`SailModelCleanup` alone accounts for 37 errors, plus `RootBranch`, `RetainedSailDataset`, `StatementPreservingSailDataset`, `SailDatasetImpl`, `UnionSailDataset`, `DelegatingSailSource`). In the other direction, classes that must stay in the shared module depend on the ones that would move: `Changeset` refers to `StreamingWritePreflight` 27 times, `StatementInput` 12 times and `SailWriteContinuation` 5 times; `DelegatingSailSource` and `SailDatasetSnapshot` refer to `FrozenFlush`.
  Evidence: scratch compile with `javac -Xmaxerrs 100000`, 2026-12-07; the working tree was not changed.


- Observation: MemoryStore's sinks implement the retained-flush part of the coordination protocol (`SailSink.beginFrozenFlush`, the `frozenOwner` bookkeeping in `MemorySailStore`) although no production code ever freezes a MemoryStore branch; only `LmdbStoreConnection` calls `freezeForFlush()`. `MemoryFrozenFlushTest` exercised that code through `backing.fork()`, which now returns the plain branch, so ten of its twelve tests failed with `UnsupportedOperationException: This source does not support retained flush batches`. The whole-module run at the end of Milestone 3 found this; the targeted classes had not.
  Evidence: `core/sail/memory/src/test/java/org/eclipse/rdf4j/sail/memory/MemoryFrozenFlushTest.java`. The test now builds coordinating branches explicitly through `MemoryAutoFlushBranchFactory.coordinating(backing)` and passes unchanged otherwise. Whether MemoryStore should keep sink-side support for a protocol it never uses is a question for the store's owners and is listed as follow-up.

- Observation: a default of "no coordination" on the `SailSource` interface is unsafe for decorators. `LmdbMixedPlaneSnapshotTest` wraps LmdbStore's sources in its own `SailSource` implementation that forwards the coordination hooks but, having been written before the flag existed, not the flag. With the default `false` it was given plain roots, LMDB's reader admission was never called, and the test failed with `SailConflictException: Unable to acquire a consistent dataset after 1000 attempts`. `LmdbBackupServiceTest.backupRemainsConsistentWhileMutationsAndAutoGrowRace` timed out in the same run and passes in 35 seconds after the fix.
  Evidence: the lmdb module run of 2026-12-07 (13,956 tests, 2 errors), and the rerun of both classes after the default was changed.

- Observation: no coordination hook on `SailSource` became uncalled. Every one still has a caller in the coordinated classes, so Milestone 5 removed only the `requiresWritePreflight()` flag.
  Evidence: a count of call sites per hook over `core/sail/*/src/main` on 2026-12-07; the lowest counts were `estimateWritePreflight` and `retainWriteOwner` with one caller each.

- Observation: after Milestone 5 the production sources of MemoryStore and NativeStore are identical to the commit the work started from. Everything that changed for them is in `core/sail/base`.
  Evidence: `git diff -- core/sail/memory/src/main core/sail/nativerdf/src/main` prints nothing.


- Observation: at SERIALIZABLE the cost of a read was dominated by how the branch records what the read observed, not by the read. Every reader got a sink of its own, a full `Changeset` with its model state and lock. Closing the reader flushed that sink, which cloned it into the branch's list of generations; the clone could not be merged into its predecessor at that moment because the reader being closed still retained the predecessor, so a second pass merged it when the reader released. On top of that, once the branch held that observation-only generation, every later reader built an overlay dataset over it, with a reader view (another `Changeset`) per read, although the generation contains no statement.
  Evidence: async-profiler, NativeStore, SERIALIZABLE, before: `ObservingSailDataset.close` 20 percent of samples (of which `SailSourceBranch.merge` 18, `Changeset.transfer` 10), `SnapshotObserver.release` 23 percent (`foldMergeableSuffix` 19), `observeDataset` 12 percent. The JFR CPU-time recording from Docker shows the same shape: `merge` 17.5, `transfer` 11.7, `SnapshotObserver.release` 20.4, `foldMergeableSuffix` 17.0. In the 6.1.0 profile the close path is 30 percent in total and the store's own iteration is the largest item.

- Observation: what remains against 6.1.0 after the fixes is at SNAPSHOT as well, and is spread thinly: about 0.16 microseconds and 300 bytes per read on NativeStore. Roughly a third of it is outside `core/sail/base`, in `AbstractSailConnection` (module `core/sail/api`), which since 6.1.0 takes its operation monitor and calls `notifyAll` on every operation and tracks open iterations in a `ConcurrentHashMap` keyed by identity hash. The rest is the chain of small wrappers a read now passes through in the base module (`SourceClosingSailDataset`, `RetainedSailDataset` with its `DatasetLifetime`, the snapshot observer, the thread-local snapshot scope, `SailModelCleanup` scopes).
  Evidence: async-profiler, NativeStore, SNAPSHOT, after the fixes, against 6.1.0: dataset acquisition 16.5 percent of 70 microseconds against 8.9 percent of 44; `registerIteration` 7.8 against 5.0 percent; iteration close 14.6 against 11.0 percent; the store's own work is the same 28 to 31 microseconds on both.

- Observation: a single-read SERIALIZABLE transaction on NativeStore still costs 6.0 microseconds and 12.1 kB against 2.6 and 5.6 kB on 6.1.0. That is per transaction, not per read, and comes from the root branches: the conflict history retained for the fix of issue 6568, and the publication of the transaction's observations through the root to the backing sink at commit.
  Evidence: `TransactionOverheadBenchmark.readOnly`, same runs.

## Decision Log

- Decision: build the lean branch as a second class beside the existing one ("parallel implementation"), and leave the existing class untouched apart from a rename, rather than extracting LMDB behaviour from the existing class into an extension object.
  Rationale: the first discovery above shows there is no small set of call points to turn into hooks. Extracting would mean rewriting the path LmdbStore depends on, and LmdbStore's correctness under map growth is the hardest thing in this code to test. A parallel implementation keeps LmdbStore's code identical and puts the risk on MemoryStore and NativeStore, where the expected behaviour is simple and well covered by the shared isolation and concurrency suites. `.agent/PLANS.md` explicitly endorses parallel implementations for risky migrations. This replaces an earlier verbal recommendation (extension object first, subclass later) made before the code was read in detail.
  Date/Author: 2026-12-07 / Claude

- Decision: derive the lean class from a copy of the current class by deleting code, not from the 6.1.0 class by adding code.
  Rationale: the current class also contains fixes made since 6.1.0 that apply to every store, and nothing separates them from the LMDB code. Starting from the current code keeps every general fix until a specific deletion is justified, and each deletion can be tested on its own. The 6.1.0 file is used only as a picture of the intended final shape.
  Date/Author: 2026-12-07 / Claude

- Decision: the rule for deleting code from the lean class is "dead-hook elimination": a block may be deleted only if it exists to call, or to hold the result of, a `SailSource` hook whose inherited default does nothing, and the store classes that will use the lean branch do not override that hook.
  Rationale: this is a mechanical test a reviewer can check line by line, and it cannot change behaviour for a store that never overrode the hook. Anything not driven by such a hook (snapshot leases, changeset compression, SERIALIZABLE validation) stays in the lean class unless separately justified and logged here.
  Date/Author: 2026-12-07 / Claude

- Decision: after Milestone 3 the lean branch is the default for any `BackingSailSource`, and a store opts in to coordination.
  Rationale: every coordination hook was added after 6.1.0 and is annotated `@InternalUseOnly`, so no code outside this repository may rely on it. Making the simple path the default means a new or third-party store gets the simple, fast behaviour without knowing the coordination exists.
  Date/Author: 2026-12-07 / Claude

- Decision: `Changeset` and `SailSourceConnection` are not split in this plan. Only their construction points for branches and unions change.
  Rationale: both are `public abstract` classes that stores and external code extend. Their LMDB-specific parts are already behind protected methods with do-nothing defaults. Slimming them is worthwhile only if the Milestone 3 measurements show they still matter, and is recorded as possible follow-up in `Outcomes & Retrospective`.
  Date/Author: 2026-12-07 / Claude


- Decision: when the Milestone 2 gate first failed, continue rather than delete the lean class, and fix the remaining allocation inside the lean class.
  Rationale: the plan's rule was to stop if the remaining cost lay in the shared classes outside the branch. The profile showed the opposite: it lay in the branch's own fields. Fixing it there is exactly the kind of change the lean class exists to make possible, because it cannot affect LmdbStore. The coordinated class was left byte-for-byte as it was apart from the rename.
  Date/Author: 2026-12-07 / Claude

- Decision: gate `SnapshotSailStore`'s own reader-admission calls on a `coordinated` flag computed once from its two backing sources, and add snapshot-store cases to the goal test.
  Rationale: the store wrapper called `beginDatasetAcquisition` and `datasetsRetainOwnSnapshot` on the backing sources itself, so lean roots alone did not make a NativeStore-shaped store free of coordination calls. For an uncoordinated store both calls return their do-nothing defaults, so skipping them changes nothing it can observe.
  Date/Author: 2026-12-07 / Claude

- Decision: skip the `SailDatasetSnapshot` wrapper for transaction branches when both roots are plain `BackingSailSource`s that do not require coordination.
  Rationale: the shared snapshot is consulted only by `SnapshotSailStore` roots and unions. A plain backing source hands out its own datasets and never looks at it, so for MemoryStore the wrapper only cost time on every begin and commit. Isolation levels below SNAPSHOT already forked the roots without it. A root that is not a plain backing source (every `SnapshotSailStore` root, any decorator) still gets the wrapper.
  Date/Author: 2026-12-07 / Claude

- Decision: `SailSource.requiresWriteCoordination()` defaults to `true` on the interface, and `BackingSailSource` overrides it to `false`. This replaces the earlier decision that the plain branch is the default for everything.
  Rationale: the two kinds of source differ in what an unknown implementation is likely to be. A class that extends `BackingSailSource` is a store, and a store that needs coordination has to implement the hooks deliberately, so it can be expected to override one more method. A class that implements `SailSource` directly is usually a decorator, written without knowledge of the flag; giving it the complete protocol costs only speed, while giving it the plain branch over a coordinating store silently removes reader admission and capacity checks. `DelegatingSailSource` forwards the flag; `ExtensibleSailSource`, which implements the interface directly and no hooks, answers `false` explicitly; `LmdbSailSource` answers `true`.
  Date/Author: 2026-12-07 / Claude

- Decision: Milestone 4 does not proceed. The coordinated classes stay in `core/sail/base`, clearly named, and are constructed only for a source that returns `true` from `requiresWriteCoordination()`, which in this repository is LmdbStore alone.
  Rationale: the gate allowed about forty widened members and none that expose `Changeset`'s mutable internals. The measurement found well over that number, found exactly such members among them, and found a dependency in the wrong direction: `Changeset`, which every store uses, calls into the coordination classes, so they cannot leave the module until `Changeset` itself is split. Splitting `Changeset` was excluded from this plan. The goal "coordination is owned by the LMDB module" is therefore reached only as "coordination is used only by LmdbStore".
  Date/Author: 2026-12-07 / Claude

- Decision: Milestone 4 is accepted as finished at its gate, and the failing `slow-tests` check on pull request 6579 is left alone.
  Rationale: the repository owner was asked both questions directly after CI finished and chose these answers. Splitting `Changeset` and moving the coordination classes is separate follow-up work; the `slow-tests` failure exists on `main` and is unrelated to this change.
  Date/Author: 2026-12-07 / repository owner, recorded by Claude


- Decision: the lean branch gets its own guard for publication attempts, a `volatile Thread publisher` field claimed by compare-and-set for the whole attempt (preparation, validation, application or cancellation) in `flush()`, `prepare()` and `autoFlush()`. An automatic flush that finds the guard taken skips. An explicit `flush()` or `prepare()` throws `SailConflictException("Concurrent publication of the same buffered source")`.
  Rationale: making `Preparation.begin()` report "busy" is not enough, because a second attempt that arrives after backing preparation has finished takes the `ownsPreparation(prepared)` shortcut, publishes, and leaves the first attempt to fail its validation. The guard must cover the attempt, not the carrier. An explicit caller does not wait, because `SnapshotSailStore.flushCommittedChanges` calls `flush()` while holding the root lock that the attempt in progress needs in order to finish, and because the backing preparation can wait on store locks the caller may hold; the conflict is also what the preflight frame reported before this plan ("Concurrent write preflight on the same buffered source"). A thread nested in its own attempt passes through, as it did before. The field costs four bytes per branch and nothing on a read-only transaction, which returns before any attempt starts.
  Date/Author: 2026-12-07 / Claude

- Decision: non-blocking ancestor admission is restored with a static thread-local counter that `autoFlush()` increments for the duration of its attempt (a counter that stays with the thread, because setting and removing a thread-local value allocates a map entry on every automatic flush). `sink()` admission and `preparedChangeset()` take the branch lock with `tryLock()` first; only when that fails do they read the counter, and throw the private `Busy` signal if it is positive, otherwise wait as before.
  Rationale: `SailSource.sink()` and `SailSink.prepare()` cannot carry a "do not wait" argument through unions and delegating sources, which is why the coordinated code also uses a thread-local frame. Reading the counter only on contention keeps the uncontended path, and every read-only transaction, free of thread-local access. `Busy` raised in an ancestor travels up to the `autoFlush()` that raised the counter and is handled by the existing skip-before-application path there. Merging into the ancestor during application stays a plain `lock()`: by then the prepared carrier holds the ancestor's lock on this thread, so it cannot wait.
  Date/Author: 2026-12-07 / Claude

- Decision: the coordinated classes are not changed by these fixes.
  Rationale: `AutomaticFlushContentionTest` passes against them when the source supports streaming preflight, which LmdbStore's does, so the frame still provides both protections there. For a coordinated source that declines streaming preflight both problems exist on `main` as well, no store is in that position, and it is outside this pull request.
  Date/Author: 2026-12-07 / Claude

- Decision: pull request 6572's change to `SailSourceBranch` is applied to both `CoordinatedSailSourceBranch` (verbatim) and the plain `SailSourceBranch` (without the parts that concern suspended writes and frozen flush batches, which the plain class does not have). The three entry points other classes need, `serializableSink`, `establishSerializableBoundary` and `copyValidation`, are declared on `RootBranch`, and `SailDatasetSnapshot` keys its retained histories by `RootBranch`.
  Rationale: the lost update is not in the coordination protocol. It comes from a transaction's datasets being pinned before its validation sink is registered with the root, which happens on any store behind `SnapshotSailStore`, so NativeStore on the plain branch needs the same fix as LmdbStore on the coordinating one. Going through the interface keeps either class from naming the other.
  Date/Author: 2026-12-07 / Claude

- Decision: in 6572 each root retains the conflict history in an override of `beginDatasetAcquisition`. Here `SailBranches.rootBranch` installs that override on a coordinated root only, and `SnapshotSailStore.acquireDatasetPair` retains the history itself before it takes the datasets.
  Rationale: a plain root has no reader admission, so nothing calls that hook on it; the first point at which a plain store can pin a dataset is the acquisition of the pair. A coordinated store may pin its view when admission begins, so there the override has to stay. The one test of 6572 whose fixture pins in `beginDatasetAcquisition` (`serializableSnapshotHistoryPrecedesRawSourceAdmission`) now declares that its sources require coordination, as every other fixture that implements a coordination hook does.
  Date/Author: 2026-12-07 / Claude

- Decision: on a transaction's branch a SERIALIZABLE reader no longer gets a sink. It collects its patterns in a small object (`SailSourceBranch.ReaderObservations`) and, when it closes, adds them under the branch guard to the newest generation the branch holds, creating the first generation if there is none. An abandoned reader drops them. Long-lived root branches keep the previous behaviour.
  Rationale: observations carry no statements, so adding them to a generation changes nothing a reader of that generation can see, and their position among the branch's writes has no meaning: all of them are handed to the validating sink together when the branch is prepared. The per-reader sink existed only to carry them there, and it was never prepared itself, so the conflict history it accumulated while pending was never used. Roots are left alone because their readers are few and their generations are published while readers run. `SerializableReadObservationTest` pins, for both branch kinds, that every pattern read reaches validation, with a write in between, with several patterns per reader, and that an abandoned reader's pattern does not.
  Date/Author: 2026-12-07 / Claude

- Decision: a reader's view leaves out generations that hold nothing but observations (`datasetChanges()`), and with it the overlay dataset when no generation is left.
  Rationale: such a generation has nothing to show a reader. The branch already returns its base dataset without an overlay when it has no generations, so the path existed. A reader that left a generation out does not retain it; if a later write is merged into that generation the reader does not see it, which is what it would have seen before, when the write went into a generation of its own.
  Date/Author: 2026-12-07 / Claude

- Decision: three small trims on the read path of the plain branch: the leases borrowed by observers are kept in a list instead of an identity map, a reader's release skips `compressChanges()` when there are fewer than two generations, and `autoFlush()` returns before entering a cleanup scope on a branch that does not flush automatically.
  Rationale: each showed up in the profile for work that cannot have an effect in the common case (the identity hash of a new object is obtained through a call into the VM; one generation cannot be compressed; a transaction's branch never flushes automatically).
  Date/Author: 2026-12-07 / Claude

- Decision: the coordinated branch and `AbstractSailConnection` are not changed.
  Rationale: the coordinated branch is LmdbStore's, whose read path has a much larger fixed cost elsewhere and needs its own investigation. `AbstractSailConnection`'s per-operation monitor and iteration registry belong to connection shutdown and cancellation; trimming them is worth doing but is a change to concurrency in another module with its own tests.
  Date/Author: 2026-12-07 / Claude

## Outcomes & Retrospective

Milestones 0 and 1 (2026-12-07): the benchmark exists and runs for both stores, the selection seam is in place, and the goal is stated by a test that failed. Lesson: check that a module's benchmarks can be built before planning around them.

Completion (2026-12-07). What was asked for was that the machinery LmdbStore needs should either run only for LmdbStore or live in the LMDB module. The first was achieved; the second was not.

Achieved: MemoryStore, NativeStore and ExtensibleStore transactions run on `SailSourceBranch` (1,778 lines) and `UnionSailSource` (207 lines), which contain no write preflight, write intent, write warning, prepared-write or publication reservation, reader admission, write continuation or retained flush batch, and which call none of those hooks on a store. `LeanBranchCoordinationIsolationTest` proves that with a store whose every hook throws, for a bare branch, a nested branch and a `SnapshotSailStore`, at three isolation levels. LmdbStore runs on `CoordinatedSailSourceBranch` (3,247 lines) and `CoordinatedUnionSailSource` (721 lines), which are the previous classes under new names with three additions: the `RootBranch` interface, the `requiresWriteCoordination()` flag and the `hasNothingToPublish()` early return that was already in the working tree. The production sources of the Memory and Native modules are unchanged; LMDB's gained one four-line override.

Measured, same machine, read-only transaction, before and after (the full table is in `Artifacts and Notes`): MemoryStore at SNAPSHOT went from 0.93 to 0.70 microseconds and from 6,552 to 2,536 bytes; at SERIALIZABLE from 2.82 to 1.97 microseconds and from 12,746 to 7,293 bytes. NativeStore at SNAPSHOT went from 1.41 to 1.32 microseconds and from 7,720 to 4,200 bytes; at SERIALIZABLE from 7.51 to 6.44 microseconds and from 18,673 to 12,960 bytes. For orientation, release 6.1.0 measured 0.40 microseconds and about 2,000 bytes for the MemoryStore SNAPSHOT case, so allocation is now close to it and time is not.

Not achieved: the coordination classes are still compiled into `core/sail/base`, and `SailSource` still declares every coordination hook (653 lines against 649 at the start: one flag removed, one added). The Milestone 4 measurement showed why. `Changeset`, which all stores share, calls into `StreamingWritePreflight`, `SailWriteContinuation` and `StatementInput`, and the coordinated branch reaches into dozens of `Changeset` and `SailModelCleanup` internals. Until `Changeset` has a lean form of its own, the coordination code cannot leave the module and the hooks cannot leave the interface.

Follow-up, in the order that would pay off. First, split `Changeset` the way the branch was split here (it is 2,756 lines against 1,076 in 6.1.0, and it is the only reason Milestone 4 failed); that is also where the remaining allocation of a small write transaction is likely to be. Second, profile the remaining time of a read-only MemoryStore transaction, which is no longer in the branch; `SailSourceConnection`, `SailDatasetImpl`'s `DatasetLifetime` and `SailModelCleanup`'s thread-local scope are the places the earlier profile pointed at. Third, decide whether MemoryStore's sinks should keep implementing `beginFrozenFlush` for a protocol no MemoryStore transaction uses. Fourth, the lean branch still carries the snapshot-admission machinery (the `SnapshotAdmission` latch and the retry on `RetryableDatasetAcquisitionException`) that was written for LMDB's limited reader slots; it was left alone deliberately and could be examined separately. Fifth, three documents still name `SailSourceBranch` where LmdbStore's branch is now `CoordinatedSailSourceBranch`: `site/content/documentation/programming/lmdb-store-transactions.md` and two files under `docs/LMDB Native Query Engine and Adjacency Index/`.

Lessons. The gate on Milestone 2 was worth having: the first measurement said the idea was worth 19 percent, and only the profile it forced showed that the larger cost was something else entirely (default-sized identity maps) that the lean class made safe to fix. Targeted test classes were not enough: both real regressions (the Memory frozen-flush test and the LMDB decorator) were found only by whole-module runs. A capability flag should default to the behaviour that is merely slow, not to the one that is silently wrong.

Open risk to settle before merging: pull request 6572 on `eclipse-rdf4j/rdf4j` rewrites much of what is now `CoordinatedSailSourceBranch.java`. Whichever lands second has to be rebased, and any general fix it makes to the branch must be assessed for the lean `SailSourceBranch` as well.


## Context and Orientation

This section explains the parts of the system the plan touches, assuming no prior knowledge of the repository.

A "Sail" is RDF4J's storage interface. A store is built from a `SailStore`, which exposes two `SailSource` objects: one for statements the user asserted ("explicit") and one for statements derived by inference ("inferred"). A `SailSource` (file `core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/SailSource.java`) is something you can read from by asking for a `SailDataset` and write to by asking for a `SailSink`. The object a store itself provides is called the "backing source"; each store implements it as a private inner class extending `BackingSailSource` (same directory): `MemorySailSource` in `core/sail/memory/src/main/java/org/eclipse/rdf4j/sail/memory/MemorySailStore.java`, `NativeSailSource` in `core/sail/nativerdf/src/main/java/org/eclipse/rdf4j/sail/nativerdf/NativeSailStore.java`, and `LmdbSailSource` in `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbSailStore.java`.

A "branch" is a private, buffered view on top of a source. Calling `fork()` on a source returns a branch; writes to the branch are held in memory in `Changeset` objects (file `Changeset.java`, same directory) until the branch's `prepare()` and `flush()` push them down to the source it was forked from. Every transaction gets a branch per source. The class is `SailSourceBranch` (same directory). It is package-private and 3,244 lines long; in 6.1.0 it was 599 lines. A "union source", class `UnionSailSource` (package-private, 721 lines; 105 in 6.1.0), presents the explicit and inferred branches as one source for reads that include inferred statements.

Branches are created in four places. `BackingSailSource.fork()` returns `new SailSourceBranch(this)`. `SailSourceBranch.fork()` and `fork(Object)` create nested branches. The constructor of `SnapshotSailStore` (same directory) creates two long-lived "root" branches that sit between a disk store and all transactions; NativeStore and LmdbStore wrap their `SailStore` in a `SnapshotSailStore` (anonymous subclasses in `NativeStore.java` and `LmdbStore.java`), while MemoryStore does not. `SailSourceConnection` (same directory, `public abstract`, the base class of `MemoryStoreConnection`, `NativeStoreConnection`, `LmdbStoreConnection` and `ExtensibleStoreConnection`) forks the transaction branches near line 864 and constructs `UnionSailSource` at lines 872, 1110, 1112, 1612, 1632 and 1641. `NativeSailSource`, `LmdbSailSource` and `ExtensibleSailSource` (in `core/sail/extensible-store`) each override `fork()`; read each override in Milestone 1 before changing anything.

"Coordination" in this plan means the collection of mechanisms LmdbStore uses to make sure a write will fit in the mapped file before it starts, and to arrange a resize safely while readers are active. In the code these are: "write preflight" (an estimate of a write's size, in a list form `SailSource.WritePreflight` and a streaming form implemented by `StreamingWritePreflight.java`); "write intent" and "write warning" (early registration that a transaction will write, and a signal that holds new readers back briefly); "prepared write" and "publication scope" (reservations taken on the backing store around `prepare()` and `flush()`); "dataset acquisition scope" (admission control for readers); "write continuation" (`SailWriteContinuation.java`, which lets a write be suspended and resumed around a resize); and "frozen flush" (`FrozenFlush.java`, `FrozenReplayCoverage.java`, which retain a batch of changes so it can be replayed after a resize). Each is exposed to stores as a default method on `SailSource`, annotated `@InternalUseOnly`, with a default that does nothing. `SailSource.java` was 76 lines in 6.1.0 and is 649 now.

Two flags already exist in the working tree this plan was written against, on branch `GH-0000-no-write-preflight-fast-commit`, and were uncommitted at the time of writing: `SailSource.requiresWritePreflight()` (default `true`; MemoryStore and NativeStore return `false`, which skips preflight) and `SailSource.hasNothingToPublish()` (default `false`; a branch returns `true` when it has no buffered change, which lets `prepare()` and `flush()` return immediately). If your tree does not have them, the plan still applies; Milestone 5's removal of `requiresWritePreflight()` then has nothing to do, and you should add the `hasNothingToPublish()` early return to the lean branch yourself because it is a large part of the read-only saving.

The module uses OSGi packaging (the `maven-bundle-plugin` is configured in the root `pom.xml`), which means two modules must not define classes in the same Java package. Code moved to the LMDB module therefore has to live in `org.eclipse.rdf4j.sail.lmdb`, and anything it needs from `org.eclipse.rdf4j.sail.base` has to be `public` or `protected` there. The repository rule for that is: use the narrowest visibility that works, and annotate anything widened only for another RDF4J module with `@InternalUseOnly` (`org.eclipse.rdf4j.common.annotation.InternalUseOnly`).

The tests that characterise transaction behaviour are these. Shared suites live in `testsuites/sail/src/main/java/org/eclipse/rdf4j/testsuite/sail/` (`SailIsolationLevelTest`, `SailConcurrencyTest`) and are run through per-store subclasses: `MemoryStoreIsolationLevelTest`, `PersistentMemoryStoreIsolationLevelTest`, `MemoryStoreConcurrencyTest`, `MemoryStoreConnectionTest`, `MemoryOptimisticIsolationTest` in `core/sail/memory`; `NativeStoreIsolationLevelTest`, `NativeStoreConcurrencyTest`, `NativeStoreConnectionTest`, `NativeOptimisticIsolationTest`, `NativeStoreNoneIsolationReadTest` in `core/sail/nativerdf`; `LmdbStoreIsolationLevelTest`, `LmdbStoreConcurrencyTest`, `LmdbStoreConnectionTest`, `LmdbOptimisticIsolationTest`, `LmdbStoreIsolationUnderMemoryPressureTest` in `core/sail/lmdb`. Tests of the branch itself are in `core/sail/base/src/test/java/org/eclipse/rdf4j/sail/base/`: `SailSourceBranchTest`, `SailSourceBranchDeepGenerationTest`, `SailSourceBranchLinearCompressionTest`, `SailSourceBranchSnapshotAdmissionTest`, `SailSourceBranchSnapshotLeaseTest`, `SailSourceBranchSnapshotLifetimeTest`, `SailSourceGrowthPreflightTest`, `SailSourcePublicationOverheadTest`, `SnapshotSailStoreTest`, `SnapshotSailStoreAcquisitionFailureTest`, `SnapshotSailStoreUnobservedReadTest` and `ChangesetTest`.


## Plan of Work

The work is six milestones. Each leaves the repository building and its tests green, and each can be committed and reviewed on its own.


### Milestone 0: a checked-in benchmark and a baseline

At the end of this milestone the repository contains a benchmark that measures the fixed cost of a transaction on MemoryStore and NativeStore, and this plan records what it reports before any other change. Without it, later milestones cannot show they achieved anything.

Create `core/sail/memory/src/test/java/org/eclipse/rdf4j/sail/memory/benchmark/TransactionOverheadBenchmark.java`, modelled on the other JMH benchmarks in that directory (JMH is the Java benchmarking harness the repository already uses; look at `QueryWriteBenchmark.java` beside it for the annotations and the `main` method convention). It needs a `@Param({"SNAPSHOT", "SERIALIZABLE"})` field naming the isolation level; a trial-level setup that creates a `MemoryStore`, seeds 1,000 subjects each with one statement `(subject, urn:bench:p, "0"^^xsd:int)` in one `IsolationLevels.NONE` transaction, and opens one connection kept for the whole trial; and two benchmark methods in average-time mode reporting microseconds. `readOnly` begins a transaction at the chosen level, iterates `getStatements(subject, p, null, false)` for the next subject in rotation into the JMH `Blackhole`, and commits. `readModifyWrite` does the same read, then removes the subject's statement and adds one with the next integer value, then commits. Create the same class in `core/sail/nativerdf/src/test/java/org/eclipse/rdf4j/sail/nativerdf/benchmark/` using a `NativeStore` on a temporary directory that is deleted in teardown. New Java files need the licence header and agent signature line described in `Concrete Steps`.

Run both benchmarks with the allocation profiler (commands in `Concrete Steps`) and paste the score and the `gc.alloc.rate.norm` line for each method and isolation level into `Artifacts and Notes` under "Milestone 0 baseline". This is a benchmark-only change, which the repository rules allow without a new failing test.


### Milestone 1: a selection seam and a failing test

At the end of this milestone there is exactly one place that decides which branch class and which union class a store gets, that place still always chooses today's classes, and there is a new test that states the goal and fails.

Write the test first. Create `core/sail/base/src/test/java/org/eclipse/rdf4j/sail/base/LeanBranchCoordinationIsolationTest.java`. It defines a test backing source extending `BackingSailSource` over a simple in-memory statement list (copy the `RecordingSource` fixture from `SailSourcePublicationOverheadTest.java` in the same directory as a starting point), which overrides every coordination hook listed in the second entry of `Surprises & Discoveries` to throw `AssertionError("coordination hook called: <name>")`, and overrides `requiresWriteCoordination()` (added below) to return `false`. Its tests drive a branch obtained from `fork()` through the full life of a transaction at `SNAPSHOT` and at `SERIALIZABLE`: open a dataset and read; open a sink, `approve` a statement, `deprecate` a statement, `flush` the sink; call `prepare()` then `flush()` on the branch; read again and assert the change is visible in the backing source; close. A further test does the same through a nested `fork()` of the branch. The tests pass only if no coordination hook was called. Run it and record the failure; it fails today because the branch calls `beginDatasetAcquisition()` on the backing source at the first read.

Then add the seam. In `SailSource.java` add an `@InternalUseOnly` default method `boolean requiresWriteCoordination()` returning `true`, documented as "whether branches of this source must use the write-coordination protocol"; it delegates through `DelegatingSailSource`, `SailDatasetSnapshot`'s inner source, `SailSourceBranch` and `UnionSailSource` the same way `requiresWritePreflight()` does. Add a package-private final class `SailBranches` in `org.eclipse.rdf4j.sail.base` with static factory methods, one per construction shape that exists today: a transaction branch from a backing source; a nested branch with a model factory and optional write owner; a root branch for `SnapshotSailStore` (taking the backing source, model factory, shared lock and snapshot-acquisition function its constructor passes today); and a union of two sources. Each method currently returns exactly what the call site constructs today. Replace every `new SailSourceBranch(...)` and `new UnionSailSource(...)` outside those two classes' own nested forks with a call to `SailBranches`, including the six sites in `SailSourceConnection`. The `fork()` overrides in `NativeSailSource`, `LmdbSailSource` and `ExtensibleSailSource` do not construct branches (see `Surprises & Discoveries`) and are left alone.

Acceptance: the whole build compiles, the branch tests in `core/sail/base` and the per-store isolation and concurrency classes pass unchanged, and `LeanBranchCoordinationIsolationTest` still fails for the same reason.


### Milestone 2 (prototype, gated): the lean branch, for MemoryStore only

This milestone is a prototype in the sense of `.agent/PLANS.md`: it is additive, it is used by one store, and it ends with a measured decision to continue or stop. At its end there is a second branch class, MemoryStore uses it, the new test passes, and the benchmark shows what the idea is worth.

Rename `SailSourceBranch` to `CoordinatedSailSourceBranch` and `UnionSailSource` to `CoordinatedUnionSailSource` with no other change to their bodies, updating references and the test classes that construct them. This is a pure rename; the tests that passed before must pass after.

Copy `CoordinatedSailSourceBranch.java` to a new `SailSourceBranch.java` in the same package; this copy is the lean branch. Reduce it by dead-hook elimination, one mechanism at a time, in this order, running the Memory test classes named in `Validation and Acceptance` after each: first the streaming preflight (the `streamingPreflight` field, every `streamingPreflight.enter(...)`, every `StreamingWritePreflight.validate` and `.failed` call, `streamingBacking`, `streamingFrozenContext`, `lockStreamingSnapshot`, `streamingChanges`); then the list preflight and write warning (`writePreflight`, `writeWarning`, `writePreflightLock`, `ensureWritePreflight`, `preflightBufferedWriteIfNeeded`, `beginBufferedWriteWarning`, `automaticPreflight`, `closeWritePreflight`, `detachWritePreflights`, and the overrides of the corresponding `SailSource` methods, which then fall back to the interface defaults); then write intents (`bufferedWriteIntents`, and in the anonymous `Changeset` in `sink()` the overrides `beforeWriteIntent`, `takeWriteIntent`, `tracksWriteIntent`, `writeIntentChanged` and the fields they use); then prepared-write reservations and publication scopes (every `beginPreparedWrite`, `beginPublication`, `tryBeginPublication`, `beginDatasetPublication` call, the try-with-resources blocks that hold their results, `SailSource.failPublication` calls, and the `preparations` map if nothing else reads it); then write continuations (`preparedContinuations`, `suspendedWrites`, `writesResumed`, `writeContinuation`, `awaitWriteResumption`, `checkWriteNotSuspended`, `checkWriteContinuationAdmission`); then frozen flush (remove `implements FrozenFlush`, `frozenBatch`, `freezeForFlush`, `freezeLocked`, `checkFreezeSupport`, `enlistValidationCarriers`, the nested `BranchFlushBatch`); and last dataset acquisition scopes (`beginDatasetAcquisition` calls and the retry loop built on `RetryableDatasetAcquisitionException`). For each deletion, confirm against the three store classes that the hook involved is not overridden by MemoryStore or NativeStore. If a block looks coordination-related but is not driven by a hook with a do-nothing default, leave it, and write an entry in `Surprises & Discoveries` naming it. Do not touch snapshot leases (`SnapshotLease`, `SnapshotAdmission`, `observerSnapshots`), `compressChanges`, or the SERIALIZABLE validation code in this milestone. Keep the `hasNothingToPublish()` early return in `prepare()` and `flush()`.

The lean branch's nested `fork()` returns a lean branch. Its constructor throws `IllegalArgumentException` if the backing source's `requiresWriteCoordination()` is `true`, so a mismatch fails at once rather than silently skipping coordination.

Point `SailBranches` at the lean class when the backing source's `requiresWriteCoordination()` is `false`, and make `MemorySailSource` return `false`. At this stage the default stays `true`, so every other store is unchanged. A MemoryStore transaction still gets a `CoordinatedUnionSailSource` over two lean branches; that is acceptable for the prototype because the union's coordination calls reach only the lean branches, which answer with the interface defaults.

Acceptance and gate: `LeanBranchCoordinationIsolationTest` passes; the Memory classes listed in `Validation and Acceptance` pass; the Milestone 0 MemoryStore benchmark is re-run and recorded. Continue to Milestone 3 if `readOnly` at SNAPSHOT allocates at least 40 percent fewer bytes per operation than the Milestone 0 baseline and is not slower. If it does not, stop, record the numbers in `Outcomes & Retrospective`, take a JFR profile with the benchmark script's `--enable-jfr` option to see where the remaining cost is, and decide in the `Decision Log` whether the remaining cost is in `SailSourceConnection`, `Changeset` or `SailDatasetImpl` (in which case this plan's premise is wrong and the lean class should be deleted again) or in the union (in which case proceed, since Milestone 3 removes it).


### Milestone 3: lean by default, coordinated by opt-in

At the end of this milestone MemoryStore, NativeStore and ExtensibleStore run entirely on lean classes, LmdbStore runs entirely on the coordinated classes, and the choice is made by the store.

Copy `CoordinatedUnionSailSource.java` to a new `UnionSailSource.java` and reduce it by the same dead-hook rule; the 6.1.0 version of the file (print it with `git show 6.1.0:core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/UnionSailSource.java`) shows the expected result: `fork`, `sink`, `dataset`, `prepare`, `flush`, `close`, each delegating to both children, plus `hasNothingToPublish()`. `SailBranches` returns the lean union when both children report `requiresWriteCoordination()` as `false`, and the coordinated union otherwise.

Flip the default: `SailSource.requiresWriteCoordination()` returns `false`; `LmdbSailSource` overrides it to return `true`; remove the override from `MemorySailSource`. No store's `fork()` override constructs a branch (see `Surprises & Discoveries`), so nothing else is needed for the stores to get the right kind.

Make the root branches in `SnapshotSailStore` follow the same choice, through `SailBranches`. Then examine the two wrappers that sit between a snapshot store and a transaction, `DelegatingSailSource` and the inner source class in `SailDatasetSnapshot.java`, and the place `SailSourceConnection` uses them (near lines 864 and 1675). Apply the dead-hook rule: where a wrapper method only forwards a coordination hook, the lean path does not need it. If the wrapper as a whole exists only for coordination, `SailBranches` should not create it for a source that does not require coordination; if it also does something NativeStore needs (it may be what pins a consistent snapshot across the explicit and inferred sources), keep it and record what it does in `Surprises & Discoveries`. Do not guess: decide by removing it for NativeStore in a scratch edit and running `NativeStoreIsolationLevelTest` and `SnapshotSailStoreTest`.

Tests of the branch in `core/sail/base` now need sorting. For each of the `SailSourceBranch*Test` and `SnapshotSailStore*Test` classes, try it against the lean class: if it compiles and passes without the coordinated class, make it run against both (a JUnit parameterised test over a branch factory); if it exercises coordination (certainly `SailSourceGrowthPreflightTest` and the publication-counting parts of `SailSourcePublicationOverheadTest` and `SailSourceBranchTest`), leave it testing the coordinated class only.

Acceptance: all classes in `Validation and Acceptance` pass for all three stores; both benchmarks from Milestone 0 are re-run and recorded; a search for coordination hook calls in the lean classes finds none (command in `Concrete Steps`).


### Milestone 4 (gated): move the coordinated classes into the LMDB module

At the end of this milestone the coordination code is compiled as part of `core/sail/lmdb`, and `core/sail/base` contains none of it.

First measure the cost in a scratch copy, without committing: move `CoordinatedSailSourceBranch`, `CoordinatedUnionSailSource`, `StreamingWritePreflight`, `SailWriteContinuation`, `FrozenFlush`, `FrozenReplayCoverage` and `StatementInput` to `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/` (changing the package line), compile the LMDB module, and count the distinct members of `org.eclipse.rdf4j.sail.base` classes the compiler reports as inaccessible. Record the list in `Surprises & Discoveries`. Gate: if the list is at most about forty members and none of them exposes mutable internal collections of `Changeset` or `SailDatasetImpl`, proceed. Otherwise stop here, record in the `Decision Log` that the coordinated classes stay in `core/sail/base` as clearly named classes used only by LmdbStore, skip to Milestone 5, and state plainly in `Outcomes & Retrospective` that the "owned by the LMDB module" goal was reached only as "used only by LMDB".

If proceeding: make each needed member `public` or `protected` with `@InternalUseOnly`, and say in the commit description for each class why LMDB needs it. `SailBranches` cannot construct classes in another module, so the choice moves to the store: `LmdbStore`'s anonymous `SnapshotSailStore` subclass supplies coordinated roots through a new `@InternalUseOnly protected` constructor of `SnapshotSailStore` that accepts the two root sources; and `LmdbStoreConnection` overrides new `@InternalUseOnly protected` factory methods on `SailSourceConnection` for "create the transaction branches" and "create a union". `SailBranches` then only ever creates lean classes, and `requiresWriteCoordination()` is used only by the lean branch's constructor check. Move the coordination-only tests from `core/sail/base/src/test` to `core/sail/lmdb/src/test` with their fixtures.

Acceptance: `core/sail/base` main sources contain no reference to the moved type names (command in `Concrete Steps`); the LMDB classes in `Validation and Acceptance` pass; Memory and Native classes pass.


### Milestone 5: shrink the shared interfaces and report

At the end of this milestone the shared interface no longer advertises LMDB's protocol, and the plan's outcome is written down.

If Milestone 4 moved the classes: create an interface in the LMDB module (suggested name `org.eclipse.rdf4j.sail.lmdb.CoordinatedSailSource`, package-private if every implementer is in that package) holding the coordination hooks and their nested types (`WriteIntent`, `WritePreflight`, `NamespaceUpdate`, `WriteWarning`, `WritePreflightScope`, `NumericWriteEstimate`, `WriteOwner`, `PublicationScope`, `DatasetAcquisition`, `FlushBatch`, `RetryableDatasetAcquisitionException`), implemented by `LmdbSailSource` and the two coordinated classes, and delete those members from `SailSource`. Move one hook at a time and compile after each; a hook that a lean class or `SailSourceConnection` still calls stays in `SailSource` and is recorded. If Milestone 4 stopped at its gate, skip the move and only delete hooks that nothing calls any more.

In either case delete `SailSource.requiresWritePreflight()` and its overrides: lean branches never preflight and LmdbStore always does, so the flag no longer selects anything. Keep `hasNothingToPublish()`.

Run the benchmarks a final time, fill in `Outcomes & Retrospective` with the three sets of numbers (Milestone 0, 3 and 5) and the line counts of `SailSource.java`, `SailSourceBranch.java` and `UnionSailSource.java`, and list as follow-up whatever the profile still shows in `Changeset`, `SailSourceConnection`, `SailDatasetImpl` or `SailModelCleanup`.


## Concrete Steps

All commands run from the repository root. The project needs JDK 25 or later. Maven runs offline with a repository-local artifact cache; always pass `-o -Dmaven.repo.local=.m2_repo`. If an offline run fails because a dependency or plugin is missing, run the same command once without `-o`, then go back to `-o`.

Before the first test run of a session, and after any change to a module that another module's tests depend on, install everything without tests (about 30 seconds; allow at least 60):

    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install 2>&1 | tee maven-build.log | awk '/\[WARNING\]/ { next } /\[ERROR\]/ { print; next } /Reactor Summary/ { summary=1 } summary { print }'

Run tests with the repository's runner, which performs that install itself and then runs one class or one method. Never add `-am` or `-q` to a test run; both are forbidden by the repository rules.

    python3 .codex/skills/mvnf/scripts/mvnf.py LeanBranchCoordinationIsolationTest
    python3 .codex/skills/mvnf/scripts/mvnf.py MemoryStoreIsolationLevelTest
    python3 .codex/skills/mvnf/scripts/mvnf.py SailSourceModelTest --module core/sail/nativerdf

A passing run ends with a Surefire summary such as `Tests run: 7, Failures: 0, Errors: 0, Skipped: 0` and `BUILD SUCCESS`. Reports are written to `<module>/target/surefire-reports/`. The first time `LeanBranchCoordinationIsolationTest` fails (Milestone 1), save the summary to `initial-evidence.txt` at the repository root:

    python3 scripts/agent-evidence.py --command "python3 .codex/skills/mvnf/scripts/mvnf.py LeanBranchCoordinationIsolationTest" core/sail/base/target/surefire-reports > initial-evidence.txt

The repository owner has asked that whole-module test suites are not run casually because they take five to ten minutes each. Use the named classes in `Validation and Acceptance` while working, and run a whole module (`python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/memory`, and likewise `core/sail/base`, `core/sail/nativerdf`, `core/sail/lmdb`) once at the end of Milestones 3, 4 and 5.

Run a benchmark method with the allocation profiler:

    scripts/run-single-benchmark.sh --module core/sail/memory --class org.eclipse.rdf4j.sail.memory.benchmark.TransactionOverheadBenchmark --method readOnly --warmup-iterations 3 --measurement-iterations 5 --jmh-arg -prof --jmh-arg gc

The lines to record look like this (numbers are illustrative of the format only):

    TransactionOverheadBenchmark.readOnly                      SNAPSHOT  avgt  5   1.150 ± 0.030  us/op
    TransactionOverheadBenchmark.readOnly:gc.alloc.rate.norm   SNAPSHOT  avgt  5  6600.0 ± 10.0    B/op

Every new Java file starts with this header, with the current year (from `date +%Y`) in place of the year shown, followed immediately by the agent signature comment for the agent doing the work (existing files in this area use `// Some portions generated by Codex` and `// Some portions generated by Claude`):

    /*******************************************************************************
     * Copyright (c) 2026 Eclipse RDF4J contributors.
     *
     * All rights reserved. This program and the accompanying materials
     * are made available under the terms of the Eclipse Distribution License v1.0
     * which accompanies this distribution, and is available at
     * http://www.eclipse.org/org/documents/edl-v10.php.
     *
     * SPDX-License-Identifier: BSD-3-Clause
     *******************************************************************************/

After creating or editing files, check headers and format:

    (cd scripts && ./checkCopyrightPresent.sh)
    mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources

Check that the lean classes call no coordination hook (expect no output after Milestone 3):

    grep -nE 'beginPublication|tryBeginPublication|beginPreparedWrite|beginWriteIntent|beginWritePreflight|beginWriteWarning|beginDatasetAcquisition|StreamingWritePreflight|SailWriteContinuation|FrozenFlush' core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/SailSourceBranch.java core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/UnionSailSource.java

Check that the shared module no longer contains the coordination types (expect no output after Milestone 4, if its gate passed):

    grep -rlE 'CoordinatedSailSourceBranch|CoordinatedUnionSailSource|StreamingWritePreflight|SailWriteContinuation|FrozenFlush|FrozenReplayCoverage' core/sail/base/src/main

Commit only when the repository owner asks. Branch names and commit messages start with a GitHub issue label; none exists for this work yet, so use `GH-0000` and say so in the hand-off. Do not add co-author trailers to commits.


## Validation and Acceptance

The change is accepted when four things can be observed.

The new test states the property directly. `LeanBranchCoordinationIsolationTest` fails after Milestone 1 with an `AssertionError` whose message begins `coordination hook called:` and passes from Milestone 2 onward.

Transaction behaviour is unchanged for every store. After each milestone these classes pass: in `core/sail/base`, `SailSourceBranchTest`, `SailSourceBranchDeepGenerationTest`, `SailSourceBranchLinearCompressionTest`, `SailSourceBranchSnapshotAdmissionTest`, `SailSourceBranchSnapshotLeaseTest`, `SailSourceBranchSnapshotLifetimeTest`, `SailSourceGrowthPreflightTest`, `SailSourcePublicationOverheadTest`, `SnapshotSailStoreTest`, `SnapshotSailStoreAcquisitionFailureTest`, `SnapshotSailStoreUnobservedReadTest`, `ChangesetTest`; in `core/sail/memory`, `MemoryStoreIsolationLevelTest`, `PersistentMemoryStoreIsolationLevelTest`, `MemoryStoreConcurrencyTest`, `MemoryStoreConnectionTest`, `MemoryOptimisticIsolationTest`; in `core/sail/nativerdf`, `NativeStoreIsolationLevelTest`, `NativeStoreConcurrencyTest`, `NativeStoreConnectionTest`, `NativeOptimisticIsolationTest`, `NativeStoreNoneIsolationReadTest`, `SailSourceModelTest`, `SailSourceModelLifecycleTest`; in `core/sail/lmdb`, `LmdbStoreIsolationLevelTest`, `LmdbStoreConcurrencyTest`, `LmdbStoreConnectionTest`, `LmdbOptimisticIsolationTest`, `LmdbStoreIsolationUnderMemoryPressureTest`, `SailSourceModelTest`, `SailSourceModelCapacityRetryTest`, `SailSourceModelLifecycleTest`. After Milestone 4 the base-module classes that moved are run from the LMDB module instead. At the end of Milestones 3, 4 and 5 the four whole modules pass, and so do `core/sail/extensible-store` and `core/sail/inferencer`, which use the shared layer through other stores.

MemoryStore and NativeStore are measurably lighter. `TransactionOverheadBenchmark.readOnly` at SNAPSHOT on MemoryStore allocates at least 40 percent fewer bytes per operation after Milestone 2 than at Milestone 0 and is not slower; `readModifyWrite` is not slower. For orientation, on the author's machine the figures for this workload were 0.40 microseconds and 2.0 kB per operation on release 6.1.0, 5.25 microseconds and 30.4 kB on the main branch before the two flags described in `Context and Orientation`, and 1.15 microseconds and 6.6 kB with them. Absolute numbers depend on the machine; compare only runs made on the same machine.

LmdbStore is unaffected. Through Milestone 3 its classes are byte-for-byte the old ones under new names, so its tests are the evidence. After Milestone 4 the same tests are the evidence that the move changed nothing.


## Idempotence and Recovery

Every milestone is a set of ordinary source edits and can be re-applied or reverted with version control; nothing migrates data or changes file formats. Commit at the end of each milestone (when the owner has asked for commits) so that reverting a milestone is a single revert.

The rename in Milestone 2 is the step most likely to collide with other work on these files, because PRs that touch `SailSourceBranch.java` will conflict with a rename plus a new file of the old name. Before starting Milestone 2, check for open pull requests that modify `SailSourceBranch.java` or `UnionSailSource.java` (at the time of writing, pull request 6572 on `eclipse-rdf4j/rdf4j`, "GH-6568 Retain serializable conflict history before snapshot admission", modifies `SailSourceBranch.java` heavily and was still open). If one exists, wait for it to merge or rebase this work after it; a fix that lands in the coordinated class after the copy must be assessed for the lean class too, and that assessment is recorded in `Surprises & Discoveries`.

If the Milestone 2 gate fails, delete the lean class, undo the rename, and keep Milestones 0 and 1; the seam and the benchmark are useful on their own. If the Milestone 4 gate fails, nothing needs undoing, because the measurement was made in a scratch copy.

Do not delete untracked files you did not create, and do not use `git checkout -- <file>` or `git restore` to inspect history; read old versions with `git show <ref>:<path>`.


## Artifacts and Notes

Sizes that motivate the work, counted with `wc -l` on 2026-12-07 against `git show 6.1.0:<path> | wc -l`, all in `core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/`:

    file                         6.1.0   now
    SailSource.java                 76    649
    BackingSailSource.java          43     63
    UnionSailSource.java           105    721
    SnapshotSailStore.java          89    311
    SailSourceBranch.java          599   3244
    Changeset.java                1076   2756
    SailSourceConnection.java     1097   1730
    StreamingWritePreflight.java     -    985
    FrozenFlush.java                 -    450
    SailModelCleanup.java            -    412
    SailDatasetSnapshot.java         -    355
    DatasetLifetime.java             -    244
    SailWriteContinuation.java       -    222

Milestone 0 baseline, 2026-12-07, working tree of branch `GH-0000-no-write-preflight-fast-commit` before the Milestone 1 seam, JDK 25, one fork, 3 warmup and 5 measurement iterations of 2 seconds. Time is microseconds per transaction; allocation is `gc.alloc.rate.norm` in bytes per transaction.

    store        method           isolation      time us/op         alloc B/op
    MemoryStore  readOnly         SNAPSHOT         0.929 ± 0.098       6552
    MemoryStore  readOnly         SERIALIZABLE     2.815 ± 0.084      12746
    MemoryStore  readModifyWrite  SNAPSHOT         9.812 ± 7.128      16751
    MemoryStore  readModifyWrite  SERIALIZABLE    12.835 ± 4.911      28179
    NativeStore  readOnly         SNAPSHOT         1.414 ± 0.022       7720
    NativeStore  readOnly         SERIALIZABLE     7.508 ± 0.581      18673
    NativeStore  readModifyWrite  SNAPSHOT       281.9   ± 357.5      27149
    NativeStore  readModifyWrite  SERIALIZABLE   229.4   ± 427.4      41767

Milestone 1 failing test (kept in `initial-evidence.txt` at the repository root):

    Tests run: 4, Failures: 4, Errors: 0, Skipped: 0 -- in org.eclipse.rdf4j.sail.base.LeanBranchCoordinationIsolationTest
    java.lang.AssertionError: coordination hook called: beginDatasetAcquisition

Milestone 2 gate measurement, MemoryStore `readOnly` at SNAPSHOT: first 0.898 microseconds and 5,288 bytes (19 percent fewer bytes than the baseline, gate failed); after sizing the identity maps 0.752 microseconds and 3,152 bytes (52 percent fewer, gate passed).

Final measurement, 2026-12-07, same machine and settings as the baseline:

    store        method           isolation      time us/op         alloc B/op    alloc vs baseline
    MemoryStore  readOnly         SNAPSHOT         0.698 ± 0.053       2536        -61%
    MemoryStore  readOnly         SERIALIZABLE     1.965 ± 0.359       7293        -43%
    MemoryStore  readModifyWrite  SNAPSHOT         9.916 ± 6.868      11446        -32%
    MemoryStore  readModifyWrite  SERIALIZABLE    14.351 ± 8.229      22866        -19%
    NativeStore  readOnly         SNAPSHOT         1.324 ± 0.062       4200        -46%
    NativeStore  readOnly         SERIALIZABLE     6.435 ± 0.299      12960        -31%
    NativeStore  readModifyWrite  SNAPSHOT       537.7   ± 1107.7     21718        -20%
    NativeStore  readModifyWrite  SERIALIZABLE   964.1   ± 5738.9     36646        -12%

The `readModifyWrite` times are dominated by noise (on NativeStore, by the disk) and say nothing either way; their allocation figures are stable.

Milestone 4 gate measurement, summary of the scratch compile:

    errors in total                                     235
    distinct inaccessible members reported directly      28   (26 on Changeset)
    errors from the package-private type SailModelCleanup 37
    references from Changeset to classes that would move 44   (StreamingWritePreflight 27, StatementInput 12, SailWriteContinuation 5)


## Interfaces and Dependencies

No new library is needed. Everything uses what the modules already depend on: JUnit 5 and AssertJ for tests, JMH for benchmarks.

At the end of Milestone 1, in `core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/SailSource.java`:

    /** Whether branches of this source must use the write-coordination protocol. */
    @InternalUseOnly
    default boolean requiresWriteCoordination() {
        return true;   // BackingSailSource overrides this to false; see the Decision Log
    }

and a new package-private class in the same package:

    final class SailBranches {
        static SailSource transactionBranch(SailSource backing);
        static SailSourceBranch rootBranch(SailSource backing, ModelFactory modelFactory, ReentrantLock lock,
                BiFunction<IsolationLevel, Boolean, SailDataset> snapshotAcquisition);
        static SailSource union(SailSource primary, SailSource additional);
    }

This is as implemented. Nested forks stay inside the branch and union classes, so there is no factory method for them. `rootBranch` returns the concrete class because `SnapshotSailStore` calls the package-private methods `datasetDirect` and `addsNothingToBacking` on its roots; when Milestone 3 lets a root be either kind, introduce a package-private interface with those two methods that both branch classes implement and return that instead.

At the end of Milestone 2, in the same package: `class CoordinatedSailSourceBranch implements SailSource, FrozenFlush` (the old class, renamed), `class CoordinatedUnionSailSource` (likewise), and `class SailSourceBranch implements SailSource` (the lean class, which does not implement `FrozenFlush`).

At the end of Milestone 4, if its gate passed: the coordinated classes and helpers are in package `org.eclipse.rdf4j.sail.lmdb`; `SnapshotSailStore` has an `@InternalUseOnly protected` constructor taking the backing store and two ready-made root sources; and `SailSourceConnection` has two `@InternalUseOnly protected` factory methods, one returning the explicit and inferred transaction branches for a transaction and one returning a union of two sources, which `LmdbStoreConnection` overrides.

Every new or widened `public` or `protected` declaration listed here exists so that a store in another module of this repository can participate in branch creation. None is intended for use outside RDF4J, which is what `@InternalUseOnly` records.


Revision note, 2026-12-07: initial version. Written after measuring the per-transaction overhead of the shared layer against 6.1.0 and establishing which hooks each store implements. The approach differs from the first verbal proposal (extension object, then subclass) for the reasons given in the first entry of the `Decision Log`.

Revision note, 2026-12-07 (second): Milestones 0 and 1 implemented. Recorded the baseline, the failing test and five discoveries; removed the planned `BackingSailSource.fork(ModelFactory)` because no store constructs branches in its own `fork()`; corrected which hook fails first; aligned the `SailBranches` sketch with the code; noted that `SailDatasetSnapshot` affects MemoryStore as well.

Revision note, 2026-12-07 (third): Milestones 2 and 3 implemented and the Milestone 4 gate measured. Recorded the first gate failure and its cause, the extra decisions taken in Milestone 3 (snapshot-store gating, skipping the shared-snapshot wrapper for plain stores), the inheritance-based way of running tests against both branch kinds, and the decision not to move the coordination classes.

Revision note, 2026-12-07 (fourth): all milestones worked through. Recorded the two regressions found by whole-module runs and their fixes, the change of the flag's default to a fail-safe one, the final measurements, and a completion retrospective that states plainly which of the two goals was reached. Where the `Plan of Work` text for Milestones 3 to 5 says the interface default becomes `false`, or describes moving classes to the LMDB module, the `Decision Log` and `Outcomes & Retrospective` record what was actually done and why.

Revision note, 2026-12-07 (fifth): recorded that the final local whole-module run was stopped on request and replaced by the pull request's CI, and what had and had not been verified locally at that point.

Revision note, 2026-12-07 (sixth): recorded the pull request's CI result and the evidence that its one failing check also fails on the base commit.

Revision note, 2026-12-07 (seventh): recorded the repository owner's decisions to accept Milestone 4 as closed at its gate and to leave the unrelated `slow-tests` failure alone. With these, the plan is complete.

Revision note, 2026-12-07 (eighth): recorded the three findings of the pull request review, corrected the observation they contradict (uncoordinated sources did enter preflight frames, and relied on them for exclusion and for non-blocking ancestor admission), and recorded the fixes and why they take the shape they do.

Revision note, 2026-12-07 (ninth): recorded that issue 6568 was reproduced on this branch and fixed by porting pull request 6572 to both branch classes, and the two decisions that port required.

Revision note, 2026-12-07 (tenth): recorded the profiling of per-read overhead against 6.1.0, its root cause at SERIALIZABLE, the changes made to the plain branch and their measured effect, and what remains and where.

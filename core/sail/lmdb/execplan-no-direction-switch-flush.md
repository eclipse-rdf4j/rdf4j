# Stop flushing a transaction every time it switches between adding and removing statements

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.


## Purpose / Big Picture

A common way to update data in RDF4J is a loop inside one transaction that removes the old version of a statement and adds the new one: `remove(s, p, o)`, `add(s, p, o')`, repeated. On the LMDB store this is about 2.5 times slower per update than first doing all the removals and then all the additions, although both produce exactly the same result. With transactions of 1000 updates on a 200,000-statement store, an alternating update costs 151 to 162 microseconds; the same updates grouped cost 60 to 68 microseconds. Transaction size hardly matters (100 updates per transaction: 237 µs, 5000: 173 µs), so this is a fixed cost per switch of direction, not a cost that grows with the transaction.

The cause is a rule in the shared connection code, not in LMDB. Every time a transaction switches from adding to removing, or from removing to adding, the connection "flushes": it hands the statements collected so far to the transaction's private copy of the store, closes its write buffer and its read view, and opens both again on the next call. An alternating loop pays for this twice per update.

After this change, an LMDB transaction that alternates removals and additions costs about the same as one that groups them, and its results are unchanged: the same statements are in the store after commit, the same statements are visible inside the transaction, and connection listeners receive the same notifications. To see it, run the scratch harness described under `Validation and Acceptance` and compare the alternating and grouped numbers, and run the new test `LmdbDirectionSwitchFlushTest`, which counts flushes and fails before the change.


## Progress

- [x] (2026-12-14 11:53Z) Investigation recorded in `connection-mixed-txn-spike.txt` at the repository root (measurements and profile); see `Surprises & Discoveries`.
- [x] (2026-12-14 11:53Z) Plan written.
- [x] (2026-12-14 13:14Z) Milestone 1: `LmdbMixedTransactionSemanticsTest` added (9 sequences x 5 isolation levels x 2 methods = 90 cases), green on the unchanged code; every predicted listener event list matched.
- [x] (2026-12-14 13:30Z) Milestone 2: `LmdbDirectionSwitchFlushTest` failed before the change (199 flushes for 100 alternating updates) and passes after it; hook `flushesOnDirectionSwitch()` added to `AbstractSailConnection`, explicit-only second removal pass added to `SailSourceConnection.remove`, `LmdbStoreConnection` opts in above `NONE`; `LmdbMixedTransactionSemanticsTest` still 90/90.
- [x] (2026-12-14 14:56Z) Milestone 3, measurement: alternating updates 90 to 95 µs against grouped 78 to 81 µs (12 to 18% apart, within the 20% target); a same-session A/B with the old behaviour gives 176 to 236 µs flushing against 96 to 103 µs not flushing. Numbers in `direction-switch-flush-measurements.txt` (untracked, repository root).
- [x] (2026-12-14 15:10Z) Milestone 3, module runs: `core/sail/api` 152 tests, `core/sail/base` 1020 tests and `core/sail/memory` 1833 tests (3 skipped) all pass. `core/sail/lmdb` ran 15,253 tests with exactly the three known failures: `LmdbReflexivePathTest`, `ScratchFlatVocabLayoutTest` (untracked scratch test) and `LmdbOverlayDatatypeSummaryMemoryTest`, which passes when run alone (`Tests run: 1, Failures: 0`). Evidence in `direction-switch-flush-{lmdb,api,base,memory}-module-evidence.txt` (untracked, repository root).
- [x] (2026-12-14 15:41Z) Milestone 4 (decision only): memory, native and extensible stores stay on the default for now, as a measured follow-up candidate; LMDB keeps the flush at `NONE`; the paused single-merge-pass plan is to be re-baselined. See `Decision Log`. Plan complete.


## Surprises & Discoveries

- Observation: the flush on direction switch is the main cost of alternating updates, not the LMDB chunk code.
  Evidence: JFR of the alternating update phase (transactions of 1000, 1711 main-thread samples). `AbstractSailConnection.flush` 450 samples (26%), `SailSourceConnection.acquireMutationDataset` (reopening the read view) 209 (12%), `RetainedCursor.hasNext` (finding the statements to remove through the store plus the branch's changes) 286 (17%). The LMDB chunk writers that apply the changes at commit are 14%.

- Observation: grouping removals before additions inside one transaction already achieves the target speed on the current code.
  Evidence (`connection-mixed-txn-spike.txt`, quiet machine, 200,000 statements, 50,000 updates):

      MODE=alternate TXN=1000  update: 150.74 us/update
      MODE=grouped   TXN=1000  update:  68.49 us/update
      MODE=grouped   TXN=1000  update:  59.83 us/update
      MODE=alternate TXN=1000  update: 162.20 us/update
      MODE=alternate TXN=100   update: 237.12 us/update
      MODE=alternate TXN=5000  update: 173.40 us/update

- Observation: on the unchanged code all five isolation levels, including `NONE`, give the same visible state and the same listener events for every Milestone 1 sequence. Listener events are compared as multisets (order within one wildcard removal depends on the index used), and each removal of a statement added earlier in the transaction is reported exactly once.
  Evidence: `python3 .codex/skills/mvnf/scripts/mvnf.py LmdbMixedTransactionSemanticsTest --module core/sail/lmdb` reported `tests=90, failures=0, errors=0, skipped=0`.

- Observation: the untracked scratch file `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchRefCountFormatTest.java` does not compile against the current code and breaks every test run of the module. Move it out of the source tree for the duration of a run and put it back afterwards; never delete or commit it.
  Evidence: `cannot find symbol ... NAMESPACE_EDGES_DATABASE` during `testCompile`.

- Observation: a measurement on a loaded machine is not comparable with one taken hours earlier. The first Milestone 3 run showed alternating updates at 152 to 168 µs and grouped at 121 to 127 µs, but inserts, which this change does not touch, were also 1.7 times slower than in the baseline (41 to 48 µs against 23 to 28 µs) and the load average climbed to 7. Compare arms only within one session, interleaved. To get a clean A/B, the harness can subclass `LmdbStore` and `LmdbStoreConnection` and override `flushesOnDirectionSwitch()`; `-Dscratch.flushOnSwitch=true` restores the old behaviour (the new removal pass is then inert) and `false` keeps the new one.
  Evidence (same session, interleaved, alternating updates, µs per update):

      flushOnSwitch=true (old behaviour):  176.01  235.57  229.53
      flushOnSwitch=false (new behaviour):  97.39   95.79  103.16
      unmodified store, alternating:        95.07   90.35
      unmodified store, grouped:            80.60   78.38
      subclass, flushOnSwitch=false:        89.15  111.89

- Observation: the flush-count test needed no tuning; before the change a transaction of 100 alternating updates at `SNAPSHOT_READ` ended its write scope 199 times before commit.
  Evidence (`direction-switch-flush-pre-evidence.txt`, untracked, repository root):

      LmdbDirectionSwitchFlushTest.alternatingUpdatesDoNotFlushOnEverySwitch -- FAILURE!
      Expecting actual:
        199
      to be less than or equal to:
        1

- Observation: `LmdbMixedTransactionSemanticsTest` does guard the new removal pass. With the pass disabled (probe only, reverted) and the hook still opting LMDB out of the flush, 48 of 90 cases failed: the six sequences that remove a statement added earlier in the transaction, at the four isolation levels above `NONE`, in both test methods.
  Evidence: `Tests run: 90, Failures: 48`, split into 24 `[inside the transaction]` and 24 `[listener events]` failures.


## Decision Log

- Decision: make skipping the flush an opt-in of the connection class, through a new internal hook on `AbstractSailConnection` whose default keeps today's behaviour; only `LmdbStoreConnection` opts in within this plan.
  Rationale: the flush rule lives in `core/sail/api` and applies to every store that extends `AbstractSailConnection`, including third-party stores we cannot test. The memory, native and extensible stores share the `SailSourceConnection` mechanism and would probably benefit, but enabling them changes behaviour in modules this plan does not measure. Milestone 4 records whether to extend it.
  Date/Author: 2026-12-14 / Claude.

- Decision: when a removal runs, it must also remove matching statements that the same transaction added earlier and that are still in the connection's write buffer, instead of relying on a flush to make them visible to the read view.
  Rationale: this is the only reason the remove-after-add flush is needed. The read view a removal searches does not contain the write buffer's own additions; without a flush, `add(s, p, o2)` followed by `remove(s, p, null)` would leave `o2` in the store. The write buffer is a `Changeset`, which can already list its added statements by pattern (`Changeset.getApprovedStatements`), so the removal can look there directly.
  Date/Author: 2026-12-14 / Claude.

- Decision: run the new removal pass for explicit removals only (`inferred == false`).
  Rationale: the private `remove(...)` also serves `removeInferredStatement`, whose sink and read view are opened together and never flushed in between. Today an inferred removal therefore does not reach inferred statements added earlier in the same scope; letting the new pass run there would change inferencer behaviour for every `SailSourceConnection` store, opted in or not. Restricted to explicit removals, the pass is inert for stores that keep the flush, because their explicit sink holds no additions when a removal starts (the flush emptied it).
  Date/Author: 2026-12-14 / Claude.

- Decision (Milestone 4): do not opt the memory, native and extensible stores in as part of this plan; record them as a follow-up candidate.
  Rationale: their connections extend the same `SailSourceConnection`, and above `NONE` their explicit sink is the same `Changeset` from `SailSourceBranch.sink`, so the mechanism is already correct for them (the memory module passed in full with the new removal pass present). But this plan measured only LMDB, and enabling the opt-in changes the flush pattern, memory profile and listener timing of stores used far more widely, including by the forward-chaining inferencers. A follow-up should override `flushesOnDirectionSwitch()` the same way as `LmdbStoreConnection`, run `LmdbMixedTransactionSemanticsTest`'s sequences against that store (the test is easily parameterized by store factory), run the store's module and the inferencer module, and measure alternating against grouped updates.
  Date/Author: 2026-12-14 / Claude.

- Decision (Milestone 4): LMDB keeps flushing on direction switch at isolation `NONE`.
  Rationale: nothing measured a cost there, the `NONE` write path (`LmdbSailSink` with `deprecateByQuery` and its own bulk-add buffer) is a different mechanism that the new removal pass does not cover, and `LmdbDirectionSwitchFlushTest.alternatingUpdatesStillFlushOnEverySwitchAtIsolationNone` pins the current behaviour. Revisit only with a measurement showing `NONE` workloads alternate directions.
  Date/Author: 2026-12-14 / Claude.

- Decision (Milestone 4): re-baseline the paused plan `core/sail/lmdb/execplan-single-merge-pass.md` before resuming it.
  Rationale: its Milestone 0 estimated a 3 to 4% gain against an update cost dominated by this flush. With the flush gone an alternating update costs about 90 to 100 µs instead of 150 to 230 µs, so the chunk work at commit is a larger share and the estimate must be repeated against the new baseline.
  Date/Author: 2026-12-14 / Claude.

- Decision: keep the flush at isolation level `NONE` on LMDB.
  Rationale: at `NONE` LMDB writes go to a different sink (`LmdbSailStore.LmdbSailSink`, which supports `deprecateByQuery` and buffers bulk additions itself) and the read path is different. The measured cost is at the default isolation level. Milestone 1 tests cover `NONE`, and the opt-in can be extended to `NONE` later if those tests and a measurement justify it.
  Date/Author: 2026-12-14 / Claude.


## Outcomes & Retrospective

Achieved (2026-12-14). An LMDB transaction above isolation `NONE` that alternates `removeStatements` and `addStatement` no longer flushes on every switch. Measured in one session on the same machine, an alternating update went from 176 to 236 µs (old behaviour) to 96 to 103 µs (new behaviour), and with the unmodified store alternating updates (90 to 95 µs) are now within 12 to 18% of grouped updates (78 to 81 µs), against 2.2 to 2.7 times before. The visible state inside the transaction, the stored state after commit and the listener events are unchanged for nine mixed sequences at all five isolation levels (`LmdbMixedTransactionSemanticsTest`, 90 cases), and `LmdbDirectionSwitchFlushTest` shows the flush count of a 100-update transaction going from 199 to at most 1. The api, base and memory modules pass in full, and the LMDB module shows only its three known failures.

The change is small: one internal hook in `AbstractSailConnection` (default unchanged), one explicit-only extra removal pass in `SailSourceConnection.remove`, and an eleven-line opt-in in `LmdbStoreConnection`. Every other store behaves exactly as before.

Lessons. First, the investigation that preceded this plan mattered more than the code: the chunk-level merge pass that was planned first would have saved 3 to 4% of update time, while the connection-level flush cost about half of it. Second, `remove(...)` in `SailSourceConnection` is shared by explicit and inferred removals; a change aimed at one silently affects the other, so the inferred path was explicitly excluded. Third, performance numbers on this workstation drift by up to 1.7 times between sessions; only interleaved runs in one session, ideally an A/B switch on the same build, give a trustworthy comparison.

Remaining. The memory, native and extensible stores could opt in with a one-line override each, subject to their own measurement and test runs (see `Decision Log`). The single-merge-pass plan should be re-baselined now that connection overhead no longer dominates updates.


## Context and Orientation

RDF4J stores are reached through a "Sail" (Storage And Inference Layer) and a `SailConnection`. A client opens a connection, calls `begin()`, issues `addStatement` and `removeStatements` calls, and calls `commit()`. A statement is a quad: subject, predicate, object and context (named graph). In `removeStatements(subj, pred, obj, contexts...)` any of the first three may be `null`, meaning "any value"; an empty `contexts` array means "all contexts", and a context array holding `null` means the default graph.

Three layers matter here.

The first is `core/sail/api/src/main/java/org/eclipse/rdf4j/sail/helpers/AbstractSailConnection.java`, the base class of most connections. Its public `addStatement(Resource, IRI, Value, Resource...)` (around line 1136), `addStatements(Iterable, Resource...)` (around line 1152) and `removeStatements(...)` (around line 1179) are `final` and contain the rule this plan changes:

    // addStatement and addStatements
    if (statementsRemoved) {
        flushPendingUpdates();
    }
    // removeStatements
    if (pendingAdds()) {
        flushPendingUpdates();
    }

`statementsAdded` and `statementsRemoved` are flags set after each add and removal; `pendingAdds()` returns `statementsAdded`. `flushPendingUpdates()` (around line 1752) calls `flush()` and clears both flags when either flag is set and a transaction is active. `flush()` (around line 1002) is `endUpdate(null)` followed by `startUpdate(null)`. Reads (`getStatements`, `size`, `hasStatement` and so on, around lines 855 to 963) also call `flushPendingUpdates()` so that a transaction sees its own changes; this plan does not touch those. An "update context" (`UpdateContext`, used by SPARQL UPDATE) has its own buffering through `startUpdate(op)`, `addStatement(op, ...)`, `removeStatement(op, ...)` and `endUpdate(op)`; those calls are not affected by the direction-switch rule and are not changed by this plan.

The second layer is `core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/SailSourceConnection.java`, which the memory, native, extensible and LMDB stores extend. For a plain transaction (update context `null`) it keeps two things in maps keyed by the update context: a write buffer called the "sink" (`explicitSinks`) and a read view called the "dataset" (`datasets`). `addStatement(UpdateContext, ...)` (around line 1200) opens a sink if needed and calls the private `add(...)`, which calls `sink.approve(...)` ("approve" means "add" at this level). `removeStatement(UpdateContext, ...)` (around line 1330) opens a dataset with `acquireMutationDataset` and a sink if needed and calls the private `remove(...)` (around line 1529). `remove` either calls `sink.deprecateByQuery(...)` when there are no connection listeners and the sink supports it (only the LMDB sink at isolation `NONE` does), or iterates `dataset.getStatements(subj, pred, obj, contexts)` and calls `sink.deprecate(st)` ("deprecate" means "remove") and `notifyStatementRemoved(st, false)` for each statement found. `endUpdateInternal(UpdateContext)` (around line 1349) flushes and closes the sink and closes the dataset. A connection listener (`SailConnectionListener`) is a callback registered on the connection that receives `statementAdded` and `statementRemoved` events; the forward-chaining inferencers rely on them.

For a branch-based store at isolation levels above `NONE`, the sink is a `Changeset` (`core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/Changeset.java`) created by `SailSourceBranch.sink(...)` or, for LMDB, `CoordinatedSailSourceBranch`. A `Changeset` holds an `approved` set and a `deprecated` set. `approve(st)` removes `st` from `deprecated` and adds it to `approved`; `deprecate(st)` removes `st` from `approved` and adds it to `deprecated` (around lines 975 to 1060), so the two sets stay disjoint and the latest call for a statement wins. Large `approveAll` batches may be held in a compact form (`compactApproved`) and are merged into `approved` on demand by `materializeApproved`. The package-private method `Changeset.getApprovedStatements(Resource, IRI, Value, Resource[])` (around line 1846) returns a snapshot list of approved statements matching a pattern, after materializing compact batches. Flushing the sink (`sink.flush()`) merges the changeset into the branch, after which new datasets see its changes; the dataset that a removal reads never sees the sink's unflushed changes.

The third layer is LMDB: `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStoreConnection.java` extends `SailSourceConnection`. It overrides `flush()` (around line 730), `endUpdateInternal` (around line 740, with special work at isolation `NONE`), `addStatement(UpdateContext, ...)` and `removeStatement(UpdateContext, ...)` (around lines 4810 and 4817). `LmdbStore.getConnectionInternal()` (in `LmdbStore.java`, around line 709) is `protected` and returns `new LmdbStoreConnection(this)`; the `LmdbStoreConnection(LmdbStore)` constructor is `protected`. A test can therefore subclass both to observe calls. `LmdbStoreConnection.getTransactionIsolation()` returns the isolation level of the running transaction.

Why each flush exists. The remove-after-add flush exists because a removal searches the dataset, which does not contain additions still in the sink; without the flush a removal would miss statements added earlier in the same transaction. The add-after-remove flush has no such need in `SailSourceConnection`: `Changeset.approve` already cancels an earlier `deprecate` of the same statement, and the listener path in `add(...)` already checks `Changeset.hasDeprecated` for exactly this case. It dates back to early versions of the API and was kept when `addStatements` was added.

The scratch harness used for measurement is `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchChunkFillTest.java`. It is an untracked file and must never be committed; if it is missing, write a small JUnit test that loads 200,000 statements in transactions of 1000, then runs 50,000 updates (`remove(s, p, o)` then `add(s, p, o')`) in transactions of 1000, once alternating and once with all removals of a transaction before its additions, and prints microseconds per update.


## Plan of Work

Milestone 1 fixes the behaviour that must not change. Create `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbMixedTransactionSemanticsTest.java` (EDL header for 2026 plus `// Some portions generated by Claude Code`). It is a parameterized JUnit 5 test over the isolation levels `NONE`, `READ_COMMITTED`, `SNAPSHOT_READ`, `SNAPSHOT` and `SERIALIZABLE`, each run against a fresh `LmdbStore` in a `@TempDir`. Each test opens a `SailConnection`, begins a transaction at the level, performs a sequence, checks what the transaction itself sees (with `getStatements` and `size`), commits, and checks what a new connection sees. The sequences are: add `x` then remove `x` (gone inside and after); add `(s, p, o2)` then `removeStatements(s, p, null)` where `(s, p, o1)` was committed earlier (both gone); remove `x` then add `x` where `x` was committed (present); remove committed `x`, add `y`, remove `y`, add `x` (only `x` present); the same as the second sequence, but the addition is made with `addStatements` of 2000 statements sharing subject `s` so that the LMDB prepared-batch path (`PREPARED_BATCH_MIN_STATEMENTS = 1024` in `LmdbSailStore.java`) is used, followed by `removeStatements(s, null, null)` (none left); an alternating loop of 500 `remove(s_i, p, o_i)` / `add(s_i, p, o_i')` pairs (exactly the 500 new statements remain); and the context cases `add(s, p, o, g1)` then `removeStatements(s, p, o)` with no contexts (removed) versus `removeStatements(s, p, o, g2)` (kept). Add one listener test per sequence that registers a `SailConnectionListener` on a `NotifyingSailConnection` and records added and removed events; assert the exact event lists produced on the current code, so that Milestone 2 must reproduce them. Run the class on the unchanged code; it must pass. If a sequence fails on the current code, that is an existing bug: record it in `Surprises & Discoveries` and leave that case out of this plan's acceptance rather than fixing it here. Commit the test.

Milestone 2 makes the change. First write the failing test `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectionSwitchFlushTest.java`. It defines, inside the test class, a subclass of `LmdbStore` whose `getConnectionInternal()` returns a subclass of `LmdbStoreConnection` that overrides `endUpdateInternal(UpdateContext op)` to increment a counter when `op == null` and then call `super`. The test begins a transaction at `SNAPSHOT_READ` (the default), commits 100 statements first in a separate transaction, then in a new transaction runs 100 alternating `removeStatements(s_i, p, o_i)` / `addStatement(s_i, p, o_i')` pairs, reads the counter before `commit()`, and asserts it is at most 1. On the current code it is about 200. A second test method does the same at `NONE` and asserts the current behaviour (at least 199), documenting the decision to keep the flush there. Run it and record the failing report.

Then add the hook. In `AbstractSailConnection` add

    @InternalUseOnly
    protected boolean flushesOnDirectionSwitch() {
        return true;
    }

with Javadoc stating the contract: a subclass may return `false` only if a removal issued without an update context also removes matching statements added earlier in the same transaction and not yet flushed, and an addition after a removal needs no flush. Change the three guards to `if (statementsRemoved && flushesOnDirectionSwitch())` and `if (pendingAdds() && flushesOnDirectionSwitch())`. Reads, `clear`, `prepare` and `commit` keep their unconditional `flushPendingUpdates()`. The flags themselves are still set exactly as today, so a later read still flushes. `@InternalUseOnly` is `org.eclipse.rdf4j.common.annotation.InternalUseOnly`; check that `core/sail/api` already depends on the module providing it (it is used elsewhere in the same module); if not, stop and record this, because adding a dependency needs the user's approval. The hook is `protected` because only subclasses override it and `public` is not needed.

In `SailSourceConnection.remove(...)`, after the loop over `dataset.getStatements(...)` (and only on that branch, not on the `deprecateByQuery` branch), add a second pass: if the removal is explicit (`!inferred`) and `sink instanceof Changeset changeset`, iterate `changeset.getApprovedStatements(subj, pred, obj, contexts)` and for each statement call `sink.deprecate(st)`, set `statementsRemoved = true` and call `notifyStatementRemoved(st, inferred)`. Because the first pass already called `deprecate`, which removes the statement from the approved set, a statement that is both stored and freshly added is reported once. When the flush has happened, the approved set is empty and the pass does nothing, so this is safe for every store whether or not it opts in. Pass the `contexts` array through unchanged, since `Model.getStatements` has the same "empty means all contexts" rule as `dataset.getStatements`.

In `LmdbStoreConnection` override `flushesOnDirectionSwitch()` to return `false` when a transaction is active and its isolation level is not compatible with `NONE` (`!IsolationLevels.NONE.isCompatibleWith(getTransactionIsolation())`), and `true` otherwise. Use the narrowest visibility the override allows (`protected`) and annotate it `@InternalUseOnly` to match.

Run `LmdbDirectionSwitchFlushTest` (now passing), `LmdbMixedTransactionSemanticsTest` (still passing), run the formatter and the copyright check, and commit.

Milestone 3 proves the effect and the absence of regressions. Rerun the scratch harness in both modes, three alternating runs and two grouped runs, and record the numbers in this plan; acceptance is alternating within 20% of grouped. Then run the LMDB module (`python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs`) and compare failures with the known list (`LmdbReflexivePathTest`, `ScratchFlatVocabLayoutTest`, and the flaky `LmdbOverlayDatatypeSummaryMemoryTest`, which passes when run alone). Then run `core/sail/api` and `core/sail/base` module tests, because the hook and the new removal pass live there, and the memory store module (`core/sail/memory`), because it shares `SailSourceConnection.remove` even though it does not opt in. Save evidence with `scripts/agent-evidence.py` into an untracked file at the repository root. Record results here and commit.

Milestone 4 is a decision, not code. With the numbers from Milestone 3, decide whether `MemoryStoreConnection` and `NativeStoreConnection` should opt in, and whether LMDB should opt in at `NONE`. Write the decision and its reason into the `Decision Log`. If the answer is yes for a store, that is a follow-up change with its own run of that store's module tests; it is not part of this plan.


## Concrete Steps

All commands run from the repository root `/home/ken/Projects/rdf4j-ws/rdf4j` with JDK 25:

    export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 PATH=/usr/lib/jvm/java-25-openjdk-amd64/bin:$PATH

Milestone 1, run the characterization test on the unchanged code:

    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbMixedTransactionSemanticsTest --module core/sail/lmdb

Expected: `Tests run: N, Failures: 0, Errors: 0` where N is the number of sequences times five isolation levels plus the listener cases.

Milestone 2, before the production change:

    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbDirectionSwitchFlushTest --module core/sail/lmdb

Expected: one failure, from the `SNAPSHOT_READ` method, similar to

    expected: a value less than or equal to 1
     but was: 200

After the change, the same command passes, and the Milestone 1 command still passes. Format and check headers:

    mvn -o -Dmaven.repo.local=.m2_repo -T 2C process-test-resources -pl core/sail/api,core/sail/base,core/sail/lmdb
    (cd scripts && ./checkCopyrightPresent.sh)

Milestone 3, measurement (the harness is untracked; see `Context and Orientation`):

    for mode in alternate grouped alternate grouped alternate; do
      python3 .codex/skills/mvnf/scripts/mvnf.py ScratchChunkFillTest#batchedTransactions --module core/sail/lmdb -- \
        -Dscratch.statements=200000 -Dscratch.updates=50000 -Dscratch.txn=1000 -Dscratch.updateMode=$mode \
        | grep "SCRATCH"
    done

Expected after the change: the `update:` lines of both modes within 20% of each other, around 60 to 70 µs per update on a quiet machine. Before the change, alternating was 151 to 162 µs. Interleave the modes in one session; if the machine is busy, add `-Dscratch.flushOnSwitch=true` and `-Dscratch.flushOnSwitch=false` arms (supported by the untracked harness) for a direct A/B of old against new behaviour.

Module runs:

    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/base --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/api --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/memory --retain-logs

Never add `-am` or `-q` to a test command.


## Validation and Acceptance

The change is accepted when all of the following hold. `LmdbDirectionSwitchFlushTest` fails before the change (about 200 flushes in a transaction of 100 alternating updates) and passes after it (at most 1 before commit) at `SNAPSHOT_READ`, while its `NONE` method passes before and after. `LmdbMixedTransactionSemanticsTest` passes before and after with identical listener event lists. The scratch harness shows alternating updates within 20% of grouped updates. The LMDB, base, api and memory module runs show no new failures compared with the known list above.


## Idempotence and Recovery

Every step can be repeated. The tests use temporary directories. If Milestone 2 breaks the semantics test in a way that cannot be fixed by the second removal pass, revert only the hook override in `LmdbStoreConnection`; the hook's default and the removal pass are inert without it, so the tree returns to today's behaviour while the investigation continues. Do not commit scratch files (`ScratchChunkFillTest.java`, `ScratchChunkCodecCostTest.java`, `ScratchRefCountFormatTest.java`) or the evidence text files at the repository root; keep them untracked.


## Artifacts and Notes

The investigation's measurements and profile summary are in `connection-mixed-txn-spike.txt` at the repository root (untracked). The relevant profile lines:

    JFR of the alternating update phase (txn=1000), main-thread samples 1711:
    J        697 SailSourceConnection.remove
    J        450 AbstractSailConnection.flush
    J        411 SailSourceConnection.endUpdateInternal
    J        362 SailSourceConnection.commit
    J        286 RetainedCursor.hasNext
    J        209 acquireMutationDataset

The paused plan `core/sail/lmdb/execplan-single-merge-pass.md` (merging removals and additions of a commit into one pass over each LMDB chunk) estimated a gain of only 3 to 4% of update time while this connection cost dominated; revisit it after this plan is complete.


## Interfaces and Dependencies

No new dependencies. At the end of Milestone 2 these exist:

In `core/sail/api/src/main/java/org/eclipse/rdf4j/sail/helpers/AbstractSailConnection.java`:

    @InternalUseOnly
    protected boolean flushesOnDirectionSwitch()   // default true

In `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStoreConnection.java`:

    @InternalUseOnly
    @Override
    protected boolean flushesOnDirectionSwitch()   // false inside a transaction above isolation NONE

In `core/sail/base/src/main/java/org/eclipse/rdf4j/sail/base/SailSourceConnection.java`, the private `remove(...)` method gains the second pass over `Changeset.getApprovedStatements(...)`, for explicit removals only; its signature does not change, and `Changeset.getApprovedStatements` keeps its package-private visibility (both classes are in `org.eclipse.rdf4j.sail.base`).

New tests in `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/`: `LmdbMixedTransactionSemanticsTest` and `LmdbDirectionSwitchFlushTest`.

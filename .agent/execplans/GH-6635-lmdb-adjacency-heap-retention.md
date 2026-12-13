# GH-6635 — Bound LMDB adjacency history while readers are open

Maintain this living plan under `.agent/PLANS.md`. A long-running query must keep its original snapshot while subsequent commits can be reclaimed. With maintenance caught up and no active rebuild, the oldest retained log boundary must reach the latest commit even before the query closes.

## Progress

- [x] 2026-12-13 — Reproduce retention and verify reopened statements.
- [x] 2026-12-13 14:35Z — Capture failing history and accounting regressions.
- [x] 2026-12-13 14:40Z — Separate key, row and maintenance lifetimes.
- [x] 2026-12-13 14:48Z — Verify snapshots across trimming and recovery.
- [x] 2026-12-13 14:50Z — Repeat controlled replay against final build.
- [x] 2026-12-13 14:52Z — Validate backlog cleanup following delayed rebuild.

## Surprises & Discoveries

At f6bf7e16c8 a view acquired at revision 5 held records 6–21 even after all 20 writes had been applied. Unapplied bytes and the PENDING ledger were both zero. The records still reached 8,650,752 bytes of event arrays and 8,704,000 bytes of pending-key arrays. Closing the view without writing reduced live heap from 35.47 to 17.95 MiB. Clearing the row field alone left 27.24 MiB. An experimental floor change left 18.91 MiB, but three randomized model tests asserted that every old reader must prevent trimming. The model must independently check historical answers and key coverage across retirement.

## Decision Log

2026-12-13 — Each exact read acquisition owns its immutable base and overlays through a retained state, plus a reference to each intervening table of touched keys. A query cannot observe later commits. Explicit rebuild holds protect the history needed to replay a scan. Active preparations borrow event rows before dispatch and keep them until completion. Separate physical charges from the unapplied work counter so readers can consume memory without blocking writer admission indefinitely.

## Context and Orientation

The production package is `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/`. Tests live in the corresponding `src/test/java` package. TripleStore stages a seal before native commit and confirms it before exposing its revision. AdjacencyCommitLog holds confirmed revisions above its floor through its head. A seal creates a delta of change events plus a sorted table of keys for which reads must use LMDB. AdjacencyApplier publishes immutable states, each containing a base and newer generations of changes. A snapshot newer than the applied revision needs every intervening touched-key table to decline affected rows safely.

## Plan of Work

First reproduce the held reader in AdjacencyApplierModelTest. Capture the failed report, then check gap-before-seal, retained table accounting and the public iterator. Verify the same tests after implementation.

Next detach rows in AdjacencyCommitLog as soon as the final consumer finishes. Treat retirement as terminal even for delayed seals. Split each table's actual primitive array capacity from LmdbDirectAdjacencyCommitDelta's existing sealing reservation. Count each table once across readers and the log. Preserve metadata, parent limits and safe failure cleanup.

In AdjacencyApplier.acquire retain a single publication and acquire tables in order. On lost ownership clean up partial references, retry a changed publication at the original snapshot, or decline safely. AdjacencyAcquisition and LmdbAdjacencyReadView release the projection and table leases at final close. Pin preparation inputs, including coalesced deltas, and guard rebuild replay. Discard superseded results before handling failure. Trim through the minimum of head, applied revision and the oldest build hold. Keep old base ownership and the applier idle handoff intact.

Finally exercise shutdown, gap recovery, replay, stale outcomes, projection failure, reader sharing, budget pressure, coalescing and both preparation modes. Compare independent expected rows and touched keys at every model step. Update the lifecycle guide and report bounded diagnostics.

## Concrete Steps

Run from the repository root with Java 25 or later. Keep the initial install output in maven-build.log, preserve initial evidence before later runs, and use focused verification.

    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install
    python3 .codex/skills/mvnf/scripts/mvnf.py 'AdjacencyApplierModelTest#heldExactViewDoesNotPinLaterCommits' --module core/sail/lmdb --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs -- -DskipITs -Dtest=AdjacencyCommitLogMirrorsDataRevisionTest,AdjacencyCommitLogNotificationTest,AdjacencyApplierModelTest,AdjacencyApplierEagerFoldTest,LmdbAdjacencyApplierCutoverTest,LmdbDirectAdjacencyCommitTest,LmdbAdjacencyFoldMemoryPressureTest,LmdbDirectAdjacencyCommitDeltaCaptureTest,LmdbDirectAdjacencyCommitDeltaSortTest,LmdbAdjacencyMemoryAccountTest,AdjacencyApplierShutdownTest,AdjacencyApplierIdleTest,AdjacencyApplierCommitterTest,LmdbAdjacencyHeapRetentionTest,LmdbDirectAdjacencyBuildInterleavingTest,LmdbDirectAdjacencyRecoveryTest,LmdbDirectAdjacencyConcurrencyStressTest,LmdbDirectAdjacencySnapshotTest,LmdbCommitAtomicityTest,LmdbDirectAdjacencyRowResolutionTest,LmdbDirectAdjacencyEagerFoldQueryTest

## Validation and Acceptance

Expect the first test to fail on the former floor assertion and pass after the change. Run the existing focused commit, recovery, pressure, snapshot, interleaving and idle tests. Preserve the model's exhaustive and randomized schedules. Require zero leaks at final release and exact old and new snapshots.

Repeat in an isolated Java 25 G1 JVM with 1 GiB heap, four processors, synchronous PREFER, spoc,posc,ospc. Seed 16,000 subjects and 20 objects. Commit one new object per subject in each of 20 SERIALIZABLE writes spaced 750 ms apart. Compare unheld and pinned runs, holding revision 5 after write four. After write 20 expect four and twenty objects respectively for an old and a fresh sentinel query, floor and head 21, and no later log payloads. Reopen with adjacency disabled and verify all 320,000 inserted statements exactly once. Keep GC measurements outside permanent unit tests.

## Idempotence and Recovery

Run each test in a fresh store. Preserve unrelated workspace changes, previous logs and the initial red evidence. If a derived allocation fails, preserve the authoritative commit and decline using the existing gap and rebuild path. No storage migration is required.

## Interfaces and Dependencies

Use package-private AdjacencyPending.tryRetain(), release() and logReleased() for shared table ownership. Use LmdbAdjacencyMemoryAccount.Charge.split and the existing shared charge implementation. No external dependency or public API change.

## Outcomes & Retrospective

The focused model failure showed floor 1 instead of 4. The second pre-change run had 13 failures out of 16 checks. The public iterator pinned floor 1 at head 5, the 34-byte table was charged zero, a late seal changed OVERFLOWED to DELTA, and cancelled capture leaked 16,960 charged bytes. See initial-evidence.txt and the retained Maven logs.

The diagnostic replay establishes a mechanism for retention. Attribution to the original large import still requires evidence of its isolation level, active capture, retained readers and build holds. A first NONE import into an empty store can defer adjacency maintenance.

Revision 1, 2026-12-13 — Record the initial investigation and test-first implementation sequence.

Revision 2, 2026-12-13 — All 17 focused reproduction and accounting checks passed. Review identified two refinements. Detach closed views from the owner's callback as well as the projection. Validate a rebuild pin against the last failed revision of a coalesced run so a scan cannot recover only part of a gap.

Revision 3, 2026-12-13 — The broader run detected a simulated second writer replacing the harness's staged future before the log rejected its commit. Defer the simulated write until the writer slot is available, register the future only after staging succeeds, and check every sealed owner after shutdown. The revised model exercised 89,664 exhaustive schedules and 2,300 randomized seeds. Both successful and failed builds released their holds without another commit. The Java 25 focused run passed 225 tests across 21 classes, including all 24 model cases, without failures, errors or skips. The verify log is `logs/mvnf/20261213-144638-verify.log`.

Revision 4, 2026-12-13 — The matched Temurin 25.0.1 replay used the baseline and the verified candidate JAR with the same dependencies. With an exact view held, whole-JVM heap after GC at write 20 fell from 35.57 to 18.93 MiB. Closing the view left 17.93 MiB on the candidate. Unheld runs measured 17.88 and 17.93 MiB respectively. The log advanced from 5/21 to 21/21 with zero later records retained. Across the 20 pinned transactions, time inside commit calls totaled 963.1 ms on the baseline and 855.7 ms on the candidate. Median exact acquisition and close measured 24.3 and 24.8 ns respectively. A single timed writer replay per case cannot establish a throughput improvement.

In a separate replay, pause application just before write four. Wait for the seal, capture two exact views at that revision, then resume. The changed row declines to the same LMDB snapshot and the untouched row stays directly available. At writes 4, 10 and 20, both readers shared one 544,000-byte charge, with the floor equal to the head. A single remaining reader still held the charge. Final release returned it to zero. All five runs met the 750 ms schedule and verified 320,000 statements on reopen.

Revision 5, 2026-12-13 — The sixth replay delayed publication after a rebuild scanned revision 5. At write 20 the log had 16 sealed revisions in its backlog, with 8,448,000 logical bytes and 17,358,848 bytes charged to PENDING. Consuming the candidate and resuming application without another write advanced the floor and applied revision to 21. All remaining log payloads and charges disappeared. Live heap fell from 34.62 to 18.03 MiB, and the reopen check verified all 320,000 statements. This replay includes paused application. The separate model tests isolate a build hold while application continues.

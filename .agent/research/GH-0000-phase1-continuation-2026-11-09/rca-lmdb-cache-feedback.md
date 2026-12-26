# RCA: LMDB plan-cache and feedback reds (qualification 2026-11-09)

Scope: the 10 red cases in four groups from `qualify-03-lmdb-phase1-affected` and `qualify-05-lmdb-feedback`.
Repository state: working tree on `GH-0000-lmdb-predicate-guarantees` (HEAD 4ab0c09438 plus uncommitted work).
Nothing in the repository was edited, formatted, staged or reverted.

All experiments ran in my own Maven workspace `rca-lmdb-cache-20261109` or in a jshell JVM that used that
workspace's built test classpath. Scratch artifacts are in
`/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/rca-lmdb-alloc/`
(`cp.txt` holds the classpath, `run*.out` the mvnf consoles, `exp2-80471.jfr` the JFR recording, `alloc.txt` its
allocation samples).

Note on core citations: the only file cited from `core/queryalgebra/evaluation` is `PackedProviderIdentityBudget`.
Its citations are by method: `tryRetain(PackedProviderCacheIdentity, long)`, its refusal condition
`additional > limit - bytes - reservedBytes`, and the constants `ROOT_BYTES` and `NODE_BYTES`. Line numbers were
re-checked after the coordinator's notice (43, 73, 24, 25). Another agent is editing that module, so they may move.
I started no build after that notice. All run evidence predates it.

Labels: **[verified-run]** means confirmed by running code. **[verified-read]** means confirmed by reading code.
**[inferred]** means a reasoned conclusion that was not executed.

| Group | Tests | Verdict | Where the fix goes |
|---|---|---|---|
| 1 | `LmdbPipelinePlanCacheTest.planThatFitsAggregateDecisionBudget...` | (b) Outdated test fixture | Test only |
| 2 | 3 × `LmdbOperatorFeedbackStatsTest.failedReset*` | (a) Real bug: fail-closed reset was never implemented | `LmdbOperatorFeedbackStats.reset()` and readers |
| 3 | `LmdbRuntimeFeedbackTargetTest.preboundOpenClose...AllocateNoLearningObjects` | (a) Real per-operation allocation that escape analysis sometimes hides | `LmdbOperatorFeedbackStats.publish` |
| 4 | 5 × `LmdbGenericPreparedFilterReadScopeTest` | (b) Test fixture race with startup background maintenance. The production NaN fix is already in place. | Test `setUp` |

---

## Group 1: `planThatFitsAggregateDecisionBudgetIsNotRejectedByRoutingSegmentShare`

**Invariant.** Routing segments must not split the store-owned decision budget. A plan that a one-segment cache
would cache under budget B must also be cached by a cache with several segments under the same B.

### Causal chain [verified-run, jshell replay against the current build]

1. The measuring cache (1 segment, 1 MB) publishes the entry. `retainedBytes()` returns **25,972**.
   This is `publicationBytes`: 512 + 2·source + template, plus the `ProviderRetainedMemory` model of the template,
   dependencies, family key and exact key. A 1 MB cache publishing `_anon_2` also gives 25,972, so the measured and
   cold entries are the same size.
2. The cold call on the segmented cache runs `LmdbPipelinePlanCache.getOrComputePlan`. Lines 177–179 send it to
   `decisionCache.tryRetainTransientIdentity(context.inputIdentity())`, which is
   `LmdbPlanDecisionCache.java:1291–1295`. That calls `pendingProviderIdentities.tryRetain(identity, retainedBytes)`,
   whose budget limit is `maximumRetainedBytes` (`:1277`).
3. `PackedProviderIdentityBudget.tryRetain` (`PackedProviderIdentityBudget.java:43–73`) charges the input-identity
   graph differently from the publication model:
   `128 (ROOT_BYTES) + 16·objects + Σ(64 (NODE_BYTES) + modeledBytes)`.
   - Measured graph: 177 objects and 12,088 modeled bytes.
   - Reservation: 128 + 80·177 + 12,088 = **26,376 bytes**.
   - Because 26,376 > 25,972 − 0 − 0, the check at line 73 refuses the reservation. Then `bypass = true` (`:179`)
     and the cold query is computed uncached (`:191–192`).
4. Because of the bypass, `publish`, `publishDecision` and `publishBuildLocked` never run. After the cold call:
   `misses = 0`, `publications = 0`, `stalePublications = 0`, `families = 0`. The hot query misses and planning runs
   twice.

**Refuted hypotheses.**
- The `pendingProviderIdentities.bytes()` term at `LmdbPlanDecisionCache.java:1430` is not the cause. Publication is
  never reached, and when it is reached the transient reservation has already been released at
  `LmdbPipelinePlanCache.java:281`, so pending is 0.
- The stale-evidence check and `publicationBytes > max` at `:1376` are also not the cause.

**Segmentation is irrelevant [verified-run].** Hot-hit results by budget, identical for 1 and 2 segments:

| Budget | 1 segment | 2 segments |
|---|---|---|
| 25,972 | miss | miss |
| 25,973 | miss | miss |
| 26,375 | miss | miss |
| 26,376 | hit, retained 25,972 | hit, retained 25,972 |

**History [verified-read].**
- The test dates from cf33557fc0 (2026-08-25).
- The transient-identity admission was added later, in 89e3e9c0e7 (2026-10-23, "repair: reconcile develop with
  LMDB execution contracts"). Blame covers `LmdbPipelinePlanCache.java:177–178` and `LmdbPlanDecisionCache.java:1291–1295, 1430`.
- The roadmap's "line 359 hot-hit assertion, deeper cause unestablished" is this same mechanism.

### Verdict: (b) outdated test

The obsolete assumption is that a cold publish never needs more budget than the steady-state `retainedBytes()`.
Since the transient-identity admission was added, the peak demand of a cold publish is
`max(publicationBytes, transient reservation)`. The reservation includes the budget's own per-object bookkeeping and
is released before the final charge, so the two never coexist. Production is consistent with the surviving
invariant: it treats 1 and 2 segments identically at every budget.

### Fix spec (test only)

Keep the measuring step. Replace the exact-fit budget with one that holds in aggregate but would fail if it were
split in half, and add a one-segment control:

```java
long budget = 2L * exactEntryBytes - 1L;            // a 2-way split leaves each share < exactEntryBytes
assertTrue(budget / 2L < exactEntryBytes, "a partitioned share could not hold the entry");
for (int segments : new int[] { 1, 2 }) {
    LmdbPipelinePlanCache cache = new LmdbPipelinePlanCache(8, segments, budget);
    try {
        // cold _anon_2, hot _anon_3 as now
        assertFalse(cold.cacheHit());
        assertTrue(hot.cacheHit(), "routing segments must not partition the store-owned decision budget");
        assertEquals(1, computations.get());
        assertEquals(exactEntryBytes, cache.retainedBytes());
    } finally {
        cache.close();
    }
}
```

This works because 2·25,972 − 1 = 51,943 ≥ 26,376. It stays valid as long as the reservation overhead is less than
the entry size.

**Optional production alternative (not recommended as the fix for this red).** If the owner wants a plan whose
steady-state size fits exactly to always be admitted, make flight admission charge the same model as publication
(`ProviderRetainedMemory`) instead of `PackedProviderIdentityBudget`'s 80 B/object bookkeeping. That is a
budget-policy change, not a regression repair.

**Risk.** None to production. The other 17 `LmdbPipelinePlanCacheTest` cases use 1 MB budgets (or `1L` for the
oversized case) and are unaffected.

---

## Group 2: `LmdbOperatorFeedbackStatsTest.failedReset*` (3 cases)

**Invariant.** A reset whose availability transition fails, here because the reset observer throws, must leave the
operator-feedback provider fail-closed until a later successful reset:
- the planning revision advances, so cached plans stop trusting the provider;
- retained exact facts and typed semi/anti evidence are withheld;
- targets resolved before the failure cannot publish.

The original throwable is still the one rethrown.

### Causal chain [verified-read and verified-run]

`LmdbOperatorFeedbackStats.reset()` (`LmdbOperatorFeedbackStats.java:841–878`):
- calls `observer.learnedStateReset()` first (`:842–845`);
- only then runs `runtimeTargetGeneration++` (`:846`), the clears, and `feedbackEpoch++`.

When the observer throws, nothing after it runs:
- `planningRevision()` returns `feedbackEpoch` (`:2529`), which has not moved. This is assertion 1 at test line 1132.
- `exactCardinalityFact(String)` (`:2062`) is gated only by the property switch and the stamp, so the fact is still
  served. This is assertion 2 at line 1132.
- `typedSemiAntiDistinctEstimate` (`:1554`) has no gate, so the retained estimate is returned (test line 1185).
- An already-open target still carries the old generation, so `publishInScope`'s check
  `destination.generation != runtimeTargetGeneration` (`:653`) accepts it and it publishes (test line 1233).

There is no "unavailable" state anywhere in the class. `grep unavailable` hits only log text.

**History [verified-read].**
- The tests were added in 4b2a72bc4c (2026-11-04). That commit's only production change to this class was the
  `loadPriorOwnerOperatorEvidence` constructor flag. The fail-closed behaviour was never implemented.
- The working tree does not modify `LmdbOperatorFeedbackStats`, so these reds are not from phase 1. They match the
  earlier counterfactual exactly.

**The same root cause spans a wider family [verified-run, my workspace, 14 of 16 red].**
- `LmdbFilterSelectivityStatsEvidencePolicyTest.failedResetWithdrawsAlreadyIssuedFilterFeedbackLease`
- `LmdbFilterSamplingSafetyTest.{cachedFilterReadRacingFailedReset..., liveSampleRacingFailedReset...}`
- `LmdbPostCommitLearnedStateRecoveryTest.{resetObserverFailureLeavesARealPublishedProviderUncleared, filterResetObserverFailureFailsClosedUntilSuccessfulReset, failedFilterResetWithholdsActualColdSynopsisUntilReconciled}`

`LmdbFilterSelectivityStats.reset()` (`:318–356`) has the identical "observer first" shape.

Separate reds in the same run, not this root cause and needing their own triage:
- `LmdbPostCommitLearnedStateRecoveryTest.{postCommitNativeBarrierFailure..., partialPostCommitFailure...[1,2]}`
  (receipt settlement)
- both `LmdbPostCommitLearnedStateFailureTest` cases ("precondition: learned services are enabled": the field
  lookup returns null)

### Verdict: (a) real bug, a missing production feature

The roadmap theme ("providers must become unavailable after a failed reset") and the sibling tests'
messages agree on the design:
- "a later successful reset reconciles the provider";
- "failed reset withdraws learned snapshots but retains independent native probes".

### Fix spec: `LmdbOperatorFeedbackStats`

1. Add `private boolean learnedStateUnavailable;`, guarded by the instance monitor.
2. Wrap `reset()` so that any abrupt exit fails closed and the original throwable propagates unchanged:
   ```java
   synchronized void reset() {
       boolean completed = false;
       try {
           // existing body, unchanged in order (observer first, then clears). Every normal exit,
           // including the early "no evidence" return, sets learnedStateUnavailable = false and
           // completed = true.
       } finally {
           if (!completed) {
               learnedStateUnavailable = true;   // fail closed until a later successful reset
               runtimeTargetGeneration++;        // withdraw already-issued targets and leases
               feedbackEpoch++;                  // invalidate cached planning artifacts
           }
       }
   }
   ```
   Do not catch and rethrow. The test asserts the identity of the injected `AssertionError`.
3. Gate the readers. Fold the flag into `adaptiveEvidenceAllowed()` (`:4267`): `return !learnedStateUnavailable && supplier...`.
   That covers `resolveRuntimeFeedbackTarget`, which returns `NO_OP` for new targets, plus `evidence(...)` and most
   accessors. Add explicit checks where `adaptiveEvidenceAllowed()` is not consulted today:
   - `exactCardinalityFact(String)` (`:2062`) returns NaN;
   - `typedSemiAntiDistinctEstimate` (`:1554`) returns null;
   - `publishInScope` (`:653`) returns false;
   - any other public getter that reads `learnedByOperator`, `semiAntiBySurface`, `planCandidates`,
     `leoSurfaceStats` or the lifecycle maps without going through `adaptiveEvidenceAllowed()`. Audit with
     `grep -n "synchronized .*(" LmdbOperatorFeedbackStats.java`.
4. Persistence: while unavailable, `persistIfDirty()` (`:2723`) must not write the retained, uncleared state. Skip
   the write. The next successful reset already sets `dirty` and persists the empty state.
5. Apply the same pattern to `LmdbFilterSelectivityStats.reset()` and its readers and leases (`recordRuntimeFeedback`,
   the sampled cache, the cold synopsis) to clear the sibling family. Its tests require that independent native
   probes such as `isExactBoundedFilterZero` stay available, so do not gate those.

**Risk to green tests.** The successful-reset path is unchanged. `LmdbMappedOperatorLearningContextTest`,
`LmdbPhysicalEventPublicationTest` and `LmdbRuntimeFeedbackTargetTest` never reset with a throwing observer
(grep shows only `LmdbOperatorFeedbackStatsTest:2097`, which uses a successful `reloaded.reset()`).
`LmdbPostCommitLearnedStateFailureTest` expects only that a reset happens, which stays true.

---

## Group 3: `LmdbRuntimeFeedbackTargetTest.preboundOpenCloseAndRootPublicationAllocateNoLearningObjects`

**Invariant.** For a prebound target, open, close, direct-cell publication, lifecycle verification and lease
release allocate nothing per operation.

### Findings [verified-run]

- 98,304 = 4,096 × 24 bytes exactly: one 24-byte object per measured iteration. The same number appeared in
  `green-43` and `qualify-05`, and again in my co-located rerun.
- **Isolated** (`-Dtest=...#prebound...`): passes (0 bytes).
- **Co-located** with `LmdbMappedOperatorLearningContextTest` in one fork (`-DforkCount=1`): fails with exactly
  98,304. In both qualification runs, fork 2 ran `LmdbMemoizedPriceClosureTest`, `LmdbOperatorFeedbackStatsTest`,
  `LmdbMappedOperatorLearningContextTest` and others before this class.
- **Co-located with JFR enabled**: passes. JIT timing changed.
- **Isolated with `-XX:-DoEscapeAnalysis`**: fails with **exactly 98,304**. This proves the bytecode allocates one
  24-byte object per iteration, and that the isolated green depends only on C2 escape analysis.
- JFR allocation samples inside the test's warm-up loop identify the object as
  `LmdbOperatorFeedbackStats$$Lambda` allocated at **`LmdbOperatorFeedbackStats.java:640`**:
  ```java
  destination.publication.publish(() -> {
      if (publishInScope(destination, observation)) {
          destination.publicationCount++;
      }
  });
  ```
  The lambda captures `this`, `destination` and `observation`: 12 header bytes + 3 × 4 = 24 bytes.
  The stack is `publish ← BoundRuntimeFeedbackDestination.publish:832 ← RuntimeFeedbackAccumulator.publish:245 ← LmdbDelegatingFeedbackTarget.publish:90 ← publishRuntimeFeedbackTargetsInScope:493`.
  No other allocation appears on the open/close/publish path.
- Mechanism [inferred, consistent with every run above]: `LmdbFeedbackReadAuthority.Publication.publish` is a
  shared default method whose `operation.run()` call site sees many `Runnable` and `Publication` types once other
  feedback paths have run in the JVM. C2 then cannot inline it, the lambda escapes, and it is materialized. Isolated,
  the site stays monomorphic (`UNRESTRICTED`) and the object is scalar-replaced. Production resembles the polluted
  case.
- History: blame dates line 640 to merge a9b477c32a (2026-10-28), which added the read-authority publication fence.
  The test is from 4b653f620f (2026-08-06). The publication fence introduced the regression, and escape analysis
  hid it in isolated runs.

### Verdict: (a) real bug

The allocation is real and per operation, not noise from TLAB, class loading or warm-up. Its visibility depends on
the JIT.

### Fix spec: `LmdbOperatorFeedbackStats`

Remove the capturing lambda without changing publication semantics:
- Make `BoundRuntimeFeedbackDestination` (`:771`) also `implements Runnable`.
- Add `private InvocationAggregateView pendingObservation;`.
- `run()`:
  `InvocationAggregateView o = pendingObservation; pendingObservation = null; if (owner.publishInScope(this, o)) publicationCount++;`
- In `publish(destination, observation)` (`:633–649`):
  `destination.pendingObservation = observation; try { destination.publication.publish(destination); } finally { destination.pendingObservation = null; ... }`

This is safe because:
- `publish` is `synchronized` on the owner;
- every `Publication.publish` implementation runs the callback synchronously on the caller's thread: the default at
  `LmdbFeedbackReadAuthority.java:30–34`, `LmdbEvaluationStatistics.java:241–247`, and
  `LmdbFeedbackReadAuthority.publish(BooleanSupplier, Runnable)` at `:98–120`.

Optional, for production-path allocation (not exercised by this test): `LmdbEvaluationStatistics.java:244` allocates
`this::stillBound` on every publish. Pre-bind it once as a field of the anonymous `Publication`.

**Verification commands.** The isolated test with
`"-Drdf4j.lmdb.test.maxHeap=4G -XX:-DoEscapeAnalysis" -DforkCount=1` must report raw=0. That is a deterministic,
bytecode-level check. Also run the co-located selection
`-Dtest=LmdbMappedOperatorLearningContextTest,LmdbRuntimeFeedbackTargetTest#prebound... -DforkCount=1`.

**Risk.** Behaviour is the same, so `LmdbPhysicalEventPublicationTest` and `LmdbMappedOperatorLearningContextTest`
are unaffected. Publication order and the generation and authority checks are unchanged.

Do not weaken the test, warm it differently, or isolate its fork.

---

## Group 4: `LmdbGenericPreparedFilterReadScopeTest` (5 cases)

**Invariants.**
- A qualified prepared filter census is learned from an authenticated, unmodified source read.
- A different input/effect surface cannot borrow that census.
- A raw parser tree alone does not authorize graph scope.
- The generic filter outcome contract carries no invented objective price (NaN).

### Causal chain

**[verified-read]** All five failures share one proximate cause: `LmdbFilterOutcomeFeedbackDescriptor.withReadIdentity`
(`:217–257`) returns null, because the test's read is no longer current. The checks that can fail are:
- `transaction.snapshotRevision() != dataEpoch`, or
- `!plane.owner().isCurrentForPhysicalCost()`, which is `ReadView.isCurrentForStatistics()` at
  `LmdbSailStore.java:4960–4966`. It requires an even publication version that has not changed since the read was
  captured.

How each test fails when that happens:
- `captureSource` returns null, so no contract is attached. This is `generic...` at line 97 ("actual not to be null").
- Learned feedback is not admitted, so `learnedFilterSelectivity().size()` is 0. This is `train:229` for `factory`
  and `nullable`.
- `readIdentity(...)` is null. This is line 126 for Surface[1] and [4].

**[verified-run]** What makes the read non-current is startup background maintenance that overlaps the test. The
test's `setUp` opens a fresh store, commits 128 rows, and then the test immediately opens a SNAPSHOT_READ.
- The qualify-05 stdout shows `LmdbStore-PostReady` interrupted at teardown in **every** case. It was inside
  deferred RDF-term-domain publication (`initializeDeferredRdfTermDomains`, which publishes plus
  `markPublicationChanged`, at `LmdbSailStore.java:7870–7912`), so it overlapped each test.
- Replaying the unmodified test methods by reflection (fresh store per call, real `setUp`/`tearDown`) gives:

| Wait after `setUp` | Failures |
|---|---|
| None | 9 of 35 (6 of 7 in a cold JVM; the failing set varies, including `assertLearned` → HEURISTIC) |
| `LmdbTestUtil.awaitPostReadyInitialization` only | 1 of 35 (`factory`, `train:229`) |
| `LmdbTestUtil.awaitBackgroundMaintenance` (post-ready plus index builds and auxiliary work) | **0 of 42**, including the first round in a cold JVM |

**[verified-read]** `genericFilterOutcomeFeedbackDoesNotInventAnObjectivePrice` is new in the working tree. Its
intended production fix is **fully landed**:
- `LmdbEvaluationFilterServices.java:100` now builds the FILTER contract with `Double.NaN` objective bounds
  (previously 0.0);
- `LmdbMappedFrontierLearningSession.java:444` no longer falls back to `workRows` or 0.

The red-44 failure ("expected NaN but was 0.0") was the real bug. The current failure ("actual not to be null") is
only the race. The test passes in every quiescent replay.

### Verdict: (b) test fixture defect, a race with startup maintenance

Production deliberately fails closed: a read that overlaps a backing-store publication cannot certify a statistics
census. The tests assume a quiescent store after `init` and commit, which is false under the current startup
design. Nothing is missing in production for these five cases.

### Fix spec (test only)

In `setUp()`, after `connection.commit()` closes:
- call `LmdbTestUtil.awaitBackgroundMaintenance(store, 30, TimeUnit.SECONDS);`
- declare `throws Exception`.

Do not use `awaitPostReadyInitialization` alone; it was insufficient in 1 of 35 replays. This matches the
quiescence helper's documented purpose and its use in 148 other LMDB tests.

Optional production follow-up, not required for green: decide whether maintenance-only publications such as
deferred term-domain publication or index builds should keep a concurrent read "current" for filter-census
authentication. Today they withhold feedback for queries that overlap startup. That is safe, but it loses learning.

**Risk.** Test-only. Cases [2] and [3], and the other classes, are unaffected.

---

## Commands used (reproducible)

- Isolated allocation test (pass):
  `python3 .codex/skills/mvnf/scripts/mvnf.py --no-offline --workspace rca-lmdb-cache-20261109 core/sail/lmdb --retain-logs -- '-Dtest=LmdbRuntimeFeedbackTargetTest#preboundOpenCloseAndRootPublicationAllocateNoLearningObjects' -DskipITs -Dimpsort.skip=true -DskipFrontend=true`
- Co-located (red, 98,304): the same with
  `'-Dtest=LmdbMappedOperatorLearningContextTest,LmdbRuntimeFeedbackTargetTest#prebound...' -DforkCount=1`
- Co-located with JFR (green): add `"-Drdf4j.lmdb.test.maxHeap=4G -XX:StartFlightRecording:filename=...,settings=profile"`.
- Isolated without escape analysis (red, 98,304): `"-Drdf4j.lmdb.test.maxHeap=4G -XX:-DoEscapeAnalysis" -DforkCount=1`.
- Failed-reset family (14 of 16 red):
  `-Dtest=LmdbOperatorFeedbackStatsTest#failedReset*(3),LmdbFilterSelectivityStatsEvidencePolicyTest#failedResetWithdraws...,LmdbPostCommitLearnedStateRecoveryTest,LmdbFilterSamplingSafetyTest#...RacingFailedReset...(2),LmdbPostCommitLearnedStateFailureTest`
- Groups 1 and 4: `jshell --execution local --class-path "$(cat cp.txt)"` with reflection over the package-private
  classes and the unmodified test methods. The exact scripts are in this session's transcript. They only construct
  caches and stores under the scratchpad directory.

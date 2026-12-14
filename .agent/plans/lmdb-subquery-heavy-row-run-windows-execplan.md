# Split a heavy subquery row's adjacency run across parallel aggregate workers

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.

## Purpose / Big Picture

The LMDB store's native query engine can evaluate a grouped aggregate in parallel. When the root of the parallel plan is a bounded subquery, for example

    SELECT ?t ?label (SAMPLE(?s) AS ?ex) WHERE {
      { SELECT DISTINCT ?t WHERE { ?s0 a ?t . FILTER(STRSTARTS(STR(?t), "http://example.org/ontology/")) } LIMIT 60 }
      ?s a ?t .
      OPTIONAL { ?t rdfs:label ?label }
    } GROUP BY ?t ?label

the engine materialises the subquery's rows (here: up to 60 type IRIs) and hands groups of those rows to worker threads. Each worker joins its types to `?s a ?t` and aggregates. If one type has most of the instances (in a real deployment one type held about 470 million of 471 million joined rows), the worker that receives that one subquery row does nearly all the work and every other worker idles. Earlier commits on this branch made the work unit one subquery row and weighted rows by their size, but a single subquery row is still indivisible.

After this change, a subquery row whose downstream adjacency run is heavier than one worker's fair share is split into several windows over that run, and different workers process different windows. Partial aggregates for the same group are merged by the existing parallel reduction. A user sees the query above finish several times faster on a multi-core machine when one type dominates, with identical results. A developer can see it in the Telemetry explain: the metric `nativeIrParallelPhysicalWorkPerWorkerActual` shows the heavy type's rows spread over several workers instead of one.

## Progress

- [x] (2026-12-14) Research and plan written (Opus). Facts below were verified in the code at commit 8b8f1e0082.
- [x] (2026-12-14) Milestone 1 (prototype): recorded the adjacency-view methods the parallel worker calls (find, size, copyNeighbors, openBoundRunCursor); `RunWindowView` written in `LmdbNativeKernelPartitions.java`; `LmdbNativeRunWindowViewTest` (7 tests) passes. Promoted.
- [x] (2026-12-14) Milestone 2: `LmdbNativeParallelSubqueryHeavyRowSplitTest` written; red before production change: 3 of 3 failed with max per-worker rows / total = 200000/205900 = 0.971 (evidence in `initial-evidence-heavy-row-split.txt`).
- [x] (2026-12-14) Milestone 3: `prepareSubquery` emits run-window morsels for the heavy row; `Morsel.views` installs `RunWindowView`; ordinal = row * 2^20 + window index. Green: 3 of 3 pass, per-worker rows 25000,25000,27700,25000,28200,25000,25000,25000 (max/total about 0.14). Pure `runWindows` and `alignRunWindows` covered by `LmdbNativeRunWindowPlannerTest`.
- [x] (2026-12-14) Milestone 4 (part): cancellation test `LmdbNativeHeavyRowWindowCancellationTest` and compiled-tier test in the heavy-row test pass.
- [x] (2026-12-14) Milestone 4 (rest): guard suites green (537 tests, 0 failures, 0 errors), slow spike measured, Outcomes written. Files formatted with spotless.

## Surprises & Discoveries

- Observation: with equal-count subquery ranges, one giant type put 99.8% of joined rows on one worker at 2, 8 and 16 workers, while the same data without a subquery root (page windows over the `?s a ?t` adjacency) scaled about 6.3x at 8 workers.
  Evidence: `LmdbNativeSubqueryPartitionImbalanceSpikeTest` output (3M-row giant, 60 types): heaviest worker 3,000,600 of 3,005,900 rows at 8 workers; flat query 27 ms at 8 workers against 170 ms serial.
- Observation: `PageWindowView` and `KeyWindowView` (in `LmdbNativeKernelPartitions.java`) override only `find`, `findBatch`, the run-level `RunView` methods and the key/page enumeration methods; batch methods such as `borrowRun`, `openFactorSource`, `fillFibers`, `openBoundRunCursor` fall back to interface defaults. Whether those defaults route through the overridden run-level methods must be confirmed in Milestone 1 before relying on it.

- Observation (Milestone 1): a temporary recorder wrapped every adjacency view of every subquery morsel in a reflection proxy that logged interface method names, and the forced parallel aggregate was run on a 60-type slice with one 20,000-row type, in both the interpreted and the (requested) Janino tier. Both runs recorded exactly: find/1, size/1, copyNeighbors/5 and openBoundRunCursor/0. The bound-run cursor returned by the interface default calls back into the same view, so it reaches find, size, neighborAt, contextAt, copyNeighbors, copyContexts, lowerBound, contextSpan, neighborInContextSpan, contextInContextSpan and copyContextSpan, and borrowRun (which stays false). `RunWindowView` overrides every one of these explicitly; borrow, factor-source, key-enumeration and page methods keep their unsupported defaults. The recorder and its scratch test were removed afterwards.
  Evidence: `core/sail/lmdb/target/run-window-recording-m1-evidence.txt`: INTERPRETED rows=60 methods={copyNeighbors/5=27611, find/1=27611, openBoundRunCursor/0=23, size/1=27611}; JANINO rows=60 methods=(same). The identical Janino counts suggest the requested compiled tier may have been served by the interpreter; Milestone 4 must verify the execution path explicitly.
- Observation (Milestone 1): run handles of `LmdbDirectNativeAdjacency` are stable packed tokens per key (`find` memoizes and `packHandle` is deterministic), so `RunWindowView` identifies the windowed run by comparing the handle it saw in `find(key)`; other handles read through unchanged.

- Observation (Milestone 3): the compiled tier (`irAggregateParallel`, Janino enabled synchronously) executes with run windows, but it does not publish `nativeIrParallelPhysicalWorkPerWorkerActual` (all zeros). The compiled-tier test therefore proves the split by `nativeIrParallelPartitionCountActual` (37 = 32 windows of the giant row + 5 other morsels, against about 5 without windows) and by at least four workers running morsels, plus result equality with the generic engine.
  Evidence: explain of the compiled run: `nativeExecutionPath=irAggregateParallel`, `nativeIrParallelPartitionCountActual=37`, `nativeIrParallelMorselsPerWorkerActual=0:4,1:4,2:8,3:4,4:3,5:4,6:4,7:6`.
- Observation (Milestone 3): kernels that fold runs of equal neighbors (aligned or distinct emission, enabled by `orderedInputsRequired`) must not see a group of equal neighbors split across windows. `alignRunWindows` therefore moves every inner cut forward past entries equal to the previous neighbor.
- Observation (Milestone 4): `LmdbNativeHeavyRowWindowCancellationTest` holds every worker at its start with a worker-scope hook until the 1 second query deadline has passed, then releases them; the query fails with `QueryInterruptedException` within seconds, every worker scope closes, and a fresh reservation of all workers is granted.

## Decision Log

- Decision: split the heavy row's run with a view wrapper (a "run window") installed per morsel, rather than rewriting the kernel so that the adjacency becomes the parallel root.
  Rationale: `Morsel.views(...)` in `LmdbNativeComposedKernelPartitions.java` already swaps adjacency views per morsel for other morsel kinds, the kernel and its lowering stay unchanged, and the change is additive. Re-rooting the plan on the adjacency would change lowering and the IR, and would scan types the subquery did not select.
  Date/Author: 2026-12-14, Opus (planning).
- Decision: only rows already marked `heavy` by `planSubqueryMorsels` (weight greater than total / workers) are split; each is cut into ceil(weight / target) windows where target = total / (workers * 16), capped at workers * 4 windows per row.
  Rationale: rows lighter than a worker's share are already balanced by weighted packing; the cap bounds per-window kernel setup cost.
  Date/Author: 2026-12-14, Opus (planning).

- Decision: the row-kernel driver (`LmdbNativeParallelKernelRows.java`) requests unsplit morsels (`prepareSubquery(..., splitHeavyRows = false)`); only the aggregate driver splits.
  Rationale: the rows driver can hand its morsels to a rank/stable-order consumer that expects contiguous input per worker, and the plan is about grouped aggregates; keeping it unsplit preserves its exact prior behavior.
  Date/Author: 2026-12-14, implementer.
- Decision: a heavy row is split only when exactly one kernel node (terminal included) reads the probed adjacency index; counted with a `Requirements` subclass over `visitNodes`.
  Rationale: `RunWindowView` windows the key's run for every reader of that adjacency, so a second reader (for example another probe on the same key) would silently see only the window.
  Date/Author: 2026-12-14, implementer.
- Decision: `RunWindowView` identifies the windowed run by the handle returned by `find(key)` and overrides every offset-taking method plus `find`/`findBatch`/`runsNeighborOrdered`; borrowed-slice, factor-source, key-enumeration and page capabilities stay unsupported so callers use the offset-based methods.
  Rationale: Milestone 1 recording; handles are stable per key.
  Date/Author: 2026-12-14, implementer.

## Outcomes & Retrospective

Achieved: a heavy subquery row is cut into up to workers*4 run windows (32 at 8 workers) by the aggregate driver, so the giant type's rows spread over all workers. Red/green: max per-worker rows / total 0.971 before, about 0.13-0.15 after (per worker 25000,25000,27700,25000,28200,25000,25000,25000). Slow spike prodGiant labelFiltered-L60 (3M giant, 8 workers): parallel warm 43-45 ms (baseline 230-250 ms); serial irAggregateInterpreted 357 ms and nestedLoop 322 ms unchanged. The guard sweep (all non-slow *Parallel*Test except ParallelismBenchmarkTest plus the named suites) passed 537 tests with 0 failures; the earlier same-day sweep had 536 reports (counts differ slightly because stale report files vary). Remaining: the auto strategy still picks the serial path for labelFiltered-L60 (357 ms) because of the cost model, which this plan does not touch; the compiled tier does not publish per-worker physical work, so its balance is proven by morsel count; the rows driver does not split heavy rows.

## Context and Orientation

All production paths below are under `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/` unless stated otherwise.

An "adjacency" (Java type `NativeLmdbQuerySource.NativeAdjacency`, declared around line 1500 of `NativeLmdbQuerySource.java`) is an in-memory or LMDB-backed index for one constant predicate in one direction. For `rdf:type` read object-to-subject, the key is a type id and the "run" for that key is the list of subject ids that have that type. `find(key)` returns an opaque run handle (or a negative value when the key is absent, or `NativeAdjacency.NOT_COVERED` when the view cannot answer); `size(handle)` is the run length; `neighborAt(handle, offset)`, `contextAt(handle, offset)`, `copyNeighbors`, `copyContexts`, `lowerBound`, `contextSpan`, `neighborInContextSpan`, `contextInContextSpan`, `copyContextSpan` read the run by offset. These run-level methods come from the `RunView` interface (`NativeLmdbQuerySource.java` around line 1027). `NativeAdjacency` adds batch and enumeration methods with default implementations (`findBatch`, `borrowRun`, `borrowNeighbors`, `supportsBorrowedNeighbors`, `openFactorSource`, `openBoundRunCursor`, `fillFibers`, key enumeration, page cursors).

A "kernel" is the compiled or interpreted pipeline that evaluates the query body for a worker. Its nodes are in `LmdbNativeKernelIr` (for example `Probe`, which looks up an adjacency run by a key taken from a column, and `PlanRows`, which pulls rows from a nested plan such as the subquery). Kernels run either in `LmdbNativeKernelInterpreter.java` (interpreted tier) or as Janino-generated classes (compiled tier). The strategies `irAggregateParallelInterpreted` and `irAggregateParallel` select the two tiers.

The parallel aggregate driver is `LmdbNativeParallelKernelAggregate.java`. For a subquery root it calls `LmdbNativeComposedKernelPartitions.prepareSubquery(...)`, which drains the subquery once into a `long[]` and returns a list of `Morsel` objects of kind `SUBQUERY`, each holding a `SubqueryRows` (a record with `from`, `to`, `producedMask`, `heavy`). Workers pull morsels from a shared `ConcurrentLinkedQueue<RootTask>` (around line 2138), so idle workers take the next morsel. For each morsel the worker rebinds the kernel: `Morsel.views(views)` may replace entries of the adjacency-view array, and `Morsel.restrictPlan(...)` replaces the subquery producer with that morsel's `SubqueryRows`. Each worker produces partial group results; the "canonical-group-partials" reduction merges them. Merges for COUNT/SUM/AVG are exact (`mergeNumeric`, `mergePartialChannel`), SAMPLE keeps the first non-null candidate (`mergeSample`), MIN/MAX keep the winner, DISTINCT aggregates merge id sets. Order-sensitive aggregates (GROUP_CONCAT and similar) set `orderedReplay`, which disables this parallel path entirely, so they never reach the code in this plan.

Since commit 8b8f1e0082, `prepareSubquery` computes per-row weights in the private method `subqueryWeights(...)`: it finds the single `Probe` whose key column is a subquery output column, opens that probe's adjacency view (`bindings.adjacencies[probe.adjacency]`, giving `predicate` and `bySubject`), and uses `size(find(key))` per row. The pure function `planSubqueryMorsels(long[] weights, int workers, int perWorker)` returns `SubqueryMorselGroup(from, to, weight, heavy)` records sorted heaviest first; `heavy` is true when a single row's weight exceeds total / workers. `Morsel.ordinal(queueIndex)` returns the morsel's first subquery row and is used as the partial-result ordinal in `RootTask` so the reduction keeps serial group order. `Morsel.heavySubqueryRow()` exposes the heavy flag.

Existing tests to imitate: `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbNativeParallelSubqueryMorselBalanceTest.java` (end-to-end balance with the per-worker metric, result equality with serial `irAggregateInterpreted`, `nestedLoop` and the generic engine, SAMPLE checked by membership), `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeSubqueryMorselPlannerTest.java` (pure planner), `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbNativeParallelAggregateOptionalProbeTest.java` (store setup, system-property save/restore, `@ResourceLock(Resources.SYSTEM_PROPERTIES)`, 8 workers, `awaitDirectAdjacencyReady` after loading). The slow-tagged spike `LmdbNativeSubqueryParallelQuoteSpikeTest#prodGiant` reproduces a single giant type at subquery position 60.

## Plan of Work

Milestone 1 (prototyping) answers one question: can a wrapper that exposes only a window `[lo, hi)` of one key's run be installed under the worker kernel without changing results? First write a recording wrapper in test code (a `NativeAdjacency` that delegates every method and records method names) and, in a test in the `evaluation` package, install it for the heavy row's view during a forced `irAggregateParallelInterpreted` run of the prodGiant-shaped query; list which methods the kernel calls. If the only package-private hook needed is a test seam in `Morsel.views`, add it with the narrowest visibility and document it. Then write `RunWindowView` (see Interfaces) and a unit test that, for a synthetic adjacency with known runs, checks every method the recording showed returns the window-translated value, and that concatenating all windows' neighbor sequences equals the whole run. Promote the prototype only if every recorded method is covered by an explicit override or provably by a default that calls overridden methods; otherwise record the gap in Surprises & Discoveries and either override that method or make `RunWindowView` report the capability as unsupported (for example `supportsBorrowedNeighbors() == false`) so callers take a run-level path.

Milestone 2 writes the failing end-to-end test. Add `LmdbNativeParallelSubqueryHeavyRowSplitTest` next to the balance test: about 60 matching types in the slice, exactly one giant (for example 200,000 subjects) and the rest about 100 subjects, labels on all types, 8 workers, forced `irAggregateParallelInterpreted`, the query above plus a `COUNT(?s)` and a `COUNT(DISTINCT ?s)` variant. Assert the giant is inside the slice, results equal serial `irAggregateInterpreted`, `nestedLoop` and the generic engine (SAMPLE by membership), and that max per-worker rows / total from `nativeIrParallelPhysicalWorkPerWorkerActual` is at most 0.5 and at least 4 workers have non-zero work. Before any production change this fails with a ratio near 0.99.

Milestone 3 implements the split. In `prepareSubquery`, when `planSubqueryMorsels` returns a heavy group and `subqueryWeights` identified the probe, replace that one morsel with N run-window morsels for the same single row, each carrying the adjacency index, the key id and its `[lo, hi)`. Extend `Morsel` with a nullable run-window descriptor and make `Morsel.views(views)` clone the array and wrap `views[adjacencyIndex]` in a `RunWindowView` when the descriptor is present. Ordinals must remain unique and preserve serial order: inspect how `RootTask` ordinals are consumed by the reduction; if they only need uniqueness plus order, encode them as `row * WINDOW_ORDINAL_STRIDE + windowIndex` for subquery morsels, with a stride larger than the window cap, and update `Morsel.ordinal`. Weight-lookup refactoring: return the matched probe's adjacency index alongside the weights from `subqueryWeights` (a small private record) so the planner does not search twice. The row-kernel driver `LmdbNativeParallelKernelRows.java` (around line 419) shares `prepareSubquery`; either make it handle run-window morsels identically through `Morsel.views` or have it request unsplit morsels; record the choice.

Milestone 4 verifies and hardens: a cancellation test (cancel the query while a windowed heavy row is running; it must stop promptly and release resources), the compiled tier (`irAggregateParallel` with Janino enabled synchronously) must produce the same results and balance, the guard suites listed under Validation must stay green, and the slow spike must show the speedup.

## Concrete Steps

Environment notes that apply to every command: run from the repository root `/Users/hottestad1/Documents/Programming/rdf4j`; always pass `-o -Dmaven.repo.local=.m2_repo`; never use `-am` or `-q` with tests; use the `test` phase (the `verify` jar step may be blocked in sandboxed environments); skip spotless during test runs with `-Dspotless.apply.skip=true -Dspotless.check.skip=true`. Upstream modules must already be installed; if not, run `mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -am -Pquick install` first (this is a compile-only install, so `-am` is allowed there).

Run a focused test:

    mvn -o -Dmaven.repo.local=.m2_repo -Dspotless.apply.skip=true -Dspotless.check.skip=true -pl core/sail/lmdb -DskipITs -Dtest=LmdbNativeParallelSubqueryHeavyRowSplitTest test

Expected before Milestone 3 (red):

    [ERROR] Tests run: 3, Failures: 3 ... max per-worker rows / total = 200xxx/205xxx = 0.97...

Expected after Milestone 3 (green):

    [INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0

Persist red evidence with `python3 scripts/agent-evidence.py --command "<the mvn command>" core/sail/lmdb/target/surefire-reports > initial-evidence-heavy-row-split.txt`.

Run the slow spike (it is tagged `slow`, excluded by default):

    mvn -o -Dmaven.repo.local=.m2_repo -Dspotless.apply.skip=true -Dspotless.check.skip=true -pl core/sail/lmdb -DskipITs -PslowTestsOnly,-skipSlowTests -Dspike.subjects=3000000 -Dspike.threads=8 -Dspike.reps=4 -Dspike.only=L60/ -Dtest='LmdbNativeSubqueryParallelQuoteSpikeTest#prodGiant' test

Results are written to `core/sail/lmdb/target/subquery-parallel-quote-spike-giant.txt`. Baseline at commit 8b8f1e0082 for `labelFiltered-L60`: parallel about 230-250 ms, serial `irAggregateInterpreted` about 366-416 ms, `nestedLoop` about 321-325 ms.

Format touched files only:

    mvn -o -Dmaven.repo.local=.m2_repo -Dspotless.check.skip=true -pl core/sail/lmdb com.diffplug.spotless:spotless-maven-plugin:apply -DspotlessFiles='<regex of touched files>'

## Validation and Acceptance

Acceptance is behavioral. With 8 workers and one giant type of 200,000 subjects among 60 selected types, the forced parallel strategies return exactly the same groups and counts as serial evaluation, and the Telemetry explain's `nativeIrParallelPhysicalWorkPerWorkerActual` shows no worker with more than half the joined rows and at least four workers with work. On the slow spike with a 3,000,000-subject giant and 8 workers, the parallel `labelFiltered-L60` warm time drops well below the 230-250 ms baseline (target: under 100 ms; the flat page-window query on the same data runs in about 27-36 ms).

Run and expect green: the new heavy-row test and `RunWindowView` unit test; `LmdbNativeSubqueryMorselPlannerTest`, `LmdbNativeParallelSubqueryMorselBalanceTest`, `LmdbNativeParallelAggregateOptionalProbeTest`; all non-slow `*Parallel*Test` classes in `core/sail/lmdb/src/test` except `ParallelismBenchmarkTest`; `LmdbNativeDeepOptionalStrategyTest`, `LmdbNativeGoldenDecisionsTest`, `LmdbNativeSelectorTest`, `LmdbNativeAliasJoinWorkTest`, `LmdbNativeBoundOptionalChainHashAdmissionTest`. Record pass counts before and after; golden data and existing fixtures must not be edited.

## Idempotence and Recovery

All steps are additive and can be rerun. If the run-window path misbehaves, the safe fallback is to not emit run-window morsels (keep the heavy row as one morsel), which is exactly the behavior at commit 8b8f1e0082; the code should route every unexpected condition (probe not identified, view missing, `NOT_COVERED`, run shorter than two windows) to that fallback.

## Artifacts and Notes

Spike evidence for the problem (8 workers, 3M giant, before this plan): heaviest worker 3,000,600 of 3,005,900 joined rows; wall about 245 ms at 2, 8 and 16 workers alike.

## Interfaces and Dependencies

No new dependencies. In `LmdbNativeKernelPartitions.java`, next to `PageWindowView`, add:

    static final class RunWindowView implements NativeLmdbQuerySource.NativeAdjacency {
        RunWindowView(NativeLmdbQuerySource.NativeAdjacency delegate, long key, long lo, long hi)
        // find(key) returns the delegate handle; other keys delegate unchanged.
        // For the windowed handle: size = hi - lo; every offset-taking method adds lo; lowerBound and
        // contextSpan results are translated back by subtracting lo and clamped to [0, hi - lo].
        // Key and page enumeration are unsupported (throw UnsupportedOperationException, like PageWindowView).
    }

In `LmdbNativeComposedKernelPartitions.java`: a nullable run-window descriptor on `Morsel` (adjacency index, key, lo, hi, window index), `Morsel.views` installing `RunWindowView`, `Morsel.ordinal` encoding row and window, and a package-private pure function

    static List<long[]> runWindows(long runSize, long target, int maxWindows)

returning `[lo, hi)` pairs that exactly cover `[0, runSize)`, unit-tested alongside `planSubqueryMorsels`. All new declarations package-private or private.

Revision note (2026-12-14): initial version written after stages (a) and (b) were committed (d52375c906, 8b8f1e0082).

Revision note (2026-12-14): Milestones 1-4 implemented; added decisions on the rows driver, single-reader requirement and neighbor-group alignment, and the compiled-tier evidence, because implementation showed the compiled tier publishes no physical-work metric and equal-neighbor groups must not straddle windows.

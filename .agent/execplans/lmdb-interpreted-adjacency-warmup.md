# Reduce recompilation during LMDB adjacency queries

This plan follows .agent/PLANS.md. Update the progress, discoveries, decisions and outcomes at each milestone.

## Purpose / Big Picture

A grouped count or distinct count over two predicates should keep the same bindings and multiplicities while doing less work during its first execution. RDF4J can interpret its query instructions while a generated kernel is being compiled. HotSpot, the JVM's compiler, separately optimizes the Java methods implementing that interpreter. We can isolate the simple scan and initialize reusable storage once to avoid invalidating optimized code when query shapes change.

## Progress

- [x] (2026-12-14 08:02Z) Establish focused baseline and allocation evidence
- [x] (2026-12-14 08:07Z) Separate ordinary and specialized adjacency scans
- [x] (2026-12-14 08:33Z) Prepare reusable cursors after memory admission
- [x] (2026-12-14 08:42Z) Inspect first tier and compilation replay
- [x] (2026-12-14 09:04Z) Separate remaining scan and batch initialization
- [x] (2026-12-14 09:14Z) Verify final workload and compiler events

## Surprises & Discoveries

On b57d3f6f7e the original workload first reached a grouped count on Q50 after weighted counts. In a separate HotSpot log the adjacency loop lost its optimized code 20 ms into Q50. Q63 had source type and cursor initialization traps in both revisions. A page predicate was allocated even for bound runs.

The first projection change passes the two-plane test with two predicate reads. Review found that constructing the physical cursor during admission would allocate six 256-long arrays even for a site with no matches. The allocation test measured 13,240 bytes for an empty activation. Deferring those buffers also requires rejecting a retained source after owner close, when its ledger reservation has gone away.

The initial eight-class run had 216 passes and one aggregate memory refusal in LmdbNativeIrKernelParallelTest#serialSubqueryKeepsRowsAcrossFilteredOptionalPages. The same method failed in isolation on an independent clean build of b57d3f6f7e. See post-05.txt and baseline-optional-evidence.txt.

The first optimized replay reduced C2 invalidations among the tracked methods from five to one during Q50 and from seven to four during Q63. The weighted dispatch in the same method as a long loop still triggered 14 traps on Q50. The first allocation of the physical cursor triggered 13 traps in Q63, and checking for a root output column triggered 29. A missing column is normal for a bound probe.

## Decision Log

On 2026-12-14 Codex chose to preserve admission, routing, generated operations and public interfaces. Isolate loop modes under the existing cursor lifetime and share the projection implementation across tiers. Keep performance evidence independent of unit tests.

On 2026-12-14 Codex kept the same ledger admission but split allocation into a ready logical cursor at admission and one physical batch on the first found run. Reuse the page proof while reading the current plane predicate once. Check for closed owners only on the allocation path, in addition to the existing checks on source binding.

The first replay showed the remaining initialization check for a found run still invalidated optimized callers. On 2026-12-14 Codex moved the physical traversal state to admission and separated the primitive lanes by copy operation. Empty runs and scalar neighbors need none. A retained resolved source must check ownership before even asking the view for the run size. The interpreter now binds its physical columns by grain once and each weighted, vector, ordinary or restricted loop is outside the dispatcher.

## Outcomes & Retrospective

The pre-change comparison in logs/sparqloscope-slowdowns-b57d3f6f7e-20261214 measured 195 ms and 274 ms on the branch for Q50 and Q63 respectively. Its compiler diagnostics are separate from the clean measurements. The repeated producer baseline passed one test and the lifecycle baseline passed seven. KernelAdjacencyCursorTest#projectionReusesPageProofAndReadsEachPlanePredicateOnce failed on nine reads for two planes. See pre-proof.txt in the local evidence directory.

The first milestone split the plain neighbor scan from the weighted, vector and restricted cases, and selected vector probes when binding the operator. The baseline method passed again. LmdbNativeRepeatedProducerTest, LmdbNativeWeightedPipelineTest, LmdbNativeProducerRecurrenceTest, LmdbNativeKernelAggregatePollPointTest and LmdbNativeKernelInterpreterParityTest passed all 70 cases including the new grouped probe multiplicity check. See post-01.txt and post-02.txt.

The second milestone reduced predicate reads from nine to two for two planes and reused one page decision across two activations. The empty batch and retained-source regressions failed then passed individually without skips. See pre-proof.txt, post-03.txt, red-empty.txt, red-closed.txt and post-06.txt through post-08.txt. All ten lifecycle tests passed. The combined run passed 226 out of 227 tests, with no skips. HotSpot exception logging traced the existing error at the 16,384-byte invocation to NativeSpillSort.admitMergeWorkspace when compacting a full spill level during Top-K. Neither the projection ledger charge nor the sorter was changed.

On 00e69cea47, optimized-01 validated 63 first responses and 15 repeats. The separate optimized-01-full-order replay validated 105 first responses and 25 repeats under heavier host load. Q50 and Q63 took 213 and 277 ms on the server in that full run, against 180 and 259 ms on b57d3f6f7e. The compiler events prompted another revision. A singleton scalar neighbor initially allocated 13,240 bytes. After separating run state and copy lanes, the same method passed its 4 KiB bound and verified one neighbor and zero context reads. See red-singleton.txt and post-09.txt. The retained plane test in red-plane.txt caught one size read after close.

The resolved owner now verifies availability before reading the view. The focused test passed with zero size reads after close. All 12 lifecycle tests, 37 adjacency cursor tests and 48 wildcard cases passed. Across 14 classes, 336 of 337 passed with zero skips and the same existing spill-sort error. See post-11.txt and post-12.txt for selectors, reports and counts. Header validation, formatting and git diff --check passed. The 357-byte key-loop method now has a 172-byte dispatcher without a loop, an 85-byte ordinary loop, a 35-byte weighted loop, a 34-byte vector loop and a 204-byte restricted loop, measured with javap on the built classes.

On 34fc212109 the boot jar contained the verified LMDB module (SHA-256 643405988da28f6d689178b4eee1876e7861b11465b231ad5ca5278a002b09f6). All 52 inspected class files matched the build. The separate compilation replay returned 95 rows across all 63 queries with unchanged routes. The tracked methods had zero uncommon traps and zero C2 invalidations in Q50 and Q63, down from 42 and 50 traps and five and seven invalidations respectively. Across the Q1 through Q63 request windows these methods had 229 traps, 25 C2 invalidations and 75 C2 installs, previously 341, 40 and 90. Workers can report multiple traps on one compiled method. Q53 still had four C2 invalidations, up from three on the previous branch and equal to main. Q50 still required initial compilation. Its two optimized loop entries became available 121 and 153 ms into the logged request, followed by the ordinary entry at 193 ms. See jit-comparison/optimized-02.json, jit-comparison/prefix-summary.json and optimized-02/compilation/hot-loops.txt.

The matched unprofiled run used the same 613,629,327-statement DBLP import, query order and five warm rounds as the saved b57d3f6f7e and local main e49d201572 runs. The first pass returned 11,101,142 rows. Of 130 responses, 128 matched byte for byte, Q60 had identical bindings in order and the 16 alternative Q51 SAMPLE memberships were verified. All 105 first routes matched the previous branch. Q50 and Q63 ran interpreted parallel IR first and generated parallel IR on the repeats.

| Query | First server ms, previous / final / main | Warm median server ms, previous / final / main |
| --- | --- | --- |
| Q50 | 180 / 172 / 91 | 47 / 52 / 51 |
| Q53 | 330 / 396 / 337 | 43 / 45 / 47 |
| Q63 | 259 / 195 / 191 | 103 / 110 / 103 |
| Q97 | 10 / 11 / 12 | 5 / 4 / 4 |
| Q104 | 186 / 190 / 175 | 72 / 77 / 69 |

The summed first-pass client time was 41.678 s against 40.018 s previously and 58.181 s on main. The host load was higher than during the earlier branch run. Q63 process CPU fell from 3.545 to 2.356 seconds. Q50 took 2.018 CPU seconds against 1.963 previously. The trace demonstrates less recompilation. A single full pass under different load cannot establish an overall speedup. First compilation on Q50 and the warm-time differences remain open. The timing and per-request data are in optimized-02-full-order/summary.json and optimized-02-full-order/timing/official/request-diagnostics.json.

## Context and Orientation

Start at the RDF4J root. The directory core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation contains LmdbNativeKernelInterpreter.java. An adjacency key owns a run of neighboring statements. A weighted count adds the run length when its payload is unobserved. A vector tail consumes a batch at the end of a query. A projection program can reject a physical run from metadata before decoding it. The codegen/KernelProjectionCursor.java and codegen/KernelAdjacencyCursor.java classes manage reusable state for one worker. Each activation borrows a source and releases it on close. Memory is admitted by the query ledger before allocating a reusable owner.

## Plan of Work

First, verify the unchanged interpreter and projection paths. In buildEnumerateAdjKeys separate plain key and neighbor traversal from weighted counting, batch selection, context handling and physical proof fallback. Preserve cursor slots, cancellation, early witness return and exception cleanup. Then move reusable cursor construction into admitted owner setup, keep the current cancellation token and context for each activation and reuse the page decision callback. Cover repeated opens, empty inputs, active close and allocation refusal.

## Concrete Steps

Run the following commands from the repository root using Java 25 or newer and the populated .m2_repo cache. Preserve the initial test evidence and retained logs. Use these same selections before and after the refactor.

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeRepeatedProducerTest#vectorCountWithTheSameKeysProducerTwice' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py KernelProjectionCursorLifecycleTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'KernelProjectionCursorLifecycleTest#missingRunsLeaveThePhysicalBatchUnallocated' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'KernelProjectionCursorLifecycleTest#retainedSourceCannotAllocateAfterOwnerClose' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'KernelProjectionCursorLifecycleTest#singletonRunsLeaveThePhysicalBatchUnallocated' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'KernelProjectionCursorLifecycleTest#retainedPlaneCannotReadTheRunAfterOwnerClose' --retain-logs

Add a focused test for page proof reuse, run it against the original implementation and verify it passes after the change. Run targeted interpreter and generated parity, weighted count, projection and parallel execution checks. Run scripts/checkCopyrightPresent.sh from scripts, then mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources and git diff --check.

## Validation and Acceptance

Require matching results for both kernel tiers and a distinct callback per independent cursor that is stable across activations. Repeat the saved DBLP workload prefix on a fresh server with the current jar, identical configuration and the existing format 8 import. Q50 counts signatures grouped by bibtexType and Q63 counts distinct types. Require eight groups and eight distinct types, exact response parity and the actual interpreted parallel strategy. Compare the uninstrumented times and inspect a separate JVM compilation log for invalidations during the same requests. Include earlier queries so compilation history is realistic. Do not add timing thresholds.

## Idempotence and Recovery

Use fresh result directories and a fresh store clone for each measurement. On admission refusal retain the ordinary producer. Preserve owner cleanup on cancellation or failures. Never change database formats or rewrite an existing store. Keep runs serialized.

## Artifacts and Notes

Keep local evidence under logs/lmdb-loop-warmup-20261214 and retained test logs under logs/mvnf. The previous diagnostic runner, workload positions, server arguments and comparison are recorded in logs/sparqloscope-slowdowns-b57d3f6f7e-20261214.

## Interfaces and Dependencies

Use private helpers and existing kernel contracts only. Only one worker uses each owner. No new dependencies, switches, benchmark sources or persistent state.

Revision 2026-12-14. Created the two-stage implementation plan from the paired Q50 and Q63 profiles.

Revision 2026-12-14. Recorded scan selection and verification before changing projection ownership.

Revision 2026-12-14. Add an allocation check for all-missing lookups. Prepare the logical projection at admission and defer the physical batch until a usable run exists.

Revision 2026-12-14. Record owner disposal and allocation tests, and the isolated baseline for the spill workspace failure. Verify compilation against the saved ordered workload.

Revision 2026-12-14. Follow the remaining traps in optimized-01. Keep long scan loops outside the dispatch method. Separate run state from bulk copy storage so scalar probes can use the same prepared cursor without needing arrays. Include the archived warm query order when comparing latency.

Revision 2026-12-14. Complete both validation passes on the same jar and document the remaining first compilation, budget failure and timing uncertainty.

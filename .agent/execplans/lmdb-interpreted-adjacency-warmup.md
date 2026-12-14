# Reduce recompilation during LMDB adjacency queries

This plan follows .agent/PLANS.md. Update the progress, discoveries, decisions and outcomes at each milestone.

## Purpose / Big Picture

A grouped count or distinct count over two predicates should keep the same bindings and multiplicities while doing less work during its first execution. RDF4J can interpret its query instructions while a generated kernel is being compiled. HotSpot, the JVM's compiler, separately optimizes the Java methods implementing that interpreter. We can isolate the simple scan and initialize reusable storage once to avoid invalidating optimized code when query shapes change.

## Progress

- [x] (2026-12-14 08:02Z) Establish focused baseline and allocation evidence
- [x] (2026-12-14 08:07Z) Separate ordinary and specialized adjacency scans
- [ ] [in_progress] Prepare reusable cursors after memory admission
- [ ] Verify tier parity and JVM compilation

## Surprises & Discoveries

On b57d3f6f7e the original workload first reached a grouped count on Q50 after weighted counts. In a separate HotSpot log the adjacency loop lost its optimized code 20 ms into Q50. Q63 had source type and cursor initialization traps in both revisions. A page predicate was allocated even for bound runs.

## Decision Log

On 2026-12-14 Codex chose to preserve admission, routing, generated operations and public interfaces. Isolate loop modes under the existing cursor lifetime and share the projection implementation across tiers. Keep performance evidence independent of unit tests.

## Outcomes & Retrospective

The pre-change comparison in logs/sparqloscope-slowdowns-b57d3f6f7e-20261214 measured 195 ms and 274 ms on the branch for Q50 and Q63 respectively. Its compiler diagnostics are separate from the clean measurements. The repeated producer baseline passed one test and the lifecycle baseline passed seven. KernelAdjacencyCursorTest#projectionReusesPageProofAndReadsEachPlanePredicateOnce failed on nine reads for two planes. See pre-proof.txt in the local evidence directory.

The first milestone split the plain neighbor scan from the weighted, vector and restricted cases, and selected vector probes when binding the operator. The baseline method passed again. LmdbNativeRepeatedProducerTest, LmdbNativeWeightedPipelineTest, LmdbNativeProducerRecurrenceTest, LmdbNativeKernelAggregatePollPointTest and LmdbNativeKernelInterpreterParityTest passed all 70 cases including the new grouped probe multiplicity check. See post-01.txt and post-02.txt.

## Context and Orientation

Start at the RDF4J root. The directory core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation contains LmdbNativeKernelInterpreter.java. An adjacency key owns a run of neighboring statements. A weighted count adds the run length when its payload is unobserved. A vector tail consumes a batch at the end of a query. A projection program can reject a physical run from metadata before decoding it. The codegen/KernelProjectionCursor.java and codegen/KernelAdjacencyCursor.java classes manage reusable state for one worker. Each activation borrows a source and releases it on close. Memory is admitted by the query ledger before allocating a reusable owner.

## Plan of Work

First, verify the unchanged interpreter and projection paths. In buildEnumerateAdjKeys separate plain key and neighbor traversal from weighted counting, batch selection, context handling and physical proof fallback. Preserve cursor slots, cancellation, early witness return and exception cleanup. Then move reusable cursor construction into admitted owner setup, keep the current cancellation token and context for each activation and reuse the page decision callback. Cover repeated opens, empty inputs, active close and allocation refusal.

## Concrete Steps

Run the following commands from the repository root using Java 25 or newer and the populated .m2_repo cache. Preserve the initial test evidence and retained logs. Use these same selections before and after the refactor.

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeRepeatedProducerTest#vectorCountWithTheSameKeysProducerTwice' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py KernelProjectionCursorLifecycleTest --retain-logs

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

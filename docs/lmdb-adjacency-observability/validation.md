# Adjacency build observability validation

Validation date: 12 December 2026. Baseline: HASMAC-AS/rdf4j `main` at `68799c9526893999a6b97cd6bbd8477039ed4da8`. The baseline and changed production trees use the same Temurin Java 25.0.5+8 toolchain and checkout-local Maven dependencies.

## Correctness and lifecycle

The unmodified baseline passes 85 relevant tests. The implementation passes the expanded selection: **157 tests, zero failures, zero errors, zero skips**. `validation-results.json` records the individual test classes and results.

| Area | Evidence |
| --- | --- |
| Existing behavior | The original applier model, shutdown, unavailable-build, transaction-family, invalidation, parallel-builder, streaming-builder, weighted-range, interleaving and memory-account selections remain green. |
| Exact output and visits | Every outgoing/incoming incidence, statement kind, neighbor and context is compared with the input fixture. Selected-predicate and fallback paths count cursor-returned quads before coverage filtering. Empty input does not invent an active plane. |
| Attempt ownership | Stepped lifecycle tests cover retained-base and worker-queue waits, suspension/resume, source failure, cancellation, retry identity, candidate discard, late completion and post-publication notification failure. |
| Diagnostic isolation | Injected clock, logger, emitter and scanner-hook failures preserve build behavior, original interruption and modeled-memory release. Visit counts remain independent of unavailable timing. |
| Sampling correctness | Deterministic tests cover all event-gate combinations, open state residence across intervals, partial recording coverage, bounded snapshot retries, out-of-order range completion, concurrent terminal publication and inactive coordinator cleanup. |
| Actual JFR | Four recording/readback tests verify metadata, independent/overlapping recordings and slow-work behavior. A separate real-store test records opening through the winning `PUBLISHED` transition, with exactly one terminal sample and no retained registration. |
| Linux pressure | Eighteen tests cover process/cgroup separation, mount and namespace resolution, limits, missing/malformed fields, group failures, resets, migration, source bounds and actual event metadata. |

The real-store capture uses 4,096 explicit quads split between default and named contexts. Its two plane-end samples each contain 4,096 visits, and its attempt total contains 8,192 visits. This small integration capture verifies event behavior and publication; it does not establish periodic sampling overhead or production paging behavior.

## Build and tooling

The LMDB module and its complete dependency reactor install successfully. The full repository quick install is blocked by an unrelated unavailable `spring-boot-starter:4.1.2` dependency. No full-repository success is claimed.

Project Spotless formatting succeeds with the configured Eclipse formatter and import order. The repository copyright/SPDX checker passes. No production dependency or public production API was introduced. Public overrides implement existing package-private interfaces; public benchmark launchers exist only under test sources.

The decoder and JFR settings have ten passing synthetic recording tests. A startup recording and JDK source-launcher decode have also been exercised. Attach-based `jcmd` commands cannot be executed successfully in this runtime because its process/attach visibility prevents connecting to the target socket; they are documented separately from the tested startup/API workflows.

## Review fixes

Independent review led to explicit fixes for terminal-phase races, unavailable timing that could lose a visit batch, interruption consumed by diagnostic hooks, post-publication candidate ownership, suspension/queue wait descriptions and residence, startup-registration rollback, and repository paths entering event payloads. Candidate-completion queue residence and resumed applier admission now remain observable until their actual handoff. The decoder orders compact count observations by producer sequence across JFR thread buffers and rejects ambiguous custom event names from independently loaded LMDB runtimes. New event repository identifiers are bounded opaque labels; the established lifecycle logs supply the build ID for correlation. Regression tests cover these fixes.

## Performance status

The initial five-block comparison is complete: **35 measured builds**, each lasting at least 32.656 seconds, with exact output, physical construction and cleanup parity. The INFO and complete-custom-diagnostic comparisons meet the provisional 2% and 5% targets under the paired interval model. Disabled mode has a favorable point estimate but an interval crossing its strict 1% target. One fixed follow-up of five additional original/disabled pairs is predeclared; every initial result is retained. [benchmark-results.md](benchmark-results.md) records the protocol, initial data and uncertainty. Final performance acceptance remains pending that follow-up and the recording audit.

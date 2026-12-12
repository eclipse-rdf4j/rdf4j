# Adjacency build observability validation

Validation date: 12 December 2026. Baseline: HASMAC-AS/rdf4j `main` at `68799c9526893999a6b97cd6bbd8477039ed4da8`. The baseline and changed production trees use the same Temurin Java 25.0.5+8 toolchain and checkout-local Maven dependencies.

**Historical validation of the pre-review implementation is complete.** The subsequent six review fixes are documented in [review-fixes.md](review-fixes.md). The results below do not establish validation of that newer implementation. The latest validated LMDB source tree is `7779ea6cbd1b78c480b7629eed7dc08dfbf2f773`, including the final INFO freshness correction; the delivery manifest binds it to the pushed commit. The original performance checkpoint remains `5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf`; follow-up production and decoder fixes have their own [regression and parity evidence](follow-up-review.md). The historical overhead intervals are not new measurements of the refined implementation. Final delivery repeats source/patch identity checks against the pushed revision, as recorded in [exec-plan.md](exec-plan.md).

## Correctness and lifecycle

The unmodified baseline passed 85 relevant tests, and the original implementation selection passed 157. The refined implementation passes the expanded seventeen-class selection: **166 tests, zero failures, zero errors, zero skips**. `validation-results.json` preserves the earlier 157/164 results and the individual final class results. Focused regression invocations are included in the 166, not additional to them.

| Area | Evidence |
| --- | --- |
| Existing behavior | The original applier model, shutdown, unavailable-build, transaction-family, invalidation, parallel-builder, streaming-builder, weighted-range, interleaving and memory-account selections remain green. |
| Exact output and visits | Every outgoing/incoming incidence, statement kind, neighbor and context is compared with the input fixture. Selected-predicate and fallback paths count cursor-returned quads before coverage filtering. Empty input does not invent an active plane. |
| Attempt ownership | Stepped lifecycle tests cover retained-base and worker-queue waits, suspension/resume, source failure, cancellation, retry identity, candidate discard, late completion and post-publication notification failure. |
| Diagnostic isolation | Injected clock, logger, emitter and scanner-hook failures preserve build behavior, original interruption and modeled-memory release. Visit counts remain independent of unavailable timing. |
| Sampling correctness | Deterministic tests cover all event-gate combinations, open state residence across intervals, partial recording coverage, bounded snapshot retries, out-of-order range completion, concurrent terminal publication and inactive coordinator cleanup. |
| Actual JFR | Six recording/readback cases verify metadata, independent/overlapping recordings, slow-work behavior, cancellation and map invalidation. A separate real-store test records opening through the winning `PUBLISHED` transition, with exactly one terminal sample and no retained registration. |
| Linux pressure | Eighteen tests cover process/cgroup separation, mount and namespace resolution, limits, missing/malformed fields, group failures, resets, migration, source bounds and actual event metadata. |

The [real-store capture](examples/store-publication/README.md) uses 4,096 explicit quads split between default and named contexts. Its two plane-end samples each contain 4,096 visits, and its attempt total contains 8,192 visits. The observed attempt lasts 108,185,803 ns, approximately 108 ms; this is distinct from test/JVM wall time. This small integration capture verifies event behavior and publication; it does not establish periodic sampling overhead or production paging behavior.

## Build and tooling

The LMDB module and its complete dependency reactor install successfully. The full repository quick install is blocked by an unrelated unavailable `spring-boot-starter:4.1.2` dependency. No full-repository success is claimed.

Project Spotless formatting succeeds with the configured Eclipse formatter and import order. The repository copyright/SPDX checker passes. No production dependency or public production API was introduced. Public overrides implement existing package-private interfaces; public benchmark launchers exist only under test sources.

The decoder and JFR settings have fourteen passing synthetic recording tests. The publication example has also been re-decoded with the refined decoder: all five CSV files are unchanged, all nine checksum entries pass, and only the coverage interpretation text and decoder provenance changed. A startup recording and JDK source-launcher decode have been exercised. Attach-based `jcmd` commands cannot be executed successfully in this runtime because its process/attach visibility prevents connecting to the target socket; they are documented separately from the tested startup/API workflows.

The expanded Java command explicitly uses `-DskipITs`. An earlier focused `verify` omitted that option, so its eight passing unit cases were followed by the broader integration suite. The Pharma investigation fork, configured with `-Xmx8G`, was killed with exit 137. No completed assertion report or application stack trace identifies the stopped phase. Resource exhaustion is plausible, but kernel/cgroup evidence is unavailable, so an OOM kill is not confirmed. This broader integration verification is **inconclusive**, not a passing suite and not an identified observability regression.

## Review fixes

Independent review led to explicit fixes for terminal-phase races, unavailable timing that could lose a visit batch, interruption consumed by diagnostic hooks, post-publication candidate ownership, suspension/queue wait descriptions and residence, startup-registration rollback, and repository paths entering event payloads. Candidate-completion queue residence and resumed applier admission now remain observable until their actual handoff. The decoder orders compact count observations by producer sequence across JFR thread buffers and rejects ambiguous custom event names from independently loaded LMDB runtimes. New event repository identifiers are bounded opaque labels; the established lifecycle logs supply the build ID for correlation. Regression tests cover these fixes.

The follow-up review reproduced and fixed seven further diagnostic issues: closing-plane observations overtaken by periodic samples; partial reader occupancy presented as exact; INFO rates spanning observed disabled periods; slow-work cancellation/map-invalidation misclassification; lost fallback visits when the matched predicate catalog is empty; decoder rates resuming from stale or unknown-age endpoints; and INFO rates accepting the same ineligible endpoints. The fixes reuse existing completion counters and preserve bounded snapshots, without adding worker locks, build barriers, per-row shared updates, or public production API. See [follow-up-review.md](follow-up-review.md) for the red/green evidence and architecture decisions.

## Historical performance evidence at `5341f49`

The initial five-block comparison contains 35 measured builds. The fixed disabled-mode follow-up adds ten builds in five pairs, for **45 preserved timed constructions**. Every build lasts 32.474–39.362 seconds and has identical canonical output, physical construction, admitted-reader/range/source-visit metadata and zero account bytes after candidate teardown. The fixture contains 75 million statements, uses one reader and all-plane projection, and performs one real warmup per arm. These are construction measurements; actual applier publication is covered by the separate integration capture.

The table reports treatment/control throughput ratios and nominal 95% intervals on paired log ratios. A ratio floor of 0.99, 0.98 or 0.95 corresponds to the declared 1%, 2% or 5% maximum regression target.

| Comparison | Pairs | Geometric mean ratio | Nominal 95% interval | Assessment |
| --- | ---: | ---: | --- | --- |
| Initial disabled / original disabled | 5 | 1.060802 | [0.985290, 1.142101] | Inconclusive at the 0.99 floor; retained without exclusions |
| Predeclared additional disabled / original disabled | 5 | 1.017585 | [0.991454, 1.044406] | Clears the 0.99 floor under the declared paired model |
| Pooled disabled / original disabled | 10 | 1.038969 | [1.004322, 1.074812] | Descriptive after follow-up selection; clears the 0.99 floor |
| INFO / original disabled | 5 | 1.058260 | [0.982459, 1.139909] | Clears the 0.98 floor under the declared paired model |
| All custom events / matched ordinary JFR + INFO | 5 | 1.003546 | [0.984176, 1.023298] | Clears the 0.95 floor for the observed platform capabilities |

The additional five-pair protocol was fixed after the initial inconclusive result and before collecting additional data. Its order is AB, BA, AB, BA, AB. Every initial result, including the unexplained 39.362-second first original control, is retained. Five-pair intervals use four degrees of freedom and `t = 2.776`; the pooled interval uses nine degrees of freedom and `t = 2.262`. The pooled nominal interval is descriptive under this model, not an unconditional sequential confidence guarantee or a general speedup claim. No further repetition is scheduled.

The [benchmark report](benchmark-results.md), [manifest](benchmark-manifest.json), [follow-up summary](benchmark-disabled-followup.json) and [follow-up run table](benchmark-disabled-followup-runs.csv) preserve the exact settings, individual observations, statistical qualifications and separate initial/additional/pooled results. Retained telemetry byte peaks were not measured: cumulative allocation, modeled adjacency charges and source-derived live-slot capacities remain distinct quantities.

## Historical acceptance-recording audit

All **20 acceptance recordings pass** the independent readback audit. Counts agree across JFR summaries, run JSON and decoded tables. [benchmark-recording-audit.json](benchmark-recording-audit.json) preserves the per-recording evidence and checks.

| Mode | Recordings | Build/plane samples | Pressure observations | Inclusive slow spans |
| --- | ---: | ---: | ---: | ---: |
| Ordinary JFR control | 5 | 0 | 0 | 0 |
| Sample only | 5 | 243 | 0 | 0 |
| Pressure only | 5 | 0 | 334 | 0 |
| All custom events | 5 | 241 | 332 | 25 |
| Total | 20 | 484 | 666 | 25 |

The timelines preserve **442 exact pressure-reference joins**, referring to 332 distinct shared pressure rows; repeated references do not duplicate resource consumption. Required/forbidden event gates, terminal/plane counts, validity masks, independent acquisition windows and scope identities pass. Missing or ambiguous pressure references, inconsistent count ordering and gaps are zero. All four excluded environment/property/process/launch snapshot event types and `jdk.DataLoss` have zero recorded events.

The audit records **333 process observations with source status `OK`** and **333 cgroup observations with resolution status `UNSUPPORTED`**. All 5,994 applicable cgroup metric cells remain unavailable; no parent or host value is substituted. Thus pressure-enabled timings measure process I/O acquisition and unsuccessful cgroup resolution. **They do not measure the additional overhead of successful cgroup metric-file reads**, and provide no cgroup refault, reclaim, PSI, local-limit or headroom measurement. Process storage-I/O deltas are shared process observations and do not attribute I/O to this build or establish absent paging/cache churn.

## Final review outcome and post-merge work

Independent implementation review found no remaining concrete defect in the refined paths. WP0–WP7 and the follow-up review are complete. The final source passes 166 Java tests, and its unchanged decoder has fourteen passing tests. All seven parity/gating smoke arms passed at the preceding `0799731` checkpoint, before the final INFO correction. Those seven arms produce the same canonical output, physical/accounting metadata and 20,000 source visits, with zero retained account charges after teardown. This 10,000-statement comparison is functional evidence for that checkpoint; it is too short to establish periodic pressure/slow-span presence or overhead targets. The 45-build overhead study and twenty-recording audit remain scoped to their historical checkpoint. The full-repository dependency blocker, unavailable attach workflow and killed broader integration fork remain disclosed limits, not successful checks.

Final archive/diff/evidence identity verification and publication are delivery steps. A bounded recording of the actual large production workload is a separate post-merge diagnostic next step. Any proposed scheduling, reader-count, read-ahead or paging-policy experiment requires its own controlled evidence; this implementation does not claim a production paging diagnosis or policy improvement.

## Delivery artifact verification

The original complete tracked-source archive contains 19,262 Git blobs. The follow-up adds a regression-test class and review report; its archive manifest records the new exact count and revision. Packaging reads raw blob objects so Git's export-time line-ending conversions do not alter the committed Windows scripts. Every file content hash is checked against Git. The external website-theme submodule is represented by its existing `.gitmodules` entry and pinned commit in `SOURCE-MANIFEST.json`; its external contents are not vendored and it is not part of the Java build. Applying the full binary patch to the original base in an isolated temporary index reconstructs the exact target tree. Final delivery repeats these checks for the pushed revision.

The original raw evidence archive contains 351 files, including all 45 measured results/commands/logs, all 20 audited JFR recordings and decoded outputs, metadata provenance and test logs. Its archive CRC and per-file SHA-256 checks pass; SHA-256 is `70c4ee27bcb9a9bc01212cacb27e6e285ba2e66f88555c5a0752b5517d41d158`. It is preserved unchanged. A separate follow-up evidence archive contains the red/green reports, seven-arm smoke outputs, independent review record and packaging verification for the new revision. Earlier unaudited recordings, compiled classes and multi-gigabyte input files are excluded; deterministic regeneration inputs and hashes are retained.

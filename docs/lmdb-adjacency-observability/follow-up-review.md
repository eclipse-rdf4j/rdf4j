# Adjacency observability follow-up review

Date: 12 December 2026. Review base: `2581837fb7fa40dba3f3dfd64fc0382a38f56c0e`.
Latest validated LMDB source tree: `7779ea6cbd1b78c480b7629eed7dc08dfbf2f773` (`core/sail/lmdb`), including the final INFO freshness correction.
The final source manifest binds that tree to the delivered commit. The first refinement checkpoint is
[`0799731d79ff50edb25a71610554dd5bc82df53f`](https://github.com/HASMAC-AS/rdf4j/commit/0799731d79ff50edb25a71610554dd5bc82df53f).
Pull request: [eclipse-rdf4j/rdf4j#6631](https://github.com/eclipse-rdf4j/rdf4j/pull/6631).

The requested second review found seven concrete diagnostic defects. All have regression evidence observed before the
production fix. The final expanded selection passes 166 Java tests and fourteen decoder tests. Independent reviewers
found no further concrete issue in the resulting changes. Build scheduling, admission, data construction, publication
ownership and retry policy retain their previous behavior.

## Findings and fixes

| Finding | Pre-fix evidence | Corrected behavior |
| --- | --- | --- |
| A periodic sample could overtake an earlier captured plane end | Two deterministic interleavings produced plane timestamps `[0, 1250000000, 250000000]` in producer-sequence order. | Check the existing terminal-range counter before and after a periodic observation. A closing plane is no longer eligible for that sample. The final observation retains its original time, 42 visits and 250 ms closing interval. |
| Incoherent worker state became a misleading partial occupancy | With two active readers and one contended slot, the sample reported `readersActive=1` rather than unavailable. | Report -1 whenever required state cannot be observed coherently. INFO and JFR consume the same observation. |
| INFO enablement reused a count baseline from an unobserved period | Enabling INFO mid-build, or after an observed disabled interval, reported 50 visits/s instead of an unavailable first rate. | Create/reset the baseline according to the observed INFO gate. The first eligible fresh line establishes a baseline; the next compatible fresh interval reports its rate. |
| Slow-work outcomes disagreed with attempt classification | Real JFR recordings reported `FAILED` for interrupted source I/O and map-resize invalidation. | Classify `InterruptedIOException` as `CANCELLED`, including the cancellation marker, and map-resize conflict as `INVALIDATED`. Exception propagation and retry decisions are unchanged. |
| An empty matched predicate catalog suppressed real scan visits | The independent source cursor visited 1,024 quads, while the observed build reported zero. | Record explicitly whether planning inserted a synthetic empty fragment because there were no active source planes. Real fallback ranges retain their observer even when every visited quad is rejected by selected coverage. |
| A stale count endpoint seeded a one-tick recovery spike | Four actual-JFR decoder cases reported `VALID` for the first fresh recovery endpoint instead of `BASELINE`. | Track endpoint freshness separately from retaining its raw values. The first fresh endpoint after stale/unknown age establishes a baseline; a second compatible fresh endpoint is required for a rate. |
| INFO rates ignored publication freshness | The INFO-only sequence reported `[10, 0, 30, 10]` instead of `[10, unavailable, unavailable, 10]`; unknown-age recovery likewise emitted an unsupported 30/s. | Retain coherent cumulative endpoints separately from their freshness eligibility. One coordinator-owned boolean prevents stale or unknown-age endpoints from supplying the next rate baseline. |

The decoder tests cover both an earlier baseline and a rolling recording whose first retained endpoint is stale or
has unknown age. They assert that the fresh cumulative count of 300 produces no interval/delta/rate, while the next
count of 400 yields exactly 100 visits/s. Existing counter-reset, source-domain, missing-reference and ordering tests
remain green.

## Architecture decisions

The plane-ordering fix uses state the worker already publishes. Its terminal-range counter advances before the final
snapshot acquires its timestamp. A check before periodic observation avoids entering a closing plane; a check after
observation rejects the race where completion began during acquisition. If completion begins after the second check,
the periodic observation already precedes the final one. There is no worker wait, added worker-side counter update,
per-range queue or telemetry lock acquired by workers.

The fix intentionally preserves final-snapshot publication and attempt termination order. If termination occurs while
a worker is still copying its final observation, the existing terminal fallback remains able to record the closing
state and unregister the attempt. A late worker completion does not emit a second terminal result or restore ownership.

The builder now represents the relevant planning distinction directly with one private `ScanPlan` boolean. The
predicate catalog describes matching output; it does not determine whether a cursor has source rows to visit. The new
flag survives range coalescing and controls only telemetry planning, phase labels and observer attachment. The real
range list, ordering, filtering, merging and memory charges are unchanged. The existing truly empty-store regression
still verifies that no active plane is invented.

The decoder likewise separates two responsibilities: retaining a raw count for diagnosis and accepting it as a rate
baseline. This requires one boolean per active count-domain traversal rather than new event fields, another history
buffer or interpolation. Domain/unavailable transitions reset both pieces of state; rejected out-of-order observations
do not replace the previous accepted endpoint. No JFR or CSV schema change is required.

The pressure parser and shared coordinator were reviewed again. No additional concrete defect justified restructuring
them. Their fixed-capacity state and single shared sampling service remain appropriate for this scope. No new production
dependency, public production API or configuration property was added.

The final INFO correction applies the same separation without sharing a runtime dependency with the standalone decoder.
It reuses the existing observation and batch-publication timestamp. It adds no worker update, clock read, allocation,
lock, event field or configuration option. Raw cumulative counts remain visible; only unsupported rates become unavailable.

## Regression and build evidence

The first refinement batch preserved these pre-fix Surefire results:

```text
Tests run: 8, Failures: 8, Errors: 0, Skipped: 0
```

The same focused Java selection after the fixes contains:

```text
Tests run: 8, Failures: 0, Errors: 0, Skipped: 0
```

The final seventeen-class Maven selection, including the additional INFO consistency fix, contains:

```text
Tests run: 166, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
Total time: 13.910 s
```

The additional INFO selection first reported **5 tests, 4 failures, 0 errors/skips**; after the fix the same five
cases passed. The cadence test remained a passing control: its fixture now publishes immediately before the 12-second
and 23-second observations while retaining the same rate, cadence and count assertions. Two new recovery tests and the
strengthened gate tests verify raw counts, fresh-baseline recovery, and zero detailed events/platform reads in INFO-only mode.

The four new decoder cases first failed against the unchanged decoder. The complete decoder suite then passed:

```text
Ran 14 tests in 7.366s
OK
```

The expanded Java selection includes telemetry/concurrency, real JFR readback, actual store publication, source visits,
Linux pressure, applier model/ownership/shutdown, memory accounting, transaction families, invalidation, parallel and
streaming construction, weighted plans and build interleaving. All focused cases are included in the final 166.
Nine new Java invocations extend the original 157; occupancy and INFO gate assertions strengthen existing tests. Individual
class counts and timings are retained in [validation-results.json](validation-results.json).

Verification uses Java 25.0.5+8 and checkout-local Maven dependencies. The LMDB module and complete dependency reactor
install successfully. The expanded command uses `mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -DskipITs -pl core/sail/lmdb
-Dtest=<the seventeen recorded classes> verify`; the evidence archive preserves the exact command and logs. Spotless,
copyright/SPDX validation and `git diff --check` pass. No test command uses `-am` or quiet mode.

## Construction and recording checks

Before the final INFO freshness correction, a bounded seven-arm comparison at `0799731` reuses the deterministic 10,000-statement fixture with one reader,
all-plane projection, one real warmup per JVM, a 512 MiB maximum heap and two active processors. The arms are original
disabled, refined disabled, INFO, ordinary-JFR control, sample only, pressure only and all custom events.

All seven arms match canonical output hash
`a2a26d8c4c9e047a42afae28a2caf4feff26d301aaaeb827d4e3d3afb78eabf3`, physical construction,
admitted-reader/range metadata and 20,000 source visits. Every arm releases all modeled account charges after teardown.
The sample-only and all-custom arms each record fifteen build/plane samples; disabled custom events remain absent.

These runs are shorter than the periodic pressure cadence and the slow-work threshold. Their lack of pressure/slow
events is therefore not evidence of a broken gate, successful platform collection or measured acquisition cost. The
controller reports `acceptanceProtocolComplete=false`: this is functional parity/gating evidence, not a new overhead
acceptance experiment. The original 45 timed constructions and twenty-recording audit remain attached to measured
checkpoint `5341f49df350df3e6dcd2150c7ec8b4c9a6b3fdf`, with their original values and limitations intact.
The final coordinator-only INFO correction is covered by the 166-test selection; no new construction or overhead claim
is inferred from the earlier seven-arm comparison.

The existing real-store publication example was decoded again with source SHA-256
`b2aabde180ce61344f96f8b6d84bb8412313ee3d0d35e58ac4c5d5dad21504cf`. All five CSVs are byte-for-byte
unchanged; only coverage interpretation text and decoder provenance changed. All nine checksum entries pass. The
original recording, capture revision and 108,185,803 ns attempt remain unchanged.

## Validation limits

An earlier focused `verify` command omitted `-DskipITs`. After the eight intended unit cases passed, Failsafe started
the broader integration suite. `LmdbPharmaNativeRegressionInvestigationIT` was killed with exit 137 in a fork configured
with `-Xmx8G`. The log contains no completed assertion report, Java `OutOfMemoryError` or application stack trace
identifying the stopped phase. This test can exercise adjacency, so its failure is not dismissed as categorically
unrelated to the implementation.

The environment exposes about 9.7 GiB total system memory and no swap, making resource exhaustion plausible alongside
an 8 GiB heap, native memory and mapped pages. The available readings are post-failure, however; no peak attribution or
kernel/cgroup OOM evidence is available. The broader integration run is **inconclusive**. Its original log is preserved,
and no full integration-suite success is claimed. The intended expanded test selection passes separately with
integration tests disabled.

The earlier full-repository quick-install dependency blocker (`spring-boot-starter:4.1.2`) and unavailable `jcmd` attach
workflow also remain disclosed. Historical pressure measurements exercised process I/O acquisition and unsuccessful
cgroup resolution; successful cgroup-file acquisition cost and production paging behavior remain unmeasured. GitHub
checks for the latest PR revision are separate from local verification and must be read at handoff.

## Delivery

The refined implementation is pushed to the existing HASMAC branch and PR. The final handoff supplies a complete
tracked-source archive, the full binary patch from original main, a smaller incremental patch from the prior handoff,
and a separate follow-up evidence archive. Packaging verifies every source blob against Git and reconstructs the exact
target tree from each patch in an isolated temporary index. Earlier source and evidence artifacts remain intact.

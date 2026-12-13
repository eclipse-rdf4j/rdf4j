# Reduce work in LMDB native string filters and projections

This ExecPlan follows `.agent/PLANS.md` and the identical root `PLANS.md`. Maintain Progress, Surprises & Discoveries, Decision Log, and Outcomes & Retrospective at each stopping point. The source baseline is `7ea5bf1bd8`. All paths and commands start at the RDF4J repository root.

## Purpose / Big Picture

A user searching millions of RDF labels should get the same bindings, duplicate counts and expression errors while the native LMDB engine does less work. For example, the engine should be able to count companies whose category contains “energy” by testing each category once and adding the number of companies using it. A filter that only needs a datatype should often read no label at all. A scan of long ASCII labels should be able to reject nonmatches without constructing a lowercase copy.

Deliver this entirely in the read and query evaluation paths. The existing indexes, persisted formats, transaction commit and recovery paths stay unchanged. Allocate no search index, cross-query cache or table proportional to the number of distinct values. There is no request to spend the previously discussed 20% memory allowance. No benchmarks, timing thresholds, broad test suites, new dependencies or configuration switches are part of this work. Establish improvement through deterministic work counts, result parity and narrowly scoped allocation assertions. These checks establish which work disappeared. Throughput and transaction latency remain unmeasured.

## Progress

- [x] (2026-12-12 21:11Z) Inspect native expression and storage paths.
- [x] (2026-12-12 21:14Z) Specify independent milestones and acceptance checks.
- [x] (2026-12-12 22:01Z) M1 Establish parity and fuse string predicates.
- [x] (2026-12-12 22:45Z) M2 Compare datatype and language metadata.
- [x] (2026-12-12 22:34Z) M3 Fuse lengths and substring comparisons.
- [x] (2026-12-12 22:34Z) M4 Compose strings and construct IRIs.
- [x] (2026-12-12 22:53Z) M5 Share repeated pure scalar expressions.
- [x] (2026-12-12 22:55Z) M6 Count filtered incoming object runs.
- [x] (2026-12-12 23:29Z) M7 Reuse bounded dictionary reader scopes.
- [x] (2026-12-12 22:39Z) M8 Search stored UTF-8 labels directly.
- [x] (2026-12-12 22:53Z) M9 Match ASCII case without allocation.
- [x] (2026-12-12 23:50Z) M10 Verify composition and document evidence.

- [x] (2026-12-13 08:51Z) Reproduce M6 parallel aggregate routing regression.
- [x] (2026-12-13 08:57Z) Restore cost competition across kernel modes.
- [x] (2026-12-13 09:07Z) Verify fixed build against attached SPARQLoscope results.

- [x] (2026-12-13 09:45Z) Establish follow-up read and matcher evidence.
- [x] (2026-12-13 09:53Z) Implement bounded read-ahead and allocation-free matching.
- [x] (2026-12-13 09:57Z) Correct unaligned native varint decoding.
- [x] (2026-12-13 10:05Z) Verify both kernels on isolated DBLP.
- [x] (2026-12-13 10:11Z) Bound speculative reads on short runs.
- [x] (2026-12-13 10:21Z) Recheck final candidate across both kernels.
- [x] (2026-12-13 12:01Z) Separate Q68 dictionary residency from compilation.
- [x] (2026-12-13 12:49Z) Compare four SPARQLoscope queries against main.

All ten original milestones and the Q68 follow-up are complete. The focused Maven selections ran one at a time. Review and follow-up verification covered generated and interpreted kernels, including serial and parallel variants.

## Surprises & Discoveries

Limiting Q39 to four workers changed the winning strategy on both builds. The selector priced parallel packed execution at 11.190 s and `factorizedTail` at 12.373 s. The four-worker rule requires the parallel price to be at most 70% of the best serial price. At 90% the packed proposal was eliminated. The actual difference was much larger and favored the packed plan.

The earlier comparison used e3898a97fb. On the current branch and clean main, the four queries had the same strategy decisions and prices across 252 measured calls. The three packed queries chose different strategies when run under extra telemetry. The normal executions recorded zero raw dictionary payload reads in the codec and no adjacency declines.

The full DBLP run and the isolated Q68 experiments measure different starting states. After Q1–67, only 25.8% of the dictionary pages in a reference Q68 scan were resident. The next request read 6.35 GB even though adjacency was ready. The four other queries flagged in that run selected packed aggregation or an adjacency census.

The final fresh-clone reads used about 8.68 GB on each kernel, 9.6% above the archived 7.92 GB, down from roughly 9.6 GB with the full initial window. The striped diagnostic counter and ramped window were measured together, so the timings cannot isolate either individual effect.

Initial probe run.acy8rEH9 reduced cold wall time by 25–27%, with 21% more disk bytes. Warm fifth calls took 0.968 s interpreted and 1.120 s compiled. Despite eliminating per-label codec allocation, the shared raw read counter still changes a single memory location from fifteen workers for nearly 13 million labels.

LWJGL can use an alignment-checking foreign memory backend when debugging. Byte sequences do not guarantee natural word alignment. A transaction can also be permanently retired before an idle worker returns its descriptors.

The dictionary uses ordered varint keys. The adjacency already traverses IDs in order, yet logical key order alone cannot prove a physical read-ahead interval. Physical page runs in the isolated DBLP clone are often contiguous. LWJGL also supplies unaligned native reads and a direct bulk copy to byte arrays, avoiding a per-record buffer view.

Q68 follow-up (2026-12-13). Both parallel kernels already call the byte matcher. Each fresh database clone read about 7.92 GB for 12,944,960 object-root tests. The matcher loop had no observed allocation but the codec allocated per-label callbacks and direct buffer views. Read logs/q68-investigation-20261213/report.md for the measurements.

M6 follow-up (2026-12-13 09:07Z) — The fixed build selected the same final route as the original attachment on all 105 queries. For Q68 Janino compilation was pending, so the selected parallel kernel ran in the interpreter. Q69–73 ran compiled. Q96 also returned to compiled parallel IR. All six Q68–73 previously ran as serial prefix counts.

M6 follow-up (2026-12-13 08:57Z) — The serial count and both parallel kernels can price the same root population. Group updates have lower bound zero after the guard. Short circuiting and variable lexical work still have uncertain cost.

M6 follow-up (2026-12-13 08:51Z) — The parallel candidates are offered. The prefix estimate misses scalar operations and models one update for the entire count, even though each accepted run adds its multiplicity. Parallel selection already applies a worker-dependent cost margin.

M6 follow-up (2026-12-13 UTC) — Q68–73 from the merged working tree on f6bf7e16c8 moved from parallel IR to serial prefixRunGroups. The six queries took 51.192 s compared with 8.760 s in the attachment. This warrants a route and cost regression test independent of timing.

The IR strategy registry distinguishes row, DISTINCT, aggregate, wildcard, type-matrix and node-domain routes. Type-matrix queries require a specialized join and can filter the edge predicate. Node-domain intersection requires a different fixture. Verify their own eligible queries separately.

The native compiler already has two ways to evaluate a string expression. The value path can preserve an RDF literal's language and direction. The string path can return just the text or signal an error. Regular expressions and string lengths already use the latter. The three string predicates currently take the former. In `LmdbNativeExpressionCompiler.java` the relevant lines read

    LmdbNativeCompiledValue left = compileValue(args.get(0));
    LmdbNativeCompiledString text = compileString(regex.getArg());

The scalar compiler already captures constants. The opportunity is to avoid intermediate values, argument arrays and redundant conversions. Plain `STR` on an existing simple string can already return the same value. `STRLEN` already consumes a precomputed length on eligible inputs. Date parts already have inline implementations.

In `LmdbNativeAggregatePlanner.tryPrefixRunGroupPlan`, the ungrouped count branch sets `prefixSlots = new int[] { pattern.s.slot }` before testing the filter's input mask. A filter reading only the object fails that test. `NativeGroupStep.appendPrefixRows` already uses `Math.addExact(state.counts[i], cursor.runRowCount())`. Preserve that arithmetic.

A worker dictionary reader is tied to the current thread. `ValueStore.WorkerDictionaryReader` rotates its native transaction after 1,024 payload lookups and can relinquish it under pressure. A query result can outlive a single call or move between threads. The lifetime of the two must stay independent.

Baseline (2026-12-12 21:46Z) — The new test initially referenced a helper that arrived after Maven collected its source list. The serial clean install included both and passed. This was a compilation issue before any optimization.

M1 (2026-12-12 22:01Z) — The isolated LCASE evaluator constructed one intermediate decoded literal at LmdbNativeFunctionLibrary.caseFold. Native and generic rows already agreed.

Verification (2026-12-12 22:01Z) — The physical invocation reports irKernelParallel and eight generated bindings but the logical projection can report nativeExecutionPath=irKernel for that same execution.

Investigation (2026-12-12 22:15Z) — An isolated dictionary without a current store generation does not prove modern core tags. A single-pattern projection has no ordinary IR fusion opportunity. A one-endpoint variable predicate can use node projection and decline a forced wildcard view.

M3 (2026-12-12 22:34Z) — The repository Substring function uses Java UTF-16 offsets, while STRLEN counts Unicode code points. An out-of-range start can be an error even when the expected result is empty.

M4 (2026-12-12 22:34Z) — The generic four-operand CONCAT used four toValue calls plus a fromValue conversion.

M8 (2026-12-12 22:39Z) — The first M8 run needed a genuine current-format store. After correcting the fixture, the old path decoded the label even for an uncached cross-chunk match.

Integration (2026-12-12 22:39Z) — M9 measured 16 bytes per chunk after instrumentation of the static cancellation method by a mock. An isolated MXBean diagnostic showed zero before mocking the interface. The cancellation check must stay in place.

M2 (2026-12-12 22:45Z) — An ID can describe a temporary value even if the same bits would encode a stored string. A certified store encoding is required to interpret a core tag. The later direct-write check shows that language presence can require a header lookup.

M5 (2026-12-12 22:53Z) — The filter planner split AND and OR before the scalar compiler saw the common inputs. The isolated child shared correctly but the bound filter still evaluated twice.

M9 (2026-12-12 22:53Z) — The guarded ASCII search now measures zero loop allocation even after other tests have instrumented the source interface.

M6 (2026-12-12 22:55Z) — Marking domain-driven enumerations before selecting the row root blocked object-grain reuse. An unapplied commit also invalidates a forced prefix request until the adjacency applier catches up.

Review (2026-12-12 22:55Z) — A nested comparison can be between two consumers of a pure string. A statically invalid regex can also register an input that its error-only evaluator will never request.

Review (2026-12-12 22:56Z) — Compressed token records can raise IllegalStateException for corrupt offsets. The ordinary decoder maps these to expression error, while the direct matcher passed them through.

Review (2026-12-12 22:57Z) — The LMDB factory has an IRI overload and an empty tag overload that may admit language datatypes without nonempty language bytes.

Review (2026-12-12 22:59Z) — The type-matrix shape admits movable scalar filters on the edge predicate. The node-domain route still requires a different fixture.

Review (2026-12-12 23:11Z) — The mixed branch needed two evaluations, and an invalid regular expression incorrectly participated in sharing. Serial IR aggregates complete their input in a separate fill call. The Sail rejects tagless language literals during captureMutationValue at commit.

Review (2026-12-12 23:13Z) — A direct dictionary writer persisted a reserved datatype without a language field even though Sail mutation capture rejects it. A datatype tag alone proves language absence for non-language literals but cannot prove presence in that case.

Verification (2026-12-12 23:21Z) — The read loops in serial aggregates, type-matrix predicate selection and worker output handoff have separate lifetime boundaries. Partial result close can retire a worker asynchronously.

M7 (2026-12-12 23:29Z) — The number of worker admissions varies slightly with partition assignment. Reader retirement checks observe the exact transaction version, so pool reuse cannot hide an active reader.

Verification (2026-12-12 23:46Z) — Callback costs varied slightly between the isolated and full class runs. Both measured zero bytes in the matcher itself.

M10 (2026-12-12 23:50Z) — The node-domain intersection has its own structural eligibility rules. Its parallel execution reports the ordinary parallel aggregate route with a distinct selected node-domain operator. The test checks both fields.

## Decision Log

2026-12-13. Balance which build runs first. Use one query per fresh JVM and DBLP clone after adjacency becomes ready. Include query preparation and result close, keep call two as the transition, and use the median of calls three through seven for each JVM's warm value. Leave OS caches alone. Check the normal projection separately over HTTP. Keep profiler sessions and diagnostic settings out of the comparison.

2026-12-13. At the user's request, follow the deterministic checks with separate DBLP measurements. Compare the verified LMDB build from 3ced312616 with clean upstream f6bf7e16c8. Report JVM startup state, page residency and HTTP order separately. Keep the diagnostic preload outside measured requests and report its cost. Use the strategy log from each measured query because telemetry can change dispatch.

2026-12-13. Keep the four-page ramp capped at 256 KiB and the striped quiescent read count. Both kernels completed the fresh scan about a quarter sooner, with less read amplification than the initial implementation. Existing noReadahead opt-out, snapshot checks, transaction lifetimes, term ownership, malformed input handling, and ordinary reads on declined leases remain in effect. No public API or format change.

Follow-up at 10:06Z. Test an initial four-page hint that grows only on a continuing physical run. Keep the existing one-increment-per-native-payload contract with a striped sum for the diagnostic counter, observing deltas after all workers finish. Recheck the same selections and compare a fresh pair of runs, never rerunning the old code.

Use explicit unaligned word access. Return borrowed descriptors to the underlying pool so late returns after shutdown are disposed of. A platform without an appropriate native linker still uses the exact cursor. Exercise the existing native Varint test with the FFM backend and debug checks before deciding whether the existing address decoder needs adaptation.

Use exact MDB_SET cursor seeks only for the retained worker lease, including backtracking and sparse keys. After a forward physical page transition, a key returned by MDB_LAST on the same live transaction bounds the advisory interval. That key can occupy an earlier physical page, in which case no hint is sent. On 64-bit Linux and macOS with native access and read-ahead enabled, request up to 256 KiB ahead per worker via madvise. Other environments retain exact cursor reads. Drop all state on lease retirement. Validate encoded field widths before native varint reads, keep the codec callback carrier thread-local and clear its query references in finally. Match short ASCII needles of one through eight bytes using word comparisons, with the existing UTF-8 validator and KMP fallback.

On 2026-12-13 the user requested bounded dictionary read-ahead, a short ASCII needle specialization and removal of per-label wrappers and callbacks. Use the existing worker snapshot and shared scalar evaluator. Keep the existing database layout and query semantics. Measure only rebuilt code. Capture pre-edit callback identity and validation coverage in focused tests.

M6 follow-up (2026-12-13 09:07Z) — Compare one fresh fixed-build run with the original attachment and the archived regressed build. Neither earlier binary was executed. Keep the exact input, client, 180 s timeout, full JSON download, no warm-up queries and 32 GiB heap. The index was ready before timing. Do not infer a stable throughput change from a single sample.

M6 follow-up (2026-12-13 08:57Z) — Keep the existing worker cost margin, generic estimate for unknown scalar work or restricted planes, and serial ungrouped prefix execution. The two test predicates have equal input size and different numbers of distinct keys, so the unforced decision tests key grain directly. No new configuration, public interfaces or persisted behavior.

M6 follow-up (2026-12-13 08:51Z) — Price unrestricted filtered directional count runs as a physical producer. Reuse the source’s exact key count, typed scalar work, existing reducer pricing and worker admission policy. Decline the exact quote if metadata cannot prove the grain.

M6 follow-up (2026-12-13 UTC) — Use the existing shared cost arbitration and preserve eligibility for serial object runs. Only run SPARQLoscope on the new build, against the attached original results, as explicitly requested for this follow-up.

- Decision — Use forced strategies and exact executed-path telemetry for the new kernel matrix. Check specialist routes with their existing structural fixtures. The requested review includes all IR families. Date/author — 2026-12-12, Codex.

- Decision — Use the existing string compiler first and share the implementation across three predicates. Rationale — This covers the requested `CONTAINS(LCASE(...))` fusion and its nested variants with one small change. Date/author — 2026-12-12, Codex.
- Decision — Prove correctness of the decoded path before adding byte and ASCII matching. Rationale — It provides an independent fallback for unsupported representations, languages and locales. Date/author — 2026-12-12, Codex.
- Decision — Exploit existing grouping and reader ownership. Rationale — A global dictionary cache or a retained reader per live result could increase memory use or impede writers. Date/author — 2026-12-12, Codex.

- Decision — Use file-level recompilation for focused mvnf runs after the complete clean build (MAVEN_ARGS=-Dmaven.compiler.useIncrementalCompilation=false), then verify again with normal compiler settings. This avoids recompiling all unchanged LMDB dependencies between selectors. Date/author — 2026-12-12 21:46Z, Codex.

- Decision — Use one simple-needle predicate compiler for all three predicates with the existing two-value compatibility route for other needles. Test work with an isolated static factory observer. Date/author — 2026-12-12 22:01Z, Codex.

- Decision — Check exact physical invocation strategy and parallel counter movement in addition to native invocation telemetry. Cap JIT tier only for the Maven launcher to reduce repeated startup work. Forked tests retain the repository JVM settings. Date/author — 2026-12-12 22:01Z, Codex.

- Decision — Create current generations through the store, retain an ordinary one-pattern projection control and also use a join for IR projection. Disable optional node projection only in the isolated wildcard fixture. Date/author — 2026-12-12 22:15Z, Codex.

- Decision — Clamp valid substring ends and compare equal-length regions, decline overflow and noninteger arithmetic. Count only to the first decisive length and use a physical summary before reading the slot. Date/author — 2026-12-12 22:34Z, Codex.

- Decision — Require a provably plain result and pure arguments before concatenating. Use the same IRI parse, base and validation rules for direct text and literal input. Date/author — 2026-12-12 22:34Z, Codex.

- Decision — Use a query-owned immutable UTF-8 prefix table admitted before allocation, shared raw literal header parsing, full-label UTF-8 validation and a four-way decision. Decode outside the callback on refusal. Date/author — 2026-12-12 22:39Z, Codex.

- Decision — Separate allocation measurement from mocked static dispatch and preserve the zero-byte requirement. Retain actual execution assertions on all forced paths. Date/author — 2026-12-12 22:39Z, Codex.

- Decision — Resolve ownership before interpreting tags. Keep the normal language spelling rule for specific tags and use RDF4J language matching for a range. Date/author — 2026-12-12 22:45Z, Codex.

- Decision — Compile shared Boolean trees before splitting filters, while retaining dedicated ID comparisons. Keep the mutable memo slots in one invocation, keyed by a pure bound scalar recipe. Date/author — 2026-12-12 22:53Z, Codex.

- Decision — Place the common cancellation checkpoint on the concrete token and delegate from the existing interface. Validate all bytes before accepting a folded match. Locale and Unicode uncertainty use the decoded path. Date/author — 2026-12-12 22:53Z, Codex.

- Decision — Choose the producer direction before marking a domain consumer and preserve that direction. For an unapplied revision check ordinary fallback, then step the applier and verify the applied overlay on the same base. Date/author — 2026-12-12 22:55Z, Codex.

- Decision — Add work assertions for both mixed Boolean trees before adjusting the planner and registration guards. Retain direct comparison specialization when independent. Date/author — 2026-12-12 22:55Z, Codex.

- Decision — Exercise malformed callback exceptions under negation and keep cancellation distinct, including the original decoder control. Date/author — 2026-12-12 22:56Z, Codex.

- Decision — Check those actual terms against generic evaluation. If a language datatype is ambiguous, consult only its header for presence. Keep all zero-read proofs for tags that are conclusive. Date/author — 2026-12-12 22:57Z, Codex.

- Decision — Supplement specialist route tests with a real edge predicate expression and a bounded scope on the coordinator. Prove admission behavior separately from ordinary IR filters. Date/author — 2026-12-12 22:59Z, Codex.

- Decision — Keep direct ID-only children separate, but let a common parent share through nested comparisons. Compile a static regex error with dependency-only registration. Scope serial aggregate fills before any group projection. Check the lower-level dictionary separately from the Sail. Date/author — 2026-12-12 23:11Z, Codex.

- Decision — Preserve all truth checks. Separate the zero-lookup proof for conclusive tags from eight header-only reads for ambiguous cases and explicitly check zero label decodes. Retain the raw callback count. Match the decoder treatment of malformed token access while preserving cancellation and deadlines. Date/author — 2026-12-12 23:13Z, Codex.

- Decision — Observe actual transaction admission and retirement by transaction version. Use the existing cancellation check during a full output queue wait. Only the base query source gains an internal optional operation, needed by the paired dataset and native loops in different packages. Test-only bridges expose existing counters and the admission observer across package boundaries. Date/author — 2026-12-12 23:21Z, Codex.

- Decision — Keep buffered input reads on the current thread and release them before returning each serial pull. The optional @InternalUseOnly base-source method defaults to declining. Its public overrides implement the same internal capability. The Java source audit found no other production API expansion. Date/author — 2026-12-12 23:29Z, Codex.

- Decision — Verify the complete fusion class and long-literal regression with normal Maven compiler settings. Keep focused file-level recompilation for the remaining individual checks. Confirm exact telemetry for all four node-domain modes. Date/author — 2026-12-12 23:46Z, Codex.

- Decision — Exercise the complete scalar matrix in every eligible execution family. Check specialist routes on their own eligible shapes. Keep allocation assertions separate from reader costs and report work by scan. No elapsed-time inference is warranted. Date/author — 2026-12-12 23:50Z, Codex.

## Outcomes & Retrospective

Four-query follow-up against f6bf7e16c8. Java 27.0.1, 32 GiB maximum heap, 613,629,327 statements. All direct counts matched. The following medians are seconds across 36 JVMs with direct adjacency enabled and the optional node-predicate projection disabled. The default parallel worker limit was 15.

| Query | Count | Pairs | Main cold | Branch cold | Main warm | Branch warm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q39 EXISTS | 61,961,860 | 6 | 2.3516 | 2.4416 | 2.0302 | 2.0033 |
| Q104 literal count | 171,292,732 | 4 | 0.6686 | 0.6712 | 0.0650 | 0.0643 |
| Q47 multicolumn join | 30,807,854 | 4 | 0.9059 | 0.9392 | 0.2454 | 0.2453 |
| Q45 restrictive UNION | 0 | 4 | 1.6642 | 1.6890 | 1.1489 | 1.1839 |

One default server per build ran five sweeps of Q39, Q45, Q47 and Q104. All 20 paired response bodies matched. First-request differences ranged from −2.9% to +2.4%. The large historical differences did not recur at the original magnitude. Small changes remain uncertain. Q47 was slower cold in three of four direct pairs and on HTTP. Q45 was slower warm in two of four direct pairs and on HTTP.

On both builds Q39 spent over 99% of recorded lock-wait time in the state lookup from `StatementPatternExistsFilter.accept`. Q47 allocated about 19.3 GB per warm call. In one diagnostic JVM per build, disabling bulk runs reduced this to 1.76 GB and warm time to 0.137–0.138 s with the same packed route. Q45 spent about 87% of sampled query CPU expanding rows before equality filtering. Q104 counted 449,506 pages from headers in a separate census explanation. The earlier server logs put 147 ms of its 153 ms increase before strategy selection. The logs cannot identify the cause within that interval. See local `logs/q39-q104-q47-q45-20261213/report.html`, `pairs.csv`, `http-phases.csv` and `results.json`.

Q39 diagnostic at four workers, one JVM per build and strategy. The automatic choice took 33.876 s warm on main and 33.807 s on the branch. Forcing `packedFtreeAggregate(parallel)` took 1.446 and 1.428 s respectively. Every call returned 61,961,860. The four-worker packed run also beat the 15-worker default. Investigate the cost estimates and synchronization together before changing a general selection threshold. The controls used existing settings and made no changes to production code.

DBLP follow-up. All 105 requests completed in the candidate run, with 67.057 s summed client time and 3.546 s for Q68. In 24 fresh JVMs, all 216 isolated Q68 evaluations returned 521,800. Cold medians fell from 7.527 to 5.794 s for interpreted parallel IR and from 7.573 to 5.913 s for compiled parallel IR. Warm medians fell from 0.953 to 0.459 s for both. The candidate read about 9% more bytes on cold files. In two separate HTTP replays, interpreted Q68 took 3.866 s on the ordinary prefix and 0.574 s after 3.268 s of dictionary preparation. A separate startup query took 6.071 s and brought the first Q68 after Q1–67 to 0.428 s. That shifts work into startup. See the local logs in `logs/sparqloscope-dblp-adaptive-20261213/` and `logs/q68-isolation-20261213/report.md`.

Final follow-up evidence at 2026-12-13 10:21Z. The archived JAR SHA-256 is 61d788b581467391624bfd2d9e8a1786cc57b675957791ee05395d402646536a. See logs/q68-opt-20261213/adaptive-gate/commands.txt and evidence.txt for the copyright and format checks, root quick clean install and selected LMDB verify. All 117 tests passed without skips. The matcher-only allocation check observed zero bytes. All eleven changed Java files matched the archived measurement source. The previous executions were not repeated on an older binary.

The command in logs/q68-opt-20261213/probe/run.sh uses --execute followed by the adaptive-gate JAR path and SHA-256 above. Logs and paired comparisons are under probe/run.q2d74VIv and logs/q68-opt-20261213/report.md. All 25 calls passed route and result checks, including three executed plans. Both routes retained 12,944,960 object roots and filter tests, 12,935,230 raw reads, 514,807 accepted roots and count 521,800. JFR sampled the short matcher and OS hints in both tiers. No per-label direct buffer views or codec callbacks were sampled. Warm fifth-call allocation changed from 1,870 to 8.37 MB interpreted and from 2,904 to 7.22 MB compiled. First-scan times changed from 7.512 to 5.528 seconds interpreted and 7.627 to 5.700 seconds compiled. Warm fifth calls changed from 0.941 to 0.530 seconds and 0.930 to 0.374 seconds, respectively. These single observations use direct repository calls with separate APFS clones on macOS. They cannot be compared directly to the 3.816-second HTTP run. Linux hint performance, transaction latency, production cache state and full-suite timings remain unmeasured.

The new DictionaryReadAheadTest#shortRunsDoNotSpeculateAFullWindow failed on a 262,144-byte window instead of 65,536 bytes for 16 KiB pages. It passed after the four-page ramp. The synthetic bound uses page units to cover 64 KiB pages. Exact commands and Surefire snippets are in logs/q68-opt-20261213/{red-window,green-window}. The counter is now a LongAccumulator. Test observations use completed-query deltas without resetting process-wide state.

The initial candidate c926480a passed 116 focused checks and the strict Varint test. All 25 probe invocations were checked in logs/q68-opt-20261213/probe/run.acy8rEH9. Both profiles include the word matcher and OS advice, with no sampled per-label native views or codec callbacks. The initial full window requested as much as 256 KiB on seeing only two adjacent physical pages, including short runs.

The same VarintTest#nativeAddressDecodeMatchesByteBufferAcrossLengthsAndAlignments command with FFM and debug enabled passed 1/1 in logs/q68-opt-20261213/varint-after. The only change in Varint is use of the three unaligned LWJGL load methods.

With -Dorg.lwjgl.system.memoryBackend=ffm -Dorg.lwjgl.util.Debug=true the existing VarintTest#nativeAddressDecodeMatchesByteBufferAcrossLengthsAndAlignments errored at Varint.getShortBigEndian on an odd address. See logs/q68-opt-20261213/varint-before/surefire-reports. Use explicit unaligned loads for all three field widths and repeat this exact selector before measurement.

The integrated gate passed 116 focused tests in ten selections with zero failures, errors or skips. The command list, copyright and formatting reports, quick install, targeted verify and Surefire reports are in logs/q68-opt-20261213/integrated. The reader seek test passed alongside the short-needle and nested-callback tests. No timing inference is made from Maven.

Pre-change mvnf LmdbNativeShortNeedleTest passed three methods. LmdbPairedReadViewAdmissionTest#dictionaryScanKeepsExactKeysAcrossSeeksAndLeaseRotation passed one method across 4,096 keys, repeated, sparse and nested reads. The latter Maven invocation flagged in-flight matcher formatting after Surefire. The next gate starts with copyright and formatting. Reports are in logs/q68-opt-20261213/pregreen-{short-needle,reader}/surefire-reports.

The initial quick install passed. A missing import in the new test prevented the first baseline from compiling. After fixing it, mvnf LmdbNativeValueOverlayTest#directContainsHonorsRecordBoundaries passed 1/1. The new LmdbNativeValueOverlayTest#matchingReusesReadersAndIsolatesNestedLookups failed 1/1 on different raw callback objects. See logs/q68-opt-20261213/{baseline,red-codec}/surefire-reports. Each mvnf selector uses --retain-logs.

Q68 follow-up starts at f6bf7e16c827874f4e13c93fd9c7e1bc23c932ee with the previous 42 source and plan changes preserved. Use logs/q68-opt-20261213 for new evidence. Run mvnf with --retain-logs on each new method and repeat after changes. Recompile the local probe against the new LMDB JAR and verify fresh-clone disk counters, warm CPU and allocation samples and both executed plans as in logs/q68-investigation-20261213. No earlier build is to be benchmarked again.

M6 follow-up (2026-12-13 09:07Z) — Finished on f6bf7e16c8 plus the local changes. Header and formatting checks and git diff --check passed. Ran python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs -- -DskipITs -Dtest=NativeAggregateMetadataCostTest,LmdbPrefixRunQueryTest,LmdbNativePrefixRunFilterProbeCleanupTest,LmdbNativeFilterFusionTest,LmdbNativeSelectorTest,LmdbNativeIrAggregateParallelTest,LmdbNativeKernelInterpreterParityTest with 134 tests passed and none skipped (logs/mvnf/20261213-085849-verify.log). Tests and server packaging checks are under logs/sparqloscope-dblp-m6-20261213/tests/. The fixed server c564c9c51157 contains the tested LMDB and query-evaluation classes. Run evidence, results.json, routes.json, sample-verification.json and comparison.html are in logs/sparqloscope-dblp-m6-20261213/. All 105 queries completed on 613,629,327 statements with no restarts, returning 11,101,142 rows. Compared with the attachment, 100 responses matched by hash, four more by RDF binding sequence and Q51 differed only in valid samples. Checked all 24 sample memberships across the three archives. Summed time was 70.909 s, down from 113.076 s regressed and 73.617 s original. Q68–73 took 8.846 s versus 51.192 s regressed and 8.760 s original. Across all queries 73 improved and 32 slowed versus the original. Geometric mean fell 3.43% and median rose 4.13%.

M6 follow-up (2026-12-13 08:57Z) — Extended NativeAggregateMetadataCostTest#filteredObjectCountsCompareSerialRunsWithBothParallelKernels passed in logs/mvnf/20261213-085533-verify.log. One test, no failures, errors or skips. Both CONTAINS and REGEX count 36,864 of 69,632 rows for the 65,536-label case, including duplicates. Tests assert both directions of price ordering, the selected unforced routes, and parity with both serial modes and generic evaluation. Header check passed. Independent review found no blocker. Check ordinary dispatch in the fixed server logs as well.

M6 follow-up (2026-12-13 08:54Z) — NativeAggregateMetadataCostTest#filteredObjectCountsCompareSerialRunsWithBothParallelKernels passed in logs/mvnf/20261213-085302-verify.log (1 test, no failures, errors or skips). Both parallel variants won for 65,536 roots and prefix runs won for four. Extend the regression with direct price comparisons and serial parity before the final build.

M6 follow-up (2026-12-13 08:51Z) — Pre-change NativeAggregateMetadataCostTest#filteredObjectCountsCompareSerialRunsWithBothParallelKernels failed as intended in logs/mvnf/20261213-085019-verify.log. The report in tests/red/surefire-reports/ under the follow-up directory records expected irAggregateParallel but was prefixRunGroups. The 65,536-root fixture had a serial estimate of 8,509,408 ns and a compiled parallel estimate of 13,185,120 ns. These are planner estimates only.

M6 follow-up (2026-12-13 UTC) — The merged build and 42 integration checks passed before this follow-up. The previous run and attachment are archived in logs/sparqloscope-dblp-fusion-20261213/. New evidence goes under logs/sparqloscope-dblp-m6-20261213/.

Started on 2026-12-12 at 21:34Z with JDK 27.0.1, HEAD 7ea5bf1bd83dfba095a22dada9b1d9b7ff68ed15 and no tracked edits. Previous initial evidence and build log are preserved in logs/mvnf/fusion/. Each run there has a UTC time and selector in its directory name, the mvnf output in run.log and a copy of the corresponding core/sail/lmdb/target/surefire-reports/*.txt. The command for each selector is python3 .codex/skills/mvnf/scripts/mvnf.py 'SELECTOR' --retain-logs. No throughput or latency measurements are planned.

Baseline (2026-12-12 21:46Z) — LmdbNativeExpressionFilterTest#stringFunctionFilterDoesNotMaterializeStoredLiterals passed 1/1 with count 2, positive compiled filters, zero lazy calls and between 1 and 4 native payload reads. See initial-evidence.txt and logs/mvnf/20261212-214439-verify.log.

M1 (2026-12-12 22:01Z) — LmdbNativeFilterFusionTest#simpleNeedleUsesStringEvaluator failed its work assertion in 214607 and passed 1/1 in 215421. No decoded factory calls in the three simple-needle cases. The tagged control still constructs its language-aware intermediate value. The category fixture returned count 4 and four rows.

Verification (2026-12-12 22:01Z) — Pre-change observed work in 214730 was nestedLoop only, despite count 4. In 215012 the seven row modes each returned 4096 expected rows but incurred 4100 to 4126 admissions. M2 and M8 fixture setup needs a current-generation store to exercise known tags.

Investigation (2026-12-12 22:15Z) — M3 baseline 220218 observed numeric RDF construction. M4 baseline 220628 observed four toValue and one fromValue calls. M5 baseline 220435 read a normalized input three times. M6 215852 passed one incoming open, three representatives, six rows and count four before a separate projection forcing error. M7 221231 and 221409 passed pressure, rotation, map growth, fresh lookup and concurrent snapshots with 4096 old and 4097 new rows. The first M10 matrix reached all 12 ordinary IR row, DISTINCT and aggregate modes before the wildcard opener declined (220017).

M3 (2026-12-12 22:34Z) — LmdbNativeFilterFusionTest#lengthAndRegionComparisonsPreserveBoundaries went from a factory invocation in 220218 to 1/1 passing in 222619, without a numeric RDF result or delegated substring value. Supplementary characters, combining marks, extreme lengths and summary access passed.

M4 (2026-12-12 22:34Z) — LmdbNativeFilterFusionTest#concatenationBuildsOnlyTheRequiredResult failed in 220628 then passed 1/1 in 223018. The isolated plain CONCAT bypassed generic conversions. IRI consumed the completed text. A join against a stored term, relative and invalid IRIs, and the all-tagged control passed.

M8 (2026-12-12 22:39Z) — LmdbNativeValueOverlayTest#directContainsHonorsRecordBoundaries failed with an unexpected decode in 221518. It passed 1/1 in 223312, with one raw or overlay callback and zero full-label decodes per eligible uncached label. The suite checks invalid encodings, header boundaries, raw accounting, missing records, budget refusal and cancellation.

Integration (2026-12-12 22:39Z) — LmdbNativeFilterFusionTest#composedFiltersPreserveBindingsAcrossEngines passed 1/1 in 223715. This covers four adjacency/overlay configurations, the two ordinary row routes, twelve serial/parallel generated/interpreted row, DISTINCT and aggregate IR routes and four wildcard routes. The separate structural kernel checks remain pending.

M2 (2026-12-12 22:45Z) — LmdbNativeFilterFusionTest#metadataTestsAvoidUnnecessaryDecodes measured 19 raw payload reads before (222010) and zero in the first implementation (223903, 1/1). Review narrowed the proof. See 232526 for the final header checks. The custom datatype control decoded. Case, subtag, direction, sentinel, nonliteral and temporary-ID controls passed.

M5 (2026-12-12 22:53Z) — LmdbNativeFilterFusionTest#repeatedExpressionsRemainLazyAndRowLocal failed in 220435 and 224433, passed in 224847. Normalization reads fell from three to one for reached branches and from two to one through the filter planner. Skipped branches did zero work. Two bounds consulted the length summary once. Row reuse, rebinding, errors and 12 overridden calls passed.

M9 (2026-12-12 22:53Z) — LmdbNativeFilterFusionTest#asciiMatchingPreservesCaseAndLocale failed in 221737 and 223501 and passed in 224519. The VM measured zero allocated bytes over 1,000 scans each at 256 and 16,384 bytes. Separate read costs were 487.024 and 467.280 bytes per raw read and 416.288 and 416.728 per overlay read. Prepared reuse, changed locales, expansions and suffixes passed.

M6 (2026-12-12 22:55Z) — LmdbPrefixRunQueryTest#filteredCountUsesIncomingRunsAndPreservesMultiplicity failed in 214730 and 222258 and passed in 225404. One incoming scan emitted three representatives and counted six visible rows for a result of four. Both serial IR projections performed three filter evaluations and emitted four rows. After two removals and an addition the pinned reader still saw four. The applied overlay yielded three representatives over five visible rows and count three. Bound subjects, subject-dependent filters, named graphs, no adjacency and no matches passed.

Review (2026-12-12 22:55Z) — M5 review follow-up is open. M6 passed and M7 remains the active milestone.

Review (2026-12-12 22:56Z) — M8 review follow-up is open. Serial aggregate baseline 225458 recorded 4,104 admissions for 4,096 rows in each kernel.

Review (2026-12-12 22:57Z) — M2 tag sufficiency is under review.

Review (2026-12-12 22:59Z) — Producer schedule passed 80/80 in 225243, filter probe cleanup 1/1 in 225549, function differential 24/24 in 225636. The blocked-output cancellation test failed in 224640 and passed in 225730.

Review (2026-12-12 23:11Z) — LmdbNativeFilterFusionTest#repeatedExpressionsRemainLazyAndRowLocal+invalidRegexKeepsDependenciesWithoutSharingUnusedText failed 2/2 in 225815 and passed 2/2 in 230906. LmdbNativeScalarPlanTest passed 28/28 in 230508 including the pinned registry replacement. LmdbPairedReadViewAdmissionTest#serialIrAggregateFiltersReuseDictionaryReaderAdmission passed both variants in 230635 with 11 admissions each. Type-matrix predicate baseline 230747 saw 69 admissions and 67 payload reads in each variant. LmdbLegacyCalendarNativeCodecTest passed 52/52 in 230023. The malformed callback reproduced in 230243, the Sail tagless fixture was rejected in 230357 before evaluation.

Review (2026-12-12 23:13Z) — LmdbNativeValueOverlayTest#directContainsHonorsRecordBoundaries passed in 231107 after the corrupt token failure in 230243. LmdbNativeFilterFusionTest#languageDatatypeAloneDoesNotProveNonemptyLanguage reproduced FALSE instead of TRUE in 231147. This supersedes the initial M2 assumption that every language datatype proves a nonempty tag.

Verification (2026-12-12 23:21Z) — LmdbPairedReadViewAdmissionTest#rowAndSerialFiltersReuseReadersWithoutLeakingScopes passed 7/7 in 231313. For 4,096 labels batch and both serial row kernels used 23 admissions each. Generated parallel IR used 5, interpreted parallel IR, pipelines and packed workers used 6 each. LmdbTypeMatrixTest#filteredTypeMatrixReusesPredicateDictionaryReader passed all four routes in 231432 with 3 coordinator admissions and 67 payload reads each. The tagless dictionary regression passed in 231533. Expression semantics and repeatability passed 15/15 and 3/3 in 231225 and 231642.

M7 (2026-12-12 23:29Z) — LmdbPairedReadViewAdmissionTest passed 26/26 in 232806, including ordered TopK, cancellation, failure, cross-thread resume, exhaustion, partial close, writer snapshots, pressure, growth and refresh. For 4,096 distinct labels there were 23 batch and serial row admissions, 6 per parallel row strategy and 11 per serial aggregate strategy in logs/mvnf/20261212-232807-verify.log. LmdbNativeFilterFusionTest#metadataTestsAvoidUnnecessaryDecodes passed in 232526, confirming zero reads on conclusive metadata and eight header lookups with no full decodes for ambiguous checks. LmdbNativeValueOverlayTest passed 13/13 in 232730. The four exact node-domain routes passed in 232125.

Verification (2026-12-12 23:46Z) — LmdbNativeFilterFusionTest passed 9/9 in 233604. The final VM readings in logs/mvnf/20261212-233605-verify.log were 0 bytes for both isolated loops, 464.536 and 454.584 bytes per raw read and 432.112 and 416.848 bytes per overlay read. The long-literal reference passed in 233055 and prefix runs passed 22/22 in 232931. Copyright and formatter checks succeeded. The formatter made no source edits. See logs/mvnf/fusion/copyright.log and format.log.

M10 (2026-12-12 23:50Z) — LmdbNativeFilterFusionTest#composedFiltersPreserveBindingsAcrossEngines passed in 223715 and as part of the complete class in 233604. Four fresh adjacency and overlay configurations matched the reference. Generated and interpreted execution was checked for serial and parallel row, DISTINCT and aggregate kernels, wildcard variants, and the separate type-matrix and node-domain cases. Scope boundaries, graph bindings, duplicate counts, computed terms and prepared-query reuse passed. Final review covered the shared compiler, planner, record reader, thread-confined lifetimes and cancellation behavior. The independent follow-up found no outstanding correctness issue in the amended metadata, Boolean sharing or record-error paths.

### Verification summary

These are the final successful selections for each area as the changes landed. The totals exclude earlier method runs and retries. Every listed report had a positive test count, zero failures, zero errors and zero skipped tests. The UTC archive column identifies `logs/mvnf/fusion/<time>-<selector>/`, which preserves the runner output and the corresponding Surefire text report. The full verify logs are in `logs/mvnf/`. The initial and final stored-literal hit tests both passed.

| Selector | UTC archive | Verify log | Tests |
| --- | --- | --- | ---: |
| `LmdbNativeFilterFusionTest` | 233604 | `20261212-233605-verify.log` | 9 |
| `LmdbNativeFunctionLibraryDifferentialTest` | 225636 | `20261212-225637-verify.log` | 24 |
| `LmdbNativeScalarPlanTest` | 230508 | `20261212-230510-verify.log` | 28 |
| `LmdbNativeExpressionSemanticsDivergenceTest` | 231225 | `20261212-231226-verify.log` | 15 |
| `LmdbNativeExpressionRepeatabilityTest` | 231642 | `20261212-231643-verify.log` | 3 |
| `LmdbNativeProducerScheduleTest` | 225243 | `20261212-225244-verify.log` | 80 |
| `LmdbPrefixRunQueryTest` | 232931 | `20261212-232933-verify.log` | 22 |
| `LmdbNativePrefixRunFilterProbeCleanupTest` | 225549 | `20261212-225550-verify.log` | 1 |
| `LmdbPairedReadViewAdmissionTest` | 232806 | `20261212-232807-verify.log` | 26 |
| `LmdbNativeLazyProjectedResultTest` | 234857 | `20261212-234857-verify.log` | 30 |
| `LmdbNativeValueOverlayTest` | 232730 | `20261212-232731-verify.log` | 13 |
| `LmdbLegacyCalendarNativeCodecTest` | 230023 | `20261212-230026-verify.log` | 52 |
| `LmdbLongLiteralContainsFilterTest#nativeEngineAgreesWithInterpretedEngine` | 233055 | `20261212-233056-verify.log` | 1 |
| `LmdbNativeExpressionFilterTest#stringFunctionFilterDoesNotMaterializeStoredLiterals` | 234745 | `20261212-234747-verify.log` | 1 |
| `LmdbNativeKernelExecutionParallelFailureTest` | 234606 | `20261212-234608-verify.log` | 39 |
| `LmdbTypeMatrixTest#usageAndLinkageMatricesUseSerialIrWithOneWorker+projectionFreeLinkageUsesRootOrdinalMorselsInParallel` | 224352 | `20261212-224353-verify.log` | 4 |
| `LmdbTypeMatrixTest#filteredTypeMatrixReusesPredicateDictionaryReader` | 231432 | `20261212-231433-verify.log` | 4 |
| `LmdbKernelExistsIntersectTest#existsIntersectionAnswersTheDistinctNodeCount` | 232125 | `20261212-232126-verify.log` | 4 |
| `LmdbNativeIrAggregateParallelTest#sipKeyWildcardParallelUsesWholePredicateWindows` | 225103 | `20261212-225104-verify.log` | 1 |

357 tests across 19 selectors.

The final scoped audit covered 38 Java files, the two engine documents and this plan. Copyright, import and whitespace checks, Maven formatting and `git diff --check` passed. The only production visibility change is the internal dictionary reader operation needed across the storage and evaluation packages. Reader overrides implement that contract. Other public overrides are implementations of internal interfaces, and the new test-only bridges expose existing observations across the test package boundary.

The results show the work removed for the covered inputs. No throughput, writer latency or overall memory measurement was performed. Run reuse is local to a certified scan. Ineligible scans, unproven ID ownership, unsupported transforms, non-ASCII case conversions, incompatible or unproven term representations and refused pattern reservations retain ordinary evaluation. A projected label can still require a separate read. The changes add no index, persistence change, configuration or dependency.

## Context and Orientation

LMDB stores RDF terms in a dictionary and statements as numeric identifiers (IDs). Some IDs encode a complete small value, others encode only a datatype and a dictionary reference. Native queries can also create temporary IDs for constants and computed terms. The owner of an ID determines how to interpret it. A slot is one variable's position in a row. A dependency mask records which slots an expression reads. A filter has three possible outcomes, true, false and error. Only true keeps a row at a final filter. Negation, Boolean combinations, `IF`, `COALESCE` and `BIND` can observe the difference between false and error.

Use the following directories as exact prefixes for file names below. Set these shell variables in a fresh shell from the repository root.

    lmdb=core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb
    evaldir="$lmdb/evaluation"
    tests=core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb
    evaltests="$tests/evaluation"
    strings=core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/function/string

In `$evaldir/LmdbNativeExpressionCompiler.java`, `compileTruth` and `compileCompare` produce evaluators for filters. `$evaldir/LmdbNativeScalarExpressionCompiler.java` provides `compileString`, `compileValue` and `compileNumeric`. `$evaldir/LmdbNativeSlotResolver.java` defines the compiled result types, row access and string compatibility checks. `$evaldir/NativeScalarPlan.java` captures the expression, fixed slot mapping and evaluation rules. The worker binding methods in the expression compiler rebuild evaluators for each execution source. `$evaldir/LmdbNativeFunctionLibrary.java` identifies supported built-ins and delegates other supported functions to the generic implementation. Use `$strings/Substring.java`, `StrBefore.java`, `StrAfter.java`, `Concat.java`, `LowerCase.java` and `UpperCase.java` in that directory as behavioral references.

The incoming adjacency index groups visible statements by object for a predicate. A run is a consecutive group of statements with the same selected key. `$evaldir/LmdbNativeAggregatePlanner.java` chooses run keys. `$evaldir/NativeGroupStep.java` consumes runs. `$evaldir/LmdbNativeProducerSchedule.java` can already place a reusable operation at a level where its inputs stay constant. `$evaldir/NativeExpressionDomain.java` already reuses some results for identical input tuples.

`$evaldir/LmdbNativeValueCodec.java` resolves stored IDs through `$lmdb/ValueStore.java`. A read can return bytes from LMDB or use the optional compressed, memory-resident copy of the same records through `$lmdb/valueoverlay/ValueStoreRecordVisitor.java`. Both views expire when the callback returns. `$lmdb/LmdbSailStore.java` owns the paired statement and dictionary snapshot, which determines what a particular query can see.

## Plan of Work

Start with the low-complexity string fusion in M1. M2 through M5 extend expression evaluation. M6 targets high repetition and M7 targets repeated dictionary access. M8 and M9 are higher-risk optimizations for long strings and mostly unique labels. M2 through M7 can be validated independently after M1. M8 uses the classification and reader rules from M2 and M7. M9 depends on M8. Keep each change independently reviewable.

The original estimates guide the order of implementation. The first three changes can ship independently of the two byte-level changes.

| Requested optimization | Milestone | Potential benefit | Complexity | Risk |
| --- | --- | --- | --- | --- |
| Fuse `CONTAINS` and `LCASE` | M1 | High | Low | Low |
| Evaluate once per distinct object in an eligible scan | M6 | Very high for repeated values | Low–medium | Low–medium |
| Reuse dictionary readers | M7 | Moderate–high | Low–medium | Low–medium |
| Search UTF-8 bytes directly | M8 | High for long literals | Medium | Medium |
| Match ASCII case without allocation | M9 | High | Medium | Medium |

Reader lifetime errors can affect concurrent queries. Treat M7 as concurrency-sensitive regardless of its relative estimate.

For every milestone, use the verification procedure under Concrete Steps. Each selector below names a proposed test method unless explicitly described as existing. Add it to the named class under `$evaltests` unless another folder is given. Include both an example that selects the optimization and a nearby example that must decline. A passing query that silently used the generic engine is insufficient evidence.

Every optimization must keep the original compiled path for unproven cases. Declining an optimization at compile time is different from producing an error for a particular row. Check arity, the actual query-pinned built-in implementation via `LmdbNativeFunctionLibrary.entry(FunctionCall)`, and all existing family settings at each recognized level. Preserve the original expression's required mask, effect classification, strict comparison mode, scope and worker rebinding. Never bypass a replacement function simply because its URI is familiar. Apply shared logic at the compiler boundary so serial, batch, interpreted native and generated native consumers agree. Keep generic RDF4J functions unchanged.

### M1. Fuse string transformations with predicates

Create `$evaltests/LmdbNativeFilterFusionTest.java` using the repository setup and native-on/off comparison pattern in `$evaltests/LmdbNativeFunctionLibraryDifferentialTest.java`. Use the fixture in Validation and Acceptance. Add `simpleNeedleUsesStringEvaluator` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFilterFusionTest#simpleNeedleUsesStringEvaluator' --retain-logs

In `LmdbNativeExpressionCompiler.compileFunctionTruth`, recognize a two-argument built-in `CONTAINS`, `STRSTARTS` or `STRENDS` with a bound constant simple `xsd:string` second argument. Support both a value constant and a variable node carrying a constant. Capture its label once. Call `compileString` on the complete left expression. It already handles the variable itself, `STR`, `LCASE`, `UCASE`, `LANG` and their valid nesting. If the string compiler declines, keep the old evaluator. A null string means error. Otherwise use Java `contains`, `startsWith` or `endsWith`. Evaluate the left operand even for an empty needle. Leave tagged, directional and variable needles on the full two-value compatibility path.

Prove the selected evaluator handles `CONTAINS(LCASE(?v), "oslo")`, `STRSTARTS(UCASE(STR(?v)), "OS")` and `STRENDS(STR(?v), "lo")` without the generic case-function argument array or intermediate case-converted RDF literal. M1 may still allocate a transformed Java string. Preserve case in the needle, including the false result of `CONTAINS(LCASE("Oslo"), "OS")`. Test nested `IF` and `COALESCE`, unbound input, non-string literals, incompatible languages and directions, and an overridden function. Run the existing `LmdbNativeExpressionFilterTest#stringFunctionFilterDoesNotMaterializeStoredLiterals` too.

### M2. Compare metadata before decoding labels

Add `metadataTestsAvoidUnnecessaryDecodes` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFilterFusionTest#metadataTestsAvoidUnnecessaryDecodes' --retain-logs

Specialize equality and inequality in `compileCompare` in either operand order. For `DATATYPE(?v) = xsd:string` and other known core datatypes, compare the expected tag with `$lmdb/ValueIds.java`'s `encodedCoreDatatypeTag(id)` when nonzero. Use `compileTypeTest` as an example of resolving ID ownership. Check boundness, the null-context sentinel, the ID's owner, term kind and supported store encoding before reading ID bits. Unbound and nonliteral inputs must produce the original error. Resolve temporary IDs, unknown tags, custom datatypes and any uncertain cases normally.

For `LANG(?v) = ""`, its inequality and `LANGMATCHES(LANG(?v), "*")`, use only tags that prove language presence or absence, including directional strings. For a specific tag, use the existing `compileString(Lang)` policy and compare the resulting string directly for ordinary equality. Use `Literals.langMatches` for a simple language range. Preserve configured language spelling. A language range can match a subtag where equality cannot. Do not apply this transformation to an ill-typed range. Test `en`, `en-GB`, `EN`, both base directions, no language, invalid inputs under negation, and constants on either side. Prove zero dictionary payload reads for known-tag decisions on an isolated evaluator. Unknown tags must exercise decoding.

### M3. Compare lengths and string regions directly

Add `lengthAndRegionComparisonsPreserveBoundaries` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFilterFusionTest#lengthAndRegionComparisonsPreserveBoundaries' --retain-logs

In `compileCompare`, recognize `STRLEN(expr)` compared with an exact, valid integer constant. Reverse the operator when the constant is on the left. Preserve an available `NativeResultCell` length summary before reading text. After validating the input, use emptiness for zero tests and stop counting Unicode code points as soon as the comparison is determined. For example, `>= 10` and `< 10` can stop at ten. Avoid overflow for extreme thresholds. Keep unsupported numeric promotions and malformed constants on the existing comparison path. Prove no numeric RDF value is built, including for `STRLEN(STR(?v)) > 0`. Test supplementary characters, combining marks and empty strings.

For `SUBSTR(STR(?v), 1, 8) = "accepted"`, compare the prefix directly. Generalize to constant regions with the same start, end, rounding, bounds and string indexing rules as RDF4J's `Substring`. The current implementation uses Java substring offsets. Only use a prefix test when the requested width and the comparison operand make it equivalent. A shorter input can equal a shorter comparison operand after truncation. Fall back on ambiguous arithmetic or error cases. For `STRBEFORE` and `STRAFTER` equality or inequality, locate the first delimiter and compare the appropriate region without creating a substring. A missing delimiter gives an empty string. An empty delimiter has different before and after results. Start with provably plain string results and compatible constants. Keep language-sensitive comparisons on the original path. Exercise empty, absent, repeated and trailing delimiters, negative or out-of-range positions, shorter inputs and non-BMP characters. Prove eligible comparisons avoid the delegating string function.

### M4. Build CONCAT and IRI results once

Add `concatenationBuildsOnlyTheRequiredResult` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFilterFusionTest#concatenationBuildsOnlyTheRequiredResult' --retain-logs

In `LmdbNativeScalarExpressionCompiler.compileLibraryFunction`, compile arbitrary-arity built-in `CONCAT` with at least one provably plain string operand, for example `CONCAT(STR(?first), " ", STR(?last))`. A successful call then has a plain result. Evaluate each operand once in order into one local builder using the string compiler. Validate every operand. Do not move an error ahead of observable calls. Decline expressions whose evaluation behavior cannot be preserved, including effectful arguments. Retain full language and direction propagation for the all-tagged case through the generic evaluator.

In `LmdbNativeExpressionCompiler.compileIriFunction`, let an eligible `IRI(CONCAT(...))` feed its completed string directly into the same URI parsing, relative resolution and factory validation as the current literal branch. Factor that branch into one shared helper. Preserve IRI passthrough for other inputs. Do not omit the intermediate binding if the query exposes or reuses it. Test a relative IRI with and without a base, an invalid IRI, an unbound operand, a tagged-only concatenation and a computed value joining an existing stored value. Verify the fused case bypasses both the decoded-argument and generic RDF argument arrays.

### M5. Evaluate a repeated pure expression once per invocation

Add `repeatedExpressionsRemainLazyAndRowLocal` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFilterFusionTest#repeatedExpressionsRemainLazyAndRowLocal' --retain-logs

In `LmdbNativeExpressionCompiler.compileTruth`, identify shared string or length expressions across arbitrary nested Boolean branches. For example, three substring tests on `LCASE(STR(?v))` should compute the normalized string once when needed. A lower and upper bound on `STRLEN(STR(?v))` should share one length calculation. Use `NativeScalarPlan`'s structural identity and effect rules over the bound slot mapping. Require the same input slots, value kind, scope, semantics and a pure, repeatable expression. Never merge different volatile calls, overridden functions, unknown callbacks, subqueries or distinct binding scopes.

Compile repeated consumers into a shared evaluator local to one invocation. Prefer a local variable for simple groups. For nested groups, pass a fixed-size, invocation-owned set of result slots only where a repetition exists. Distinguish unevaluated, error and valid results. Compute on first demand and preserve the original Boolean order and three-valued truth tables. Never store mutable results in a cached plan, shared lambda, reusable batch reader or a global map. A physical row reader can be reused for several different solutions. Avoid any new per-row structure for filters with no shared work. If several predicates share a normalized value, keep that benefit when adding M8 and M9 rather than opening the dictionary repeatedly.

Use a test-side counting evaluator over a known pure compiled child to prove one evaluation when both branches are reached and zero when an earlier branch short-circuits. Test an error in a skipped branch, `ERROR || true`, `ERROR && false`, reuse of the same row object with changed bindings, parallel worker rebinding and a volatile or custom function whose invocation count must remain unchanged.

### M6. Evaluate object-only filters once per visible object run

Add `filteredCountUsesIncomingRunsAndPreservesMultiplicity` to `$tests/LmdbPrefixRunQueryTest.java` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbPrefixRunQueryTest#filteredCountUsesIncomingRunsAndPreservesMultiplicity' --retain-logs

In `LmdbNativeAggregatePlanner.tryPrefixRunGroupPlan`, extend the ungrouped `allCountEveryPatternRow` branch. For a single pattern with an object slot and a movable, repeatable filter whose nonempty dependency mask is wholly covered by that slot, request an object prefix through `tryPrefixRunPlan`. Require a certified incoming adjacency plan for this new shortcut. Keep the current subject and whole-plane choices for their existing cases. A filtered scan must never collapse the entire plane. Preserve existing range, repeated-variable, initial-binding, context, source, grouping, distinct and `HAVING` guards. Keep the ordinary route if a run does not guarantee that all of its rows satisfy the same binding constraints.

Use the existing representative binding, rollback and checked addition in `NativeGroupStep.appendPrefixRows`. The desired count is the sum of visible statement counts for accepted runs. Grouped and distinct queries keep their own semantics. The existing parallel prefix code in `$evaldir/LmdbNativeParallelPrefixRuns.java` declines ungrouped execution. Keep that guard. For projections, verify the existing producer schedule and expression reuse before adding anything. If an eligible ordinary scan still repeats a pure object-only test, place it at the earliest existing incoming object stage that preserves scope, order and earlier callbacks. Keep every matching output row. Never use a distinct operation to remove duplicates from query results.

The test's `isolatePrefixRunTier` method normally disables `LmdbDirectAdjacencyStore.SCAN_AGGREGATES_PROPERTY`. Set it to `"true"` for this case before opening the store and let the existing teardown restore it. Follow `$tests/LmdbDirectAdjacencyQueryTest.java` to load the data, finish a direct rebuild with `rebuildNowForTest()` and reset `LmdbPrefixRunPlan` metrics. Force `prefixRunGroups` only for the eligible execution through `prefixRunQuery`. Assert a positive `INCOMING_ADJACENCY_OPENED` count and the work counts below. Use an ordinary unforced query for the generic reference and fallback controls. Run the eligible query unforced too to check normal routing.

Use the fixture below to establish three object evaluations for six visible statements and a count of four in a single certified incoming scan. Observe the chosen direction and actual run callbacks with a counting cursor or existing test observer. Opening a prefix cursor alone proves too little. Repeat with an empty match, incoming adjacency unavailable, a subject-dependent filter, a bound subject, named graphs, concurrent snapshots, and additions and deletions in the adjacency overlay. Compare unordered results by multiplicity. There is no promise of one evaluation across independent scans, graph partitions or unrelated joins.

### M7. Reuse dictionary readers within bounded execution scopes

Add `rowAndSerialFiltersReuseReadersWithoutLeakingScopes` to `$tests/LmdbPairedReadViewAdmissionTest.java` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbPairedReadViewAdmissionTest#rowAndSerialFiltersReuseReadersWithoutLeakingScopes' --retain-logs

Begin with the existing aggregate example `$evaldir/LmdbNativeParallelKernelAggregate.java` and the admission observer in `parallelRegexWorkersReuseDictionaryReaderAdmission`. A reader admission is the acquisition of a native read transaction. Extend the current `ParallelSource.openWorkerDictionaryReader()` scope to eligible row scans in `$evaldir/LmdbNativeParallelKernelRows.java`, `$evaldir/LmdbNativeParallelPipelines.java` and `$evaldir/LmdbNativePackedMorsels.java`. Open it on the executing worker after its context is active. Close it on that same worker using try-with-resources before releasing the source. Do not wrap existing aggregate scopes twice. Keep the no-reader path for plans without dictionary demand.

For serial scans, expose the same optional operation on the base source as described under Interfaces. Delegate only through a proven paired snapshot. In `$evaldir/FilteringIteration.java` start at the call to `NativeUnorderedInput.fill()` in `NativeRowsIteration.getNextBatchElement()` and the input loop of `NativeRowsStep.evaluateBudgetedTopK()`. Consider `NativeUnorderedInput.advance()` only when it consumes multiple dictionary records in one synchronous call. Also cover the serial run-consumption loop in `NativeGroupStep` when applicable. Release the scope before a pull returns to the caller. Leave single-row pulls on ordinary access when the scope would span caller code or provide no reuse. Do not capture a thread's native stack, transaction or read barrier in an iterator. Keep projected lazy values under their existing independent owner.

Use the existing `ValueStore` logic for lease rotation, nested restoration, reader pressure, fresh lookup after an older retained reader misses, active-writer bypass and refusal on an unproven snapshot. Test forced serial and parallel paths with many distinct stored labels, including a scan larger than a lease, and distinguish input reads from projection reads. Assert positive reader use, fewer admissions than payload reads under uncontended conditions and release after exhaustion, partial close, exception, cancellation and a pull resumed on another thread. Use latches from the existing concurrent-write test to prove the writer can finish while the old query sees its original data and a new query sees the commit. Test pressure and map growth without timing assertions.

### M8. Search the stored lexical bytes directly

Add `directContainsHonorsRecordBoundaries` to `$evaltests/LmdbNativeValueOverlayTest.java` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeValueOverlayTest#directContainsHonorsRecordBoundaries' --retain-logs

Implement an internal matcher in `$evaldir/LmdbNativeStringMatcher.java`. For a simple constant needle, validate that its Java string represents whole Unicode characters and encode it as UTF-8 once. Use a linear streaming substring algorithm, for example a prefix table storing how much of the needle can still match after a mismatch. Reuse that immutable table across rows. Carry just the current match position across chunks of a record and reset it at each label. Bound scratch space independently of the haystack length. Charge retained pattern storage against existing query memory where required and use the decoded evaluator on refusal.

Add a narrow operation to `LmdbNativeValueCodec` next to `readStoredPayload`. Select it from M1 for stored string literals in `CONTAINS(?v, constant)` and for provably equivalent lexical access through `STR`. Use the normal resolver first for temporary IDs and prefer an already decoded input when available. Confirm that the ID belongs to this value store and the datatype meets the actual expression's rules. A numeric literal can be a valid input to `STR` even though it is an error as the direct argument of `CONTAINS`. Do not search an IRI's local part alone, since a match can span its namespace. Keep inline IDs, unproven datatypes and other term kinds on their existing paths.

Use both callbacks of `ValueStore.withData`. Share the current record-header parsing with `readStoredPayload`, including variable-length datatype references, long language tags, directions and bounds checks. Search only the lexical payload, never headers or language bytes. On compressed records, use the callback's bounded `copyLexical` ranges and keep matches across chunks. An overlay callback returning null is treated as a hit by the store. Return an explicit decision and invoke any decoded fallback outside the callback. No borrowed address, buffer, record or scratch may escape. Avoid a second lookup for ordinary eligible hits and misses. Preserve the existing handling of missing, malformed and legacy records.

For valid UTF-8 and well-formed Java needles, byte containment preserves substring matching. Validate while scanning or rely only on a proved encoding contract. If bytes are malformed, use the existing decoder's replacement behavior. Do not return a negative answer on an unproven encoding. Validate type even for an empty needle. Check cancellation and probe deadlines during long scans using existing polling conventions. Do not swallow cancellation in a codec error handler.

Test raw and overlay reads, a hit across a chunk boundary, a match only in a language header, an empty needle, a longer needle, repeated prefixes, emoji, combining sequences, invalid encodings, an unpaired Java surrogate and a missing record. Verify one callback and zero full-label decodes on eligible uncached cases. Check parity for legacy and unsupported cases. Large matching labels may still need normal materialization if projected. Preserve the existing raw callback increment of `LmdbNativeValueCodec.ZERO_COPY_READS` exactly once per nonempty native payload. Overlay access has separate accounting. The existing `stringFunctionFilterDoesNotMaterializeStoredLiterals` test expects positive raw reads. Use a separate test observer to prove the label decoder was bypassed.

### M9. Match ASCII case without allocating a transformed string

Add `asciiMatchingPreservesCaseAndLocale` and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFilterFusionTest#asciiMatchingPreservesCaseAndLocale' --retain-logs

Extend M8's matcher for the built-in `CONTAINS(LCASE(?v), constant)` and symmetric `UCASE` case. Include `CONTAINS(LCASE(STR(?label)), "alpha")` in the selected-path assertions for stored literals. For a known-safe default locale, fold only ASCII letters from the transformed operand before testing them. Keep the original needle unchanged. An ignore-case comparison would incorrectly accept an uppercase needle under `LCASE`. A cheap conservative initial guard can accept only root and English locale rules. Recheck the current default at evaluation, including prepared query reuse. For unsupported locales, non-ASCII inputs or more complicated transformations, return to M1 and apply Java's whole-string conversion. The entire label must satisfy the guard before an ASCII-only answer is definitive. Do not normalize Unicode, discard accents or case-convert independent chunks.

Reuse the same operation for prefix and suffix predicates where their bounds are proven. The match loop must have no per-input allocation, no lowercase byte array and no transformed String. Fixed reader or callback costs must be reported separately. Add a small allocation assertion following the existing `$evaltests/LmdbNativeValueAllocationTest.java` pattern, isolating the matcher from setup and projection. Compare allocation growth with label size, and explicitly check that the matching loop allocates nothing when the test VM supports that assertion. Do not introduce a timing benchmark. Verify Turkish and Azeri I, Greek final sigma, expanding uppercase characters, mixed ASCII and non-ASCII, uppercase needles under `LCASE`, empty inputs and a match spanning a chunk boundary. Restore the default locale in a finally block and isolate any global-setting test.

### M10. Verify composition across native execution paths

Add `composedFiltersPreserveBindingsAcrossEngines` to the new test class and run

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeFilterFusionTest#composedFiltersPreserveBindingsAcrossEngines' --retain-logs

Exercise the same expressions through direct filters, computed bindings, projected values and aggregates. Compare results with native evaluation disabled, then with it enabled with and without resident adjacency and the compressed value overlay. Select representative serial, batch, worker and generated executions with the repository's existing strategy controls. Confirm the actual selected strategy or callback in each targeted case. Do not equate a configuration request with execution. Exercise filters inside and outside `OPTIONAL`, `UNION`, `MINUS`, `EXISTS`, `NOT EXISTS`, subqueries and `GRAPH` with outer bindings, plus a prepared query reused with different bindings. Verify no movement of filters across these boundaries. Require the same result with ordinary native fallback when an optimization is refused.

Run the focused regressions listed below. Resolve unexpected differences by finding the first changed value, truth result, binding or multiplicity. Review changes to `docs/LMDB Native Query Engine and Adjacency Index/query-expression-semantics.md` and `docs/LMDB Native Query Engine and Adjacency Index/query-memory-and-result-lifecycle.md` at implementation time. Document actual eligibility, resource lifetime and fallback behavior in those files where the implementation changes them. Finish by recording work counts and remaining limitations in this plan.

## Concrete Steps

Use JDK 25 or newer, Python 3 and Maven in a checkout with the repository-local Maven cache. Preserve unrelated tracked and untracked work and record the starting revision. From the repository root use the normal initial quick install with tests skipped. Allow at least 60 seconds.

    git status --short --untracked-files=no
    git diff --stat
    git rev-parse HEAD
    java -version
    set -o pipefail
    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install 2>&1 \
      | tee maven-build.log \
      | awk '/\[WARNING\]/ { next } /\[ERROR\]/ { print; next } /Reactor Summary/ { summary=1 } summary { print }'

Expect `BUILD SUCCESS` before testing. Use the repository's `mvnf` runner in each milestone. It installs current upstream artifacts and selects the requested test. Never pass `-am` or `-q` to a test or verify command. Run one selection at a time. Limit local work to targeted checks. This is Routine D. Write the smallest relevant automated test before a behavior-changing edit, see the intended failure and capture the report first. For behavior-preserving improvements, run existing coverage and establish the current work path before changing it. Add an assertion that distinguishes the old work from the new work wherever an existing observation permits it. Rerun precisely the same selection after the edit. Never weaken a parity assertion to permit a proposed shortcut.

At the start of M1 use the existing hit test below. Immediately save the initial verification evidence before subsequent runs overwrite reports. Preserve any previous unrelated evidence file separately first. Use the actual selector and log printed by the runner if the first selection differs.

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeExpressionFilterTest#stringFunctionFilterDoesNotMaterializeStoredLiterals' --retain-logs
    python3 scripts/agent-evidence.py \
      --command "python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeExpressionFilterTest#stringFunctionFilterDoesNotMaterializeStoredLiterals' --retain-logs" \
      core/sail/lmdb/target/surefire-reports > initial-evidence.txt

Capture the report path, command, outcome and relevant assertions immediately after each pre-change and post-change run. Keep full logs under `logs/mvnf/`. For a failing test distinguish the intended assertion from compilation, dependency or environment failures. A successful method run must show a nonzero executed test count, no failures or errors and no skipped proof. A skipped allocation check leaves that measurement unresolved. Do not infer a measured gain from Maven times.

Use these targeted class selections as their milestones land. Run only the affected selections again after an integration change.

    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeFilterFusionTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeFunctionLibraryDifferentialTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeScalarPlanTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeExpressionSemanticsDivergenceTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeExpressionRepeatabilityTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeProducerScheduleTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbPrefixRunQueryTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativePrefixRunFilterProbeCleanupTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbPairedReadViewAdmissionTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeLazyProjectedResultTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeValueOverlayTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbLegacyCalendarNativeCodecTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbLongLiteralContainsFilterTest#nativeEngineAgreesWithInterpretedEngine' --retain-logs

Follow the source header and import rules in `AGENTS.md` when writing Java. Before finishing implementation, check copyright headers, format, review the scoped diff, and rerun any selection affected by formatting. Inspect unrelated changes without overwriting them.

    (cd scripts && ./checkCopyrightPresent.sh)
    mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources
    git diff --check
    git diff --stat
    git status --short

## Validation and Acceptance

Use a fresh temporary repository per configuration. For M6 use the dedicated prefix-run setup above. Its setup disables competing strategies, so use separate tests for ordinary routing. For resident tests follow `seedDictionary` in `$tests/LmdbPairedReadViewAdmissionTest.java`, select `DirectAdjacencyMode.PREFER`, and wait for `awaitIndexRebuild` and `awaitDirectAdjacencyReady` after commit. Assert the selected route actually consumed adjacency. Use `LmdbStoreConfig("spoc,posc,ospc").setNativeEvaluationEnabled(true)` and explicitly select `setDirectAdjacencyEnabled` and `setValueOverlayEnabled` for the variant. Follow `$evaltests/LmdbNativeValueOverlayTest.java` to obtain a known covered overlay instead of waiting for background warmup. Toggle `rdf4j.lmdb.nativeQueryEngine.enabled` under the existing test isolation pattern and restore all global changes. Compare actual RDF values including datatype, original label, language, direction and absent bindings. Compare duplicate frequencies for unordered results and ordered sequences where order is defined.

Insert these six statements in the default graph in one transaction. The final two statements deliberately reuse one language-tagged RDF term.

    <urn:s1> <urn:category> "Renewable ENERGY companies" .
    <urn:s2> <urn:category> "Renewable ENERGY companies" .
    <urn:s3> <urn:category> "Renewable ENERGY companies" .
    <urn:s4> <urn:category> "Energy services" .
    <urn:s5> <urn:category> "Transport services"@en .
    <urn:s6> <urn:category> "Transport services"@en .

Run the following through the repository API with native execution disabled and enabled.

    SELECT (COUNT(*) AS ?n) WHERE {
      ?s <urn:category> ?label .
      FILTER(CONTAINS(LCASE(?label), "energy"))
    }

    SELECT ?s ?label WHERE {
      ?s <urn:category> ?label .
      FILTER(LANGMATCHES(LANG(?label), "en"))
    }
    ORDER BY ?s

The first query returns one integer binding of 4. Replacing the aggregate with `SELECT ?s ?label` returns four rows, three sharing a label. The second returns `urn:s5` and `urn:s6` with the original English literal. A datatype equality against `xsd:string` accepts the first four. A variant with `FILTER(!CONTAINS(?unbound, ""))` returns no rows. Check these expectations independently of engine parity. For the ASCII tests choose a locale with deterministic ordinary ASCII casing. Exercise changed default locales separately.

Prove which work disappeared. Prefer the counters already in `LmdbNativeExpressionFilterTest`, the reader-admission observer, a counting test cursor and test-side evaluators. A zero lazy-materialization count alone does not prove a zero-decode path. Where needed, expose a package-private immutable choice on the compiled operation or a test-owned observer at binding time. Do not add global atomic increments, per-row logging or test-specific production switches. Keep path assertions separate from result assertions and include a control that uses the fallback. Explicitly cover a query-pinned replacement function using `LmdbNativeScalarPlanTest#preparedRecipesRetainTheirResolvedFunctionAcrossRegistryChanges`.

## Idempotence and Recovery

Repeat test selections on fresh temporary data. Make each optimization a guard around the existing implementation. Refusal from a missing proof, unsupported source or exhausted optional scratch budget keeps the normal evaluation. An interruption, cancellation, storage failure or corruption is never converted into a false match or an empty result. Keep the same error handling as the authoritative path. Do not replay already emitted rows when recovering. Close cursors and reader scopes on every exit and restore the previous nested context.

If offline installation fails specifically for missing dependencies, retry once online with the same command minus `-o`, then return offline. For other installation failures retry without `-T 1C` and diagnose the first error. Keep previous logs and initial evidence. If a milestone regresses an earlier one, isolate the offending guard, correct it or narrow eligibility to where its proof holds, and rerun both selectors. No data migration, index rebuild or destructive reset is required.

## Artifacts and Notes

Retain the repository-root `maven-build.log`, `initial-evidence.txt`, relevant `logs/mvnf/*-verify.log` files and the specific Surefire snippets under `core/sail/lmdb/target/surefire-reports/` before the next clean. Record actual results here using a short entry such as

    Revision and milestone     <git revision and M number>
    Command and report         <exact selector and report path>
    Observable result          <bindings, multiplicities and errors>
    Execution evidence         <selected path, work count and fallback control>
    Open limitations           <unverified cases or skipped checks>

The source catalog in `testsuites/benchmark-common/src/main/java/org/eclipse/rdf4j/benchmark/common/ThemeQueryCatalog.java` contains useful expression shapes in `adaptiveFilterPlacementQueries`. Read the queries as examples only. Do not run that benchmark suite.

## Interfaces and Dependencies

Keep compiler helpers private and evaluation-only classes package-private. In the existing compilers, the intended internal boundaries are

    LmdbNativeCompiledTruth compileStringPredicate(FunctionCall call)
    LmdbNativeCompiledTruth compileMetadataComparison(Compare comparison)
    LmdbNativeCompiledTruth compileStringComparison(Compare comparison)
    LmdbNativeCompiledString compilePlainConcat(FunctionCall call)

A null compiled object declines an optimization. During evaluation preserve `LmdbNativeTruth.TRUE`, `FALSE` and `ERROR`. For M8 and M9 use a separate internal decision with four values `TRUE`, `FALSE`, `ERROR` and `DECLINE` so an unsupported byte representation can still use M1. Pass the already resolved ID and an immutable, precompiled needle to a package-private codec method such as `LmdbNativeStringMatcher.Decision matchStoredLiteral(long id, LmdbNativeStringMatcher needle)`. Use `NativeLmdbQuerySource.checkpointCancellation()` for checkpoints inside long scans. Ensure cancellation propagates beyond any broad exception-to-error conversion in `decodeUncached`. Keep record access and per-call matcher state inside the read owner. Reuse existing bounded scratch only when reentrancy is safe.

For M7 prefer the existing `NativeLmdbQuerySource.ParallelSource.openWorkerDictionaryReader()`. For serial access, put a declining `default SailClosable openWorkerDictionaryReader()` on `$evaldir/NativeLmdbQuerySource.java` with `@InternalUseOnly` if the base source needs that capability. Preserve existing implementations and delegate through `LmdbSailStore.LmdbSailDataset` to the committed read snapshot and through `$evaldir/SyntheticValueSource.java` to its owning source. Composite sources without one certified owner must decline. This is the only proposed visibility expansion. Its callers are the native read loops across the storage and evaluation packages. Reuse the existing snapshot and reader implementation. Never cast an opaque projected-value token to get a reader.

Use the current JDK, RDF4J, LMDB and test dependencies only. Preserve the public SPARQL algebra, registered function behavior, planner inputs, graph visibility, serialized data and existing index interfaces.

Revision note — 2026-12-12, Codex. Created one plan for all requested fusions and the five scan optimizations. Combined overlapping case and substring work in M1, M8 and M9 and separated reader lifetime and object-run correctness into independently verifiable milestones. Review added the required M6 adjacency configuration and the M8 raw read counter contract so the tests distinguish optimizer selection from ordinary fallback.

Revision note — 2026-12-12, Codex. Began implementation and expanded M10 to verify the requested IR execution matrix and include a final code review.


Revision note — 2026-12-12 UTC, Codex. Implemented and reviewed M1 through M10. Follow-up verification tightened the language-tag proof, preserved malformed-record errors, kept invalid regex inputs out of expression sharing, and covered cancellation during output backpressure and reader scopes in serial aggregates and type-matrix predicate selection.

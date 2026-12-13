# Reduce cold dictionary latency and repeated work in LMDB queries

Maintain this ExecPlan under `.agent/PLANS.md` and the identical `PLANS.md`. Start at RDF4J revision `d8ad8d2e1fe34d181121ce3167ca128205abae7e`. Its executable sources are those of `a3f4aa5492`. Implementation began on aa01adaf07e842abebdb9b0f66d308970ab79aef with the same executable baseline. Keep Progress, Surprises & Discoveries, Decision Log and Outcomes & Retrospective current at every stopping point.

## Purpose / Big Picture

A first search through millions of stored labels should spend less time waiting for the dictionary. Counting matches, computing the smallest name, and downloading ten million rows should then require less conversion and copying. Users must receive the same RDF terms, duplicates, errors, graph visibility and response order. Verify the work eliminated as well as elapsed time.

Use the existing LMDB read and query paths. Preserve indexes, file formats, import, commit, recovery, snapshot rules, public SPARQL behavior and default settings. Do not add a persistent projection, search index, cross-query cache, table sized to distinct values, startup warm-up or dependency. Use bounded scratch charged to the existing query budget. The large files used to understand access order are offline diagnostics only.

## Progress

- [x] (2026-12-13 16:17Z) Trace dictionary ordering and reader ownership.
- [x] (2026-12-13 16:18Z) Compare existing page residency evidence.
- [x] (2026-12-13 16:21Z) Record lookup order and required pages.
- [x] (2026-12-13 16:23Z) Replay bounded sorting and read-ahead alternatives.
- [x] (2026-12-13 16:40Z) Verify interpreted range costs across rotations.
- [x] (2026-12-13 16:45Z) Confirm schedule sensitivity in compiled execution.
- [x] (2026-12-13 16:46Z) Identify interleaving with ordinary dictionary keys.
- [x] (2026-12-13 16:48Z) Measure full stored-filter allocation and review.
- [x] (2026-12-13 16:48Z) Review scope and select implementation gates.
- [x] (2026-12-13 16:59Z) Preserve baseline and verify dictionary lease.
- [x] (2026-12-13 17:15Z) M1 Prove bounded dictionary access improvements.
- [x] (2026-12-13 17:15Z) M1b Verify allocation-free native filter reads.
- [x] (2026-12-13 17:18Z) M2 Avoid per-row integer term resolution.
- [x] (2026-12-13 17:27Z) M3 Compare string extrema without full decoding.
- [x] (2026-12-13 17:37Z) M1c Reuse the covered overlay callback adapter.
- [x] (2026-12-13 17:57Z) M4 Separate projection from JSON encoding costs.
- [x] (2026-12-13 18:39Z) M5 Verify composition and repeat comparisons.

## Surprises & Discoveries

Q68 took 1.877 s in the ordered suite with 5.95 GB of process reads. It started with less dictionary work left than either isolated cold scan. Its CPU time was 7.62 s versus 7.35 s in the previous unprofiled run. Q77 and Q78 dropped from about 15.2 s of CPU each on that run to 6.69 and 5.78 s. The large isolated SUM cold scans still use the coarser schedule. No observed route was outside the set seen for that query in the three previous branch runs.

Q68 and Q77 each performed 12,935,230 raw dictionary visits on the direct runs. Q68 used 900 windows, Q77 and Q78 used 60. The two SUM queries are outside the count-only subdivision proof. Adding more workers did not account for the difference. Each used 15. The first mixed M4 call in the disabled arm followed an extra untimed reference download, so its latency cannot be compared with the first call in the other arms.

The first projection harness completed the request but failed before digest verification due to a missing scratch import. The corrected harness persisted the digest first. Its verified response matched all 1,466,179,364 bytes for 10 million rows. The callback instrument observed 9,999,999 of those rows in 156,258 captures. It recorded 14,896,047 local hits, 64,110 shared hits, 5,039,841 native term gets, 463,458 namespace gets and 218,493,361 shared-copy bytes. All 5,039,268 first-column misses were in increasing order. Only 77,346 were on adjacent rows. Cache hits between successive misses leave an independent term cursor undisturbed. The allocation sample hit singleton callbacks only.

The first unsupported-record fixture (172949) used an RDF triple term, which has a different lookup path. A valid long private-use language tag exercised the intended typed-overlay refusal. Review also showed that counting total cache hits did not prove reuse between captures.

The projection control observes the same detached object term across pulls despite some evictions by colliding subjects. The dataset can be cleared and all returned rows still resolve in order.

The mixed test's mock did not implement the two-argument lazy lookup used for typed comparisons. Correcting that fixture exposed a separate risk on a missing datatype reference. The decoder can retain literal bytes even when the datatype is unavailable. Converting that partial value to a string would bypass the source's missing-record semantics. Also, the warmed covered filter and the callback alone each allocated 144 bytes per lookup. The exact JFR recording attributes 72 to token access, 40 to the expiring record, 16 to the snapshot lease and 16 to the anonymous adapter.

A Boolean cast can change the computed-copy flag. Q77 still fails the independent count-only adjacency rule, bare-pattern prefix rule, distinct-count intersection rule and multi-join type-matrix rule. IR generated code needs no new operation. Both ordinary and weighted updates already dispatch to the same hook.

The first inline-cast change left the weighted hook resolving IDs 32 and 288 into RDF numbers. The four-test run at 170936 exposed that remaining work. The MIN control at 170802 showed a cache hit after a losing candidate. Its label had already been decoded.

With the new test fixture, the original retained transaction lambda survived compilation. `allocation-original/records.txt` attributes 32 bytes per seek to `WorkerDictionaryReader.read`. The first two dictionary reads also issued a read-ahead hint. The foreign address wrapper contributed a separate 32 bytes. The earlier probe had seen neither cost in its warmed windows. This depends on the compiled call chain.

For fixed predicates, the bound adjacency request is authoritative about direction. The default IR constructor itself sets bySubject to true. The scheduler checks the request and the actual filter operand and engine slot. Page count and independent root count differ. The red matrix case saw 49 pages, 49,155 object roots, two workers and eight actual ranges.

The first Surefire method passed before Spotless flagged concurrent test-file edits. The wrapper records the Maven exit independently of the test report. A successful integrated verification is still required.

Q68 already consumes object roots in key ranges. The key merge in `LmdbDirectNativeAdjacency.advanceKeyEnumeration` uses unsigned ID order. `ValueStore.id2data` prepends a common marker and uses the order-preserving unsigned encoding in `Varint.writeUnsigned`. The dictionary's search order therefore agrees with the object ID order inside an ascending range. A worker can receive a new range, and other queries can visit the same objects in subject order. File offsets may jump or reverse even when IDs increase. The ID includes type bits, and core literal references include six datatype bits. Subtracting two IDs cannot identify a file page or prove how many dictionary records intervene.

On the archived replay through Q83, Q68 made 375,224 additional 16 KiB dictionary pages resident. Of these, 85.31% were in contiguous ranges of at least 16 pages, against 55.03% for Q58. The corresponding Q77 delta was only 15 pages. These are differences in operating system residency before and after a request. They include speculative reads and exclude previously resident hits, so they cannot show lookup order or the minimum I/O required.

The dictionary already has a retained exact-seek cursor, rotating transactions and adaptive physical read-ahead. Projection has a separate snapshot reader and an existing per-result cache. The numeric reducer already has an exact partial-state bridge. The JSON server deliberately keeps identifier-only responses serial in automatic mode. Reuse these boundaries.

The captured 15-worker query returned 521,800. It read 12,935,230 distinct tagged literal IDs from native storage. Every worker requested strictly increasing IDs. Sorting batches of 64, 256, 1,024 or 4,096 by unsigned key made zero changes. Sorting the interleaved timeline of all workers gives a misleading impression of random access. Inside workers, 405,901 of 442,729 changes of page went forward one page. Only 554 went backwards. No worker revisited a page after leaving it. Addresses within the same page often decrease as entries are packed. This does not imply a disk seek.

The payloads totalled 1,126,793,913 bytes spread over 442,688 pages containing 7,253,000,192 bytes. All the requested records fit within their individual pages. None of those pages were resident before this direct scan. The scan also made 87,403 additional pages resident. Read-ahead, tree navigation and other reads can contribute. At 16 KiB per page even an ideal demand-only read would need to bring in about 18.1 GB/s to finish this fully cold workload in 400 ms. This arithmetic describes the demand of this mapping, excluding other work. Hardware bandwidth remains unmeasured.

The first worker served 215,584 lookups on 158,292 pages. That is 1.67% of all lookups and 35.76% of all distinct payload pages. It averaged 1.36 lookups per page versus 44.72 for the other workers. In the instrumented run its final lookup came 5.50 s after the first, while the other fourteen finished their lookups within 2.10 s. Tracing adds overhead. In the separate archived suite-order replay, 79,164 of this worker's pages intersected the Q68 newly resident page set, compared with 247,540 of the other distinct pages. This weaker imbalance is why the suite-order trial is important. No result should assume a particular range, worker number or DBLP layout.

The difference is in the contents of the dictionary leaves, the pages holding the records themselves. A literal reference with an encoded core datatype uses six bits for the tag inside the value field. `ValueIds.createCoreLiteralReferenceId` shifts the literal ordinal by six before `createId` shifts the value field by seven. Ordinary IRIs and blank nodes use the seven-bit shift alone. Thus consecutive tagged ordinals can span 64 ordinary ordinal positions in the same sorted key space, with multiple kinds per position. ID family ranges overlap early in this fixture. This is a property of the encoding and data distribution. The expensive region could land on a different worker or occur elsewhere on another dataset.

A read-only LMDB cursor checked 1,536 sampled consecutive lookup pairs against both recorded file offsets on the same snapshot. With a tagged ordinal difference of one, none of 512 pairs in the sparse stream were adjacent keys. The median was 129 cursor advances, with a range of 65–129. The next key was an IRI 341 times and a blank node 171 times. On the sampled anchor pages, 97.73% of key and payload bytes belonged to ordinary reference keys. All 512 matching dense controls were immediate successors. For differences of two through four, 256 pairs per stratum took a median 258 steps versus two. The sampling is stratified and does not estimate the global rates.

## Decision Log

2026-12-13 18:39Z, Codex. Keep the verified scheduling and aggregation changes. Keep the automatic identifier-only writer policy unchanged. All six Q83 requests with explicitly enabled workers exhibited encoder activity or waits, and no such activity was sampled for the other six. Explicitly setting org.eclipse.rdf4j.server.json.workers=2 won the isolated sweeps, but the fixture does not establish a concurrency-safe default. No change to the storage format, generic SPARQL functions, transaction protocol or public interfaces was required.

2026-12-13 18:32Z, Codex. Limit the comparison to two complete rotations as requested. Exclude partial data, omit the separate prefix and cursor experiments and use the full ordered HTTP run to observe Q68 in context. Leave production projection and JSON policy in place. With two repeats per tier small differences are inconclusive.

2026-12-13 17:57Z, Codex. Keep default JSON policy and production projection unchanged through M5. The JSON comparison involved one request at a time on separate JVMs. The planned cursor control would compare consecutive misses in the same column even when repeated subjects separate them with intervening hits. The later decision to shorten the run superseded that experiment.

2026-12-13 17:37Z, Codex. Use one lazy private visitor per worker only while a borrowed transaction is active. The nested lookup cannot enter this worker, and both the pending callback and result are cleared on all exits. Preserve the separate expiring record, token reader and snapshot lease. In the projection test force the same serial batch route and require an uninterrupted identity chain longer than the full read-ahead capacity.

2026-12-13 17:30Z, Codex. Keep the writer and projection production paths untouched while isolating their costs. Use the HTTP controls to decide whether an additional experiment is justified.

2026-12-13 17:27Z, Codex. Compare candidate ASCII directly against the incumbent's UTF-16 code units only after proving store and record eligibility. Decode other text in the same callback. Retain only the existing winner ID and codec cache. Loan the existing bounded array for compressed comparisons, isolating reentrant reads until the loan ends. Resolve incomplete datatype metadata through the normal source. As an M1b follow-up, isolate the measured overlay adapter and keep expiration and lease ownership unchanged.

2026-12-13 17:18Z, Codex. Prove the producer after IR rewriting and follow direct aliases and nullable-input normalization only. Bind zero and one again from each worker source. Use the existing numeric memory reservation for the per-group total and the exact literal path for promoted results. Keep the original general integer-cast classification.

2026-12-13 17:15Z, Codex. Keep the extra splits specific to lexical counts. The lazy ordinal allocator needs one pair of endpoints per worker even on the finer schedule. Keep the reader dispatch edit separate from the scheduling decision. Use the existing exact numeric state for overflow and merges.

Decision 2026-12-13, Codex. Use a saturating lazy ordinal claim with exactly the same ordinary splits as the queue. The split adds no retained descriptors, so there is no optional reservation to refuse. Worker memory refusal and retry stay with the existing admission path. Retain the current 4,096-key scan floor, independently of statement multiplicity. A cost quote expressed in rows and worker starts needs no extra range multiplier.

Decision 2026-12-13, Codex. Pass callback arguments on the stack through one borrowed-context implementation. Isolate the allocation test from operating system hints with the existing noReadahead setting and check normal hints independently in the JFR diagnostic. Keep the raw filter assertion at zero within a primed lease. Preserve the 1,024-lookup limit. Audited the synchronous serial and parallel fills and found existing reader scopes in the locations specified in M1b. No wider transaction lifetime is justified.

Decision 2026-12-13, Codex. Keep M1 as the integration step while separate workers prepare independent M2 and M3 failing tests. Use the repository runner under a single filesystem lock. Give the work-count tests their own classes to isolate fixtures. Validate M1 through the real matrix first, since the baseline has no separate dictionary range allocator.

2026-12-13, Codex. Preserve the already allocation-free steady-state callback on the measured path. First trace which multirow consumers still use ordinary access and why. Improve safe reader coverage or proven renewal overhead before considering tighter integration. Keep record ownership and cleanup in ValueStore. Keep function eligibility, fallbacks and language semantics in the shared expression compiler and codec.

2026-12-13, Codex. Preserve exact MDB_SET seeks. Even the most promising ordinal difference can hide 128 unrelated entries on the sparse path. Walking these keys would do more work in the very region that finishes late. An adaptive successor experiment might reduce warm CPU in dense regions only. It is outside M1 and must prove a gain after paying for its misses.

2026-12-13, Codex. Rule out sorting the already ordered Q68 input and adding a global page map. Compare smaller, still contiguous units of work against the original queue. An idle worker can claim the next unit but cannot split an already running unit. This can leave one sparse interval on the critical path despite equal input counts.

2026-12-13, Codex. Keep adaptive advice during range comparisons. In 15 independent cold file replays with equal checksums, the median of three was 6.167 s for the original page streams without explicit hints, 6.339 s for sorting 256 pages per worker without hints, 5.852 s with four-page hints and 5.206 s with adaptive hints. The latter raised median reads from 7.951 to 8.612 GB. An idealized globally ordered and evenly distributed traversal took 3.467 s. It knew the page set in advance and changed both order and distribution. This diagnostic reference requires knowledge the engine lacks. The replay approximates hints without native cursor lease resets and excludes the Java query.

2026-12-13, Codex. Investigate physical access before changing the matcher or sorting inputs. The same interpreted Q68 kernel took 4.282 s with ordinary access versus 0.992 s after 3.389 s of page preparation. Count preparation and CPU costs in any comparison. A 400 ms warm response gives context. The cold target remains unproven.

2026-12-13, Codex. Keep the computed-term cache and its scope checks. A diagnostic cache-off run shifted contention from scope validation to direct lookup and raised sampled median allocation from 4.11 to 5.60 GB per compiled Q77. Optimize the conversion that requests the lookup.

2026-12-13, Codex. Keep the milestones independent. A negative result for sorting or read-ahead should close that experiment while leaving the aggregate and export work independently verifiable. Do not change strategy prices to compensate for time spent fetching cold data.

## Outcomes & Retrospective

The complete ordered download took 64.557 seconds of summed client time. All 105 responses passed binding checks against the archived suite, including Q51 membership verification, with 92 identical hashes and 13 equivalent responses. All 16 subsequent warm controls passed. There were no restarts. All 105 row counts also matched the uploaded results. The previous three full branch runs took 81.414, 65.090 and 65.544 seconds. The new run is 1.5% below their median and 12.3% below the uploaded file's 73.617 seconds. It is 3.7% below the adaptive run's 67.057 seconds. The improvement is concentrated in the string queries. Only 41 of 105 queries beat their previous branch median.

| Query | Uploaded (s) | Previous branch median (s) | New (s) | Change from branch median |
| --- | --- | --- | --- | --- |
| Q68 CONTAINS | 3.740 | 3.742 | 1.877 | -49.8% |
| Q77 STRSTARTS sum | 3.100 | 2.576 | 0.550 | -78.6% |
| Q78 STRENDS sum | 3.048 | 2.167 | 0.566 | -73.9% |
| Q58 String MIN | 3.615 | 3.545 | 3.349 | -5.5% |
| Q59 String MAX | 3.086 | 2.802 | 3.122 | +11.4% |
| Q60 GROUP_CONCAT length | 2.910 | 2.854 | 3.560 | +24.7% |
| Q66 Transitive join | 3.223 | 2.795 | 3.513 | +25.7% |
| Q69 Fixed regex | 0.994 | 0.481 | 0.487 | +1.2% |
| Q70 Regex expression | 1.140 | 0.987 | 1.064 | +7.8% |
| Q82 Export 1M | 0.705 | 0.856 | 0.788 | -7.9% |
| Q83 Export 10M | 6.453 | 7.232 | 7.036 | -2.7% |
| Q39 EXISTS chain | 2.233 | 0.250 | 0.258 | +2.9% |
| Q45 Restrictive UNION | 1.358 | 1.352 | 1.369 | +1.3% |
| Q47 Multicolumn join | 0.604 | 0.235 | 0.315 | +33.9% |
| Q104 Literal count | 0.198 | 0.206 | 0.203 | -1.1% |

Q60 and Q66 account for the largest increases against the three-run branch medians. Neither enters the new lexical count split or Boolean sum. Q60 still selected groupedLengthFold, and Q66 used interpreted parallel IR on a transitive path. Both recorded zero process read bytes. Q60 and Q59 remain inside the earlier three-run ranges. Q66 exceeded that range but was faster than the separate previous unprofiled run of 4.434 seconds. Q47 cost 0.080 seconds more than the prior median on the same packed plan. The four warm control medians for Q39, Q45, Q47 and Q104 were 0.163, 1.539, 0.138 and 0.105 seconds, all higher than their previous warm medians. The one-minute load sample at Q66 was 42 versus 19 in the previous instrumented run. These observations flag variation worth following up. They do not isolate a causal slowdown. No claim of a general speedup, a cold 400 ms scan or a faster default export follows from this experiment.

The independent review checked range arithmetic and ownership, the binding proof, error propagation, exact promotion, worker merges and nested overlay lifetimes. It led to the unresolved-datatype guard and a stronger cross-capture identity test. The verified source passed the copyright check, formatting, scoped diff check, clean build and 294 selected tests. The two balanced rotations, full suite and JSON controls are the completed measurement scope. An in-flight third-rotation case was preserved separately and excluded. The optional cursor comparison and extra prefix pass were omitted after the user shortened the measurement request.

All 20 fresh JVMs began on separate clones with zero resident dictionary and statement pages before launch. All 60 requests produced the required typed binding and used the requested parallel tier. The table below uses medians of the two observations in each cell, with the last of two repeats as warm. See m5-direct/rotation-{1,2}.csv. The pre-change Q68 comparison uses archived 60-window controls only. The interpreted median was 6.324 seconds across three cold trials. The single compiled control took 5.734 seconds. No old code ran.

| Direct query | Interpreted cold / warm (s) | Generated cold / warm (s) | Process reads cold, interpreted / generated (GB) |
| --- | --- | --- | --- |
| Q68 CONTAINS | 2.995 / 0.444 | 3.219 / 0.501 | 8.65 / 8.62 |
| Q77 STRSTARTS | 5.744 / 0.494 | 5.942 / 0.518 | 8.66 / 8.66 |
| Q78 STRENDS | 5.795 / 0.541 | 5.783 / 0.558 | 8.65 / 8.63 |
| Q58 MIN | 4.226 / 2.986 | 4.642 / 3.005 | 1.69 / 1.82 |
| Q59 MAX | 4.235 / 3.281 | 4.432 / 3.024 | 1.71 / 1.86 |

The first Q68 scan is still dominated by dictionary access. Moving 8.6 GB in 400 ms would require about 21.5 GB/s before accounting for the filter. Q58 and Q59 still visit about 30.7 million payloads. Measured JVM allocation on the last warm call was about 492 and 434 MB respectively, including all workers. The isolated zero-allocation result only describes eligible raw filter reads inside a primed lease.

The 17 focused selections now total 294 passed with zero failures, errors or skips. Commands and Surefire paths are in verified-tests.json. The clean offline build at 8b28a6bed2bdd2f27fa7034a086c0190e64c2a0e preserved source hashes. Boot f3dce6ca383462b51cd499c6a961db4e0c246fd767d7d9747fa741e945daadab contained LMDB d30eb06544e7d27ac6b14e14bada74a2e4ff304c7351e75267a82a55d4e1270d and both exact HTTP modules. Across disabled, two, four and automatic encoder settings, all 52 M4 transfers matched byte hashes. Respective medians over three calls were 0.824, 0.416, 0.889 and 0.577 seconds for Q82 and 9.414, 4.653, 7.039 and 6.151 for Q83. The throttled mixed responses took 1.641–1.644 seconds. The first mixed request varied from 0.576 to 13.516 seconds across processes. These are diagnostic series under JFR, separate from the ordinary full run. See artifact-integrated/manifest.json, m4-http/workers-*/results.json and m4-projection/run-observe/totals.tsv.

The exact worker test passed before (173041) and after (173229). The strengthened projection selector passed at 173120 and the class passed all 31 tests at 173155. With the same probe over 1,022 covered reads, warmed allocation decreased from 147,168 to 130,816 bytes. The independent 16,384-read check fell from 2,360,320 to 2,098,176 bytes. Both eliminated 16 bytes per lookup. The raw filter retained zero allocations in the 1,022-read window. See allocation-overlay/profile-after/{exact,tlab}. Formatting and copyright checks passed. M4 and M5 will use only the newly built server.

At 17:29Z, 293 tests across 17 focused class selections passed, with no failures, errors or skips. Exact commands and report paths are in pre-overlay-tests.json. These include all nine IR matrix tests, nine filter composition tests, 31 projection tests and 41 JSON tests. The worker-overlay follow-up will repeat its affected selectors on the final source.

The Boolean class at 171948 passed all four tests. The 172012 IR selector returned integer 144 with an 80-row repeated label on each forced route. The MIN work selector passed at 171845 and again at 172303. The malformed-reference guard was red at 172041 and green at 172131. The unfiltered extrema matrix passed at 172236, and all 13 raw, compressed, allocation, cancellation and fallback tests passed at 172650. Aggregate parallelism, memory and term identity passed 36, 39 and 10 tests. See allocation-overlay/profile/{exact,tlab} for 1,022 covered reads and the independent TLAB-enabled recording.

The two work checks live in LmdbNativeBooleanIntegerSumTest to isolate source lookups and synthetic overflow. The original cast selector passed at 171456 and the weighted selector at 171802. Both saw zero unwanted term resolutions. Adding one and seven to Long.MAX_VALUE yielded the exact integer 9223372036854775815. The full scalar-plan and paired-reader classes passed 28 and 27 tests respectively. The detached projection control at 171825 passed on 2,048 ordered rows. The first combined extrema run (171531) found a distinct-term tie in the mixed test, under investigation. The integrated matrix will separately verify route choice.

The same range selector passed at 171101 with 12 windows on the weighted lexical query and eight on its metadata control. The page and ordinal test passed at 171314 and read-ahead controls passed at 171255. The exact raw allocation selector passed at 171227 with zero median bytes within the primed lease. These are work checks. DBLP timing and the remaining integration checks are pending.

The first matrix run (`165927`) failed on eight instead of twelve windows after returning the right count. The Boolean cast test in `LmdbNativeBooleanIntegerSumTest` (`170241`) found no inline evaluator. The allocation test (`170411`) found 96 bytes over two raw reads. The first extrema attempt overlapped a test compilation and is excluded from the work evidence. A standalone JFR control with the revised raw callback measured seven zero-byte full-filter samples of 1,022 reads both with and without hints. Including lease renewals, 16,384 reads used 3,584 and 2,944 bytes respectively. See `allocation-hints/result.txt` and `allocation-isolated/result.txt`. Those figures exclude query opening, projection and overlay leases.

Implementation evidence is under `logs/lmdb-cold-implementation-20261213/`. Each `runs/<UTC>-<selector>/` retains the exact command, root install, verify log, report text and process exit. JDK 27.0.1 completed the initial offline clean install. The first `LmdbPairedReadViewAdmissionTest#dictionaryScanKeepsExactKeysAcrossSeeksAndLeaseRotation` Surefire report has one test, zero failures, errors or skips. See `initial-evidence.txt` for the report and the note above for the subsequent format check.

The preceding suite verification ran the current executable once in 68.857 s. It verified all 105 responses and kept the four plans, prices and adjacency routes. In suite order Q68 took 4.057 s with 6.229 GB of process reads, Q77 2.685 s, Q58 3.303 s and Q83 6.930 s. Four interleaved warm requests per query gave medians of 0.454, 2.743, 4.200 and 6.904 s respectively. The older single run has no matching per-request counters. Treat these as historical observations. None of these measurements establishes a new implementation gain.

### Diagnostic range controls

Use fifteen workers and force the same direct Q68 query. With an isolated JVM, a fresh filesystem clone and ready adjacency per case, time evaluation through result close. The stock four ranges per worker execute 60 ranges. In two scratch builds the only aggregate source change is the existing constant at 16 or 64. The reader, matcher, query, data, worker count and route stay fixed. Vary the order across three interpreted rotations. Verify the actual route with dispatch logs and count the partitions in a separate telemetry call.

| Interpreted parallel IR | Rotation 1 | Rotation 2 | Rotation 3 | First-call median | Third-call median | First reads, median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 60 ranges | 8.319 s | 5.558 s | 6.324 s | 6.324 s | 0.533 s | 8.629 GB |
| 240 ranges | 4.025 s | 4.431 s | 3.255 s | 4.025 s | 0.480 s | 8.625 GB |
| 960 ranges | 2.962 s | 3.014 s | 3.408 s | 3.014 s | 0.479 s | 8.628 GB |

All 27 evaluations returned 521,800 with 12,935,230 payload reads. Each used one parallel execution. The three first-call median page-in counts in the table's order were 493,248, 493,048 and 493,181. Both finer schedules beat the original in all three comparisons, but the finest lost to 240 ranges once. This supports sharing the same I/O across more workers. It does not establish an optimal universal count. Request-time page residency was not sampled for this series. Matched process reads and page-ins corroborate comparable first-scan work. The second call could still incur reads, hence the separate third-call comparison. These are direct repository controls without the preceding 67 HTTP queries. They do not measure a change in the full benchmark.

The forced compiled controls took 5.734, 3.507 and 3.078 s for 60, 240 and 960 ranges respectively. The third calls took 0.496, 0.500 and 0.499 s. First-call reads were 8.632, 8.630 and 8.630 GB. Each compiled point has one fresh JVM. Pre-launch residency checks found zero resident pages on its clone, before store startup. A second request still read up to 665 MB. Across all twelve JVMs, 36 timed results were correct, actual routes matched the controls, and telemetry reported EnumerateAdjKeys with 15 workers and the intended range count. Compared with 60 ranges, the interpreted first-scan median was 52.3% lower at 960 ranges. The corresponding one-run compiled difference was 46.3%. This result motivates a bounded experiment on the ordinary route. Production performance across the suite remains unmeasured for this experiment.

### Does the filter need to allocate objects?

In two Java 27.0.1 processes on the verified current JAR, the native Boolean CONTAINS evaluator read resident stored labels through its codec and ValueStore with a retained worker reader. The probe used 2,048 distinct stored ASCII labels sorted by unsigned ID, half matching the needle, a prebuilt slot reader and an overlay-disabled store. It checked the count, admission and one native callback per input. Seven repetitions in each JVM measured zero Java heap bytes at 1, 32, 256 and 1,022 lookups within an active lease, after one priming lookup. Including the release on the 1,023rd additional read also measured zero.

Opening the scope took 128 bytes, the first read 208 and closing it zero. A measured loop of 16,384 reads after priming spanned 16 renewals and allocated 3,328 bytes, about 0.20 bytes per read. The same three-argument raw callback control, codec and complete predicate agreed. The ordinary path without a retained reader took 96 and 136 bytes per lookup respectively across the two JVMs, even with a trivial callback. A separate two-argument raw callback measured 224 bytes over 1,022 retained reads. Therefore the proof applies to the specific filter path. It does not cover arbitrary callbacks, native memory, other JVMs, compressed data, nested access, worker startup or whole-query allocation. No separate bytecode inlining result is claimed.

## Context and Orientation

All paths and shell commands start in the repository root. Expand these prefixes when a filename below has no directory. Production files beginning with LmdbNative, Native, or Kernel are under `ev` unless explicitly qualified. Other storage files are under `lm`. Tests use `tests` or `et` in the corresponding package.

    lm=core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb
    ev="$lm/evaluation"
    tests=core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb
    et="$tests/evaluation"
    server=tools/server-spring/src/main/java/org/eclipse/rdf4j/http/server/repository
    st=tools/server-spring/src/test/java/org/eclipse/rdf4j/http/server/repository
    json=core/queryresultio/sparqljson/src/main/java/org/eclipse/rdf4j/query/resultio/sparqljson

LMDB maps a file into the process. A cold lookup may need to bring one or more file pages into RAM. The operating system can also fetch neighboring pages. A record offset in this plan is relative to the start of the mapped file, never a disk sector. A logical dictionary key, an address in one mapping and a page in the filesystem are three different things. A direct adjacency scan groups statements sharing an endpoint into runs. Their lengths are multiplicities. A predicate can be evaluated once per eligible object run and its contribution weighted by the visible statement count.

The native evaluator translates queries to an intermediate representation (IR), a set of operations that can be interpreted or compiled to Java using Janino. `LmdbNativeKernelLowering.java` builds it, `LmdbNativeKernelBindings.java` binds its inputs, `LmdbNativeKernelInterpreter.java` and `LmdbNativeKernelEmitter.java` execute or emit those operations, and `LmdbNativeKernelHooks.java` supplies shared evaluation logic. `LmdbNativeKernelPartitions.java` splits work into ranges. `LmdbNativeParallelKernelAggregate.java` combines partial aggregates. A compiled serial execution does not prove a compiled worker ran. Test each route explicitly.

`ValueStore.withData` checks the compressed in-memory overlay before using the native reader. The overlay is optional and was disabled for the DBLP measurements. `WorkerDictionaryReader.read` validates ownership and holds a read barrier while a single callback borrows the data. Its native transaction rotates after 1,024 payload lookups and can yield earlier. `readNative` uses MDB_SET for an exact key, and can consult MDB_LAST for a conservative same-mapping bound. `DictionaryReadAhead.java` issues optional operating system hints after consecutive physical pages, initially four pages, growing to 256 KiB and replenishing partway through. A gap, reverse seek or new lease resets the prediction. No page hint supplies an RDF answer.

## Plan of Work

### M0. Determine which access order is actually available

For a fresh copy of the 613,629,327-statement DBLP snapshot, first establish the route and count for the query below. Keep any instrumentation in a separate scratch directory and never use its elapsed time as a production measurement.

    PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
    SELECT (COUNT(*) AS ?count) WHERE {
      ?s rdfs:label ?o FILTER CONTAINS(?o, "com")
    }

The integer result must be 521800. In the established incoming plan there are 12,944,960 object roots and 12,935,230 raw record reads. Reconcile inline values, cache hits and unrelated reads separately. Collect the sequence of full IDs, sizes and file-relative offsets on each worker for successful payload callbacks. Never write term contents, native pointers or a shared per-record log. Keep observations separate from query state. Include the smaller string-extremum workload when possible.

Compare unchanged order, sorting by unsigned key in bounded batches and sorting by already known page number. The last case has information the live engine lacks. It measures headroom only. Count page crossings, revisits, distinct pages covering the records, jumps and the lengths of forward runs. Include records spanning pages. Compare demanded pages against new residency and measured process reads. Distinguish tree navigation, metadata, overflow and speculative reads where observable. Do not assign every unexplained byte to the hint.

For a separate file experiment, replay the same ordered page touches on independent file clones. Verify the page set and a checksum, record initial residency, include any scheduling and sorting overhead and repeat with rotated order. Report page size, threads, process reads and wall time. The replay excludes tree searches, native binding work and text evaluation. Use it to choose which experiments deserve a real query trial.

### M1. Reduce the longest dictionary-bound work unit

Use `LmdbNativeParallelKernelAggregate` where the ordinary aggregate builds its queue with `LmdbNativeKernelPartitions.ranges`. Start with the actual incoming object scan and a pure dictionary-consuming reduction. Keep ascending, contiguous, half-open windows of the existing root ordinals or adjacency pages. The range allocator already gives each worker one window and lets it poll for more. Make the most expensive indivisible window smaller where that improves the end-to-end query. No worker should have to materialize or sort an array of all object IDs. Respect the current page continuation contract. Aggregate every visible statement exactly once even if the physical encoding continues a run on a second page.

Make eligibility explicit. `LmdbNativeKernelBindings.mayReadDictionary()` is a useful negative filter. Its positive answer includes arbitrary hooks, so require independent proof from the bound expression and the root dependency mask that there is repeatable lexical work. Start with the mergeable count family and include any predicate with the same proof. Avoid tests against a predicate name, ID distribution, file offset, query string or benchmark size.

Compare the existing four windows per worker with splitting each baseline window into at most one subwindow per admitted worker. This gives all workers a chance to participate in a single expensive window without assuming where it is. Cap the split by whole partition units and by work sufficient to amortize measured binding and merge costs. Preserve the old schedule on small workloads. Compare a lazily claimed ordinal counter with a bounded preallocated queue. The former can compute start and length by quotient and remainder, with an immutable total and a bounded claim operation. It avoids retaining a descriptor for every subwindow. Reuse worker admission, initial ownership and cancellation. Preserve original ordinal boundaries in telemetry and completion bookkeeping. Promote the simplest design that passes both work and sensitivity checks. The experimental 16 and 64 settings test sensitivity. Neither is established as a general default.

Do not set a larger global `RANGES_PER_WORKER`. It also influences type-matrix scheduling. Inspect `PartitionPlan.planAdjacency`, `PartitionPlan.segments`, `rangeCount`, the initial assignments and subsequent polls, and the worker code that reopens hooks and merges state per segment. Share one decision for both IR kernels. Pass the resulting count to telemetry, memory estimates and any cost estimate that actually depends on work-unit count. Preserve normal worker admission. The queue is built before worker memory is established. Reserve any extra descriptors before allocating them, bound them by workers and the existing query allowance and use checked arithmetic. Keep the shared decision in the aggregate caller instead of changing the default behavior of every ranges caller. Filter and bind evaluators are forked once per worker, but views, hooks, kernel setup, fill, cleanup and partial merging can recur every segment. Measure this cost on dense and warm controls. Keep the previous plan on insufficient evidence or optional budget refusal before any output. Require a dictionary dependency on the partitioned input and a safe reduction. Retain exact seeks even when splitting work. Keep the existing schedule for replicated hash builds, ordered consumers, early termination, unproven effect or merge order, composed tasks, other partition resources and reductions requiring global distinct or group-order state until each has independent evidence. Preserve existing parallel eligibility, including the serial prefix-run guard. Do not change a row-producing join or prefix-run plan as a side effect.

The first new selector is `LmdbNativeKernelPartitionsPageTest#dictionaryWindowsCoverSkewedRangesExactlyOnce`. Feed a synthetic root domain with a sparse high-cost interval first, in the middle and last, along with uniformly dense and tiny controls. Use a test-owned page-cost function. Prove exact, gap-free coverage, existing boundaries for unsupported plans, lower maximum indivisible work for the skewed case, and bounded descriptors with overflow-sized estimates. Exercise root-ordinal and page windows, graphs, overlays with tombstones, repeated labels, a supernode, empty selection and cancellation midway through a stolen window. Test an explicitly denied reservation. Check the actual worker and partition counters with `LmdbNativeIrAggregateParityMatrixTest#dictionaryRangesPreserveWeightedCounts`, using the six-statement fixture below. Force the route only in diagnostic cases. Verify the normal planner and both serial controls separately.

Keep `ValueStore.WorkerDictionaryReader` and `DictionaryReadAhead` unchanged in the scheduling experiment. Do not confuse a batch of input IDs with holding a transaction across pulls. Never expand the 1,024-read lease, carry a borrowed pointer or transaction across a callback, skip pressure checks, coalesce across owners or change the order of externally observable callbacks. The neighbor experiment rejects an unconditional cursor walk. If later evidence supports testing a single next-key probe in dense regions, measure it independently. A forward cursor advance is usable only when the returned key is verified byte for byte. On a mismatch or exhausted cursor, perform the original exact lookup. Preserve the missing-retained-record retry outside the barrier, errors, cancellation, nested reads, spill and map-growth handling. MDB_LAST moves the cursor, so any successor proof must be reset after that probe and after rotation. Do not infer successor status from IDs.

### M1b. Fuse lookup and predicate evaluation without per-label heap allocation

Treat this as an independent work target. It is possible to evaluate an eligible stored string without constructing an RDF literal, a label String or a result object. The existing `LmdbNativeExpressionCompiler.compileStoredStringPredicate` already calls `LmdbNativeValueCodec.matchStoredLiteral`. The codec borrows a per-thread `LiteralReader` for raw and compressed callbacks, obtains a query-owned immutable matcher from `NativeExecutionContext.stringMatcher`, and returns one of four enum constants. A raw lookup hands the matcher a borrowed address and a lexical length after checking the header. The matcher never owns the payload. A successful match is true or false, an expression error is distinct, and a decline invokes the compiled decoded fallback. Keep this boundary between storage and SPARQL. Copying LMDB transaction code into generated Java would duplicate snapshot and cleanup policy and leave the interpreter behind.

Start with `LmdbNativeValueAllocationTest#storedFilterAllocationsAreIndependentOfPayloadCountWithinLease`. Follow `LmdbNativeStringMatcherTest.assertAsciiMatcherAllocation`, using a real uninstrumented store, a certified execution source and a reusable slot reader. Compare a prebuilt matcher alone, `withData` with a reusable trivial callback, and the complete compiled Boolean predicate on the same uncached stored IDs. Warm compilation, prepare the matcher and admit a reader before measuring. Alternate hits and misses including short and long labels. Consume decisions in a primitive checksum outside assertions. Measure the calling thread's allocated bytes with ThreadMXBean, recording its empty-loop cost. Prove the exact raw payload count, zero fallback and the correct checksum. Test multiple lengths of loop that end before the 1,024-read boundary and then measure many full leases. Account for reader acquisition, cursor creation, pressure, read-ahead hints, lease rotation, worker forks and results separately. Never hide a positive slope by subtracting an estimated fixed cost. An unsupported allocation counter leaves the zero-byte proof open.

Use the measured allocation sites to choose a change. The initial result supports a regression test and a coverage audit before touching the hot callback. Check `LmdbNativeKernelExecution.scopesDictionaryFills`, `LmdbNativeKernelBindings.mayReadDictionary`, `LmdbNativeParallelKernelRows`, `LmdbNativeParallelPipelines`, `LmdbNativePackedMorsels`, `FilteringIteration.java` and `NativeGroupStep.java`. Use a test-side admission observer to isolate multi-record synchronous work that lacks a retained scope. Only extend coverage on a certified paired snapshot with enough reads to amortize setup. Install and close on the executing thread, restore the previous reader and release before returning a pull. Do not wrap an existing aggregate scope again or force single-row reads into a retained reader. If evaluating renewal cost, measure the transaction, descriptor and hint components separately. Keep the reclamation, age and pressure policy intact. If coverage and reuse are already adequate, stop at the regression proof.

The source contains a capturing transaction lambda in `WorkerDictionaryReader.read`, a `LiteralHeader` record in `readLiteralHeader`, and an adapter and lease on covered overlay lookups. The JVM can eliminate some temporary objects. A source allocation site alone is insufficient evidence. If the retained raw path already measures zero within a lease, preserve it and lock in the result. If a carrier survives, move only that state into the existing worker-owned reader or bound callback. Keep the shared checked header parser, let it deliver primitive fields to the active callback if needed, clear transient references in finally and retain the independent nested-read path. If transaction dispatch allocates, use a worker-owned reusable operation with the existing borrowed-context save and restore. Never store pending arguments in a shared plan or let nested reads overwrite them. Never retain a cursor, stack or mapping beyond its current owner. Reuse the existing `ValueDataReader` interface where possible and keep generated code free of raw pointers.

Prove the normal raw path with the overlay disabled and then measure a known covered overlay separately. Require a single visit, correct raw-read accounting, valid UTF-8, exact language and direction handling and no materialization for eligible hits and misses. Preserve reentrancy, store ownership, locale fallback, nested Boolean error semantics, cancellation and deadlines. Do not promise zero allocation for decoded fallbacks, compressed leases, a complete worker lifetime, or a projected result. Measure both interpreted and generated serial and parallel consumers. Any allocation eliminated here affects CPU and garbage collection. It cannot remove the required cold pages.

### M1c. Reuse the covered overlay callback adapter

A second experiment in M1b measured the anonymous adapter in ValueStore.readData allocating on every covered read. Exercise a real paired worker with nested calls, a covered null result, an exception, a missed lookup and expired records. Reuse only the adapter within a synchronous worker lookup. Keep ordinary and nested lookups independent. Clear the function and its return value on every exit. Do not reuse records that have escaped their callbacks or change when a snapshot lease expires. Use the same callback, direct match and complete filter allocation probe before and after, including seven trials of 1,022 reads. Repeat the original raw controls. The DBLP fixture has no overlay and cannot establish any speed benefit for this change.

### M2. Avoid per-row integer term resolution for Boolean inputs

Use Q77 and the suffix variant Q78 as motivating examples. Three interleaved controls on DBLP produced the same integer 72 in 2.369 s for Q77 and 0.497 s for a filtered count at their medians. This isolates the extra conversion and aggregation work collectively. A general rewrite to filtered COUNT would be wrong when a group has only false or error inputs or sibling aggregates also consume those rows.

    SELECT (SUM(xsd:integer(STRSTARTS(?o, "a"))) AS ?count)
    WHERE { ?s rdfs:label ?o }

First add `LmdbNativeIrAggregateParityMatrixTest#booleanIntegerSumAvoidsComputedTermResolution`. Trace `LmdbNativeAggregateFilterCompiler.applyAggregateExpressionCopies` for private aggregate inputs and `compileExtensionCopies` for BIND, `CopyBinding` in `RowState.java`, `LmdbNativeKernelLowering.buildAggregate` and `LmdbNativeKernelHooks.computeBind`. Extend `LmdbNativeExpressionCompiler.compileInlineId` and `bindInlineId` through one shared helper for the query-pinned built-in xsd:integer applied to a proven Boolean-valued expression. Check arity, `LmdbNativeFunctionLibrary.entry(FunctionCall)` and all family settings at each recognized level. Require a Boolean result. Other values can have an effective Boolean value too. Use the original `NativeScalarPlan` and `compileTruth` semantics, required masks, strict mode, errors, scope and repeatability. Rebind to each worker. Pack the canonical integer literals 0 and 1 once per binding through the owning codec and format. If either lacks an exact inline ID or the expression is unproven, use the existing compiled path. Never change the general guaranteed-inline classification of integer casts. Leave failed extension markers and their conversion to an absent aggregate input intact. Bindings visible anywhere else must remain real RDF terms. Inspect the effect on `sawComputedValueCopy` in `LmdbNativeAggregatePlanner.java`. Removing the need to intern a binding can admit additional prefix-run, adjacency, intersection or type-matrix candidates. Check their independent eligibility and ordinary planner choice. Do not simply clear that flag for other computed values.

A packed ID alone still goes through `AggState.numericLiteral` and `AggState.addNumeric` in `EncounterOrderFallback.java`. Measure these separately from interning. Next add `LmdbNativeIrAggregateParityMatrixTest#weightedBooleanSumsRetainExactIntegerSemantics`. Identify non-distinct SUM inputs with this producer and an unambiguous reaching definition. Use the shared numeric hooks for ordinary and weighted execution. Accumulate exact zero or the positive run weight per valid Boolean input with checked addition. Overflow must promote the existing partial and add the current input once through exact integer arithmetic. Use `numericSumAt`, `numericResult` and `installNumericPartial` for extraction, finalization and parallel merging. Inspect `fragment/PrimitiveSumAccumulator.java` and `numericEscapeBridge` for promotion semantics. That accumulator accepts single ordered IDs and does not itself account for all weighted, memory or reset obligations here. Reuse existing numeric-state capacity, reservation, release and reset logic. Never smuggle a Boolean marker into an RDF ID column. Preserve the original hook path for mixed numerics, AVG, DISTINCT, unknown producers, temporary sources, untrusted callbacks and non-representable casts. Validate the ordinary and weighted call sites in both interpreter and emitter. Any new representation affecting generated code must participate in kernel identity and rebinding.

Count per-row term lookups through a test-owned source wrapper and verify typed results, including lexically noncanonical casts on the fallback path. Cover no input, all false, all errors, error alongside true and false, integer overflow in a synthetic weighted partial, duplicate runs, multiple groups and aggregates, HAVING, exposed BIND, aliases, OPTIONAL, UNION, MINUS, correlated EXISTS and subqueries. Include stores with literal inlining disabled, a variable holding string "0" and a replacement function with the built-in URI. Check skipped branches and prepared recipes across registry changes. Ensure no additional lookup for a successful private cast and no duplicated evaluation of any operand.

### M3. Compare simple string extrema with bounded scratch

Q58 asks for MIN of the objects of `<https://dblp.org/rdf/schema#signatureDblpName>`. Q59 asks for MAX. Previous warm profiles found 842 of 1,022 worker stacks under `decodeKnown` and about 6.88 GB in sampled allocations per request. The observed Q58 timing increase did not consistently reproduce. The codec already caches decoded terms. Count actual misses separately for candidates and incumbents before adding state.

Start with `LmdbNativeIrAggregateParityMatrixTest#stringExtremaAvoidDecodingLosingCandidates`. Instrument a test-owned codec or reader to distinguish requests, winner changes, payload visits and full decodes. Examine `LmdbNativeKernelHooks.replacesWinner`, `compareExtrema`, `LmdbNativeParallelKernelAggregate.mergeWinner` and `LmdbNativeExpressionOps.nativeCompare` in `LmdbNativeSlotResolver.java`. Keep the winning ID authoritative. Reuse an available decoded winner. If measurements justify retaining its text, bound it by bytes per worker and aggregate site with an owner, position and ID check. A miss, group change or oversized term simply uses the ordinary comparison. Avoid a second retained text for every group.

For proven store-owned simple xsd:string inputs only, compare candidate lexical bytes in `LmdbNativeValueCodec.java` to the winner without building a losing RDF term or String. Use the same raw and overlay record boundaries and owner, format and legacy guards as `matchStoredLiteral`. Follow `decodeStoredLiteral` for both operands. An untagged record with no language and datatype reference zero denotes xsd:string. An explicit datatype reference needs an authoritative type proof. A langString or directional string is ineligible even if the bytes are ASCII. A safe first version can compare ASCII against ASCII and decline as soon as the proof fails. Use unsigned bytes. Preserve Java String UTF-16 code-unit order, first difference, equal-prefix length, cancellation, malformed input replacement and the existing tie check on distinct RDF terms. In particular, UTF-8 byte order disagrees with UTF-16 for U+10000 versus U+E000. Keep decoded evaluation for unsupported Unicode, invalid or unknown encodings, numeric and mixed values, language and direction, custom types, inline conflicts or ambiguous owners. Avoid a second dictionary lookup on declined candidates if the current callback can produce the authoritative decoded input. Do not change general ORDER BY or filter comparison. Count both reads and allocations to guard against a second scan hidden by a lower decode count.

Exercise the actual unfiltered simple-string query in addition to the mixed-data control. Test increasing, decreasing, tied, all-equal and alternating winners for MIN and MAX. Include empty strings, embedded NUL, long common prefixes crossing chunks, supplementary characters, combining sequences, malformed data, custom tags, both directions, projection of the original term, identity-sensitive ties and missing bindings. Cover parallel merges with incompatible terms and verify the existing encounter-order fallback. A descending input making every candidate the MIN winner is an important control.

### M4. Separate projection work from JSON encoding

Q83 is `SELECT ?s ?o WHERE { ?s a ?o } LIMIT 10000000`. Q82 uses one million. On the recorded Q83 run the body was 1,466,179,364 bytes. Two warm downloads with zero page-ins differed by 1.51 s despite similar server CPU. Wall time includes output backpressure and scheduling. Keep measuring through the last byte.

Before edits, compare automatic mode with separate JVMs using the existing `-Dorg.eclipse.rdf4j.server.json.workers=0`, `=2` and `=4` controls. Use identical clients and response sinks, mixed literal, identifier-only and small controls, and a deliberately slow consumer. Check actual worker submissions, CPU headroom, per-request CPU and time to first byte. The automatic gate in `$server/ParallelJsonTupleResult.java` requires sampled literal rows. The suite's identifier-only response is intentionally serial. Keep `ParallelJsonTupleResponseTest#keepsLargeIdentifierOnlyResponsesSerialByDefault` intact. If parallel encoding alone helps on a verified deployment, document its existing explicit control separately. A default change would need independent evidence across concurrent requests.

Use `LmdbNativeLazyProjectedResultTest#orderedProjectionReusesBoundedDictionaryWork` to isolate projection. `ValueStore.Utf8Projection.capture` already shares a reader across captured rows, a result-local 1,024-slot cache and a 1 MiB budget. `NativeProjectedBindingSet.captureUtf8` detaches complete rows. Q83 selected batch execution. `NativeRowsIteration.bufferedRowsSource` in `FilteringIteration.java` can expose rows already in that batch. The HTTP handler advances one solution at a time. Check `LmdbStoreConnection.bufferObservedScan` and count the actual rows captured per snapshot callback, repeated object IDs, cache misses, adjacent misses for the same column, namespace changes, and cursor setup and teardown costs. Separate cache-hit array clones and namespace plus local-name copying from time in native lookups. A retained cursor still performs one exact lookup per miss. If multirow captures and neighboring misses justify setup, test one scoped exact-seek cursor for the monotone column inside the existing snapshot callback. Keep namespace resolution independent so it cannot displace that cursor. Skip sorting on ordered input. Preserve source identity, lexical spelling, owner changes, partial capture, byte exhaustion and fallback at the first declined row. For unordered requests only evaluate a bounded permutation of already captured IDs if a trace shows revisits and there is a safe way to restore row order without extra I/O for declined rows. Otherwise leave ordinary evaluation alone.

Use `$st/ParallelJsonTupleResponseTest.java` to verify first-batch publication, order, blocked output, cancellation, exception cleanup and resumed serial writing. If profiling instead isolates serialization as the issue, address copying inside `$json/AbstractSPARQLJSONWriter.java` or `$json/CompactJsonBatch.java` independently, using identical bytes, escaping, typed results and detached lifetime tests. Do not change projection and the writer in the same experiment. Retain the old path if neither improvement is demonstrated.

### M5. Verify composition and repeat measurements

Keep these queries in the parity matrix in `$et/LmdbNativeIrAggregateParityMatrixTest.java`. Exercise its GENERIC, GENERATED_SERIAL, INTERPRETED_SERIAL, GENERATED_PARALLEL and INTERPRETED_PARALLEL modes. Use the strategy names `irAggregate`, `irAggregateInterpreted`, `irAggregateParallel` and `irAggregateParallelInterpreted` only where the existing shape supports them. Assert actual dispatch and worker counters. Code generation requested while compilation is pending can execute the interpreter. Exercise synchronous compilation and automatic fallback separately. Test the native non-IR path, ordinary unforced choice and generic reference too. Do not broaden planner eligibility to make a forced check pass.

Use fresh repositories with spoc,posc,ospc, direct adjacency off and on in PREFER mode, and covered and uncovered compressed overlays. Follow the matrix setup and `LmdbPairedReadViewAdmissionTest.seedDictionary`, including readiness and overlay proofs. Verify saved prepared queries with a changed binding, graph partitions, projections reusing the computed binding, error under negation and optional evaluation, shared expressions, cancellation, memory refusal and a concurrent commit. Keep callback count, term identity, multiplicity and ordering assertions independent of timing.

Recheck Q68, Q69, Q70, Q77, Q78, Q58, Q59, Q82 and Q83. Include pure counts, selective probes, skewed grouping, Q39, Q45, Q47 and Q104 as controls for unrelated strategy changes. Replay the full ordered 105-query suite on the verified new binary only for final integration, separately from diagnostic calls. Compare complete outputs against archived responses and report meaningful regressions, any changed routes, and all limitations. Update `docs/LMDB Native Query Engine and Adjacency Index/query-expression-semantics.md` and `docs/LMDB Native Query Engine and Adjacency Index/query-memory-and-result-lifecycle.md` where behavior, memory or ownership constraints changed. Review the resulting source and scoped diff before publishing.

## Concrete Steps

These steps describe how to reproduce the implementation checks. Use JDK 25 or newer, Python 3, Maven and the repository-local dependency cache. Preserve untracked work, previous build logs, reports and initial evidence in separate dated paths before the first clean. The reference diagnostics used Java 27.0.1, a 32 GiB heap, 15 workers and a 16 KiB operating-system page. Use the same settings for comparisons. Begin with the normal quick install, with at least 60 seconds allowed.

    git status --short --untracked-files=no
    git diff --stat
    git rev-parse HEAD
    java -version
    set -o pipefail
    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install 2>&1 \
      | tee maven-build.log \
      | awk '/\[WARNING\]/ {next} /\[ERROR\]/ {print; next} /Reactor Summary/ {summary=1} summary {print}'

Expect BUILD SUCCESS. If missing dependencies are the cause, retry once online without `-o`, then return offline. Otherwise retry without `-T 1C` and diagnose the first failure. Before a behavior change, add and run the smallest method named for that step and capture its intended failing assertion. A compiler error, route refusal or skipped proof is insufficient. For strictly behavior-preserving work, establish the original executed path first and add a work assertion that distinguishes the two implementations. Each selector below is one invocation, with one running at a time. Method names introduced in the milestones are proposed methods. Run only the relevant selections at each stage. Repeat the exact failing selector immediately after its edit.

    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbPairedReadViewAdmissionTest#dictionaryScanKeepsExactKeysAcrossSeeksAndLeaseRotation' --retain-logs
    python3 scripts/agent-evidence.py --command "python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbPairedReadViewAdmissionTest#dictionaryScanKeepsExactKeysAcrossSeeksAndLeaseRotation' --retain-logs" core/sail/lmdb/target/surefire-reports > initial-evidence.txt
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeKernelPartitionsPageTest#dictionaryWindowsCoverSkewedRangesExactlyOnce' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeIrAggregateParityMatrixTest#dictionaryRangesPreserveWeightedCounts' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeValueAllocationTest#storedFilterAllocationsAreIndependentOfPayloadCountWithinLease' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeIrAggregateParityMatrixTest#booleanIntegerSumAvoidsComputedTermResolution' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeIrAggregateParityMatrixTest#weightedBooleanSumsRetainExactIntegerSemantics' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeIrAggregateParityMatrixTest#stringExtremaAvoidDecodingLosingCandidates' --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py 'LmdbNativeLazyProjectedResultTest#orderedProjectionReusesBoundedDictionaryWork' --retain-logs

Save the report text and selector immediately after each run in a dated evidence directory. Use the relevant module's `target/surefire-reports` and the full log printed by the runner in `logs/mvnf`. Run these focused regressions as the corresponding changes land. Never pass `-am` or `-q` for tests.

    python3 .codex/skills/mvnf/scripts/mvnf.py DictionaryReadAheadTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbPairedReadViewAdmissionTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeKernelPartitionSafetyTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeKernelPartitionsPageTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeParallelKernelAggregateMemoryTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeParallelKernelAggregateSubmissionDrainTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeIrAggregateParityMatrixTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeIrAggregateParallelTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeParallelAggregateTermIdentityTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeScalarPlanTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeFilterFusionTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeValueAllocationTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeValueOverlayTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeLazyProjectedResultTest --retain-logs
    python3 .codex/skills/mvnf/scripts/mvnf.py ParallelJsonTupleResponseTest --retain-logs

Use the project's copyright and import rules for any edited Java. Format before the final affected selectors. Check that the diff is limited to intended files.

    (cd scripts && ./checkCopyrightPresent.sh)
    mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources
    git diff --check
    git diff --stat
    git status --short

## Validation and Acceptance

Load the following six rows in one transaction in a new temporary repository. The object repetitions must survive projection and contribute their full weight. Add named graph and adversarial data in separate cases. Keep this tiny fixture for exact answers. Force worker execution on a larger, otherwise identical fixture with fresh subjects and a known repeat factor when the planner legitimately declines a tiny input. Include both a large mostly unique population and a few very heavy repeated values.

    <urn:s1> <urn:category> "Renewable ENERGY companies" .
    <urn:s2> <urn:category> "Renewable ENERGY companies" .
    <urn:s3> <urn:category> "Renewable ENERGY companies" .
    <urn:s4> <urn:category> "Energy services" .
    <urn:s5> <urn:category> "Transport services"@en .
    <urn:s6> <urn:category> "Transport services"@en .

Run the following queries with the usual xsd prefix bound to `http://www.w3.org/2001/XMLSchema#`. Expect COUNT 4 and integer SUM 3. The plain-string MIN and MAX are "Energy services" and "Renewable ENERGY companies". Project the six original rows separately. An all-false group still produces a SUM of integer zero. Check all-error groups against the generic engine including absent bindings.

    SELECT (COUNT(*) AS ?n) WHERE {
      ?s <urn:category> ?o FILTER(CONTAINS(LCASE(?o), "energy"))
    }
    SELECT (SUM(xsd:integer(STRSTARTS(?o, "R"))) AS ?n) WHERE {
      ?s <urn:category> ?o
    }
    SELECT (MIN(?o) AS ?lo) (MAX(?o) AS ?hi) WHERE {
      ?s <urn:category> ?o FILTER(DATATYPE(?o) = xsd:string)
    }

For performance, split three experiments. First use a separate, never-scanned filesystem clone per direct cold trial with the same ready adjacency. Exclude clone, build, repository setup and query preparation. Include evaluation through complete consumption and close. Record the actual route, count, payloads, page-ins, process reads, CPU, elapsed time and per-worker completion distribution. Repeat immediately in the same process to test warm execution. Then use a fresh clone and the original HTTP suite order through Q68 to capture the effect of previous queries. Finally use a separate complete suite with the original file-backed download client. Report the median and range over at least three interleaved repeats for decisive comparisons, warming and compilation state separately. Never subtract the time of prefetch or move I/O into setup. Avoid concurrent large I/O, global cache flushing or running an old binary.

On the measurement machine obtain the original workload and client path from `logs/sparqloscope-dblp-adaptive-20261213/benchmark-command.txt`. If using another machine, supply an equivalent saved QLever benchmark client, DBLP TSV and identical repository snapshot before comparing times. Rebuild the new server or replace only the LMDB dependency in a scratch server for LMDB-only changes. Check the loaded module digest. Server or JSON changes require rebuilding and checking those modules too. Wait for 613,629,327 statements and publication of 6,025,479,664 adjacency bytes on this fixture. Run in a fresh output directory with absolute paths and the isolated server port in the environment.

    PYTHONHASHSEED=0 "$CLIENT" benchmark-queries --queries-tsv "$QUERIES" --result-file dblp.rdf4j \
      --sparql-endpoint "http://127.0.0.1:$PORT/rdf4j-server/repositories/dblp?timeout=180" \
      --timeout 180s --accept application/sparql-results+json --download-or-count download \
      --system native --show-prefixes --log-level DEBUG

Compare original term labels, datatype, language, direction and unbound slots. Compare multisets when order is unspecified and ordered sequences where specified. Separately check byte hashes for the same deterministic export order. Verify any different SAMPLE result belongs to the same group. Do not treat equal row counts as equivalent bindings. Do not put timing thresholds in CI. Require fewer measured work units in the target case, correct fallback in the adjacent control and repeatable end-to-end benefit after all extra work. Investigate any consistent regression in the controls before keeping an optimization.

## Idempotence and Recovery

Use isolated temporary stores, snapshot clones and unique measurement directories. Confirm initial page residency before calling a run cold. Stop only the processes started for the trial. Leave unrelated evidence intact. On cancellation, interruption, map growth, pressure, a changed snapshot or a denied memory reservation, preserve the engine's existing semantics and release all workers, cursors, permits and reservations. A storage error must propagate. A speculative optimization may decline only before observable output or at the existing exact continuation point. Never replay emitted rows or partial aggregates. Restore global test properties in finally blocks. Existing stores require no migration or destructive reset.

## Artifacts and Notes

The implementation evidence directory is `logs/lmdb-cold-implementation-20261213/`. The downloadable comparison is `m5-http/comparison.csv` with each query, its prior routes and its changes against the upload, the adaptive run and the prior branch. `m5-http/results.json` identifies the measured artifacts. Response files and the original client YAML are under `m5-http/official/`. The combined diagnostic report is `workflow-integrated-full/report/report.md`. Raw probes, Java Flight Recorder files and repository clones stay outside Git.

The traced run used a scratch copy of ValueStore with private buffered per-worker callbacks and a verified unmodified candidate JAR for the remaining engine. The experiment varied the existing aggregate range constant in separately compiled scratch copies. No production source, default or persisted data changed.

For the new evidence, read `trace/demand.csv`, `trace/windows.csv`, `lanes.csv`, `overlap.csv`, `neighbors/retry/summary.json`, `replay/dblp-q68/trials.jsonl`, `range-trials.csv` and `allocation/run-{2,3}.tsv` under `logs/lmdb-cold-order-20261213`. The allocation probe initially assumed insertion order matched IDs. The two successful runs pair each ID with its own label and sort those pairs before timing. The first bounded neighbor probe reached its 512-step limit. The diagnostic retry allowed 4,096 and verified every endpoint. These changes were confined to diagnostics.

The previous review lives in `.agent/execplans/lmdb-packed-query-work.md`. Local data for it is under `logs/lmdb-regressions-20261213`. The new offline diagnostics are under `logs/lmdb-cold-order-20261213`. Store new source identities, trial order, raw counters, route confirmations, checksums, report extracts and query text in a new dated directory. Keep traces and production data out of Git. This document includes the observations needed to continue without the large local traces.

## Interfaces and Dependencies

Prefer private or package-private helpers in the existing owners. A range decision should take the proven root kind, query demand, unit count, admitted workers and available memory and return a bounded count for the existing allocator. A declined decision retains the previous count. A Boolean cast helper should return a bound `LmdbNativeCompiledInlineId` or decline at compile time. An extrema helper should distinguish less, equal, greater and decline. Never encode an error as equality. A projection helper must use the existing completed-prefix count. Keep generated hook contracts and query-specific bound state separate. Use existing JDK, LMDB, RDF4J and test dependencies only.

Revision 2026-12-13, Codex. Created a staged implementation plan for the read-only investigation. Measurements and future implementation gates are separate.

Revision 2026-12-13 16:48Z, Codex. Recorded the range and key-neighbor experiments, measured allocations across the entire native filter call and incorporated independent review of all four proposals. M1 is next when implementation begins. No production edits have started.

Revision 2026-12-13 17:00Z, Codex. Started execution, preserved the first report and separated integration from independent work-count reproductions.

Revision 2026-12-13 17:09Z, Codex. Recorded the work-count failures, scope audit, worker scheduling design and direct allocation diagnosis.

Revision 2026-12-13 17:15Z, Codex. Verified the two scheduling and raw allocation reproductions and moved the active step to Boolean aggregates.

Revision 2026-12-13 17:18Z, Codex. Recorded Boolean work and exact arithmetic, with route checks in the integration gate.

Revision 2026-12-13 17:27Z, Codex. Verified both extrema kernels and added a measured overlay callback follow-up before M4.

Revision 2026-12-13 17:30Z, Codex. Recorded the integrated pre-overlay checks for projections, JSON and kernel parity.

Revision 2026-12-13 17:37Z, Codex. Measured and removed the retained reader adapter allocation and tightened the projection work proof.

Revision 2026-12-13 17:57Z, Codex. Verified the new executable and initial projection controls. Keep the cursor experiment independent of the M5 measurements.

Revision 2026-12-13 18:32Z, Codex. Shortened the remaining measurements per user feedback. Report only two complete matched rotations and one official run.

Revision 2026-12-13 18:39Z, Codex. Finished verification and review. The measured executable is 8b28a6bed2. Later commits record evidence only.

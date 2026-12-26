# Structural scan occupancy on Wikidata Truthy

**Nine workers ran out of eligible ranges while three continued scanning SPOC.** This happened in both 12-worker builds on 25 December 2026. More POSC workers would leave the same outgoing bottleneck.

The [26 December comparison on a 10% sample](psoc-823b8a9f.md) tested a different way to spread the outgoing work. Replacing SPOC with PSOC cut mean structural build time by 17.7% across two pairs, with a longer initial import. The experiments below remain relevant to stores that retain SPOC.

## Measurement

The two control JVMs used Zulu 27.0.1, a 16 GiB heap and a 90 GiB adjacency limit. Each format-10 store held 7,919,157,949 statements in each of SPOC and POSC. Workers 0–2 took four outgoing ranges (plane 0, ordinals 0–3). Workers 3–11 took fifteen incoming ranges (plane 1, ordinals 4–18). The numbered build thread names start at 1. The structural and lexical pools are separate. Changing the lexical worker setting alone does not change this allocation.

The local evidence is under `logs/truthy-sparqloscope-20261220/semantic/` in `d4-format10-aedb5dee15-wide300/control/` and `d4-format10-280044d591-retire302/control/`. Use `args.txt` and the `Adjacency range` records in `server.log`. For each distinct ordinal, sum `endMillis − startMillis` for occupied worker time and `cpuMillis` separately. Divide occupied time by twelve times the interval from the earliest start to the latest end. Times below are seconds at the logs’ millisecond resolution. Endpoints use the coordinator’s clock. The logged `idle` field tracks producer handoff and cannot measure idle time between claims.

| Run | Plane | Worker seconds | CPU seconds | Last range end |
| --- | --- | ---: | ---: | ---: |
| wide300 | SPOC | 1,368.685 | 667.656 | 478.821 |
| wide300 | POSC | 1,872.750 | 834.183 | 252.262 |
| retire302 | SPOC | 1,282.019 | 640.245 | 447.303 |
| retire302 | POSC | 1,804.042 | 782.102 | 235.316 |

| Run | First start | Range interval | Occupied / available worker seconds | Occupancy | Time after POSC finished | Final single-worker interval |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| wide300 | 0.855 | 477.966 | 3,241.435 / 5,735.592 | 56.51% | 226.559 | 32.486 |
| retire302 | 0.841 | 446.462 | 3,086.061 / 5,357.544 | 57.60% | 211.987 | 25.760 |

All 19 ranges are present in each log and the pairs sum to the full store size in each direction. The three large SPOC ranges contained 2.475–2.599 billion pairs apiece. Worker 2 followed ordinal 1 with the remaining 370,814,620 pairs in ordinal 3. Workers 0 and 1 had already taken their only ranges. For at least 47% of each range interval, nine workers had no more eligible work. The final single-worker interval begins when the second-to-last SPOC range ends.

Occupied time includes scanning, building and sealing a fragment, and any waiting within the task. It excludes gaps between ranges and downstream work. From the store’s adjacency creation log to structural publication, wide300 took 522.487 seconds and retire302 took 492.208 seconds. These intervals include separate node-predicate projections of 36.722 and 38.143 seconds respectively. Both builds reported the same 83,950,512,220-byte high water at publication. The lexical pass and query timings are outside the occupancy measure. Each revision ran once. Profiling, filesystem cache state and other host conditions can differ. The shorter interval in retire302 cannot be attributed to lexical retirement.

## Query results, coverage and shutdown

**retire302 took 593.354 seconds longer to reach the lexical summary.** It retained more posting events and served the first lowercase `helmet` SELECT in 3.257 seconds compared with 105.512 seconds in wide300. The upstream total moved in the opposite direction.

| Observation | wide300 | retire302 |
| --- | ---: | ---: |
| Creation to lexical summary, s | 816.824 | 1,410.178 |
| Structural publication to lexical summary, s | 294.337 | 917.970 |
| Extension 01 first request, ms | 105,511.500 | 3,257.349 |
| Extension 01 repeats in order, ms | 105,256.653 / 125,071.751 | 145.900 / 132.528 / 131.204 |
| Upstream queries passed | 105/105 | 105/105 |
| Sum of upstream query medians, ms | 13,299.797 | 13,874.612 |
| Geometric mean of upstream query medians, ms | 14.901 | 14.868 |
| Anchor sampling threshold out of 65,536 | 3,264 | 3,188 |
| Anchor events | 306,482,173 | 888,814,999 |
| Missing blocks / incomplete buckets | 830 / 1,441,580 | 0 / 85 |
| Search heap / budget refusals | 9,571,864 / 0 | 5,816 / 0 |
| Adjacency used / high water at lexical memory log, MiB | 82,806 / 87,546 | 84,910 / 88,632 |
| SIGTERM sent to process wait return, s | 8.295 | 7.023 |

Both builds installed 6,929,339 pages including all 6,707,008 eligible pages. Page installation alone does not prove complete posting coverage. The 85 incomplete buckets in retire302 were saturated. The memory numbers describe the adjacency account, not process RSS.

The upstream summary in `benchmark.log` uses three measured requests per query and excludes the extension. All seven completed Extension 01 records in `extension.tsv` show 8,740 rows and 998,582 bytes. The three wide300 hashes differ from each other and from the stable retire302 hash. Counts and sizes alone cannot establish equal result bags. The wide300 supervisor was interrupted during the extension. Only two repeats completed and no full extension comparison is available. Both `shutdown-events.json` receipts show exit code zero, no forced kill and no sampler errors. Server exit does not imply workload completion.

## Independent thread samples from retire302

The collapsed async-profiler stacks in `logs/helmet-frequencies/profile302/` provide a cross-check. Keep only stacks starting with `[lmdb-paged-csf-build-` and sum the final sample weights. The frame columns below count inclusive occurrences once per stack and can overlap. The samples cover short windows of the build.

| File | Interval | Build thread samples | In runRangeTask | In getTask | Containing mdb_cursor_get |
| --- | ---: | ---: | ---: | ---: | ---: |
| scan/cpu.txt | CPU 8 ms | 9,638 | 9,576 | 0 | 2,161 |
| scan/wall.txt | Wall 20 ms | 8,885 | 8,850 | 0 | 4,659 |
| outgoing/wall.txt | Wall 20 ms | 9,072 | 2,265 | 6,804 | 1,355 |

In the outgoing window, every sample on threads 4–12 was in the pool’s `getTask` path (9 × 756). Threads 1–3 were in `runRangeTask` for 2,265 of 2,268 samples. This distinguishes workers waiting for assignments from active scan workers. The scan CPU window also had 3,024 leaf samples in `LmdbPagedCsfBaseBuilder$1.begin`, which spans group setup, validation and predicate lookup. Sampling cannot isolate an individual instruction there. Cursor frames identify a code path. They do not establish random I/O, page faults, storage latency or a count of physical reads.

## Why the work stops spreading

At both revisions, `LmdbPagedCsfBaseBuilder` requests up to four cuts per requested worker per plane in `planRanges` (lines 595–620). Three later decisions matter.

1. `planWorkspace` (lines 754–808) reserves the costliest possible concurrent scans and protects minimum seal and output space. A tenth of remaining room is the soft scratch allowance. Interleaved SPOC can keep partitions open across the catalog. The model charges 208 KiB per active predicate plus catalog arrays in `ImmutablePagedQuadCsfIndex` (lines 71 and 594–596). A predicate-first POSC worker can retire previous predicates. Its estimate allows one active partition, 4 MiB of headroom and 256 bytes per additional predicate (builder lines 1211–1235). The first build reservation in retire302 was 7,842,668,356 bytes. Dividing it by three would overstate the incremental price of a general worker because it also covers shared and ordered-worker costs.
2. `coalesceRanges` (lines 696–750) targets the general width for interleaved work and the full width for predicate-first work. Extra SPOC cuts can flush partially filled pages across many predicates.
3. `RangeClaims.claim` (lines 910–929) lets general workers take ordered work after exhausting interleaved ranges. Ordered-only workers lack the scratch reservation to take SPOC. The tail therefore persists even though an executor thread is available.

## Experiments in priority order

1. Record actual general and ordered widths, per-class reservations, live open partitions, staging growth, partial-page counts and seal headroom. Keep the same 12 workers and compare 3+9 with 4+8, then 5+7 only if safely funded. Recompute the SPOC cuts for each width. Preserve all hard limits and fall back to the previous width on refusal. If the extra reservation cannot fit, first test bounded early flushing of cold partitions with charged growth and correct continuation handling.
2. Separate that experiment from simply adjusting range boundaries at 3+9. Holding measured worker time fixed and perfectly balancing within each class gives an optimistic interval of `max(SPOC worker seconds / general workers, POSC worker seconds / ordered workers)` for these assignments. At 3+9 this is 456.2 and 427.3 seconds, leaving only 21.7 and 19.1 seconds of modeled upside from better cuts alone. At 4+8 it is 342.2 and 320.5 seconds. At 5+7 it is 273.7 and 257.7 seconds. These are arithmetic scenarios. Worker service time, bandwidth, page fill and merge cost can all change with width.
3. Force split rows, mixed predicates, duplicate contexts, budget refusal and cancellation in focused tests. Compare ordered rows, exact multiplicities, fanout sums and continuation fences with a serial oracle. Verify pinned reads and complete refunds. Then alternate fresh paired runs and record scan occupancy, merge and projection time, structural publication, lexical completion, page counts, peak memory, physical reads and page-ins separately. Require a net publication benefit with unchanged answers and bounded memory before changing defaults.

## Lexical worker retirement after publication

In retire302, the first 15-second lexical wall sample captured only the publisher comparing two
weighted literal domains. All 757 publisher samples included `sameWeightedLiterals`. An exact comparison
of batches of logical keys and weights could amortize the cursor overhead while preserving continuation
counts. The next 16-second window saw all twelve workers. Of 7,807 worker samples, 3,980 included
`WorkerDictionaryReader.readLexical`. Later, only two workers remained. Of 1,208 worker samples then,
674 included `LmdbCharacterSummary.adjust`. The windows cover different data and cannot isolate the
effect of changing concurrency.

The controller retired ten workers between 23:58:03.348 and 23:58:31.100 CET. Each event reported
zero heap and budget refusals so far. The first decision projected 2,704,211,840 bytes of growth from
the accumulated search charge per launched worker times eleven. It treated all of that growth as heap
demand. The milestone 28 ms earlier shows 735,145,975 bytes of build counters. The raw fragment
allowance for 6,929,339 pages in 19 ranges was 776,087,792 bytes.

With a 16 GiB heap, the larger of the two estimated free-heap requirements was about 7.93 GiB.
One test doubles publication plus growth for copy headroom. The other adds the configured reserve
(at least 4 GiB) to publication plus growth, including pending allocations. The shared account
had about 6.59 GiB available after publication at the nearby milestone, enough for the 2.52 GiB
forecast. This points to the heap test. The exact check and instantaneous free heap were not logged.
G1 logged a collection from 8,824 to 7,460 MiB at JVM uptime 595.558 s, near the first retirement.
A collection can restore headroom, but a retired writer cannot return in this build.

Test releasing idle lane scratch before retiring, separating heap growth from native growth and
rechecking after a retiring writer has sealed and refunded its workspace. Compare with temporary
pauses that retain only bounded state and allow recovery. Retain the independent allocation checks,
including the last reader's publication space. Record the deciding check, free heap, pending
publication and actual per-worker allocation deltas at each decision.

## Reversible worker trial on 26 December

Revision `32dfac3b96` allowed paused writers to resume but kept their posting arrays at full capacity.
The fresh format-10 run used the same JDK, CPU, heap and adjacency settings as retire302, without
attaching a profiler. Local evidence is in `d4-format10-32dfac3b96-resume303/control/` under the
same semantic benchmark directory. The run stopped early after a slow extension request.

| Observation | retire302 | resume303 |
| --- | ---: | ---: |
| Structural publication, s | 492.208 | 504.315 |
| First billion literal rows after publication, s | 383.05 | 242.59 |
| Lexical summary after publication, s | 917.970 | 1,087.375 |
| Anchor slack, bytes | 19,059,192 | 553,680,716 |
| Incomplete buckets | 85 | 1,278,036 |
| Heap refusals | 5,816 | 1,403,738 |
| Adjacency retained / peak, MiB | 84,910 / 88,632 | 84,191 / 88,966 |
| First helmet SELECT, ms | 3,257.349 | 111,336.178 |

There were 351 pauses and 340 resumptions. Between 00:45:06.271 and 00:45:06.274 CET the
remaining worker limit dropped from 12 to 1. All 6,707,008 eligible pages installed, but 128
posting blocks were missing. Sampling thresholds differed (3,188 versus 3,262 of 65,536).
The early lead disappeared by 1.83 billion literal rows. This trial failed the coverage and
latency goals. It cannot isolate the effects of heap occupancy, sampling and writer scheduling.

All 420 upstream requests completed. First-pass times summed to 31.871 s. Warm medians
summed to 13.390 s with arithmetic and geometric means of 127.526 and 14.744 ms.
The first helmet request returned 8,740 rows with a different raw response hash from retire302.
Its process counters increased by 130,750,214,144 read bytes and 7,854,710 page-ins.
The supervisor stopped further measurement. A repeat was in flight and the JVM shutdown
watchdog fired, so there is no clean shutdown result or complete extension comparison.
The temporary store was removed. Reclaiming unused capacity on pause requires separate
measurement. None of the results above include that change.

## Trimming writable heads on pause

The follow-up at `2d72f39c2b` kept the same settings, using another fresh clone.
See the local `d4-format10-2d72f39c2b-trim304/control/` logs. All 6,707,008 eligible pages
installed. The first billion literal rows took 228.61 s after publication, but after
292 pauses and 281 resumptions the worker limit again dropped from twelve to one.
All eleven retirements occurred at 5,333,886 processed pages within 2 ms.
The first retirement already reported 13,680 heap refusals. The 90 GiB account
still had available capacity. These counters do not isolate why each allocation failed.

| Measurement | trim304 |
| --- | ---: |
| Creation to structural publication | 496.596 s |
| Publication to lexical summary | 1,070.174 s |
| Retained / peak adjacency account | 83,114 / 88,183 MiB |
| Sampling threshold out of 65,536 | 3,193 |
| Unused anchor capacity | 81,146,624 bytes |
| Anchor events | 446,659,006 |
| Missing blocks / incomplete buckets | 61 / 400,057 |
| Search heap / budget refusals | 673,938 / 0 |
| Upstream first-pass sum / warm median sum | 32.210 / 13.582 s |
| Arithmetic / geometric mean of warm medians | 129.353 / 15.300 ms |
| First helmet SELECT | 109,953.180 ms |

The first helmet response had 8,740 rows, 998,582 bytes and a different raw hash.
Equality of unordered result bags remains unverified. The process registered 130,754,899,968
read bytes and 7,854,455 page-ins during the request. All 420 upstream requests completed.
The extension stopped early and shutdown hit the watchdog during a repeat. The temporary
store was removed. This is a failed performance trial despite lower slack. The next comparison
should isolate the cost of reopening writers, use separate heap and native growth estimates
and verify the recovery margin before admitting another writer. Keep retire302 as the comparison
for posting coverage and first-use search time.

## Replaying label samples through the deferred coordinator

On 26 December 2026 we compared `2d72f39c2b` with `5dd689a8ab`. The candidate protects
heap reserves in the sampling forecast, trims large private trigram tails on pause and
serializes emergency retirement. Both used Zulu 27.0.1+9, 16 visible CPUs, 12 lexical
workers, three structural workers, a 16 GiB heap and a shared 90 GiB adjacency limit.
Native posting slabs were enabled, digit and feature-first postings disabled.

We scanned format-10 POSC for the 695,154,989 distinct label IDs. For stratum
`i = 0..99`, we took 69,515 or 695,155 consecutive IDs starting at zero-based rank
`floor(i × 695154989 / 100)`. We kept the original dictionary, object IDs and statement
weights. Synthetic unique blank-node subjects reproduced the weights without other
predicates or cross-subject joins. Each pair used a fresh APFS clone, with both orders
tested in fresh JVMs. Elapsed time covers deferred lexical start through its completion
callback. An exhaustive dictionary scan checked lowercase `helmet` matches after each
build, which could warm the following run. Neither position is a controlled cold start.

| Sample | Revision | First in pair | Second in pair | Peak charged MiB, first / second |
| --- | --- | ---: | ---: | ---: |
| 1% | Control | 3.503 s | 3.177 s | 1,440 / 1,438 |
| 1% | Candidate | 3.557 s | 3.169 s | 1,440 / 1,439 |
| 10% | Control | 19.872 s | 15.804 s | 6,266 / 6,299 |
| 10% | Candidate | 19.991 s | 15.806 s | 6,316 / 6,243 |

All eight builds reached 12 active workers, installed every eligible page, used the
posting stream, matched the independent ID and weight digests and refunded all charges
after close. The smaller sample selected 298 candidates for 85 matching IDs and 85 rows.
The larger selected 787 candidates for 787 matching IDs and 803 rows. It had one saturated
bucket in each run. No heap or budget refusals occurred. Workers paused and resumed on
10%, but none retired. Run order mattered more than revision. These samples do not
establish an improvement under full-store pressure, measure SELECT latency or exercise
the later split between heap and native growth forecasts.

Local evidence is under `logs/helmet-frequencies/worker307/` in `WorkerReplay.java`,
`live1/`, `live2/`, `summary1`, `summary2` and `host.jsonl`. The sample digests are
`f70d5ed4f28e86e70ccf60a95639857d3a561e8bb142e91a32b0efe1c9fafa81` and
`e572e932f1081862ca5512e007d17e933d2cd899e5cf6a7ca421c7f12e994ffa`
for SHA-256 over consecutive big-endian 64-bit ID and weight pairs.

### Worker heap stress on the format-10 label replay

We repeated the label replay with `5dd689a8ab` as control and `c7fd2470f3` as candidate.
The latter deducts native slabs from the Java heap forecast while charging them to the shared
adjacency account. Both JVMs saw 16 processors, ran up to 12 workers on Zulu 27.0.1+9,
and used a 16 GiB heap and a 90 GiB adjacency limit. Setting
`rdf4j.query.breaker.warn.free.mb=9216` left 7 GiB before publication and scratch reservations.
This deliberately stresses the heap. The replay retains about 796 MiB of input ID and weight
arrays at 10% that the live transaction scanner does not require.

The 1% runs all returned 298 candidates and 85 matching IDs. The control took 3.620 s
first and 3.174 s second. The candidate took 3.510 s first and 2.901 s second. At 10%,
the 69,515,500 IDs carried 74,270,839 statements. Build time ends before the oracle scan.

| 10% order | Version | Build | Charged peak MiB | Workers retired | Heap refusals | Refused buckets | Helmet candidates |
|---|---|---:|---:|---:|---:|---:|---:|
| First pair, first | Candidate | 37.109 s | 4,014 | 11 | 314,217 | 261,975 | 69,515,500 |
| First pair, second | Control | 26.790 s | 4,367 | 0 | 26,484 | 0 | 787 |
| Second pair, first | Control | 37.461 s | 4,154 | 11 | 310,553 | 260,907 | 69,515,500 |
| Second pair, second | Candidate | 27.515 s | 4,260 | 11 | 293,879 | 259,136 | 69,515,500 |

Every 10% build installed 140,432 pages. Sampling ranged from 36,277 to 36,279 out
of 65,536. The first candidate had already refused 111,584 heap allocations before the
first retirement. Its eleven retirements spanned 551 ms. The G1 log shows 19.48 s between
young collections around that period. Neither the amount of reclaimable memory nor its contribution
to the failures can be determined from those collections alone. No search allocation failed
the shared adjacency budget. Coverage varied within the control, and the forecast change
alone did not protect posting coverage. These timings cannot establish a speedup.

All eight checks matched the source oracle, including 787 distinct IDs and 803 weighted
rows in each 10% arm. All charges returned to zero. Both disposable clones were removed
and the guard recorded 258 samples. Local receipts are in
`logs/helmet-frequencies/worker309/{live1,live2}.summary` with worker logs and G1 traces
in the corresponding directories.

### Rejected attempt to recycle short posting buffers

Against the same `c7fd2470f3` code and stress configuration we tried retaining one charged
buffer per power of two from 8 through 2,048 IDs per large private builder. A focused test
confirmed fewer growth allocations. The 1% builds still selected the same 298 IDs.
The 10% builds all retired eleven workers and all four fell back to all 69,515,500 IDs.

| 10% version | First | Second | Incomplete buckets first / second |
|---|---:|---:|---:|
| Control | 39.090 s | 27.927 s | 183,335 / 260,703 |
| Buffer reuse | 35.171 s | 28.432 s | 261,610 / 261,865 |

All eight answers matched, all charges were refunded and both clones were removed. The
experiment failed to preserve the access path. We dropped the change. Local evidence
and the isolated patch are in `logs/helmet-frequencies/worker311`.

### Sharing short-list saturation during parallel builds

On the same label replay and stress settings, the next candidate shared a lower bound
on distinct IDs per folded trigram or wildcard pair across workers. Only large domains
with the default alphabet participate. Workers credit each feature once per interior
root in batches of 256. Page starts are excluded from the bound because a root can span
pages. Once the bound exceeds the final list capacity, a worker can drop its local IDs
and keep counting exact weights. Neither the counters nor a retained copy of the list
is needed after publication.

| 10% order | Version | Build | Average worker CPU cores | Charged peak / retained MiB | Retired | Heap refusals | Helmet candidates |
|---|---|---:|---:|---:|---:|---:|---:|
| First pair, first | Shared | 15.532 s | 7.57 | 3,028 / 2,391 | 0 | 0 | 787 |
| First pair, second | Control | 34.293 s | 2.96 | 3,559 / 1,585 | 11 | 294,941 | 69,515,500 |
| Second pair, first | Control | 36.295 s | 3.33 | 4,038 / 1,895 | 11 | 310,824 | 69,515,500 |
| Second pair, second | Shared | 10.905 s | 9.76 | 3,024 / 2,389 | 0 | 0 | 787 |

All four builds reached 12 active workers and installed all 140,432 pages. Neither shared
build paused a writer or refused any buckets. One bucket saturated in each. Higher retained
memory reflects the additional postings available for queries. Both versions made about
69.5 million dictionary reads during construction. Average worker CPU is summed worker
CPU time divided by elapsed build time. The candidate's first-position run used more
worker CPU seconds than its paired control.

The smaller replay peaked at 1,104–1,106 MiB with sharing versus 1,439–1,440 MiB without.
In first / second position it took 3.696 / 3.312 s with sharing and 3.729 / 3.174 s without.
All four selected 298 IDs. Both samples preserved the independent counts, weights and
matching ID digests in both orders. This is evidence for the label replay under pressure.
It does not measure end-to-end query latency or demonstrate a full-store speedup.
Local receipts are under `logs/helmet-frequencies/worker312`. The control is the same
`c7fd2470f3` binary as in the previous comparison. Candidate LMDB jar SHA-256
`2949c1e93b1383826b29ad1a9dfadacec555923e545c1d7934ad2470304eec49`.

## Full format-10 Truthy rebuild on 26 December 2026

The build at `a8d7d4adb2` reached lexical readiness in **13 min 41 s** from the supervisor's start.
It installed all 6,707,008 eligible pages and processed 2,679,993,115 literal rows.
The earlier successful build at `280044d591` took 23 min 38 s on the same store.
These are two separate runs on the M3 Max with 16 processors visible, Zulu 27.0.1,
a 16 GiB heap, 12 lexical workers and a shared 90 GiB limit. The new build includes
both the posting forecast and shared saturation. The comparison cannot isolate either
change or control for cache state. No artificial heap pressure was applied.

| Measurement | 280044d591 | a8d7d4adb2 |
| --- | ---: | ---: |
| Supervisor start to structural publication (s) | 499.57 | 511.99 |
| Structural publication to lexical memory report (s) | 918.01 | 309.27 |
| Peak active workers / permanent retirements | 12 / 10 | 12 / 0 |
| Lexical worker CPU (s) | 1,733 | 1,991 |
| Retained / peak adjacency charge (GiB) | 82.92 / 86.55 | 82.83 / 84.26 |
| Search heap refusals / budget refusals | 5,816 / 0 | 0 / 0 |
| Incomplete buckets from saturation | 85 | 2 |
| Anchor coverage parameter (out of 65,536) | 3,188 | 2,065 |

Workers paused 180 times and resumed 176 times. Peak parallelism was intermittent.
The new build used more CPU in total and finished the lexical phase 66% sooner.
Structural publication retained 78.08 GiB. After lexical publication, the account
included 61.75 GiB base, 15.95 GiB native node-predicate, 1.42 GiB Java metadata,
3.67 GiB lexical search and about 41 MiB in other categories. Process footprint
reached 91.54 GiB in sampling. The adjacency limit applies to the shared account.

### Query trade-off

Each query ran once followed by three repeats. Warm figures use the median of those
three per query. All times below are milliseconds, including response transfer.
First use follows readiness and earlier requests in the suite, with no cache flush.

| Suite and pass | Revision | Sum | Arithmetic mean | Geometric mean | Median |
| --- | --- | ---: | ---: | ---: | ---: |
| 105 first | 280044d591 | 33,069.69 | 314.95 | 33.50 | 39.06 |
| 105 first | a8d7d4adb2 | 31,555.72 | 300.53 | 33.22 | 41.06 |
| 105 warm | 280044d591 | 13,874.61 | 132.14 | 14.87 | 7.20 |
| 105 warm | a8d7d4adb2 | 13,195.67 | 125.67 | 14.53 | 8.35 |
| 18 first | 280044d591 | 22,766.23 | 1,264.79 | 128.26 | 142.18 |
| 18 first | a8d7d4adb2 | 23,919.75 | 1,328.88 | 146.10 | 167.12 |
| 18 warm | 280044d591 | 1,513.60 | 84.09 | 36.71 | 88.59 |
| 18 warm | a8d7d4adb2 | 1,950.57 | 108.36 | 45.83 | 142.88 |

The helmet SELECT returned 8,740 bindings in 3,430 ms first and 175 ms warm,
previously 3,257 and 133 ms. Several slower warm queries including rare-long and
Unicode had zero recorded reads and page-ins in both runs. Separate explains
showed the same strategies for all 12 retained extension plans. Packed segments
fell from 334,802 to 207,394 while array bytes rose from 831,621,204 to
1,487,310,124. Compare traversal CPU and segments visited at equal feature coverage
before attributing the 28.9% warm extension slowdown to storage layout.

### Verification limits

All 564 timed responses (105 upstream, 18 extension and 18 diagnostics, four
requests each) matched the archive by size, digest and count. The supervisor
observed 197 clean samples. Graceful shutdown took 7.16 seconds and cleanup
removed the disposable store. The original offline audit failed. Its pinned runner
predated a client guard to save and stop after a first helmet response over 30 s.
A separate replay verified the sealed runner and checked the only four added lines.
The guard never fired. The extra untimed P217 query 19 returned the same three
rows in another order. It has no ORDER BY. The replay checked both exact digests,
the header, size and binding multiplicities against the POSC oracle. The original
timed digest checks were unchanged. This is a diagnostic result pending replication.

Local receipts are in `logs/helmet-frequencies/d4-supervisor-format10-a8d7d4adb2-safe313`
(`timed.log`, `offline313.log`, `replay313.py`, `supplement313.py`, `replay313.log`).
The raw run directories under `logs/truthy-sparqloscope-20261220/semantic` are
`d4-format10-280044d591-retire302/control` and `d4-format10-a8d7d4adb2-safe313/control`.

## Isolated layout comparison on format-10 labels

The feature-first layout reduced the median time to retrieve candidate IDs for
`helmet` from **7.37 ms to 12.94 µs** on the 10% sample. Both returned the same
3,272 IDs, including all 787 matches representing 803 statements. The remaining
candidates still require exact lexical verification. These figures cover the
anchor cursor alone. They exclude dictionary access, lexical verification,
subject expansion and HTTP. The full engine can choose another access path.

| Label sample | 1% | 10% |
| --- | ---: | ---: |
| Physical IDs | 6,951,500 | 69,515,500 |
| Range-first median per round (ms) | 3.833 | 109.503 |
| Feature-first median per round (ms) | 0.069 | 0.296 |
| Extra publication time (ms) | 127 | 917 |
| Range-first retained bytes | 32,462,208 | 244,172,332 |
| Feature-first retained bytes | 20,162,040 | 180,831,314 |
| Feature-first wins | 12/12 | 12/12 |

Each of 100 evenly spaced POSC strata contributed its first 69,515 or 695,155
distinct label IDs and their original weights. A single thread replayed successive
1,024-ID slices round-robin to 12 logical writers in each of two indexes.
Both received identical features at the full run's admission parameter of 2,065
out of 65,536. We enabled native storage for both, then converted one at publication
with `rdf4j.lmdb.adjacency.featureFirstPostings=true`. The 10% sample started
with 57,815,460 posting events across 5,975 groups in each copy. Sorting and
deduplication left 57,812,316 events in the converted copy.

The same Zulu 27 build, saturation candidate, 16 GiB heap and 90 GiB shared
account as above ran one JVM per sample. Each JVM ran six warm-up rounds and
12 measured rounds, rotating the needles and alternating which layout ran
first. Opening and draining the cursor included an ID checksum. Fourteen of
19 probes used Matches versus PackedChoice. Five declined in both layouts.
The panel includes related helmet variants and deliberately repeated terms.
All ordered candidate hashes agreed. The independent oracle agreed on all
weighted and distinct matches, and the account returned to zero after close.
At 10%, the helmet checkpoint callback ran 66,608 times versus 12. Callback
counts reflect traversal and polling granularity, not comparable instruction counts.

These results justify a full execution comparison. They do not establish why
the previous full runs differed. Check for residual groups, the selected driver
and concurrent update costs first. Local receipts in `logs/helmet-frequencies/layout314`
include `protocol.md`, `LabelStudy.java`, `verify.py`, `live1` and `result.txt`.

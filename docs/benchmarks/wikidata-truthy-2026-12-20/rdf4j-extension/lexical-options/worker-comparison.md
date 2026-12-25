# Two and four lexical workers on Wikidata Truthy

On 25 December 2026, the four-worker build finished lexical publication **794.561 seconds earlier** than the two-worker build, measured from the start of adjacency construction. The two-worker build retained more posting events, recorded no search budget refusals and served the first lowercase `helmet` request in **3.306 seconds** versus **248.820 seconds**. Its median repeat for that query was slower. The four-worker run hit its time limit during the extension workload. These observations do not establish an optimal worker count.

## What was held constant

Both historical controls used RDF4J revision `ea5d75b4cc7c824f274e6ccae75e312106aa2728`, the same server artifact, format-10 SPOC/POSC clones with 7,919,157,949 statements, Temurin 25.0.1, eight visible processors, a 16 GiB heap, a 94 GiB direct-memory limit and a shared 90 GiB adjacency account. Janino and native lexical postings were enabled. Digit postings and feature-first postings were disabled. The Vector API module was loaded. The server argument lists differ only in run-specific paths, port and the second run's `-Drdf4j.lmdb.adjacency.lexicalWorkers=2`.

`live291` ran first with four active lexical workers. `two292` followed with two. Each used a fresh JVM. There was one run per setting, no reversed order and no controlled filesystem-cache reset. The effective anchor sampling thresholds differed. The results cannot separate worker count, layout, coverage, memory pressure and cache state. Use fresh matched controls for JDK 27 or 16-processor experiments.

## Publication and coverage

Times in seconds start at the server's `Creating in-memory adjacency structures` message. Structural publication uses the applier's `Published` event. Lexical completion uses the publisher's `Adjacency lexical` summary. Both readiness logs show a ten-row adjacency query succeeding between those two events.

| Observation | Four workers | Two workers |
| --- | ---: | ---: |
| Structural publication | 577.718 | 636.256 |
| Additional time to lexical publication | 874.416 | 1,610.439 |
| Total time to lexical publication | 1,452.134 | 2,246.695 |
| Installed eligible pages | 6,706,873 / 6,706,873 | 6,706,873 / 6,706,873 |
| Sample threshold out of 65,536 | 1,652 | 1,638 |
| Search budget refusals | 6,141,894 | 0 |
| Search heap refusals | 0 | 0 |
| Missing blocks | 118 | 0 |
| Incomplete buckets across indexes | 2,003,102 | 155 |
| Groups | 372,598 | 459,509 |
| Stored posting events | 1,311,039,897 | 1,695,170,172 |
| Events in full packed segments | 861,720,576 | 1,351,346,176 |
| Events in integer arrays | 449,319,321 | 343,823,996 |

Both builds processed 2,679,993,115 literal rows and installed all 6,929,204 pages. Page installation alone says little about posting completeness. In the four-worker run 1,740,932 buckets recorded refusal, 27 saturation, one both and 262,144 belonged to a discarded directory. All 155 incomplete buckets in the other run recorded saturation. Posting events can repeat across features and workers. The counters do not identify which specific bucket affected a query. See [Substring access under memory pressure](README.md) for the separate anchor analysis.

## Where the space went

| Memory observation | Four workers | Two workers |
| --- | ---: | ---: |
| Packed payload including native, MiB | 2,670.853 | 4,188.418 |
| Array capacity including slack, MiB | 3,066.646 | 1,333.142 |
| Unused array bytes | 1,418,334,388 | 22,604,312 |
| Native slab capacity, MiB | 2,685 | 4,206 |
| Native payload used, MiB | 2,664.441 | 4,184.464 |
| Slab charge including heap allowance, MiB | 2,686.311 | 4,208.054 |
| Combined unused array and native capacity, MiB | 1,373.188 | 43.093 |
| Anchor charge, MiB | 6,062.169 | 5,874.186 |
| Retained lexical table including anchors, MiB | 8,201.243 | 8,186.835 |
| Highest logged account milestone, GiB | 88.875 | 88.376 |
| Estimated retained account after construction, GiB | 86.184 | 86.170 |

The rows overlap. Each packed segment holds 2,048 events in 6,656 bytes. Subtracting packed events from total events gives the array events, which also equal `(anchorArrayBytes - anchorSlackBytes) / 4`. The native payload is part of the packed payload. Each 1 MiB native slab also carries a 512-byte heap allowance. Subtract that allowance before computing idle native capacity from `anchorNativeReserved - anchorNativeBytes`. Counting the allowance as unused space would give 1,374.499 and 45.147 MiB of combined slack.

The additional 1,521 MiB of native capacity with two workers held 1,520.022 MiB more packed data. The anchor charge fell by 187.983 MiB, but other lexical charges grew by 173.576 MiB. The lexical table therefore shrank by only 14.407 MiB. At this revision `LmdbLexicalAnchors.sealWorker` can skip trimming after an allocation refusal. The logs do not establish how much of the difference this explains.

The retained estimate subtracts temporary `BUILD_COUNTERS` from structural publication's `memoryUsedBytes` and adds the publisher's `retainedBytes` once. It assumes those temporary charges retire and other structural charges stay fixed. The logged milestones are sparse. Neither the exact peak nor the final post-cleanup account balance was logged. These are accounting figures, distinct from physical RAM and JVM heap occupancy.

### Heap headroom at GC boundaries

As a retrospective check, reserving the larger of one quarter of the maximum heap and the query breaker's WARN threshold would leave 4,096 MiB free on this heap. The recorded arguments have no WARN override. The default was 328 MiB. The corresponding usage threshold is 12,288 MiB before any outstanding allocation promises or publication headroom.

| From structural publication through lexical completion | Four workers | Two workers |
| --- | ---: | ---: |
| Logged GC pause summaries | 58 | 47 |
| Maximum before / after pause, MiB | 13,680 / 12,960 | 11,536 / 11,008 |
| Observations above threshold before / after pause | 11 / 5 | 0 / 0 |

GC uptime was aligned approximately using the first host sample. The last four-worker pause in this interval fell within a second of lexical completion. These discrete, rounded observations cannot show continuous free heap or predict which allocation requests would have been refused by a new policy.

## HTTP results and matching scope

Each complete query has one first request and three repeats. The table sums first-request times and per-query medians of the repeats, in seconds. First use of a query can follow other queries on the same server. Process I/O counters include background work.

| Workload | Four first | Two first | Four repeat | Two repeat |
| --- | ---: | ---: | ---: | ---: |
| All 105 upstream queries | 40.411 | 41.043 | 18.845 | 19.054 |
| Eight extension queries with all four body hashes matched | 507.615 | 25.195 | 113.095 | 0.927 |
| Extension 01, lowercase `helmet` SELECT alone | 248.820 | 3.306 | 0.081 | 0.134 |

All 420 upstream requests in each run returned HTTP 200, and the recorded SHA-256 digests matched by query and pass across both controls and the historical reference. The eight extension queries are 01, 04, 05, 08, 09, 10, 11 and 12. They form a retrospective subset of the first 12 completed in both runs. Query 01 is included in that subset. It returned 8,740 rows with identical hashes throughout. During its first request the process recorded 122.246 versus 0.966 GiB of reads and 7,919,653 versus 23,895 page-ins.

The four-worker control recorded 49 extension responses, four passes for queries 01–12 and only the first request for 13. The supervisor interrupted the run at its time limit during a request. The server exited with status 1 and the verification postlude did not run. Of those 49 responses, 36 body hashes matched. A separate check reconciled nine more responses by binding multiset or Boolean result. **Only the four passes of query 03 remain unresolved across runs.**

The two-worker control completed cleanly. All 72 recorded hashes for the 18-query extension matched the reference. Its full extension repeat sum was 1.613 seconds. There is no four-worker counterpart for this total. Neither control establishes a comparison with digit postings enabled.

### What the 13 differing body hashes mean

None of queries 02, 03, 06 and 07 specifies `ORDER BY`, `LIMIT` or `OFFSET`. Compare the SELECT results as multisets, retaining duplicate bindings. Query 06 is an ASK. The timed harness reused a temporary reply file. The retained two-worker bodies came from separate requests after timing. For each query below those bodies matched the corresponding two-worker measured SHA-256 digests. The interrupted four-worker run did not reach that step.

| Query | Differing responses | Evidence |
| --- | ---: | --- |
| 07, companies with a matching label | 4 | The earlier `http-pressure/probe1/07-helmet-exists.tsv` matches all four recorded four-worker body digests. Its eight item rows are the same as the two-worker rows in a different order. |
| 02, companies and labels | 4 | Stably grouping the 20 rows of `02-helmet-company.tsv` from `two292` by the item order in that earlier 07 file preserves the order within each item. The resulting TSV matches the recorded size and SHA-256 of every four-worker pass. |
| 06, existence of a matching label | 1 | Pass zero had 44 versus 26 bytes. The frozen harness parsed and validated a JSON Boolean and logged `true` for both. The exact serialization difference is unknown. |
| 03, English labels | 4 | Each response had 4,092 rows and 482,925 bytes. The four-worker digests all differed. The harness verified identical row multisets across its four passes. No four-worker body or canonical digest survived to compare that multiset with the two-worker result. |

For 02 and 07, retain the header, sort the complete TSV data lines bytewise with duplicates, and include the original final LF. The resulting SHA-256 digests agree across the two representations for each query.

* 02 — `008ed244f07561818a11a7d1edea3503e0872f9cc7631181b29062d9804de696`
* 07 — `ddbbcf962ae20c96dc53b93f8ec93818a854629e26d6d2278e1a0370422f1cfc`

Filtering the retained query 01 rows for the case-insensitive language range `en` (including subtags) reproduced the two-worker query 03 TSV byte for byte. This checks the expected English subset. It cannot establish what the missing four-worker 03 bodies contained. The frozen `extension.py` functions `signature` and `measure` compare row counts per distinct TSV line within a run. The completion line for 03 in `live291/control/extension_run.log` confirms that check finished.

Query 04 has `LIMIT 25` without ordering. Its observed hashes matched throughout, and the 25 retained bindings occur in query 01 with at least the required multiplicities. Other valid executions could select different subsets. Query 17 has `LIMIT 100` and was never reached in the four-worker run.

## Evidence and reproduction

The retained local receipts are under `logs/truthy-sparqloscope-20261220/semantic/`. They are separate from this document.

* `d4-format10-ea5d75b4cc-live291/` and `d4-format10-ea5d75b4cc-two292/` contain `boot.txt`, `seal.sha256`, `frozen/extension/inputs.sha256` and `control-supervisor.log`. Both boot receipts identify SHA-256 `d1d7bd11bc9e3827f8b6d65ed4096615884077a0ed032e595a7b7eee1fa6d582`. The stage manifests differ only at `supervise90.py`.
* Each `control/` contains `args.txt`, `config.ttl`, `ready.txt`, `readiness.log`, `server.log`, `gc.log`, `host.jsonl`, `inputs.sha256`, `runs.tsv` and `extension.tsv`. The two-worker `control-proof.json` binds the successful control to its recorded files. Both configurations hash to `4a732a6d43db90593a4968898d26a87d2404a1aeca4a41102b254a8d5acc8d85`.
* Compare `runs.tsv` by `(name, run)` and `extension.tsv` by `(query, run)` against `http-69e075454c/control/`. Use pass 0 for first requests and the median of passes 1–3 for repeats. The hash comparison uses recorded response digests. It does not require every original HTTP body to remain on disk.
* The admission and shutdown receipts are `logs/helmet-frequencies/d4-supervisor-format10-ea5d75b4cc-live291/window291.log` and `logs/helmet-frequencies/d4-supervisor-format10-ea5d75b4cc-two292/window292.log`. The former ends at the arm cap. Only the latter records a verified control.

# Truthy after checkpoint eviction, 26 December 2026

RDF4J answered all **420 requests** on the 7,919,157,949-statement repository. The service became ready 76.423 s after JVM launch. The first 105 requests took **47.985 s** in HTTP time. The sum of the 105 warm medians was **14.509 s**. This is one sequential run. Only the two checkpoint files had verified zero residency before launch.

[Per-query times and response digests](cold-105.tsv) · [25 December reference](native-69e07545.md) · [Machine and data](../README.md)

The first pass took 8.37% less HTTP time than the previous 26 December restore.
Five exports accounted for 4.11 s of the 4.38 s difference. The other 100 queries
improved by 1.62% in total. Only 25 of the 105 queries ran faster individually.
The geometric mean rose from 38.344 to 43.464 ms and p95 rose from 486.368
to 516.603 ms. Query order, code and cache state varied across sessions.

## First use and repeats

Every row summarizes 105 values. First means each query's first execution in workload order. Warm uses each query's median of three later executions. The table reports arithmetic and geometric means and nearest-rank percentiles in milliseconds. Only the sum is in seconds.

| Session | Use | Sum (s) | Mean | Geometric mean | Median | p95 | p99 | Maximum |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 25 Dec, build | First | 38.511 | 366.771 | 33.565 | 36.476 | 789.585 | 8537.396 | 10939.096 |
| 25 Dec, build | Warm | 18.653 | 177.650 | 16.262 | 6.918 | 318.554 | 4574.367 | 6572.071 |
| 26 Dec, off/build | First | 50.998 | 485.694 | 44.612 | 49.309 | 566.616 | 13498.394 | 19093.718 |
| 26 Dec, off/build | Warm | 15.699 | 149.515 | 19.406 | 9.568 | 229.882 | 4237.227 | 5298.920 |
| 26 Dec, off/restore | First | 52.369 | 498.752 | 38.344 | 42.711 | 486.368 | 11830.209 | 23579.178 |
| 26 Dec, off/restore | Warm | 14.991 | 142.776 | 17.752 | 9.269 | 216.652 | 3951.627 | 5338.442 |
| Restored, full passes | First | 47.985 | 456.998 | 43.464 | 41.221 | 516.603 | 10264.344 | 21025.747 |
| Restored, full passes | Warm | 14.509 | 138.182 | 16.760 | 6.662 | 242.733 | 3530.987 | 5051.426 |

The three later full passes summed to 17.165, 14.274, 14.492 seconds of HTTP time respectively. The largest first measurement was `result-size-xlarge` at 21,025.747 ms. The largest warm median was `result-size-xlarge` at 5,051.426 ms.

The five `result-size-*` queries transfer 11,101,010 rows per pass. Their HTTP measurements include server execution, serialization and transfer to a local client.

| Session | First exports (s) | Other 100 first (s) | Warm exports (s) | Other 100 warm (s) |
| --- | ---: | ---: | ---: | ---: |
| 25 Dec, build | 15.513 | 22.998 | 5.047 | 13.606 |
| 26 Dec, off/build | 32.660 | 18.338 | 5.979 | 9.720 |
| 26 Dec, off/restore | 35.484 | 16.885 | 5.861 | 9.130 |
| Restored, full passes | 31.374 | 16.611 | 5.689 | 8.820 |

The current client ran the complete upstream suite in filename order four times. The older clients grouped all four requests for each query together after readiness probes. Earlier requests can warm code, dictionary entries and mapped pages. The server can also perform asynchronous startup work. Cache state, query order, JDK, worker settings and competing work can change the times. The historical columns describe separate sessions and cannot isolate a checkpoint speedup.

* The [25 December run](native-69e07545.md) used `69e075454c`, Temurin 25.0.1+8 and eight active processors. Its report records two test failures and uncontrolled OS cache state.
* Both 26 December references used `b946e73c08`, Zulu 27.0.1+9, 16 processors and digit postings disabled. The build had competing build activity. The subsequent restore returned matching responses and stopped, but the image observation check after shutdown failed. No accepted post-close image comparison exists for that session. Its times and answer receipts are diagnostic only.

## Startup and shutdown

Restoring the checkpoint took **71.146 s** inside the engine. The original
structural build took 681.761 s from JVM launch to observed publication.
Lexical completion followed 432.136 s later. These are separate stages. The
preparatory build overlapped with other Java builds and tests. The measured
query passes began after those tests finished.

The separate preparatory JVM published the structural index after 681.761 s. The launcher observed lexical completion at 1113.897 s and checkpoint save at 1250.179 s. It verified ten type bindings, native adjacency telemetry and 8,740 case-folded label matches for `helmet`, then stopped. These probes ran before checkpoint eviction.

The first eviction removed all 5,391,060 resident checkpoint pages. A launcher
check then stopped before Java started because the clean seal had grown the
LMDB value file by two 16 KiB pages. The launcher now checks the lengths recorded
after a successful close. The independent audit read a few checkpoint headers,
so we repeated eviction. The second inspection found 24 resident pages. After
`MS_SYNC | MS_INVALIDATE` on the two files, a fresh mapping and an independent
reopen both returned zero resident pages with `mincore` on 16 KiB pages. The
estimated gap from the final check to JVM launch was 2.541 s, using the first
process sample's wall and monotonic clocks. The measurements establish the
checkpoint cache state only. LMDB files, device caches and subsequent readahead
were uncontrolled.

The new JVM opened the repository with `GET /size`. The launcher observed restore at 76.417 s and publication at 76.418 s. It required zero replay bytes, zero rebuild visits and all 6,937,941 lexical pages restored. These are log observation times. The supervisor issued no preliminary SELECT, ASK or explain requests. The client dispatched `date-day` 21.285 ms after readiness. Curl reported 71.090 ms to first response byte and 71.111 ms to completion. JVM launch through completion of that first request took 76.536 s and through the first pass took 126.126 s.

| Phase | Wall (s) | CPU (s) | Page-ins | Reads (GiB) | Writes (GiB) | Max sampled RSS (GiB) | Max sampled footprint (GiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Launch to ready | 76.423 | 65.763–73.140 | 5,162,140–5,162,780 | 82.294–82.331 | 0.040–0.040 | 83.81 | 5.04 |
| Pass 1 | 49.682 | 174.100–192.857 | 225,511–226,151 | 6.270–6.307 | 0.000–0.000 | 89.83 | 7.07 |
| Passes 2–4 | 50.694 | 341.194–356.179 | 191–191 | 0.007–0.007 | 0.000–0.000 | 90.89 | 8.12 |

Ranges use cumulative Darwin process counters from samples inside each phase and samples bracketing it. The maximum sampling gap was 1112.3 ms. They include all JVM threads. Reads and writes lack file attribution, page-ins are event counts, and neither proves physical media traffic. RSS includes mapped resident pages. Footprint uses OS charging. Wall time includes client dispatch and checks between requests. Sampling stops before shutdown.

The live adjacency account held **82.69 GiB** on completion of the initial
build and peaked at **83.56 GiB**. It held **82.18 GiB** after restoration.
The build installed all 6,715,610 eligible lexical pages. Two posting buckets
saturated and there were zero allocation refusals. The descriptor contained
12,124 predicates and 436,867 primary shards. The account and process RSS
measure different things. RSS includes mapped pages and other JVM memory.

The preparatory and restored JVMs shut down gracefully in 6.911 and 0.835 s. Both retained the same repository and native file identities. The restore emitted no new save. Both image files matched by identity, logical size, modification time and full digest after close. Hashing ran outside the timings. Allocated blocks are separate observations.

| File | Logical bytes | SHA-256 |
| --- | ---: | --- |
| `adjacency.snapshot` | 84,561,772,544 | `6620b845798f70d57126d3cfe9d85200adb74344491d83ec4e32054f74769572` |
| `adjacency.snapshot.meta` | 3,765,339,061 | `bf5d436bcdff19bd6f07d3e3993d1def3fb0410c2fa84c48f878a041d414894b` |

A separate verification JVM reopened the same repository after the measured
run. It restored all 6,937,941 pages, replayed zero bytes and made zero
third-pass source visits. It returned ten bound type rows and 8,740 matches for
`helmet`. The [reuse checker](lexical-options/checkpoint-reuse.md) found both
original digests, unchanged file identities and no new save across both reopens.
That extra startup overlapped with test builds and is excluded from the timings.

## Reproduction and scope

The source was RDF4J 6.2.0-SNAPSHOT at revision `fc7f91516516bf2f513708f1c92bfa204a64693b` with server JAR SHA-256 `48820997991a9ef95573d1fa46618fcd7d89d14ff5d97220e6c0fd7251ccfc3d`. The [host configuration](../README.md) is an Apple M3 Max with 128 GiB shared memory and APFS. The residency receipt identifies Darwin 25.6.0 arm64. The JVM used Zulu 27.0.1+9, 16 available processors, a 16 GiB maximum heap and 94 GiB direct limit. The format-10 SPOC/POSC repository used full adjacency with a shared 90 GiB limit and 12 lexical workers. Native lexical postings were enabled, feature-first postings disabled and `digitPostings=false`. Janino was enabled.

The archive receipt identifies 3,611 LMDB classes, checkpoint format 3 and frontend resources from `b946e73c08`. To reproduce the setup, build the server boot archive and LMDB module offline with the quick profile and the local Maven repository. Use the settings below in both processes, replacing the digit setting with the recorded value. Stage a closed copy of the format-10 store on its own volume path. Enable full native adjacency at startup in PREFER mode with a 96,636,764,160-byte shared limit and the value overlay disabled. Keep both native files and the stored checkpoint in place across reopens. A different clone has a different native identity.

```text
-Xmx16g -XX:MaxDirectMemorySize=94g
--enable-native-access=ALL-UNNAMED --add-modules=jdk.incubator.vector
-Drdf4j.lmdb.directAdjacency.snapshot.minFreeBytes=274877906944
-Drdf4j.lmdb.adjacency.lexicalWorkers=12
-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true
-Drdf4j.lmdb.adjacency.featureFirstPostings=false
-Drdf4j.lmdb.adjacency.digitPostings=false
-Drdf4j.lmdb.janinoCodegen.enabled=true
-Drdf4j.lmdb.kernelInterpreter.enabled=false
```

Use serial HTTP/1.1 SPARQL POST over loopback with TSV responses and a 300 s limit. The measurements use curl `time_total`, excluding process launch and subsequent hashing. Each response matched the two retained 26 December tables by SHA-256, bytes and rows. The 105 published 25 December digests also matched. These comparisons test byte reproducibility against earlier RDF4J results. They do not independently validate SPARQL semantics. Only responses up to 1 MiB were retained for rehashing.

The query manifest SHA-256 is `6b0c3d741e717e4dc586e605c0c64b77585cdbe8d91af9c0b4b71cbda61b7dff`. The request receipt SHA-256 is `d15cd2c90a81e6ae93a36c8a8848b34d57bdc7cdfc77c61c61df25c0b205980a`, and the process log SHA-256 is `26fe39402e54d3d341854c79d41d98c37da3d279daea9f78d0beef60b36c7384`. No extension or supplemental query timings enter this comparison.

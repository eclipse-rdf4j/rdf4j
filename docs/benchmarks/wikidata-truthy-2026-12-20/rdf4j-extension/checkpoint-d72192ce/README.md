# Reading the same full Truthy checkpoint with two LMDB revisions

On 27 December 2026, runs **598 and 600** each completed all 492 timed HTTP requests on the same executable.
Every result matched its archived response digest and size. Run 600 took **48.549 s** for the first
105 SPARQLoscope requests. Its warm per-query medians summed to **13.896 s**.
Compared with [run 524](../checkpoint-c20f11a1/README.md), the first pass was 0.925 s shorter
and the warm sum was 0.368 s longer. Two large exports explain more than the first-pass saving.

Several ordered searches after the timed suites returned invalid bodies despite HTTP 200.
In a separate diagnostic run, **601**, a different reader completed all seven checks.
The first `Ж` search took **160.431 s** with a 180 s deadline. The identical repeat took **428.905 ms**.
The earlier 45 s and 120 s deadlines would both have been too short for that first response.
Reader revision, query order, host load and deadlines all matter when interpreting these observations.

[105 queries](upstream105.tsv) · [18 extension queries](extension18.tsv) · [Totals](totals.tsv) ·
[Comparisons](comparisons.tsv) · [Activity](activity.tsv) · [Ordered searches](#ordered-searches) ·
[Reproduction](#reproduction)

## Timed suites

Each JVM ran four passes of the original 105 queries, then four passes of the RDF4J 18.
**First** means pass 0 of the given suite. The extension therefore follows 420 HTTP requests.
**Warm** takes each query's median of passes 1, 2 and 3, then weights each name once.
The sums exclude startup, gaps and validation. The mean, geometric mean, median and nearest-rank
tails are across query names. For 18 names, p95 and p99 both select the maximum.
These tails do not estimate a single query's latency distribution.

| Suite | Run | Phase | Sum (s) | Mean (ms) | Geom. mean (ms) | Median (ms) | p95 (ms) | p99 (ms) | Max (ms) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 105 | 524 | first | 49.474 | 471.180 | 37.461 | 39.959 | 463.310 | 11402.435 | 22300.705 |
| 105 | 524 | warm | 13.528 | 128.838 | 14.246 | 7.648 | 205.494 | 3661.852 | 4481.185 |
| 105 | 598 | first | 60.975 | 580.710 | 48.191 | 48.350 | 650.639 | 13612.848 | 26944.369 |
| 105 | 598 | warm | 14.995 | 142.814 | 17.335 | 6.952 | 241.311 | 3910.228 | 4934.269 |
| 105 | 600 | first | 48.549 | 462.368 | 38.904 | 41.496 | 478.301 | 12454.453 | 19818.601 |
| 105 | 600 | warm | 13.896 | 132.343 | 14.435 | 5.919 | 197.794 | 3889.615 | 4599.641 |
| 105 | Fluree | median | 444.024 | 4228.800 | 148.128 | 373.857 | 23975.667 | 29833.510 | 32101.167 |
| 18 | 524 | first | 21.848 | 1213.784 | 123.797 | 138.468 | 8049.397 | 8049.397 | 8049.397 |
| 18 | 524 | warm | 1.547 | 85.967 | 35.102 | 89.838 | 273.772 | 273.772 | 273.772 |
| 18 | 598 | first | 22.610 | 1256.086 | 125.404 | 138.991 | 8290.396 | 8290.396 | 8290.396 |
| 18 | 598 | warm | 1.624 | 90.239 | 37.636 | 92.953 | 284.808 | 284.808 | 284.808 |
| 18 | 600 | first | 20.269 | 1126.037 | 121.187 | 139.525 | 8018.401 | 8018.401 | 8018.401 |
| 18 | 600 | warm | 1.537 | 85.368 | 34.610 | 89.343 | 271.463 | 271.463 | 271.463 |

The three actual 105-query repeat passes in run 600 summed to 16.313, 13.786 and 13.857 s.
The warm sum above combines medians across those passes. Each [per-query table](upstream105.tsv)
records pass 0 time to first byte (`ttfb`), full times for passes 0–3 and the warm median.

### What changed in run 600

Deltas are 600 minus the reference. The geometric ratio is the geometric mean of the
individual 600/reference time ratios. A value below 1 means shorter times for 600 by
that measure. The [comparison table](comparisons.tsv) also reports ratios of sums.
Each category is a subset of the suite's `All` row.

| Suite | Phase | Reference | Sum change (ms) | Geometric ratio | Faster | Tied | Slower |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 105 | first | 524 | -925.356 | 1.038535 | 37 | 0 | 68 |
| 105 | first | 598 | -12425.942 | 0.807305 | 90 | 0 | 15 |
| 105 | first | Fluree | -395475.371 | 0.262641 | 64 | 0 | 41 |
| 105 | warm | 524 | 368.013 | 1.013228 | 48 | 0 | 57 |
| 105 | warm | 598 | -1099.459 | 0.832689 | 97 | 0 | 8 |
| 105 | warm | Fluree | -430127.955 | 0.097447 | 74 | 0 | 31 |
| 18 | first | 524 | -1579.442 | 0.978909 | 11 | 0 | 7 |
| 18 | first | 598 | -2340.883 | 0.966366 | 11 | 0 | 7 |
| 18 | warm | 524 | -10.771 | 0.985976 | 11 | 0 | 7 |
| 18 | warm | 598 | -87.674 | 0.919596 | 18 | 0 | 0 |

The two largest exports consumed 32.273 s of the first 48.549 s in run 600, down from
33.703 s in 524. Excluding them leaves **16.276 s** in 600 versus **15.771 s** in 524.
The first byte of the 10M-row response arrived after 3.167 ms in 600, yet receiving the
full body took 19.819 s. In the extension, the first company-label `com` count alone fell
by 1.582 s compared with 524, close to the whole suite's first-pass difference.

| Query | Result | 524 first / warm (ms) | 598 first / warm (ms) | 600 first / warm (ms) |
| --- | ---: | ---: | ---: | ---: |
| `result-size-large` | 1M rows | 11402.435 / 478.915 | 13612.848 / 554.527 | 12454.453 / 516.819 |
| `result-size-xlarge` | 10M rows | 22300.705 / 4481.185 | 26944.369 / 4934.269 | 19818.601 / 4599.641 |
| `multicolumn-join-large` | 1 row | 4309.048 / 3661.852 | 5533.389 / 3910.228 | 4437.885 / 3889.615 |
| 01 folded `helmet` SELECT | 8,740 rows | 3146.048 / 130.208 | 3346.348 / 131.985 | 3226.179 / 127.960 |
| 08 folded `helmet` COUNT | 8,740 | 112.007 / 110.060 | 108.465 / 112.405 | 110.089 / 108.390 |
| 11 `com` in company labels | 6,119 | 7934.304 / 184.132 | 8276.828 / 216.205 | 6352.618 / 179.624 |
| 12 folded `university of` | 115,817 | 8049.397 / 273.772 | 8290.396 / 284.808 | 8018.401 / 271.463 |
| 14 `東京` | 11,804 | 546.019 / 73.463 | 548.020 / 75.337 | 547.697 / 75.034 |

The [Fluree 5.0.1 medians](../../comparison.tsv) cover only the 105 original names.
The [published setup](../../README.md) used a May 2026 snapshot of 8,180,602,084 triples
on an AWS r7a.16xlarge with 64 AMD EPYC cores, 512 GB RAM and Ubuntu 24.04.
Both the first and warm comparisons use those same Fluree medians. Data, selectivity,
hardware and request schedules differ. These are historical times with no cross-engine
answer check or controlled estimate of relative performance.

## Startup, memory and other activity

Each run opened the same format-10 native files and the same [five-file checkpoint](../checkpoint-c20f11a1/checkpoint.tsv).
The readers required the existing posting companion. All three restored the projection and lexical state,
reported 6,937,941 of 6,937,941 pages, zero replay bytes and zero third-pass source visits.
None extended the postings or saved a replacement checkpoint. Clean-close checks preserved the identities
and digests of all five files, including the 48-byte redo file, and verified the updated native seal.

| Run | Launch to ready (s) | Stop to JVM exit (s) | Startup reads (GiB) | Startup page-ins | Other Java samples during startup |
| --- | ---: | ---: | ---: | ---: | ---: |
| 598 | 107.110 | 1.535 | 92.445 | 5,622,080 | 11/11 |
| 600 | 99.952 | 1.662 | 92.445 | 5,622,080 | 0/10 |
| 601 | 124.354 | 4.833 | 92.446 | 5,622,087 | 11/13 |

Readiness included a size check and publication. These are fresh JVM starts without a verified
cold-cache condition. Run 524 had verified eviction of the five checkpoint files and reached
readiness in 99.863 s. Native dictionary and statement file cache state was uncontrolled.

All three readers charged **33,734,224,672 bytes** at publication against a 90 GiB shared allowance.
The reported peak at publication was 33,741,224,448 bytes. Primary storage accounted for
16,523,524,840 bytes and native projection for 4,271,730,688. Reported lexical data was
12,696,626,312 bytes. Both the lexical and total charges were 128 bytes higher than 524.
These categories overlap. The unchanged checkpoint digests rule out growth of the five files.
The 25% charge for eligible mapped pages is an accounting policy. Actual resident memory can exceed it.

The [process samples](activity.tsv) record server counters roughly once per second and competing
processes roughly every ten seconds. Other Java work used at least 10% of one core in 11/11
upstream and 3/3 extension samples in 598, versus 0/10 and 0/3 in 600. These observations
make 598 useful for seeing variability on the same executable. They do not isolate the effect
of contention. Read and page-in deltas cover samples inside each interval. Blanks mean unavailable.

## Ordered searches

The [original diagnostic records](diagnostics.tsv) follow the timed suites. Run 598's client
exited with an error while parsing the third body, a 45-byte invalid response. The last two
requests never ran. The recorded duration of the third request is unavailable. The owner and
JVM both exited cleanly. Run 600 preserved individual failures, finished the other requests,
then repeated `Ж` with a 120 s deadline. Both `Ж` attempts and the quoted-title attempt
returned HTTP 200 with invalid bodies. They provide no answer or successful query latency.

Run 601 started a separate JVM on a newer reader. It ran only the seven checks below,
beginning with two identical ordered `Ж` requests, then four controls and a separate COUNT.
No result from this run contributes to the timed suites.

| Run 601 request in order | Deadline (s) | Full HTTP time (ms) | Rows or count | 1% / 10% projected rows |
| --- | ---: | ---: | ---: | ---: |
| P1476 `Ж` first | 180 | 160431.220 | 6,400 | 64 / 676 |
| P1476 `Ж` repeat | 180 | 428.905 | 6,400 | 64 / 676 |
| P2093 `Tromsø` | 45 | 169.953 | 58 | 5 / 5 |
| P1476 `Tromsø` | 45 | 639.283 | 633 | 10 / 68 |
| P1476 `"The` | 45 | 35171.642 | 13,257 | 126 / 1,335 |
| Folded `helmet` | 45 | 9648.339 | 8,740 | Full archived bag |
| P1476 `Ж` COUNT | 180 | 212.039 | 6,400 | Both ordered answers |

The two `Ж` results had 5,852 distinct object terms and identical JSON documents.
The first had 159 extra leading spaces. Its first byte arrived after 1.046 s,
well before a result row could be inferred. The two `Tromsø` bodies matched 598 and 600
byte for byte, and the ordered `helmet` body matched 600. There was no earlier valid full
answer for `Ж` or the quoted title in these runs. The [attempts](diagnostic-attempts.tsv)
keep the original positions, deadlines, failed bodies' digests and skipped requests.
The [pairwise checks](diagnostic-comparisons.tsv) match exact SPARQL bytes, including
the first-versus-repeat pair. All six pairs with two verified answers agreed on the bag.

The operator took two `jcmd Thread.print` samples during the first `Ж` request after 45 s.
[Competing Java activity](diagnostic-activity.tsv) appeared in 14/15 samples during that request
and 19/20 across the panel. The server process recorded 84,826,120,192 bytes read and
4,550,049 page-ins between the samples inside the first request. No process sample fell
inside the repeat. Its read volume is unknown. The observations cannot identify the cause of
the long first response, prove a particular query plan or predict how performance scales.
The [smaller sample trials](../lexical-options/sample-cache/mixed-checkpoint-d72192ce.md)
used different queries without the computed ordering or limit.

## Reproduction

### Store and executable identities

Use the [format-10 bulk import](../../format-10-load.md#reproduction) with the matching
66,239,062,587-byte Truthy gzip, SHA-256
`84e9880cb2a50e43a6f5f59015d6e261601cab478303940a40f788ba712667d7`.
The import stored 7,919,157,949 statements in SPOC and POSC. Use full native adjacency in
PREFER mode, build on start, no value overlay, and the shared limit of 96,636,764,160 bytes.
Prepare a [base checkpoint](../checkpoint-f66eceaf/README.md#reproduction) at
`f66eceaff4e257a9bb00bdce3c31bf592ffe3d21` and perform the
[posting repair](../checkpoint-c20f11a1/README.md#reproduction) at
`c20f11a1edc26f75de1e5071d9db1a44e9797320`. Let each save and close finish.
These preparation costs are separate. Keep the native pair in place for the entire series.
Cloning changes file identities. Require the completed repair only on the measured restores.

The host was an Apple M3 Max with 16 available cores, 128 GiB unified memory,
internal SSD, APFS and macOS 26.7.2. The readers used Zulu 27.0.1.1.1+1,
G1 and Java 25 bytecode. Both are RDF4J 6.2.0-SNAPSHOT builds assembled from the
same Spring Boot server at `4e7b24ceaad211aec6c2bd0b3ccd56ace4c28d6f`,
base JAR SHA-256 `854de7d4eba40961be453023e69a2cc859fe7eff676ea8f4a43354aa82bccebb`.
Substitute only `BOOT-INF/lib/rdf4j-sail-lmdb-6.2.0-SNAPSHOT.jar`, keeping the original
classpath order. All 217 other nested JAR digests agreed. Each LMDB module had 3,711 classes.

| Identity | Runs 598 and 600 | Run 601 |
| --- | --- | --- |
| LMDB revision | `d72192ce8416010827531a0e5c1d0c5f2263b5d3` | `d8bd8abfbf02f030e8e4798b86a57fcc91156d28` |
| Server JAR SHA-256 | `9715f5ea5a342f9fce667240425a148a5f30300c6c7b863a5f5b31ec1b11f050` | `7537b29813dba8ea58f76a721f639b0dba287b52fa99157d8b9f769a1640984a` |
| LMDB JAR SHA-256 | `4acbacc2db884399988f4d1283e510aafae48d68d11c2d6bfe5378b6f2e48fd0` | `6014ddc98689bc5d3adc66882ae504124931bb81e7ba63d2d1f5381f3fa72f9c` |
| Class digest list SHA-256 | `9152694c368ea099a6ba6568e2043393da84008424e8fe8855adc16671e2d41c` | `097ef32ad11742d155a5fa9e916b68b29448c3baaf39ee30058f3c778e611c17` |

Archive digests identify the measured binaries. Packaging timestamps can change a rebuild.
To compare compiled code independently of ZIP metadata, sort the module's class entries by
path. For each class write its lowercase SHA-256 in hex, two spaces, its JAR entry path and LF.
Hash the concatenated lines to obtain the class digest list SHA-256.

### Reader launch

For each measured start use a fresh JVM, the same repository named `truthy`, a private empty
temporary directory and a fresh log directory. The variables below are placeholders for those
locations and the matching server JAR. Keep at least 256 GiB free at launch and 250 GiB during
the run. Bind only to loopback. Use the default snapshot enablement.

```sh
"$JAVA_HOME/bin/java" \
  -Drdf4j.lmdb.directAdjacency.mappedPageChargePercent=25 \
  -Drdf4j.lmdb.directAdjacency.snapshot.minFreeBytes=274877906944 \
  -Drdf4j.lmdb.adjacency.lexicalWorkers=12 \
  -Drdf4j.lmdb.directAdjacency.snapshot.requireRestore=true \
  -Drdf4j.lmdb.directAdjacency.snapshot.requireExistingPostings=true \
  --add-modules=jdk.incubator.vector \
  "-Xlog:gc:file=$LOG_DIR/gc.log:uptime,level,tags:filecount=1,filesize=16M" \
  -Drdf4j.lmdb.adjacency.featureFirstPostings=false \
  -Drdf4j.lmdb.adjacency.unicodePostings=true \
  -Drdf4j.lmdb.adjacency.digitPostings=false \
  -Drdf4j.lmdb.adjacency.nativeLexicalPostings=true \
  "-Duser.home=$REPOSITORY_HOME" \
  -Xmx16g -XX:MaxDirectMemorySize=94g \
  -Xlog:gc+init=info:stdout:uptime,level,tags,pid \
  --enable-native-access=ALL-UNNAMED \
  -Drdf4j.lmdb.janinoCodegen.enabled=true \
  -Drdf4j.lmdb.kernelInterpreter.enabled=false \
  "-Dorg.eclipse.rdf4j.appdata.basedir=$REPOSITORY_HOME/appdata" \
  "-Djava.io.tmpdir=$EMPTY_TEMP" -jar "$SERVER_JAR" \
  --server.address=127.0.0.1 --server.port=8080
```

Issue one GET of `/rdf4j-server/repositories/truthy/size`. Require the full statement count,
the restored posting repair, verification without extension, zero-byte replay, restored projection
and lexical state, and publication before sending queries. A running HTTP endpoint alone is
insufficient. Stop gracefully after the diagnostics. Verify the native clean seal and unchanged
checkpoint identities and digests before the next start.

### HTTP order and validation

Use a fresh curl process per request. Send serial HTTP/1.1 POST requests to
`http://127.0.0.1:8080/rdf4j-server/repositories/truthy?timeout=300` with
`Content-Type: application/sparql-query`, no proxy and a 300 s client deadline.
Request `text/tab-separated-values`, except for the extension ASK which uses
`application/sparql-results+json`. Use `time_total` through full body consumption and
`time_starttransfer` for the first byte. Count and hash after timing.

1. Take the [pinned 105 query files](https://github.com/fluree/benchmark-db/tree/19fba6b57086ff7d1e33a320b0b29cd5eae78605/benchmarks/sparqloscope/datasets/wikidata-truthy/queries)
   in [manifest order](../../inputs.sha256). Decode UTF-8, discard lines that start with `#`,
   join the remaining lines with a single space and append one space. Send those exact bytes.
2. After four complete passes, run four passes of the [18 extension queries](../inputs.sha256)
   in manifest order as stored. Limit each extension response to 2 MiB. Use no preliminary
   SPARQL requests. The full response digests, sizes and row counts matched the archived
   references in every pass. The extension also checked duplicate-preserving bags, the ASK
   boolean, ordering for language groups and the 25-row slice. Matching prior runs establishes
   repeatability. An independent SPARQL oracle for every query was unavailable.
3. For the separate ordered probes use the [attempt order and timeouts](diagnostic-attempts.tsv)
   for the run in question. On 601 skip steps 1 and 2. Use the same endpoint with each probe's
   timeout in seconds, curl allowance five seconds longer and a 16 MiB response limit.
   Use SPARQL JSON for title and author SELECTs and TSV for the helmet SELECT and COUNT.

The following Python constructs the exact UTF-8 diagnostic bodies. Pass the predicate and
needle shown in the attempt table. Supply the unmodified [helmet query](../queries/01-helmet-select.rq)
as `helmet` bytes. The quoted-title needle begins with a literal double quote.

```python
import json

def ordered(predicate, needle, helmet, count=False):
    if predicate == "label":
        return helmet + b" ORDER BY STR(?item) LIMIT 65536"
    term = json.dumps(needle, ensure_ascii=False)
    select = "SELECT (COUNT(*) AS ?count)" if count else "SELECT ?s ?o"
    suffix = "" if count else " ORDER BY STR(?s) LIMIT 65536"
    return (select + " WHERE { ?s <http://www.wikidata.org/prop/direct/" + predicate
            + "> ?o FILTER(CONTAINS(STR(?o), " + term + ")) }" + suffix).encode("utf-8")
```

### Reading and checking the digests

All digest fields use SHA-256. The request and body fields cover transmitted bytes, including
whitespace. For extension SELECT bags, omit the TSV header, sort data rows bytewise with
duplicates, and join with LF without a final LF. Hash the lowercase boolean for ASK.
For the ordered helmet check use the same SELECT bag rule and verify subject order separately.

For JSON bindings require ascending subject IRI order and verify the original case-sensitive
substring for each object. Encode each field separately as standard Base64 of its UTF-8 bytes.
Join five encoded fields with `|` and append LF. The fields are the subject IRI, object kind
(`I` or `L`), lexical value, lowercased language tag and datatype IRI. For IRI objects both
suffix fields are empty. For literals use the explicit datatype or default to `rdf:langString`
for language-tagged terms and `xsd:string` otherwise. Sort these encoded records, preserving
duplicates, concatenate and hash. Distinct term counts exclude the subject. Also project
by the [whole-subject hash](../lexical-options/sample-cache/sample.c) into the 1% and 10%
samples and check rows, distinct terms and digests against the [sample oracle](../lexical-options/sample-cache/mixed-panel.tsv).
These subset checks cannot prove completeness outside the sampled subjects.

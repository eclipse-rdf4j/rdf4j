# Full Truthy HTTP results after restoring the format-7 checkpoint

Run 675 completed all **492 timed requests** on 27 December 2026. Its first SPARQLoscope
pass took **68.570 s**. The sum of the warm medians was **17.014 s**. The most expensive
regression was in the separate RDF4J extension. Searching for `electroencephalography`
returned 9,274 on every pass, but the median repeat took **91.620 s**, up from 96 ms
in [run 600](../checkpoint-d72192ce/README.md).

The two runs used different revisions, checkpoints and HTTP clients. Other Java jobs
were active throughout much of run 675. Filesystem cache state was uncontrolled.
Treat the changes as observations to investigate. This comparison cannot isolate
the effect of a new index layout or a planner decision.

[Upstream 105](upstream105.tsv) · [RDF4J 18](extension18.tsv) · [All passes and groups](totals.tsv) ·
[Paired differences](comparisons.tsv) · [Result checks](proofs.tsv) · [Process activity](activity.tsv)

## Response times

Each suite ran four times in manifest order. First means pass 0 of that suite.
The first extension pass followed 420 upstream requests. Warm gives each query
one observation, the median of its three subsequent full response times.
Means and nearest-rank percentiles are across query names. With 18 queries,
p95 and p99 both select the slowest query.

| Queries | Run | Phase | Sum (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 105 | 600 | first | 48.549 | 462.368 | 38.904 | 41.496 | 478.301 | 12454.453 |
| 105 | 600 | warm | 13.896 | 132.343 | 14.435 | 5.919 | 197.794 | 3889.615 |
| 105 | 675 | first | 68.570 | 653.045 | 46.794 | 48.616 | 561.067 | 14906.724 |
| 105 | 675 | warm | 17.014 | 162.034 | 16.538 | 7.370 | 340.056 | 4921.690 |
| 18 | 600 | first | 20.269 | 1126.037 | 121.187 | 139.525 | 8018.401 | 8018.401 |
| 18 | 600 | warm | 1.537 | 85.368 | 34.610 | 89.343 | 271.463 | 271.463 |
| 18 | 675 | first | 95.013 | 5278.495 | 224.839 | 164.207 | 69742.154 | 69742.154 |
| 18 | 675 | warm | 108.133 | 6007.411 | 118.912 | 119.978 | 91619.582 | 91619.582 |

Five export queries accounted for 17.873 s of the 20.021 s first-pass increase
on the upstream suite. Excluding them, the remaining 100 went from 16.202 to
18.350 s first and from 8.713 to 11.459 s warm. Run 675 was faster on 31 of the
105 first responses and 28 warm medians.

## Label searches

The [full label SELECT](../queries/01-helmet-select.rq) delivered the first
response byte in 126 ms and finished all 8,740 rows in 3.997 s. The three
repeats took 599, 199 and 206 ms. These are HTTP observations. The
[connection-level probe](README.md#startup-and-label-lookup) measures a different
operation and checks candidate work separately.

The [long search](../queries/13-rare-long.rq) took 69.742, 73.132, 91.620 and
99.746 s. All four dispatch records selected `irAggregateParallel`. The first
used the interpreted implementation while compilation was pending. Samples
inside those four requests covered 330.516 of 334.240 s and recorded
468,637,990,912 bytes read and 28,049,938 page-ins by the server process.
Those counters include other threads and cannot identify which dictionary
or adjacency pages the query accessed. The logs do not establish whether a
particular posting was absent or rejected by the cost model.

Even without that query, the other 17 warm medians rose from 1.441 to
16.514 s. The most expensive remaining repeats were the common long search
(6.181 s), the company join with `com` (5.077 s) and grouping `helmet` by
language (2.576 s). Another Java or Maven job used at least 10% of one core
in 12 of 13 upstream and 39 of 40 extension samples in run 675. The corresponding
counts in run 600 were zero of ten and zero of three.

## Validation and reproduction

All 420 upstream responses matched the archived sizes and SHA-256 digests.
For the medium, large and extra-large exports the evidence consists of recorded
sizes, row counts and digests only. All 72 extension responses passed validation.
Of these, 44 matched byte for byte, 24 matched after accounting for row order
and four returned valid alternate unordered 25-row slices. Checks preserve
duplicates, the ordered language groups and the ASK boolean. Agreement with an
earlier run cannot establish independent SPARQL correctness.

A [subsequent diagnostic](timeout.tsv) for `title-quote` returned HTTP 200 with
invalid JSON after 45.021 s. It failed validation and is excluded from both
timed suites.

To reproduce run 675, use the [same import, machine settings and checkpoint
flags](README.md#reproduction) and the freshly sealed format-7 files on their
original format-10 repository. Build RDF4J Server Boot 6.2.0-SNAPSHOT from
`24dc978f77a6a36adcccc526421c37002ad4c355` with Java 27 targeting 25.
Match the JVM flags for the strict second open. Bind to loopback on port 8080.
The server JAR SHA-256 was `ce97eb04e6fcfce8b37eb3f866e81883f394dbea8451cf0699acb1b106459d6c`.
The embedded LMDB JAR containing 3,725 classes had SHA-256
`0a3cfc8ada0aa4b06f4a19f4b64d0d7dfc88e44cf89e620e7bd53e38f7ffdd7f`.

Issue a GET of `/rdf4j-server/repositories/truthy/size`. Verify the statement
count and the restored projection, lexical data and postings. Run 675 recorded
zero source visits and zero replay bytes. Launch to verified readiness took
178.741 s. Timing for the first request began 1.336 s later.

Use the [same query bytes, order and response types as run 600](../checkpoint-d72192ce/README.md#http-order-and-validation).
For run 675, use Python `http.client` with a reusable HTTP/1.1 connection to
`http://127.0.0.1:8080/rdf4j-server/repositories/truthy?timeout=300`. Send
serial POSTs with `Content-Type: application/sparql-query` and identity encoding.
Allow five seconds beyond the server deadline. Start timing after establishing
and checking the local connection, immediately before sending each request.
Record the first readable response and the time through the last body read.
Check status, contents and result digests before continuing. Run 600 timed
a new curl process's HTTP transfer for each request. Keep those timing boundaries
in mind when comparing short queries.

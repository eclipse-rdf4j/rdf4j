# Truthy rerun with held-out filters, 21 December 2026

RDF4J completed **105 of 105** SPARQLoscope queries. The sum of per-query
warm medians fell from **379.123 s to 18.446 s**. The largest change was
in three full-label searches. A long substring outside the benchmark
still took about 100 seconds on every attempt.

| Across 105 queries | [Previous RDF4J](semantic-results.md) | RDF4J rerun | [Fluree 5.0.1](https://github.com/fluree/benchmark-db/blob/19fba6b57086ff7d1e33a320b0b29cd5eae78605/benchmarks/sparqloscope/reports/wikidata-truthy/REPORT.md) |
| --- | ---: | ---: | ---: |
| Total (s) | 379.123 | 18.446 | 444.024 |
| Arithmetic mean (ms) | 3,610.698 | 175.676 | 4,228.800 |
| Geometric mean (ms) | 43.961 | 17.162 | 148.128 |
| Median (ms) | 35.332 | 7.338 | 373.857 |
| P90 (ms) | 1,180.108 | 282.182 | 18,084.830 |
| P95 (ms) | 6,717.273 | 310.342 | 23,975.667 |
| P99 (ms) | 106,792.587 | 4,492.391 | 29,833.510 |
| Maximum (ms) | 112,386.520 | 6,284.743 | 32,101.167 |

RDF4J improved on 90 queries versus the previous deployment and had
lower observed times on 75 than Fluree. The ratios of summed times
are 20.55 and 24.07 respectively. Fluree used 64 AMD cores, 512 GB RAM
and 8,180,602,084 triples. RDF4J used eight active processors on an
M3 Max with 128 GiB unified memory and 7,919,157,949 explicit statements.
Hardware, dataset versions, cache histories and protocols differ. These
are descriptive comparisons. Answer checks below compare RDF4J deployments
only. Each ran once and the revisions differ by multiple optimizations.

## First requests and repeats

The first request for each query ran in a fresh server process shared
across the suite, after index construction and readiness probes. Prior
requests can warm caches and teach the engine facts about later queries.
For example, CONTAINS precedes the fixed regex with the same needle.
No OS cache flush occurred. This measures first use after startup,
with no independently cold disk measurement.

| First requests | Total (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | P95 (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Previous | 389.267 | 3,707.305 | 92.874 | 85.096 | 10,729.283 |
| Rerun | 37.216 | 354.436 | 37.157 | 49.471 | 872.689 |

* The six queries named strbefore, strafter, strends, regex-3,
  regex-3-fixed and regex-3-contains fell from 294.620 s to **30.671 ms**
  on first requests and from 310.182 s to **9.653 ms** for summed warm
  medians. The 24 requests incurred four process page-ins and 400 KiB
  of process disk reads. All 420 requests together incurred 102,114
  page-ins and 2.48 GiB of reads. These deltas cover request windows,
  excluding construction and the extra probes below.
* Numeric ABS fell from 27.046 s to 2.898 ms and numeric greater-than
  from 12.800 s to 1.846 ms. The two largest remaining times,
  multicolumn-join-large (6.285 s) and result-size-xlarge (4.492 s),
  account for 58.4% of the total.
* The largest observed deficit against Fluree was regex-prefix-3
  at about 349 ms. See the [comparison by query](rerun-comparison.tsv)
  for both gains and regressions. Old and new refer to f3d3797f93
  and 622553e927. Speedup divides old by new. The final three columns
  use medians over timed requests.

## Construction and resource cost

| Since the first adjacency creation log | Previous | Rerun |
| --- | ---: | ---: |
| Structural publication | 710.491 s | 737.102 s |
| Lexical completion | 1,479.787 s | 1,586.689 s |
| Publication to lexical completion | 769.296 s | 849.587 s |

Structural publication took 26.611 s longer. The ten-row probe used
adjacency at publication. The account then held 82,070,189,536 bytes
with a high water mark of 82,187,420,000 bytes and an 80 GiB cap.
Two lexical workers processed 6,929,316 pages, installed all 6,706,960
eligible pages and reported zero refusals, 5,211,769,498 keys,
5,171,600,343 dictionary reads and 1,295,062,240 retained bytes.
The extra 106.902 s to lexical completion is excluded from query totals.
See also [write, fold and pinned-reader measurements](semantic-results.md)
for higher commit tails and the cost of multiple live revisions.

## Reproducing the run

Use the [dataset, loader, host details and query sources](README.md)
and [server build procedure](range-results.md) with RDF4J 6.2.0-SNAPSHOT
revision `622553e9271b1dfe7873b9d2b032310626f50d8d`. The measured Boot
archive had SHA-256
`3bc36838f60eef23dc4a2e62e5f3c889e82afb0d75f3f6e0f70f043b871f88e0`.
All 3,476 embedded LMDB classes matched the verified build.

Use a fresh APFS clone of the closed SPOC/POSC store, FULL coverage,
PREFER mode and the existing 80 GiB adjacency allowance. Run Temurin
25.0.1+8 on macOS 26.7.2 with `-Xmx16g -XX:MaxDirectMemorySize=84g
-XX:ActiveProcessorCount=8 --enable-native-access=ALL-UNNAMED
-Drdf4j.lmdb.janinoCodegen.enabled=true -Drdf4j.lmdb.kernelInterpreter.enabled=false`.
Use private appdata and temporary directories and a free loopback port
(54762 here). Follow the [previous readiness checks](semantic-results.md)
and wait for lexical completion before replay.

Run the [105 pinned inputs](inputs.sha256) in filename order using the
[HTTP replay procedure](measure.py). POST each query over HTTP/1.1,
request TSV and consume the complete body. Run zero is the first use.
Use the median of three immediate repeats and nearest-rank percentiles
across queries, weighting each query once. The previous deployment used
the upper middle of two repeats for two slow queries under the same
300 s budget. The new run took 100 seconds of wall time including all
repeats and client work, from 18:20:34 to 18:22:14 CET.

* [Requests and process counters](rerun-runs.tsv)
* [Dispatch decisions in request order](rerun-dispatch.tsv)
* [Additional probes and process counters](rerun-unseen.tsv)

## Previously unseen filters

After all 105 queries, run each filter below once followed immediately
by three repeats, in table order. Use the same HTTP settings and this
pattern, replacing the FILTER expression. The extra requests are
excluded from both suite totals.

```sparql
SELECT (COUNT(*) AS ?count) WHERE {
  ?s <http://www.w3.org/2000/01/rdf-schema#label> ?o
  FILTER CONTAINS(?o, "abc")
}
```

| Filter | Count | First (ms) | Median repeat (ms) | First process reads (GiB) |
| --- | ---: | ---: | ---: | ---: |
| CONTAINS abc | 21,131 | 2.868 | 1.887 | 0 |
| CONTAINS zxy | 3 | 2.230 | 1.879 | 0 |
| REGEX t.e | 62,052,913 | 1.833 | 1.871 | 0 |
| CONTAINS Com | 3,997,604 | 97,382.404 | 2.047 | 108.37 |
| CONTAINS zxyzzq | 0 | 98,297.568 | 100,504.376 | 111.80 |

For each expression, after all repeats, use a separate REGEX request
replacing each letter with its singleton class and preserving the dot.
For example, use `[a][b][c]` and `[t].[e]`. All five reference responses
matched the corresponding four counts and body hashes. These are
different expressions on the same engine. They provide a consistency
check with a slower evaluation path.

The first three selected serial structural counting from first use.
The mixed-case search first used parallel aggregation, then benefited
from learning. Separate telemetry explanations after the references
reported `predicateTrigramCountsActual=1` on those four expressions.
The longer substring still used interpreted parallel aggregation,
reading about 112 GiB on every attempt. The counts of individual
trigrams cannot establish that they appear together in order.

All 420 suite responses matched the prior RDF4J row counts and complete
TSV hashes. Each request matched a logged POST, query hash, strategy
selection and completion. A dash in the dispatch file denotes missing
explicit adjacency usage logging for the four indexed counts of all
triples. In the probe file, RSS and footprint are process samples in
bytes. Page-ins, read bytes and written bytes are per-request deltas.
The server exited cleanly and the disposable store was removed.

# Truthy deployment and numeric range planning

On 20 December 2026 the server running commit `3a1e34f7d5943694884954ad7d69446ea052febc`
completed all 105 queries against the same 7,919,157,949 explicit statements.
This run preceded the change to reuse the integer domain proof during planning.

| Per-query statistic | [Original server](README.md) | Deployed server | Fluree 5.0.1 |
|---|---:|---:|---:|
| Sum of representative times | 828.596 s | 709.009 s | 444.024 s |
| Arithmetic mean | 7,891.390 ms | 6,752.469 ms | 4,228.800 ms |
| Geometric mean, P2 and P10 | 133.225 ms | 121.434 ms | 148.128 ms |
| Median | 128.777 ms | 105.171 ms | 373.857 ms |
| 95th percentile, nearest rank | 84,763.988 ms | 93,806.821 ms | 23,975.667 ms |

The deployment was faster on 34 queries than the original server and on 56 than
[Fluree](https://github.com/fluree/benchmark-db/blob/19fba6b57086ff7d1e33a320b0b29cd5eae78605/benchmarks/sparqloscope/reports/wikidata-truthy/REPORT.md).
The two RDF4J runs span multiple changes. Fluree used a different snapshot and host.
The six full scans for REGEX, STRBEFORE, STRAFTER and STRENDS still took 627.424 s
combined. Their median process disk reads were roughly 106–112 GiB per request.

## Replay and interpretation

Use the [original instructions](README.md) for the loader, machine, dataset, server
options and pinned queries. Replace only the server build invocation with the following
commands in the same shell. The original source delta applies only to the loader here.

```bash
mkdir "$R/server"
git archive 3a1e34f7d5943694884954ad7d69446ea052febc | tar -x -C "$R/server"
(cd "$R/server" && mvn -B -ntp -T 5 -Dmaven.repo.local=.m2_repo -Pquick clean install)
```

The deployed server archive had SHA-256
`9007f902ea6342c6af61844b16e8524f637c32fb4c3a6c87403ad066ecf7f5bb`.
All 3,410 LMDB classes matched the tested build. Starting from the creation log,
structural publication took 14m39s. Wait for the lexical completion line too
(28m20s here, 6,706,960 eligible pages installed, zero refusals).
A ten-row type query and telemetry check ran at startup, after publication and
after lexical completion. Use a fresh output directory for the measurement.

* [Request data](range-runs.tsv) includes all 419 requests from 21:59:12 to
  22:45:01 CET. The macOS process counters are additional observations outside
  curl timing. Sample proc_pid_rusage version 2 around curl. Record page-ins and
  disk bytes read and written as deltas, resident size and physical footprint as
  end values in bytes. These counters include concurrent server work.
* [Comparison](range-comparison.tsv) uses one warmup and the upper middle timed
  duration per query. STRBEFORE had two measured requests under the time budget,
  all others had three. Ratios above one favor the deployed server. I/O columns
  use medians across measured requests.
* 104 query names matched the original response hashes. The unordered million-row
  export differed. A separate ten-million-row response matched the original full
  digest and its first million rows matched the deployed million-row digest.

## Profiling the range filters

After the run, two additional rounds of the three numeric FILTER queries produced
49,163,045, zero and 20,981,660 rows counted for the 50/50, 95/5 and 70/30
thresholds. Each request took 2.55–2.59 s with zero process page-ins and zero
disk bytes read. With async-profiler 4.4 CPU sampling at 2 ms, 7,665 of 7,697
samples included LmdbDirectNativeAdjacency.orderedIntegerDomain. The planner
declined the incoming page walk above 4,096 pages and scanned the outgoing
rows to prove ordering before executing the count. The query log showed
adjacencyIntegerSummary in every case. This explains why even an empty range
cost about as much as a range matching millions of statements.

## Isolated planner check after the profile

The planner can take the first and last incoming keys when the whole-view
integer sum certifies the ordered encoding. Without that proof, the same
endpoints could conceal other types in the interior.

A separate disposable store crossed the 4,096-page limit. For each integer
`i` from zero through 4,195,327, load one triple with subject `urn:i:{i}`,
predicate `http://schema.org/version` and object `2042999475 + 50 * i` as an
xsd:integer. Use the original trusted loader with SPOC and POSC, four workers,
1 GiB working memory, 32 partitions and fastest compression.

Open the store in four fresh Temurin 25.0.1 JVMs in the order below, using the
deployment dependencies and changing only the LMDB JAR. Use eight active
processors, 3 GiB heap, full adjacency with a 1 GiB allowance, seven query
workers, two lexical workers, synchronous Janino and no kernel interpreter.
After readiness, prepare each original numeric filter in the order shown,
request telemetry, warm three times, then time seven calls from evaluate
through draining and closing the result. Each cell is a process median in ms.

| Numeric filter | Expected count | Deployed | Fixed | Fixed | Deployed |
|---|---:|---:|---:|---:|---:|
| 50/50 | 2,097,664 | 71.373 | 1.664 | 1.646 | 71.478 |
| 95/5 | 0 | 71.175 | 1.376 | 1.318 | 71.379 |
| 70/30 | 225,310 | 71.470 | 1.225 | 1.193 | 71.471 |

All 120 results, including warmups, matched the integer oracle. All 12 plans
reported one object range count. The percentages are benchmark query names.
The synthetic selectivities differ from Truthy. These in-process observations
do not measure HTTP latency or establish the fixed server's full-dataset times.

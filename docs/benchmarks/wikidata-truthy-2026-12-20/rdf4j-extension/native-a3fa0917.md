# Truthy lexical search and reader reuse, 24 December 2026

The 105 upstream queries completed with a **19.240 s sum of repeat medians**.
The [previous run](native-df269441.md) took 26.262 s. Of the 105 queries, 79 had
a lower repeat median. Three exports account for 5.981 s of the 7.022 s difference.
On first use the ten-million-row export alone fell from 61.582 s to 9.943 s.
These sequential runs had different cache and paging conditions. They cannot
isolate an engine speedup.

The full case-insensitive `helmet` search returned 8,740 rows in 3.340 s on first use
and 142.401 ms on repeat. The company join returned 20 rows in 115.190 ms and
89.252 ms respectively. Subsequent telemetry showed about 28,200 candidate IDs
for both queries.

## HTTP results

The first request follows index publication in workload order with uncontrolled
filesystem cache state. Repeat means the median of the following three requests
for each query. Columns summarize those per-query times, with nearest-rank p95.
The tables link to all four individual timings. All 564 responses matched
`df269441d2` in SHA-256, byte length and answer or row count.

| Workload | Pass | Total (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Upstream 1–105](upstream-a3fa0917.tsv) | First | 40.199 | 382.851 | 39.625 | 57.929 | 1,134.531 |
| Upstream 1–105 | Repeat | 19.240 | 183.241 | 18.400 | 9.164 | 327.675 |
| [Extension 1–18](extension-a3fa0917.tsv) | First | 25.467 | 1,414.821 | 131.748 | 142.833 | 11,789.245 |
| Extension 1–18 | Repeat | 1.816 | 100.913 | 39.413 | 102.721 | 412.529 |
| [Identifiers 19–24](supplement-a3fa0917.tsv) | First | 45.220 | 7,536.742 | 1,662.527 | 3,878.528 | 21,885.613 |
| Identifiers 19–24 | Repeat | 0.132 | 21.944 | 11.682 | 9.732 | 89.592 |
| [Misses 25–28](supplement-a3fa0917.tsv) | First | 1.424 | 356.009 | 138.897 | 259.783 | 893.457 |
| Misses 25–28 | Repeat | 0.920 | 229.993 | 105.683 | 143.916 | 620.583 |
| [Outside alphabet 29–36](supplement-a3fa0917.tsv) | First | 4.501 | 562.617 | 413.495 | 571.026 | 1,396.649 |
| Outside alphabet 29–36 | Repeat | 0.052 | 6.443 | 5.532 | 4.735 | 13.403 |

Only the upstream queries enter the [Fluree 5.0.1 comparison](../README.md).
RDF4J recorded a lower median for 74 of 105 queries. Fluree reported a 444.024 s
total and 148.128 ms geometric mean on a different machine and dataset snapshot.

## First-use costs

The inventory search for `gro0824` returned three bindings. Its repeat median
fell from 689.460 ms to 5.474 ms. First use still cost 15.218 s, compared with
15.488 s before. The catalogue digit search took 21.886 s on first use and
12.311 ms on repeat. Planning and coverage on the full dataset matter here.
An isolated reload of all inventory statements selected a nested loop with
lexical candidates, while the full dataset's subsequent inventory telemetry
reported `irKernelInterpreted`, 30 resident scan pages and about 1.4 million
individual evaluations. Telemetry was captured separately from timed requests.

## Build, memory and reproduction

Structural publication took 12 min 10.334 s from build start. A native ten-row
query succeeded while lexical indexing continued. Lexical publication finished
at 38 min 06.621 s with 6,706,960 eligible pages installed, 2,679,952,278
literal rows processed, nine trigram indexes, 156 incomplete buckets and no
reported heap or search budget refusals. Native posting payload occupied
3,993,040,896 bytes in 4,015,908,864 reserved bytes. The final adjacency memory
milestone was 86 GiB. Process footprint reached 98 GiB and host swap usage
exceeded 18 GiB. Shutdown took 8.333 s with exit status zero. The supervisor
removed its temporary clone and verified the source manifest.

Use the [machine and data description](../README.md) and [extension protocol](README.md)
with revision `a3fa0917397237e375c15beedb40f6aa11825ccd`, Temurin 25.0.1,
eight active processors, 16 GiB heap, a 94 GiB direct memory limit and the
shared 90 GiB adjacency allowance. Use the default trigram alphabet and set
`-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true`,
`-Drdf4j.lmdb.janinoCodegen.enabled=true` and
`-Drdf4j.lmdb.kernelInterpreter.enabled=false`. Run upstream first and then
the other four workloads separately in table order.

# Truthy search with native postings, 23 December 2026

The full case-insensitive `helmet` SELECT returned 8,740 rows in 2.869 seconds on
first use and 135 ms on repeat. The company join returned 20 rows in 106 ms and
90 ms. The hardest identifier search was catalogue code `08020` on P528.
Its repeat median was 5.407 seconds. A later plan inspection showed 28.7 million
native filter evaluations for 2,646 results.

## HTTP measurements

Each link gives all four timings and the response size, row count or answer, and
SHA-256. The size, answer and digest were identical across passes for each query.
First use measures the first request in workload order after index construction.
It does not imply a cold filesystem cache. Repeat uses each query's median of the
next three requests. Totals sum the per-query times. The last column uses
nearest rank across queries.

| Workload | Pass | Total (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Upstream 105](upstream-c786ac98.tsv) | First | 39.030 | 371.717 | 39.757 | 55.391 | 1,042.823 |
| Upstream | Repeat | 19.219 | 183.035 | 18.343 | 8.259 | 335.634 |
| [Extension 1–18](extension-c786ac98.tsv) | First | 26.892 | 1,493.991 | 130.182 | 131.118 | 12,963.726 |
| Extension | Repeat | 1.826 | 101.420 | 38.898 | 102.577 | 417.168 |
| [Identifiers 19–24](supplement-c786ac98.tsv) | First | 44.208 | 7,367.971 | 1,397.273 | 3,658.385 | 20,737.506 |
| Identifiers | Repeat | 6.187 | 1,031.206 | 67.124 | 47.900 | 5,406.957 |
| Misses 25–28 | First | 1.210 | 302.591 | 130.779 | 254.343 | 689.597 |
| Misses | Repeat | 0.936 | 233.933 | 105.265 | 141.269 | 641.740 |
| Outside alphabet 29–36 | First | 3.747 | 468.358 | 388.040 | 555.732 | 655.451 |
| Outside alphabet | Repeat | 0.599 | 74.909 | 9.641 | 5.082 | 554.095 |

Queries 35 and 36 found no matches. Both took over 540 ms initially and under
3.2 ms on repeat. The Cyrillic miss in query 31 still took 554 ms on repeat.
The upstream and extension responses matched the preceding native-postings
run for all 492 requests. The other 72 responses passed the [supplementary
checks](README.md). Only the upstream queries enter the comparison with
[Fluree 5.0.1](../README.md). RDF4J had lower repeat medians on 74 of 105.
Fluree's published total was 444.024 seconds and its geometric mean was
148.128 ms. Machines and dataset snapshots differ.

## Configuration and limitations

Use the [same machine and dataset description](../README.md) and [extension
protocol](README.md) with RDF4J revision `c786ac980cab536f303d4596e4721f9f6f4ad1c3`,
Temurin 25.0.1, eight active processors, 16 GiB heap, 94 GiB direct memory
limit and a shared 90 GiB adjacency budget. Set
`-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true`,
`-Drdf4j.lmdb.janinoCodegen.enabled=true` and
`-Drdf4j.lmdb.kernelInterpreter.enabled=false`. Run upstream first and then
each extension group separately in the order shown above.

Structural publication took 18 min 23 s from build start. Lexical publication
finished at 53 min 39 s. All 6,706,960 eligible pages received summaries.
Search reported 4,003,710,464 native payload bytes in 4,027,448,832 reserved
bytes, 158 incomplete buckets and zero heap or search budget refusals.
Complete summary installation does not imply complete posting coverage.

This is one run with other processes active and substantial host swap use.
It cannot isolate the effect of native placement. The last adjacency milestone
was 86 GiB and sampled process footprint peaked around 98 GiB. After all
requests, the macOS sampler lost access to the exiting process before the
supervisor recorded its exit status or checked the source manifest. The process
and temporary clone were gone on inspection. Shutdown qualification remains open.

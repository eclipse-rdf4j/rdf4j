# Truthy search and repeated catalogue filters, 23 December 2026

Searching P528 for `08020` returned 2,646 rows. The first request took 21.908 s,
up from 20.738 s in the [previous run](native-c786ac98.md). The median repeat
fell from 5.407 s to 11.077 ms. After the timed requests, the query plan showed
28.1 thousand pages using learned row membership and 121 native filter
evaluations, down from 28.7 million evaluations. A complete scan can now save
matching positions for reuse on eligible pages.

The case-insensitive `helmet` SELECT returned 8,740 rows in 3.058 s on first
use and 136.919 ms on repeat. Restricting it to companies returned 20 rows in
103.987 ms and 88.848 ms. Two inventory queries still evaluated the filter on
about 1.5 million values each. Query 19 found three matches in 674.634 ms on
repeat and the Cyrillic miss in query 31 took 561.180 ms.

## HTTP measurements

First use means the first request in workload order after indexing. Filesystem
cache state was uncontrolled. Repeat uses each query's median of the next
three requests. Totals sum the per-query times. The p95 uses nearest rank.
The linked tables give individual times, response sizes, checksums and answers.

| Workload | Pass | Total (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Upstream 1–105](upstream-326c890b.tsv) | First | 38.924 | 370.703 | 37.353 | 53.231 | 1,005.478 |
| Upstream | Repeat | 18.622 | 177.351 | 17.283 | 8.350 | 305.680 |
| [Extension 1–18](extension-326c890b.tsv) | First | 26.309 | 1,461.631 | 124.784 | 129.560 | 12,404.832 |
| Extension | Repeat | 1.785 | 99.151 | 37.066 | 101.317 | 395.851 |
| [Identifiers 19–24](supplement-326c890b.tsv) | First | 47.455 | 7,909.212 | 1,615.552 | 4,088.594 | 21,907.570 |
| Identifiers | Repeat | 0.792 | 131.954 | 23.372 | 11.364 | 674.634 |
| [Misses 25–28](supplement-326c890b.tsv) | First | 1.250 | 312.496 | 127.339 | 248.758 | 742.252 |
| Misses | Repeat | 0.922 | 230.618 | 100.174 | 135.120 | 642.080 |
| [Outside alphabet 29–36](supplement-326c890b.tsv) | First | 3.775 | 471.854 | 389.929 | 553.942 | 675.606 |
| Outside alphabet | Repeat | 0.605 | 75.630 | 9.394 | 4.473 | 561.180 |

All 564 responses matched the previous run in SHA-256, size and row count or
answer. Only the original 105 queries enter the comparison with
[Fluree 5.0.1](../README.md). RDF4J had lower repeat medians on 74 of 105.
Fluree's published total was 444.024 s and its geometric mean was 148.128 ms.
The machines and dataset snapshots differ. The previous RDF4J repeat total
was 19.219 s. These single runs cannot isolate the cause of timing differences.

## Reproduction and resource use

Use the [machine and dataset description](../README.md) and [extension
protocol](README.md) with revision `326c890b523ebe49d5a69beb335c4825aaf0b676`,
Temurin 25.0.1, eight active processors, 16 GiB heap, 94 GiB direct memory
limit and a shared 90 GiB adjacency budget. Set
`-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true`,
`-Drdf4j.lmdb.janinoCodegen.enabled=true` and
`-Drdf4j.lmdb.kernelInterpreter.enabled=false`. Run upstream first, then each
extension group separately in the order shown.

Structural publication took 14 min 16 s from build start. A native query
returned ten rows while indexing continued. Lexical publication finished at
41 min 50 s. All 6,706,960 eligible pages received summaries. Search reported
4,082,830,336 native payload bytes in 4,105,081,344 reserved bytes and zero
heap or search budget refusals. The 161 incomplete buckets still require
fallback for missing coverage.

The last adjacency memory milestone was 86.126 GiB. Whole-process footprint
reached 98.43 GiB and host swap use exceeded 18 GiB. Across the upstream query
windows the process recorded 106,610 page-ins on first use and 1,640, 1 and 2
on the subsequent passes. The server exited with status zero after 7.904 s of
shutdown. The supervisor removed the temporary clone and verified the source
manifest was unchanged.

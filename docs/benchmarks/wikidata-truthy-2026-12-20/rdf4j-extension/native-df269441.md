# Truthy search under memory pressure, 23 December 2026

The full `helmet` SELECT returned 8,740 rows in 4.023 s on first use and
143.595 ms on repeat. The native nested loop plan selected about 28,200
candidate IDs. The company join returned 20 rows in 122.152 ms and 98.459 ms.
The Cyrillic inventory miss (query 31) went from a 561.180 ms repeat in the
[previous comparison](native-326c890b.md) to 3.569 ms. First use still took
574.083 ms. Query 19, the case-insensitive inventory search, still took 15.488 s
on first use and 689.460 ms on repeat.

## HTTP measurements

All 564 responses matched revision `326c890b52` in SHA-256, byte count and
answer or row count. The linked tables give the four individual timings.
First use means the first request in workload order after indexing, with
uncontrolled filesystem cache state. Repeat uses the median of the next three
requests for each query. Totals sum those per-query times. The p95 uses nearest
rank across queries.

| Workload | Pass | Total (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Upstream 1–105](upstream-df269441.tsv) | First | 94.887 | 903.687 | 47.159 | 57.107 | 1,069.062 |
| Upstream | Repeat | 26.262 | 250.116 | 22.286 | 12.381 | 449.735 |
| [Extension 1–18](extension-df269441.tsv) | First | 27.520 | 1,528.864 | 138.935 | 139.667 | 13,150.568 |
| Extension | Repeat | 1.954 | 108.545 | 44.557 | 118.793 | 412.583 |
| [Identifiers 19–24](supplement-df269441.tsv) | First | 48.639 | 8,106.436 | 1,435.430 | 3,796.158 | 25,314.933 |
| Identifiers | Repeat | 0.808 | 134.600 | 24.095 | 12.079 | 689.460 |
| [Misses 25–28](supplement-df269441.tsv) | First | 1.438 | 359.425 | 143.923 | 307.248 | 811.431 |
| Misses | Repeat | 0.987 | 246.700 | 108.165 | 145.584 | 684.154 |
| [Outside alphabet 29–36](supplement-df269441.tsv) | First | 3.854 | 481.760 | 397.719 | 573.720 | 680.346 |
| Outside alphabet | Repeat | 0.050 | 6.220 | 5.271 | 3.944 | 13.138 |

Only the upstream 105 enter the [Fluree 5.0.1 comparison](../README.md).
RDF4J recorded a lower repeat median on 69 of 105. Fluree published a total
of 444.024 s and geometric mean of 148.128 ms. The machines and snapshots
differ.

### Where the additional time went

The upstream repeat total increased from 18.622 s to 26.262 s. The 100,000,
one-million and ten-million-row exports contributed 6.063 s of the 7.640 s
difference. Only six upstream queries had a lower repeat median in this run.
The first ten-million-row export took 61.582 s versus 9.279 s previously.
The process reported 52,106 page-ins and 1,634,668,544 read bytes in that
request window. The GC log recorded a single 28.763 ms pause during it.
The million-row export repeats took 0.914, 15.927 and 3.541 s. The slowest
recorded zero page-ins and 32,768 read bytes. The server logged 61.486 s and
15.638 s respectively from batch selection to explicit dataset close for
these two slow requests. These intervals include writing to the client and
can include backpressure. The variation warrants separate
server, client and output profiling. These single runs cannot establish how
much of the difference was caused by the code changes.

### Why the build considers all predicates together

An intervening trial at `0d46e5d0ae` allowed every domain of at least 262,144
keys to compete for postings. On full Truthy this raised the trigram index
count from 9 to 123. All eligible pages received summaries, yet the build
reported 4,041,350 heap refusals and 5,053,847 incomplete buckets. The first
`helmet` request timed out at 300 s after 965,478 bytes. This incomplete run
is excluded from the tables.

Revision `df269441d2` forecasts the combined cost of eligible domains before
expanding coverage. Under pressure it prioritizes domains too large for the
compressed scan cache. On Truthy the build selected nine indexes with 158
incomplete buckets, zero missing blocks and no heap or search budget refusals.
Structural publication took 11 min 59.610 s from build start. A native query
returned ten rows while lexical indexing continued. Lexical publication
finished at 41 min 08.996 s, covering all 6,706,960 eligible pages. Native
postings used 3,993,300,480 bytes in 4,018,007,040 reserved bytes. The last
adjacency milestone was 86 GiB. Whole-process footprint reached about 96.7 GiB
and host swap use exceeded 17 GiB. Shutdown took 7.554 s with exit status zero.
The supervisor removed the temporary clone and verified the source manifest.

## Reproduction

Use the [machine and dataset description](../README.md) and [extension
protocol](README.md) with revision `df269441d2f91f081293beff60f2aa3313721470`,
Temurin 25.0.1, eight active processors, 16 GiB heap, 94 GiB direct memory
limit, a shared 90 GiB adjacency allowance and the default trigram alphabet.
Set `-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true`,
`-Drdf4j.lmdb.janinoCodegen.enabled=true` and
`-Drdf4j.lmdb.kernelInterpreter.enabled=false`. Run upstream first and then
each extension group separately in the order shown above.

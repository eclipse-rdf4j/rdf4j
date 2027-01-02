# Two full Truthy checkpoint starts, 26 December 2026

The same snapshot answered the same 105 queries twice. First-pass HTTP time varied from
**52.622 s to 21.847 s**. Warm totals were much closer at **12.843 s and 13.083 s**.
Five large exports account for 26.266 s of the 30.774 s first-pass difference.
All 840 upstream responses and all 144 separate extension responses matched the
recorded reference sizes and SHA-256 digests.

[First start, 105](first-upstream105.tsv) · [Repeat, 105](repeat-upstream105.tsv) ·
[First start, 18](first-extension18.tsv) · [Repeat, 18](repeat-extension18.tsv)

## Original SPARQLoscope queries

Times other than the sum are in milliseconds. Each row contains 105 measurements.
Warm takes the median of three later passes for each query, then summarizes those 105 medians.
Percentiles use nearest rank. The first and repeat sessions each started a fresh JVM.

| Session | Pass | Sum (s) | Mean | Geometric mean | Median | p95 | p99 | Maximum |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Earlier checkpoint](../cold-105.md) | First | 47.985 | 456.998 | 43.464 | 41.221 | 516.603 | 10264.344 | 21025.747 |
| First start | First | 52.622 | 501.159 | 44.197 | 42.255 | 614.505 | 11295.819 | 21514.364 |
| Repeat | First | 21.847 | 208.070 | 33.045 | 31.705 | 436.033 | 4607.601 | 5288.170 |
| First start | Warm | 12.843 | 122.314 | 13.846 | 6.128 | 188.355 | 3151.051 | 4440.875 |
| Repeat | Warm | 13.083 | 124.597 | 13.797 | 6.462 | 205.160 | 3412.390 | 4400.865 |

The five `result-size-*` queries return 11,101,010 rows per pass. They took 32.891 s and
6.625 s on first use. The other 100 queries took 19.731 s and 15.223 s respectively.
Warm times for those 100 were 7.856 s and 8.137 s. The earlier full-pass checkpoint
reference recorded 16.611 s and 8.820 s on the same 100 queries.

The first run overlapped other Java work in all three samples taken during its first
pass. A process-check permission failure delayed client launch by 18.18 s after readiness,
before any benchmark query. The repeat started requests 25 ms after readiness during a
quieter interval. File-cache state for the authoritative store was uncontrolled. The
two runs cannot isolate the contributions of contention, page residency and timing.

The [published Fluree 5.0.1 data and comparison method](../../README.md) give 444.024 s
in total and a geometric mean of 148.128 ms. Both RDF4J warm runs had lower observed
times on 76 of 105 queries. Hardware, dataset version and selectivity differ. In
particular a numeric threshold can fall outside the range of one snapshot.

## Separate RDF4J extension

| Session | Pass | Sum (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 / maximum (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| First start | First | 16.607 | 922.590 | 129.521 | 155.302 | 7235.015 |
| Repeat | First | 5.189 | 288.270 | 85.480 | 139.806 | 2592.812 |
| First start | Warm | 1.575 | 87.502 | 40.521 | 96.334 | 264.124 |
| Repeat | Warm | 1.842 | 102.317 | 46.626 | 124.334 | 290.184 |

Each extension pass followed the upstream workload. The unbounded `helmet` SELECT
returned 8,740 rows in 793.473 and 2,592.812 ms on first use, then 134.438 and
154.564 ms warm. The separate substring coverage investigation varies the result
limit, case, language tags and character windows. Keep its measurements separate.

## Reproduction

Use the [data and machine description](../../README.md) and the [format-10 protocol
and JVM arguments](../cold-105.md#reproduction-and-scope) with RDF4J 6.2.0-SNAPSHOT
at `f66eceaff4e257a9bb00bdce3c31bf592ffe3d21`. These runs used Zulu 27.0.1.1.1+1,
Java 25 bytecode, G1, 16 processors on an Apple M3 Max, 128 GiB RAM and macOS 26.7.2.
The server boot JAR digest was
`a7da5b05af6cb8687d95b2bda4c9bc5406b5587b6c39f454e3555b919bb3625b`.
The build identified 3,668 LMDB classes and used existing Workbench static assets
from `b946e73c08`. The 7,919,157,949 statements used SPOC and POSC, full native adjacency,
a 90 GiB shared limit, 16 GiB heap, 94 GiB direct limit and 12 lexical workers.
Native lexical postings and Janino were enabled. Feature-first and digit postings
were disabled.

Build and reopen on the same native files. From launch, the first build published
structural service in 573.158 s and finished lexical work at 1,004.557 s. Writing
the checkpoint took another 167.417 s. The lexical builder installed all 6,715,610
eligible pages, with two saturated buckets. Page completion alone gives no guarantee
that a particular substring has a usable posting.

For each subsequent start, evict only the two closed checkpoint files and verify
zero resident pages in both using independent mappings before launch. Each check
covered 5,391,133 16 KiB pages. Keep the native pair in place. Both restores
reported zero base-scan visits, zero replay bytes, 6,937,941 restored pages and
88,235,116,472 bytes charged to the adjacency account. Engine restore took 87.846 s
and 76.114 s, with readiness at 92.719 s and 81.283 s from JVM launch.

Send the original 105 queries in filename order, serially over loopback using TSV
responses, four complete passes, followed by four complete passes of the 18 extension
queries. Record end-to-end HTTP time through body consumption, rows, bytes and body
hash for every request. Compare only like query sets. The later multilingual diagnostics
were issued after those eight passes in the second JVM.

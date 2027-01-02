# Feature-first postings on Wikidata Truthy, 26 December 2026

**Feature-first postings made repeat label searches faster in this comparison.**
The sum of the 18 warm medians fell from 1.966 s to 0.898 s, with 16 of 18 queries faster.
The original 105 queries showed little change in the sum of warm medians, from 13.207 s
to 13.290 s. All 564 pairs of complete responses matched.

The unrestricted `helmet` SELECT returned 8,740 rows. Its warm median fell from
170.0 ms to 81.7 ms. First use took 3.53 s with the option on and 3.37 s with it off,
even though the enabled process read 427 MiB less during the request. The company
join returned 20 rows and went from 122.4 ms to 29.8 ms warm. It followed the
unrestricted query, so its first request had already benefited from earlier work.

Both builds installed all 6,707,008 eligible pages. Two posting buckets saturated in each
build. There were no heap or adjacency budget refusals. The enabled run retained
0.412 GiB less in the shared account and spent 9.8 seconds longer on lexical work.
Its peak process footprint was 3.61 GiB higher and shutdown took 2.33 seconds longer.
Keep the option off by default pending reversed runs, including fresh first-use checks
and a repeat of shutdown under memory pressure.

## What the execution evidence establishes

The enabled build stored 617,921,436 events in 70 feature-first blocks. Publication
sorts and deduplicates entries within those blocks. An event count is therefore
neither a distinct-term count nor a measure of completeness. Both post-run
`helmet` plans selected `LEXICAL_CANDIDATES` in the object-to-subject direction.
Those plans are separate executions. They cannot identify the precise posting
representation consumed by an individual timed request.

## Request times

Both processes used the same format-10 import and executable. The only experimental setting was
`rdf4j.lmdb.adjacency.featureFirstPostings`. Off keeps the existing postings ordered by ID region.
On can reorganize eligible regions by search feature during publication. Both cases retain
native postings and the same verification of candidate values. Digit postings were off throughout.

Each query ran four times in succession. First is the first complete response for that query.
Warm is its median of the following three responses. The tables summarize those per-query values.
All times below are milliseconds, including the HTTP transfer. Tails use nearest ranks.
The sum excludes validation, explanations, startup and shutdown. First use can benefit from
earlier queries and cached operating-system pages. No cache flush was attempted.

### First response

| Workload | Layout | Sum | Mean | Geometric mean | Median | p95 | p99 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SPARQLoscope (105) | Off | 31,467.916 | 299.694 | 34.802 | 40.092 | 472.453 | 4,796.853 | 10,284.327 |
| SPARQLoscope (105) | On | 32,930.663 | 313.625 | 34.209 | 37.777 | 534.272 | 4,849.285 | 11,192.862 |
| RDF4J extension (18) | Off | 23,981.688 | 1,332.316 | 148.739 | 167.707 | 9,215.038 | 9,215.038 | 9,215.038 |
| RDF4J extension (18) | On | 23,261.004 | 1,292.278 | 91.199 | 76.015 | 9,022.101 | 9,022.101 | 9,022.101 |
| Identifiers (6) | Off | 25,602.407 | 4,267.068 | 732.637 | 1,282.782 | 19,491.297 | 19,491.297 | 19,491.297 |
| Identifiers (6) | On | 24,604.361 | 4,100.727 | 679.778 | 1,207.831 | 18,890.716 | 18,890.716 | 18,890.716 |
| Known misses (4) | Off | 287.351 | 71.838 | 45.323 | 68.530 | 143.474 | 143.474 | 143.474 |
| Known misses (4) | On | 288.047 | 72.012 | 48.475 | 65.541 | 147.868 | 147.868 | 147.868 |
| Outside alphabet (8) | Off | 3,685.706 | 460.713 | 286.443 | 380.750 | 1,596.110 | 1,596.110 | 1,596.110 |
| Outside alphabet (8) | On | 3,725.436 | 465.680 | 298.717 | 393.602 | 1,566.123 | 1,566.123 | 1,566.123 |

### Warm responses

| Workload | Layout | Sum | Mean | Geometric mean | Median | p95 | p99 | Max |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SPARQLoscope (105) | Off | 13,207.134 | 125.782 | 15.677 | 8.127 | 176.194 | 3,346.775 | 4,627.435 |
| SPARQLoscope (105) | On | 13,290.026 | 126.572 | 15.190 | 7.324 | 180.189 | 3,395.174 | 4,627.516 |
| RDF4J extension (18) | Off | 1,966.471 | 109.248 | 47.514 | 133.416 | 296.133 | 296.133 | 296.133 |
| RDF4J extension (18) | On | 897.541 | 49.863 | 21.838 | 31.382 | 193.273 | 193.273 | 193.273 |
| Identifiers (6) | Off | 163.079 | 27.180 | 14.629 | 10.370 | 84.260 | 84.260 | 84.260 |
| Identifiers (6) | On | 167.266 | 27.878 | 15.450 | 12.047 | 71.792 | 71.792 | 71.792 |
| Known misses (4) | Off | 249.116 | 62.279 | 39.893 | 58.127 | 126.655 | 126.655 | 126.655 |
| Known misses (4) | On | 255.455 | 63.864 | 41.358 | 59.674 | 129.433 | 129.433 | 129.433 |
| Outside alphabet (8) | Off | 35.821 | 4.478 | 4.299 | 3.826 | 6.768 | 6.768 | 6.768 |
| Outside alphabet (8) | On | 40.567 | 5.071 | 4.845 | 4.347 | 7.388 | 7.388 | 7.388 |

### Differences

Negative changes mean lower latency with feature-first enabled. Faster counts use strict comparisons.

| Workload | First sum | First geometric mean | Faster first | Warm sum | Warm geometric mean | Faster warm |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| SPARQLoscope (105) | +4.65% | -1.71% | 57 | +0.63% | -3.11% | 55 |
| RDF4J extension (18) | -3.01% | -38.69% | 15 | -54.36% | -54.04% | 16 |
| Identifiers (6) | -3.90% | -7.21% | 5 | +2.57% | +5.61% | 3 |
| Known misses (4) | +0.24% | +6.95% | 1 | +2.54% | +3.67% | 0 |
| Outside alphabet (8) | +1.08% | +4.29% | 2 | +13.25% | +12.71% | 2 |

### Search cases

First-use reads are deltas of the process counters in MiB, including any other process activity within that JVM.

| Query | Rows or answer | First off | First on | Warm off | Warm on | MiB off | MiB on |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01-helmet-select | 8740 | 3,368.317 | 3,531.651 | 170.031 | 81.745 | 1,254.14 | 827.04 |
| 02-helmet-company | 20 | 143.611 | 50.385 | 122.368 | 29.812 | 1.27 | 2.40 |
| 03-helmet-english | 4092 | 193.577 | 110.002 | 157.030 | 65.953 | 6.16 | 9.62 |
| 04-helmet-limit | 25 | 17.101 | 5.425 | 16.403 | 4.336 | 0.00 | 0.00 |
| 05-helmet-optional | 8740 | 252.088 | 161.624 | 174.740 | 78.225 | 13.59 | 11.62 |
| 06-helmet-ask | true | 16.999 | 5.258 | 16.518 | 4.299 | 0.00 | 0.00 |
| 07-helmet-exists | 8 | 166.584 | 71.303 | 155.478 | 63.127 | 0.14 | 0.14 |
| 08-helmet-count | 8740 | 148.402 | 56.308 | 145.692 | 53.721 | 0.00 | 0.00 |
| 09-helmet-case-sensitive | 3839 | 168.831 | 80.727 | 2.869 | 2.819 | 5.09 | 6.89 |
| 10-com-count | 8987729 | 2.459 | 1.880 | 2.472 | 2.099 | 0.00 | 0.00 |
| 11-com-company | 6119 | 9,215.038 | 9,022.101 | 185.473 | 160.926 | 12,579.86 | 12,865.45 |
| 12-common-long | 115817 | 8,260.479 | 8,511.918 | 296.133 | 193.273 | 1,364.92 | 1,348.75 |
| 13-rare-long | 9274 | 1,138.707 | 1,027.213 | 144.463 | 28.469 | 152.03 | 149.72 |
| 14-unicode | 11804 | 449.954 | 386.728 | 106.782 | 21.159 | 51.97 | 59.56 |
| 15-helmet-languages | 197 | 276.608 | 177.314 | 147.895 | 69.524 | 4.14 | 4.09 |
| 16-folded-com | 12950553 | 2.851 | 3.444 | 1.974 | 2.983 | 0.00 | 0.00 |
| 17-helmet-company-limit | 20 | 156.333 | 54.299 | 118.051 | 32.952 | 0.00 | 0.00 |
| 18-unsupported-middle | 0 | 3.749 | 3.424 | 2.099 | 2.119 | 0.03 | 0.03 |
| 19-inventory-folded | 3 | 2,398.586 | 2,265.542 | 84.260 | 71.792 | 2,316.92 | 3,021.82 |
| 20-inventory-mixed | 92 | 166.979 | 148.082 | 47.556 | 61.120 | 27.52 | 26.14 |
| 21-catalogue-digits | 2646 | 19,491.297 | 18,890.716 | 13.111 | 15.367 | 8,148.14 | 8,274.55 |
| 22-isbn-13 | 39835 | 39.863 | 33.278 | 7.058 | 6.920 | 25.97 | 26.82 |
| 23-issn | 26 | 3,357.680 | 3,116.623 | 3.464 | 3.340 | 1,176.97 | 1,147.62 |
| 24-orcid | 199 | 148.002 | 150.120 | 7.630 | 8.727 | 162.24 | 161.77 |
| 25-inventory-repeated | 0 | 88.075 | 79.350 | 70.674 | 72.862 | 26.66 | 28.16 |
| 26-inventory-unseen | 0 | 48.985 | 51.732 | 45.579 | 46.486 | 11.44 | 13.31 |
| 27-issn-near | 0 | 143.474 | 147.868 | 126.655 | 129.433 | 0.00 | 0.00 |
| 28-isbn-near | 0 | 6.817 | 9.097 | 6.208 | 6.674 | 0.95 | 0.84 |
| 29-inventory-cyrillic | 1712 | 1,596.110 | 1,566.123 | 5.206 | 6.657 | 375.50 | 341.39 |
| 30-inventory-punctuation | 9894 | 73.633 | 75.730 | 6.768 | 6.941 | 0.61 | 0.34 |
| 31-inventory-cyrillic-miss | 0 | 386.963 | 435.688 | 2.967 | 4.772 | 0.00 | 0.06 |
| 32-inventory-punctuation-miss | 0 | 40.388 | 48.305 | 6.211 | 7.388 | 0.17 | 0.34 |
| 33-inventory-slash | 663 | 433.816 | 434.828 | 4.008 | 3.922 | 20.59 | 43.06 |
| 34-inventory-dash | 346 | 408.606 | 408.154 | 3.608 | 3.670 | 9.44 | 15.64 |
| 35-inventory-slash-miss | 0 | 374.538 | 377.557 | 3.409 | 3.353 | 0.16 | 0.00 |
| 36-inventory-dash-miss | 0 | 371.652 | 379.051 | 3.644 | 3.864 | 0.08 | 0.00 |

### Earlier Fluree results

The [earlier comparison](../../README.md) documents Fluree 5.0.1 on an AWS r7a.16xlarge with
512 GB of RAM and 8,180,602,084 triples. This run used a Mac with 128 GiB and 7,919,157,949
statements. These are descriptive comparisons across different hardware, snapshots and
selectivities. Only the original 105 query names are aligned. Query answers were checked
between the two RDF4J runs. The two databases can legitimately return different answers.

| Engine | Sum | Mean | Geometric mean | Median | p95 | p99 | Max | Faster than Fluree |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fluree | 444,023.967 | 4,228.800 | 148.128 | 373.857 | 23,975.667 | 29,833.510 | 32,101.167 | — |
| RDF4J off | 13,207.134 | 125.782 | 15.677 | 8.127 | 176.194 | 3,346.775 | 4,627.435 | 75 |
| RDF4J on | 13,290.026 | 126.572 | 15.190 | 7.324 | 180.189 | 3,395.174 | 4,627.516 | 75 |

## Construction and memory

Elapsed times are seconds from the start of each supervised process unless specified. The shared adjacency budget is 90 GiB.

| Measurement | Off | On |
| --- | ---: | ---: |
| Adjacency build starts | 8.964 | 6.580 |
| Incoming POSC scan span | 239.267 | 234.350 |
| Incoming workers | 9 | 9 |
| Incoming ranges | 15 | 15 |
| Outgoing SPOC scan span | 454.822 | 450.264 |
| Outgoing workers | 3 | 3 |
| Outgoing ranges | 4 | 4 |
| Combined range occupancy | 56.32% | 55.37% |
| Structural publication | 508.848 | 502.917 |
| First probe confirmed using adjacency | 509.017 | 503.266 |
| Lexical completion | 805.815 | 809.677 |
| Additional lexical time | 296.967 | 306.760 |
| Lexical worker CPU seconds | 1,783.617 | 1,790.883 |
| Lexical workers | 12 | 12 |
| Dictionary read attempts | 3,410,313,720 | 3,410,313,458 |
| Record reuse events | 1,352,841,364 | 1,352,872,113 |
| Eligible pages installed | 6,707,008 | 6,707,008 |
| Literal rows processed | 2,679,993,115 | 2,679,993,115 |
| Fragment refusals | 0 | 0 |
| Incomplete buckets | 2 | 2 |
| Saturated buckets | 2 | 2 |
| Search heap refusals | 0 | 0 |
| Search budget refusals | 0 | 0 |
| Anchor events | 797,821,286 | 789,010,537 |
| Feature-first blocks | 0 | 70 |
| Feature-first events | 0 | 617,921,436 |
| Other anchor events | 797,821,286 | 171,089,101 |
| Accounted anchor GiB | 2.972 | 2.560 |
| Native anchor payload GiB | 1.308 | 1.928 |
| Native anchor capacity GiB | 1.345 | 1.967 |
| Retained lexical GiB | 4.904 | 4.492 |
| Structural charge GiB | 78.078 | 78.078 |
| Base at lexical completion GiB | 61.746 | 61.746 |
| Java metadata GiB | 1.424 | 1.424 |
| Native node–predicate index GiB | 15.949 | 15.949 |
| Java node–predicate index MiB | 38.293 | 38.293 |
| Edge fanout MiB | 0.370 | 0.370 |
| Integer sums MiB | 2.274 | 2.274 |
| Lexical search GiB | 3.695 | 3.283 |
| Total charge at lexical completion GiB | 82.855 | 82.443 |
| Peak charge through lexical completion GiB | 84.349 | 84.290 |
| Peak process footprint GiB | 91.175 | 94.788 |
| Process reads before shutdown GiB | 581.526 | 582.138 |
| Process page-ins before shutdown | 36,378,419 | 36,380,634 |
| Shutdown observed in seconds | 6.497 | 8.828 |
| Host checks | 194 | 194 |

The scan spans overlap. Combined range occupancy is the sum of worker time within
ranges divided by twelve times the elapsed span across both scans. That includes time
waiting inside a range. CPU utilization requires a separate measurement.

The two memory measures have different boundaries. The adjacency charge covers accounted
index state. The operating-system footprint covers the whole process. The process read
counters include startup, build, measured queries and later checks. Page-ins alone cannot
distinguish random from sequential I/O. Anchor events can repeat across physical IDs.
Blocks show which layout was built. The physical posting cursor can vary by filter.

## Reproduction

Use RDF4J 6.2.0-SNAPSHOT at `46b2d642eff165cd1dba7e06a26ab3e85aec4acd` and the
[format-10 import](../../format-10-load.md). This was an Apple M3 Max with 16 logical
processors visible, 128 GiB RAM, macOS 26.7.2 and Zulu 27.0.1+9. The boot JAR had SHA-256
`ddb1228526a9d4bb953aab1b7eb879db9a626650f707869d974dc87791faf31b`.
Its 3,574 LMDB classes were checked against the build. Use a new disposable copy of the same
SPOC/POSC store for each process, native evaluation, full adjacency in PREFER mode, build
on start and `directAdjacencyMaxBytes=96636764160`. Disable the value overlay. Keep the
default alphabet. Use these flags with `LAYOUT` replaced by `false` and then `true`.

```text
-Xmx16g -XX:MaxDirectMemorySize=94g
--enable-native-access=ALL-UNNAMED --add-modules=jdk.incubator.vector
-Drdf4j.lmdb.adjacency.lexicalWorkers=12
-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true
-Drdf4j.lmdb.adjacency.digitPostings=false
-Drdf4j.lmdb.adjacency.featureFirstPostings=LAYOUT
-Drdf4j.lmdb.janinoCodegen.enabled=true
-Drdf4j.lmdb.kernelInterpreter.enabled=false
```

Wait for lexical completion and confirm native access before timing. Follow the
[HTTP protocol](../../README.md) and [extension instructions](../README.md), in the
order shown above. The [paired records](feature-first-46b2d642.tsv) contain the
individual times, results, byte counts, response SHA-256 and process counter deltas.
For all 564 request pairs the complete response hashes, lengths and answers matched.
The plans and 15 held-out counts on P217, P528 and P496 were checked after timing.
Both processes exited successfully. The supervisors verified unchanged source metadata
and removed the two clones. The host checks saw no competing JVM workloads.

One control-first comparison cannot separate run order, cache state and host pressure.
The [CI run on this revision](https://github.com/eclipse-rdf4j/rdf4j/actions/runs/51887661147)
reported eight LMDB unit test failures. These benchmark checks do not establish release readiness.

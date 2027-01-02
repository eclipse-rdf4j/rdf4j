# Truthy with feature-first postings enabled first

On 26 December 2026 we ran the full format-10 Truthy workload with feature-first
postings enabled, then repeated it with the option disabled. The clearest gain
was in repeated text searches. Across the 18 RDF4J extension queries the warm
total fell from 1.950 s to 0.909 s. Searching for companies containing `helmet`
returned 8,740 rows in both cases. First use fell from 3.458 s to 3.248 s and
the warm median from 182 ms to 82 ms. In the [earlier run](feature-first-46b2d642.md)
warm searches also improved, but first use of `helmet` went the other way.

Across the original 105 queries the warm total increased by 2.79%. One query,
`multicolumn-join-large`, added 292 ms of the 378 ms difference. Two large result
transfers, `result-size-xlarge` and `result-size-large`, added 6.208 s and 4.046 s
respectively on first use. The six identifier searches all took longer when warm.

The enabled process retained about 371 MiB less charged adjacency memory. Its
sampled process footprint peaked 3.39 GiB higher and full readiness took 35.5 s
longer. We kept the option **off by default**. One pair on this revision leaves
the effects of cache state, build variation and process order unresolved.

## Answer and execution checks

All 564 paired HTTP responses matched in answer or row count, byte length and
SHA-256. We also checked 15 held-out identifier counts and collected 25 query
explanations per process after timing. Both `helmet` plans used
`LEXICAL_CANDIDATES`. The enabled process consumed a mixed cursor that can read
both packed and ordinary segments. Its output count alone cannot show how many
candidates came from either source. No sampled query consumed a dedicated
feature-only cursor. Posting events can repeat an ID, so the event totals below
measure storage activity rather than distinct values.

## HTTP timings

Each of the 141 queries ran four times. First use is the first complete HTTP response.
Warm is the median of the next three. Each row below summarizes the resulting
per-query times. Tails use nearest ranks. Times include HTTP transfer. The totals
exclude setup, explanations, cross-checks and shutdown. The suites are scored separately.

| Suite | Pass | Feature-first | Sum (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) | p99 (ms) | Faster with option |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SPARQLoscope | first | off | 31.860 | 303.426 | 34.640 | 39.449 | 570.274 | 4892.368 |  |
| SPARQLoscope | first | on | 41.863 | 398.699 | 32.076 | 28.522 | 502.421 | 8401.231 | 52/105 |
| SPARQLoscope | warm | off | 13.545 | 129.004 | 15.393 | 8.104 | 193.324 | 3568.661 |  |
| SPARQLoscope | warm | on | 13.924 | 132.607 | 15.175 | 8.807 | 198.278 | 3861.129 | 52/105 |
| RDF4J extension | first | off | 23.279 | 1293.273 | 147.267 | 168.745 | 8711.338 | 8711.338 |  |
| RDF4J extension | first | on | 21.185 | 1176.940 | 87.425 | 72.994 | 8466.764 | 8466.764 | 16/18 |
| RDF4J extension | warm | off | 1.950 | 108.351 | 47.503 | 132.246 | 286.473 | 286.473 |  |
| RDF4J extension | warm | on | 0.909 | 50.521 | 21.212 | 31.221 | 202.055 | 202.055 | 16/18 |
| Identifiers | first | off | 26.499 | 4416.440 | 721.652 | 1307.257 | 20329.719 | 20329.719 |  |
| Identifiers | first | on | 25.764 | 4293.918 | 802.802 | 1298.309 | 19794.362 | 19794.362 | 3/6 |
| Identifiers | warm | off | 0.153 | 25.554 | 14.556 | 11.372 | 72.771 | 72.771 |  |
| Identifiers | warm | on | 0.177 | 29.477 | 16.235 | 12.035 | 78.468 | 78.468 | 0/6 |
| Absent needles | first | off | 0.338 | 84.467 | 51.743 | 86.081 | 158.534 | 158.534 |  |
| Absent needles | first | on | 0.284 | 71.104 | 46.636 | 63.249 | 149.643 | 149.643 | 3/4 |
| Absent needles | warm | off | 0.254 | 63.529 | 40.314 | 59.159 | 129.670 | 129.670 |  |
| Absent needles | warm | on | 0.248 | 61.943 | 40.506 | 56.522 | 127.858 | 127.858 | 3/4 |
| Outside alphabet | first | off | 3.649 | 456.149 | 287.022 | 379.961 | 1570.548 | 1570.548 |  |
| Outside alphabet | first | on | 3.714 | 464.261 | 297.583 | 393.350 | 1566.490 | 1566.490 | 1/8 |
| Outside alphabet | warm | off | 0.036 | 4.439 | 4.257 | 3.793 | 6.686 | 6.686 |  |
| Outside alphabet | warm | on | 0.037 | 4.653 | 4.471 | 4.113 | 6.915 | 6.915 | 1/8 |

Lower times are better. Changes are relative to the disabled setting. Each win is
a query with a strictly lower time in the enabled process.

| Suite | First sum change | First wins | Warm sum change | Warm wins | Warm geometric mean change |
| --- | ---: | ---: | ---: | ---: | ---: |
| SPARQLoscope | +31.40% | 52/105 | +2.79% | 52/105 | -1.42% |
| RDF4J extension | -9.00% | 16/18 | -53.37% | 16/18 | -55.35% |
| Identifiers | -2.77% | 3/6 | +15.35% | 0/6 | +11.53% |
| Absent needles | -15.82% | 3/4 | -2.50% | 3/4 | +0.48% |
| Outside alphabet | +1.78% | 1/8 | +4.82% | 1/8 | +5.03% |

### RDF4J extension

Times in the next two tables are milliseconds. Answers are rows or aggregate values.

| Query | Rows or answer | First off | First on | Warm off | Warm on |
| --- | ---: | ---: | ---: | ---: | ---: |
| 01-helmet-select | 8740 | 3458.456 | 3247.542 | 181.949 | 81.773 |
| 02-helmet-company | 20 | 147.947 | 54.183 | 122.383 | 32.673 |
| 03-helmet-english | 4092 | 204.832 | 108.075 | 156.757 | 65.802 |
| 04-helmet-limit | 25 | 17.614 | 5.768 | 16.540 | 4.650 |
| 05-helmet-optional | 8740 | 289.126 | 161.496 | 172.925 | 79.305 |
| 06-helmet-ask | true | 17.177 | 5.556 | 18.586 | 4.676 |
| 07-helmet-exists | 8 | 168.268 | 71.273 | 156.034 | 64.419 |
| 08-helmet-count | 8740 | 148.046 | 57.531 | 147.155 | 54.202 |
| 09-helmet-case-sensitive | 3839 | 169.221 | 74.716 | 3.127 | 2.611 |
| 10-com-count | 8987729 | 2.396 | 1.903 | 2.355 | 1.802 |
| 11-com-company | 6119 | 8711.338 | 8466.764 | 155.974 | 173.368 |
| 12-common-long | 115817 | 7948.588 | 7434.308 | 286.473 | 202.055 |
| 13-rare-long | 9274 | 1107.805 | 928.94 | 142.110 | 28.375 |
| 14-unicode | 11804 | 492.857 | 358.153 | 109.582 | 20.900 |
| 15-helmet-languages | 197 | 259.112 | 154.041 | 157.801 | 58.910 |
| 16-folded-com | 12950553 | 2.793 | 2.832 | 1.925 | 1.895 |
| 17-helmet-company-limit | 20 | 130.115 | 48.317 | 116.684 | 29.768 |
| 18-unsupported-middle | 0 | 3.22 | 3.514 | 1.960 | 2.198 |

### Identifier and negative controls

| Panel | Query | Rows or answer | First off | First on | Warm off | Warm on |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Identifier | 19-inventory-folded | 3 | 2419.397 | 2282.074 | 72.771 | 78.468 |
| Identifier | 20-inventory-mixed | 92 | 145.382 | 159.129 | 47.273 | 62.548 |
| Identifier | 21-catalogue-digits | 2646 | 20329.719 | 19794.362 | 14.926 | 15.261 |
| Identifier | 22-isbn-13 | 39835 | 29.959 | 37.278 | 7.817 | 8.810 |
| Identifier | 23-issn | 26 | 3379.065 | 3176.12 | 3.253 | 3.259 |
| Identifier | 24-orcid | 199 | 195.117 | 314.543 | 7.286 | 8.514 |
| Negative | 25-inventory-repeated | 0 | 119.342 | 76.665 | 72.451 | 67.920 |
| Negative | 26-inventory-unseen | 0 | 52.819 | 49.833 | 45.867 | 45.123 |
| Negative | 27-issn-near | 0 | 158.534 | 149.643 | 129.670 | 127.858 |
| Negative | 28-isbn-near | 0 | 7.173 | 8.274 | 6.130 | 6.870 |
| Outside alphabet | 29-inventory-cyrillic | 1712 | 1570.548 | 1566.49 | 5.343 | 5.165 |
| Outside alphabet | 30-inventory-punctuation | 9894 | 80.531 | 89.666 | 6.686 | 6.915 |
| Outside alphabet | 31-inventory-cyrillic-miss | 0 | 387.36 | 392.796 | 2.903 | 3.058 |
| Outside alphabet | 32-inventory-punctuation-miss | 0 | 39.828 | 41.35 | 6.121 | 6.599 |
| Outside alphabet | 33-inventory-slash | 663 | 429.635 | 441.278 | 3.851 | 4.219 |
| Outside alphabet | 34-inventory-dash | 346 | 400.702 | 413.995 | 3.735 | 3.919 |
| Outside alphabet | 35-inventory-slash-miss | 0 | 372.562 | 374.606 | 3.333 | 3.344 |
| Outside alphabet | 36-inventory-dash-miss | 0 | 368.027 | 393.904 | 3.541 | 4.006 |

### Process I/O for selected requests

The two page-in columns and first two read columns cover the initial response.
The last columns sum bytes over the next three responses. These are process-wide
deltas. They cannot tell us which file was read or whether access was random or sequential.

| Query | Off page-ins | On page-ins | Off read (MiB) | On read (MiB) | Off warm reads (MiB) | On warm reads (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| result-size-xlarge | 41511 | 92529 | 1209.32 | 2468.75 | 0.07 | 5.80 |
| 01-helmet-select | 24103 | 24326 | 844.41 | 949.85 | 0.00 | 0.00 |
| 11-com-company | 540321 | 555474 | 12680.83 | 11799.36 | 34.91 | 47.88 |
| 12-common-long | 66338 | 66155 | 1317.81 | 1304.91 | 0.00 | 0.00 |
| 13-rare-long | 7853 | 7849 | 154.13 | 141.70 | 0.00 | 0.00 |
| 14-unicode | 2717 | 2731 | 58.63 | 51.70 | 0.00 | 0.00 |
| 19-inventory-folded | 125135 | 124394 | 2280.24 | 2266.90 | 88.47 | 74.83 |
| 21-catalogue-digits | 488514 | 487823 | 8140.95 | 8478.71 | 0.03 | 0.03 |
| 23-issn | 58266 | 58341 | 1196.57 | 1170.96 | 0.00 | 0.00 |

## What the posting cursors returned

After timing, the server evaluated selected queries with telemetry. Each cell lists
the number of cursors pulled, followed by the IDs they returned. Counts retain the
precision displayed by the plan. A dash means no cursor count was reported. These
IDs precede exact lexical checks and any subject or context expansion.

| Query | Off | On |
| --- | --- | --- |
| 01-helmet-select | Segment × 1 (28.2K IDs) | Mixed × 1 (28.2K IDs) |
| 08-helmet-count | Segment × 1 (28.2K IDs) | Mixed × 1 (28.2K IDs) |
| 12-common-long | Segment × 1 (114.4K IDs) | Mixed × 1 (114.4K IDs) |
| 13-rare-long | Segment × 1 (9.1K IDs) | Mixed × 1 (9.1K IDs) |
| 14-unicode | Segment × 1 (12.3K IDs) | Mixed × 1 (12.3K IDs) |

## Adjacency, memory and shutdown

Readiness starts at the launch of each supervised process. The adjacency high-water
mark covers the build through lexical completion. The operating system measures the
whole JVM footprint separately. Process reads and page-ins cover startup, building,
queries and validation through the start of shutdown. They include unrelated activity
inside the JVM.

| Metric | Off | On |
| --- | ---: | ---: |
| Structural publication (s) | 502.714 | 516.429 |
| First confirmed native query (s) | 503.167 | 516.556 |
| Full lexical readiness (s) | 803.851 | 839.383 |
| Additional lexical time (s) | 301.137 | 322.954 |
| Workers | 12 | 12 |
| Peak active workers | 12 | 12 |
| Dictionary lookup attempts | 3,410,313,591 | 3,410,313,559 |
| Record reuses | 1,352,857,651 | 1,352,841,517 |
| Literal rows | 2,679,993,115 | 2,679,993,115 |
| Eligible pages | 6,707,008 | 6,707,008 |
| Eligible pages installed | 6,707,008 | 6,707,008 |
| Saturated posting buckets | 2 | 2 |
| Refused buckets | 0 | 0 |
| Missing posting blocks | 0 | 0 |
| Heap refusals | 0 | 0 |
| Budget refusals | 0 | 0 |
| Feature-first blocks | 0 | 61 |
| Feature-first events | 0 | 588,655,946 |
| Retained adjacency (GiB) | 82.828 | 82.466 |
| Peak charged adjacency (GiB) | 84.335 | 84.297 |
| Peak sampled process footprint (GiB) | 91.457 | 94.851 |
| Process reads before shutdown (GiB) | 582.266 | 584.629 |
| Process page-ins before shutdown | 36,406,362 | 36,517,142 |
| Shutdown (ms) | 7157.88 | 7127.87 |

## Comparison with the published Fluree measurements

The [original report and input links](../../README.md) identify the datasets and query sources.
This comparison uses the 105 matched names in the [published comparison table](../../comparison.tsv).
Times are in milliseconds. The two RDF4J results use warm medians. Fluree ran on an AWS
r7a.16xlarge with 512 GB of RAM and 8,180,602,084 triples. RDF4J ran on the 128 GiB Mac
with 7,919,157,949 statements. The snapshots, hardware and selectivities differ.
The hash comparison applies only to the two RDF4J processes.

| Engine | Sum | Mean | Geometric mean | Median | p95 | p99 | Maximum | Faster than Fluree |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fluree 5.0.1 | 444023.967 | 4228.800 | 148.128 | 373.857 | 23975.667 | 29833.510 | 32101.167 | — |
| RDF4J off | 13545.457 | 129.004 | 15.393 | 8.104 | 193.324 | 3568.661 | 4590.678 | 74 |
| RDF4J on | 13923.715 | 132.607 | 15.175 | 8.807 | 198.278 | 3861.129 | 4699.845 | 75 |

## How to repeat the comparison

Use the [format-10 import](../../format-10-load.md) and the [HTTP workload](../../README.md)
with the [RDF4J extension](../README.md). The starting store has 7,919,157,949
statements and exactly two statement indexes, SPOC and POSC. Use a fresh copy of the
same store for each process. Start a new server for each copy and let it finish
building the adjacency and lexical indexes before running the queries.

The two processes use RDF4J 6.2.0-SNAPSHOT at
`06e42de7e794eb1315bf995dc27b9006f9912ffc`, with the same 3,580 LMDB class files.
The server JAR has SHA-256 `50c911f1e058fd2ed705ab21c6f4df32fa55ae55e701e00b01201cdfee75fbf3`.
The host is an Apple M3 Max with 16 visible CPU cores and 128 GiB RAM,
macOS 26.7.2 and Azul Zulu 27.0.1+9. The JVM exposes all 16 processors.
The adjacency builder uses up to 12 workers.

Enable native evaluation and full direct adjacency in PREFER mode with startup
construction and `directAdjacencyMaxBytes=96636764160`. Disable the value overlay.
Keep the default search alphabet. Replace LAYOUT with `true` for the first process
and `false` for the second.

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

Send four consecutive requests per query. Use the first complete HTTP response
as first use and the median of the next three as warm. The total is the sum of
those per-query times. Request order and response hashes are in the
[paired records](feature-first-06e42de7.tsv). This protocol leaves operating-system
caches intact. A first request can benefit from earlier queries and from the build.

The [previous comparison](feature-first-46b2d642.md) ran the other order on an
earlier revision. Compare the two layouts within each revision. Changing both the
revision and the order prevents attributing a difference between runs to order alone.

## Recompute the paired summaries

Run this Python 3 script in the directory containing the two published TSV files.
It prints totals in seconds and the mean, geometric mean, median, p95 and p99 in milliseconds.

```python
import csv, math, statistics
from collections import defaultdict
from pathlib import Path

for path in sorted(Path(".").glob("feature-first-*.tsv")):
    groups = defaultdict(dict)
    with path.open(encoding="utf-8") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            runs = groups[row["suite"], row["query"]]
            i = int(row["run"])
            assert i not in runs
            runs[i] = row
    assert len(groups) == 141
    assert all(set(runs) == set(range(4)) for runs in groups.values())
    assert all(len({(r["rows_or_answer"], r["sha256"], r["bytes"])
                    for r in runs.values()}) == 1 for runs in groups.values())
    for suite in sorted({name for name, query in groups}):
        for layout in ("off", "on"):
            for phase in ("first", "warm"):
                times = []
                for (name, query), runs in groups.items():
                    if name == suite:
                        x = [float(runs[i][layout + "_ms"]) for i in range(4)]
                        times.append(x[0] if phase == "first" else statistics.median(x[1:]))
                times.sort()
                stats = [sum(times) / 1000, statistics.mean(times),
                         statistics.geometric_mean(times), statistics.median(times)]
                stats += [times[math.ceil(p * len(times)) - 1] for p in (.95, .99)]
                print(path.stem, suite, layout, phase, *(round(n, 3) for n in stats))
```

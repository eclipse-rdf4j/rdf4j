# Truthy label search with a 16 GiB heap

The full case-insensitive `helmet` SELECT returned all 8,740 rows in 3.054 seconds
on first use and 149 ms on repeat. A previous build had timed out after 300 seconds
on the same heap. Two searches that dominated the [earlier
run](routes-2026-12-22.md), `university of` and `loǥhg`, took 269 ms and
4 ms on repeat.

| Workload | Request per query | Sum (s) | Mean (ms) | Geometric mean (ms) | Median (ms) |
| --- | --- | ---: | ---: | ---: | ---: |
| [Upstream, 105](upstream-ce537c67.tsv) | First | 68.593 | 653.266 | 57.498 | 72.407 |
| Upstream | Median of next three | 24.344 | 231.844 | 26.693 | 18.957 |
| [RDF4J extension, 18](extension-ce537c67.tsv) | First | 29.627 | 1,645.943 | 187.540 | 152.794 |
| RDF4J extension | Median of next three | 2.163 | 120.169 | 54.630 | 133.194 |

Only 5 of 18 extension medians improved over the earlier run. A few large gains
account for the reduction in total time. Only 8 of 105 upstream medians improved.
The upstream total rose from 19.941 s to 24.344 s. Other JVMs were active, so
these single runs cannot isolate regressions or establish a general speedup.
RDF4J had a lower observed median on 67 of 105 names in the [archived Fluree
comparison](../README.md). Hardware and data snapshots differ. The extension
has no Fluree baseline.

## What the memory counters showed

All three runs used a 90 GiB shared adjacency limit. The lexical builder can
decline optional allocations to preserve Java heap space for publication,
even when the adjacency account has space. A single incomplete fingerprint
can make a candidate list unsafe to use. It then supplies no constraint.

| Revision | Heap | Five-letter sample out of 65,536 | Heap refusals | Shared budget refusals | Missing blocks | Incomplete buckets | Helmet first / warm (ms) | Server exit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 9555a2047e | 16 GiB | 2,590 | 3,206,759 | 0 | 11 | 1,215,799 | Timeout / unavailable | 1 |
| 9555a2047e | 20 GiB | 2,620 | 0 | 0 | 0 | 540 | 8,099.911 / 196.180 | 1 |
| ce537c67e8 | 16 GiB | 1,659 | 0 | 0 | 0 | 387 | 3,053.754 / 148.666 | 0 |

The revised forecast reserves room for publishing compact copies and allows
for temporary heap use between collections. The smaller sample limits which
prefixes are indexed. Incomplete bucket counts include frequency saturation
across six indexes and exclude unsampled features. They do not measure recall.
In a separate two-worker replay over all 695,154,989 distinct label IDs with
the same sample of 2,578 slots, packing the high byte of sealed segments
reduced the accounted storage for long-search anchors from 2,606,434,624 to
2,246,603,584 bytes. Four probes produced identical candidate sequences.

## Verification and reproduction

Use `ce537c67e8a181ddbdbbcc51aaa94298c9f1cb8f` with the [dataset and HTTP
procedure](../README.md) and [extension driver](README.md). The diagnostic
control was `9555a2047ed1fb16545c1c31aebd599447527780`. Use a fresh private
clone per JVM, SPOC/POSC, FULL direct adjacency in PREFER mode, build on
start and a shared allowance of 96,636,764,160 bytes. These runs used an M3
Max with 128 GiB, Temurin 25.0.1, eight active processors, 94 GiB maximum
direct memory, Janino enabled and the kernel interpreter disabled.

The final run served ten rows through adjacency after 16m43s. At 49m24s
all 6,706,960 eligible lexical pages were installed. Run the 105 upstream
queries first and then the 18 extension queries in order. First requests may
benefit from previous queries and warm OS pages. All 492 response hashes,
sizes and answers matched the earlier run. The [independent
checks](routes-2026-12-22.md) passed for all 18 extension queries. Eleven
separate post-measurement responses also matched their timed hashes.

Telemetry after timing showed about 28,200 candidate IDs for `helmet`,
114,400 for `university of`, 36,100 for `electroencephalography`, 12,300 for
`東京` and 540 for `loǥhg`. Every positive candidate still requires verification.
The last query returned zero. The company join for `com` remains expensive
at 12.859 seconds on first use.

Both control servers exceeded their ten-second SIGTERM deadline while the
applier was releasing native shards. The final run exited cleanly. One
success leaves shutdown reliability open. All three temporary stores were removed.

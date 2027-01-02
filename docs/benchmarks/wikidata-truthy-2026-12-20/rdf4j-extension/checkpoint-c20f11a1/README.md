# Two cold checkpoint starts on full Wikidata Truthy

On 27 December 2026 the same RDF4J server executable restored the same repaired
checkpoint twice. Across the 105 SPARQLoscope queries, first-pass HTTP time fell
from **76.209 s to 49.474 s**. The sum of the warm per-query medians fell from
**19.754 s to 13.528 s**. Other Java work was visible throughout the first run
(516) and absent from the samples in the repeat (524). The runs show how much
timings can vary with an unchanged binary. They cannot separate host contention,
native-store cache state or the effect of a particular optimization.

[Original 105](upstream105.tsv) · [RDF4J 18](extension18.tsv) · [Process samples by phase](phases.tsv) ·
[Multilingual diagnostics](#multilingual-diagnostics) · [Reproduction](#reproduction)

## Startup and memory

Each fresh JVM opened a closed [format-10 store](../../format-10-load.md) with
7,919,157,949 statements. Independent fresh mappings found **zero resident pages**
among 6,058,897 16 KiB pages in the checkpoint payload, descriptor, posting
payload, posting descriptor and redo file immediately before each launch.
“Cold” applies to those five files. The dictionary, triple files and storage
device caches had no equivalent precondition.

| Measure | 516 | 524 |
| --- | ---: | ---: |
| Engine restore, s | 113.842 | 94.903 |
| JVM launch to ready, s | 119.492 | 99.863 |
| Ready to first request dispatch, ms | 18.858 | 4.759 |
| Launch through first complete query response, s | 119.682 | 99.960 |
| Startup CPU, s | 99.712 | 88.098 |
| Startup reads, GiB | 92.462 | 92.481 |
| Startup page-ins | 5,622,102 | 5,622,568 |
| RSS near ready, GiB | 90.15 | 90.27 |
| Peak sampled RSS through the eight passes, GiB | 97.80 | 104.92 |
| Peak sampled macOS physical footprint, GiB | 4.79 | 4.78 |

Both opens restored projection and lexical state, including the separate posting
file, at revision zero. They reported 6,937,941 of 6,937,941 pages, zero replay
bytes and zero third-pass source visits. Readiness required publication and
a size check. The first SPARQL request was `date-day`. Its HTTP times were
147.913 and 74.139 ms. The launch-to-completion figures include client overhead.

Both JVMs shut down cleanly with exit code 0. The [five checkpoint file
hashes](checkpoint.tsv) from the shutdown receipts matched the repaired image
after each run. The four payload and descriptor files retained their identities.
Each close republished the 48-byte redo reference with identical contents.
These hashes cover the checkpoint files only. The receipts also confirmed a
matching native seal.

At publication both charged 33,734,224,544 bytes (31.417 GiB) against a shared
90 GiB allowance. Primary storage accounted for 16,523,524,840 bytes and native
projection for 4,271,730,688. The engine reported 12,696,626,184 lexical bytes.
These breakdowns overlap. The 25% charge for eligible unprotected mappings is
an accounting policy. RSS includes resident mapped pages and other process memory.
Neither the charge nor macOS physical footprint bounds resident memory.

## Query measurements

All four passes of the original 105 ran before all four passes of the separate
18. **First** is each suite's pass 0. **Warm** takes each query's median of
passes 1, 2 and 3, then weights each query once. The tables summarize those
values across query names. Percentiles use nearest rank, so p95 and p99 both
equal the maximum for 18 queries. These tails describe variation across queries.
Three repeats per name cannot establish a per-query service percentile.

| Suite | Run | Pass | Sum (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) | p99 (ms) | Max (ms) |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 105 | 516 | First | 76.209 | 725.797 | 63.502 | 53.645 | 983.420 | 14481.004 | 28947.865 |
| 105 | 524 | First | 49.474 | 471.180 | 37.461 | 39.959 | 463.310 | 11402.435 | 22300.705 |
| 105 | 516 | Warm | 19.754 | 188.136 | 22.283 | 8.650 | 325.477 | 5660.147 | 5987.863 |
| 105 | 524 | Warm | 13.528 | 128.838 | 14.246 | 7.648 | 205.494 | 3661.852 | 4481.185 |
| 18 | 516 | First | 40.105 | 2228.047 | 166.534 | 160.374 | 15674.793 | 15674.793 | 15674.793 |
| 18 | 524 | First | 21.848 | 1213.784 | 123.797 | 138.468 | 8049.397 | 8049.397 | 8049.397 |
| 18 | 516 | Warm | 1.764 | 98.006 | 44.014 | 97.062 | 288.937 | 288.937 | 288.937 |
| 18 | 524 | Warm | 1.547 | 85.967 | 35.102 | 89.838 | 273.772 | 273.772 | 273.772 |

Run 524 took less time on 100/105 first and 103/105 warm requests, with
geometric time ratios of 0.590 and 0.639 relative to 516. The corresponding
extension results were 15/18 and 18/18, ratios 0.743 and 0.798. The actual
upstream repeat pass sums were 24.338, 19.478 and 18.850 s on 516, then
16.224, 13.582 and 13.530 s on 524.

| Query | Result | 516 first / warm (ms) | 524 first / warm (ms) |
| --- | ---: | ---: | ---: |
| `result-size-large` | 1M rows | 14481.004 / 618.847 | 11402.435 / 478.915 |
| `result-size-xlarge` | 10M rows | 28947.865 / 5987.863 | 22300.705 / 4481.185 |
| `multicolumn-join-large` | 1 row | 9369.603 / 5660.147 | 4309.048 / 3661.852 |
| 01 folded `helmet` SELECT | 8,740 rows | 10105.072 / 140.906 | 3146.048 / 130.208 |
| 04 folded `helmet` LIMIT 25 | 25 rows | 6.658 / 5.786 | 4.862 / 3.628 |
| 08 folded `helmet` COUNT | 8,740 | 120.257 / 120.263 | 112.007 / 110.060 |
| 11 `com` in company labels | 6,119 | 15674.793 / 278.924 | 7934.304 / 184.132 |
| 12 folded `university of` | 115,817 | 11195.660 / 288.937 | 8049.397 / 273.772 |
| 14 `東京` | 11,804 | 601.095 / 79.424 | 546.019 / 73.463 |

The two large exports consumed 33.703 s of the 49.474 s first pass in 524.
The 10M response started in 3.155 ms and finished in 22.301 s. Excluding just
these exports leaves 32.780 s first and 13.148 s warm in 516, then 15.771 s
and 8.568 s in 524. In the extension, 01, 11 and 12 consumed 19.130 s of
21.848 s first in 524. The first byte for 01 arrived at 524.508 ms in 516
and 117.686 ms in 524. The LIMIT and COUNT queries followed the full SELECT.

### Context for comparisons

The [previous checkpoint starts](../checkpoint-f66eceaf/README.md) recorded
12.843 s and 13.083 s upstream warm. Run 524 was 5.33% and 3.40% slower on
this measure. The earlier binary, posting coverage and evicted files differed.

The [published Fluree 5.0.1 comparison](../../README.md) gives 444.024 s summed
medians and a 148.128 ms geometric mean on the original 105. RDF4J's warm medians
were lower on 73 and 76 of the 105 names. The [reference times](../../comparison.tsv)
come from a May 2026 snapshot of 8,180,602,084 triples on an AWS r7a.16xlarge
with 64 AMD EPYC cores, 512 GB RAM and Ubuntu 24.04. The hardware, data, selectivity
and request schedule differ. No cross-engine answer parity or controlled speedup
can be inferred. The extension and diagnostics have no Fluree comparison.

### Host activity

Across startup and the eight passes, other Java processes used at least 10% of
one core in 33/33 samples for 516 and 0/24 for 524. Samples were roughly ten
seconds apart. Each run had one sample in a gap between the phases listed in
the table. Other processes remained active, including Spotlight indexing
during the 1M export. Server process readings were about one second apart.

| Phase | 516 GiB read / page-ins | 524 GiB read / page-ins |
| --- | ---: | ---: |
| 105 first | 13.581 / 654,275 | 5.085 / 261,408 |
| 105 three repeats | 0.391 / 23,929 | 0 / 0 |
| 18 first | 21.106 / 864,928 | 13.536 / 735,211 |
| 18 three repeats | 0.061 / 3,242 | 0.049 / 3,047 |

[Phase data](phases.tsv) reports cumulative process counter changes across
each interval, including gaps. The nearest samples estimate the boundaries.
Inner and outer pairs bracket reads in bytes and page-ins where available.
Adjacent outer intervals can overlap. Blank fields lack a measurement.
The three upstream repeats used 335.812 vs 359.378 CPU seconds even as summed
HTTP time dropped from 62.665 to 43.336 s. Counters include concurrent server
work and cannot identify individual dictionary reads or prove the cause.

## Multilingual diagnostics

After the eight timed passes, 524 ran 235 unrestricted label searches. Each
requested up to 25 rows without ordering. All returned HTTP 200, yet 55 bodies
were incomplete. Each of those 55 had a corresponding server interruption on
the dispatch thread. The 180 complete answers included 119 positives and 61
empty results. Every returned binding satisfied the requested condition. An
empty result alone cannot prove absence. The [case table](searches.tsv) includes
elapsed time through interruption, with a dash for unavailable row counts.

The comparator here is the [earlier unrestricted screen](../contains/labels.tsv)
on `f66eceaff4`. Run 516 supplied the separate fixed-subject checks. The same
235 request texts and deadlines were used in the previous and current unrestricted
screens. The deadlines were 50 s for 6 requests, 12 s for 66 and 5 s for 163.
Classify short needles first, then distinguish all-ASCII, all-non-ASCII and mixed
strings by Unicode code point. The groups describe the selected cases, including
repeated strings, without weighting by real-world frequency.

| Needle group | Cases | Previous complete | 524 complete | Newly completed | Newly interrupted | Complete empty on 524 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| One or two code points | 28 | 21 | 21 | 0 | 0 | 0 |
| ASCII only, three or more | 69 | 51 | 52 | 5 | 4 | 9 |
| Non-ASCII only, three or more | 67 | 41 | 45 | 7 | 3 | 17 |
| Mixed, three or more | 71 | 38 | 62 | 26 | 2 | 35 |
| All | 235 | 151 | 180 | 38 | 9 | 61 |

Folded `tromsø` returned 25 rows in 46.445 ms. Raw `Tromsø` took 13.131 ms.
Composed `café` in `accent-composed` returned 25 rows in 55.032 ms while the
corresponding decomposed spelling timed out at 12 s. The mixed-script
`øЖ東م2026` returned zero rows in 76.195 ms. Raw `ホテル` completed in the
earlier screen and timed out here. Of the interruptions, 53 had a batch dispatch
record and two lacked a strategy record. A missing record leaves the route unknown.
The screens differed in previous requests, software and cache state.

### Separate 22-second diagnostic retries on 524

The same JVM later repeated only the 55 interrupted requests, in their original
order. All 55 query texts matched the original bytes. The [retry table](retries-22s.tsv)
includes each request digest. Each request kept LIMIT 25. The server deadline changed to
22 seconds, a shorter allowance for the two cases originally given 50 seconds.

| Original deadline | Retried | Completed | Interrupted |
| --- | ---: | ---: | ---: |
| 5 s | 36 | 14 | 22 |
| 12 s | 17 | 2 | 15 |
| 50 s | 2 | 0 | 2 |
| All | 55 | 16 | 39 |

Fifteen responses returned 25 rows. The 24 rows from `e117-repeat` matched the
previous response byte for byte and agreed with a separate archived COUNT of 24.
All 399 returned bindings satisfied the filters. The other 39 requests returned
HTTP 200 with incomplete bodies and a matching server interruption on the same
dispatch thread.

Four retries completed within their original time allowance, including `ホテル`
in 11.410 s. Earlier work and cache state could affect these observations. The
retries leave the initial **180/235** completion result unchanged and are
excluded from the scored suites and the original deadline results.

### Independent checks on 516

* The [235 fixed-subject searches](searches.tsv) returned 14,980 bindings across
  55 nonempty results. All 235 bags matched a local filter of [26,452 unfiltered
  bindings from 110 subjects](../contains/subjects.rq), including duplicate counts
  and language tags. Folded cases used whole-string Python lowercasing without
  normalization. This checks the observed corpus.
* All [434 language-tag counts](languages.tsv), including 48 tags with subtags,
  matched a local count of compatible labels. The sum was 689. Both fixed-subject
  panels used 10 s deadlines. These 434 tags come from the fixture. The 197 groups
  in extension query 15 instead cover every folded `helmet` match on the store.
* In [56 known-positive held-out searches](held-out.tsv), 51 finished in 3 s
  each, compared with 41 previously. Eleven newly completed and one newly timed
  out. For each result shorter than 25 rows, the source binding had to be present.
  All five unfinished requests had matching server interruptions. The held-out
  results include only the initial 3-second attempts.
* [Focused searches](focus.tsv) used `norwegian` for folded `tromsø`,
  `e016-nord` for raw `Tromsø` and `helmet` for folded `helmet`. `first25` is a
  slice. `first` and `repeat` are unbounded projections and their bags matched.
  The corresponding counts were 3,027, 3,004 and 8,740. First binding means the
  first complete JSON binding visible to the client. Separate telemetry identified
  nested-loop lexical candidates for all three projections. This does not establish
  the route of a timed request. Two passes of [33 identifier controls](../contains/identifiers.tsv)
  also matched the archived bags.

To reproduce the panels, join by `name` with [cases](../contains/cases.tsv)
or [held-out inputs](../contains/held-out.tsv), and by `tag` with
[language inputs](../contains/languages.tsv). Use the [request generator and
validation method](../contains/README.md#replay-a-query). These panels use JSON
responses with the elapsed time measured through body consumption. The identifier
controls use TSV. None contribute to the 105 or 18 scores.

## Reproduction

The [host and dataset](../../README.md) were an Apple M3 Max with 16 available
cores, 128 GiB unified memory, APFS and macOS 26.7.2. The two starts used
Zulu 27.0.1.1.1+1, G1 and Java 25 bytecode. The build used RDF4J 6.2.0-SNAPSHOT
at `c20f11a1edc26f75de1e5071d9db1a44e9797320` with static Workbench assets
from `b946e73c086b7922f6a517aa39b1f476fc7a8dec`. The boot archive and embedded
LMDB JAR contained the same 3,673 verified LMDB classes in both runs.

| Artifact | SHA-256 |
| --- | --- |
| Server boot JAR | `a8131f295d40fe87e0a54e9cd8429bb0fdb97f48850993f462bf805aaf42fa34` |
| Embedded LMDB JAR | `7bb7f8d8872a1f998a9feaadf6786d3ae61dee1939350a11c1bd476dd4558928` |
| LMDB class digest list | `31e6a2e6ac54e14433c5891125c1b8d4844a13f2bfb07df8437064b0a6a4fa04` |

Use the [original format-10 import](../../format-10-load.md#reproduction)
with SPOC/POSC, full native adjacency in PREFER mode, build on start, no value
overlay and a shared limit of 96,636,764,160 bytes. Keep the native file identities
fixed. Start from the [f66eceaff4 checkpoint](../checkpoint-f66eceaf/README.md#reproduction).
Before measuring restores, reopen that base with the following reader settings,
allow the posting repair to finish and save, then close cleanly. The preparatory
process took 1,133.279 s from launch to its ready signal, including work over
1,088,844,161 keys and a 20.528 s posting save. Its cost is separate from each
restart. The reader used checkpoint format 4.

```text
-Xmx16g -XX:MaxDirectMemorySize=94g
--enable-native-access=ALL-UNNAMED --add-modules=jdk.incubator.vector
-Drdf4j.lmdb.directAdjacency.mappedPageChargePercent=25
-Drdf4j.lmdb.directAdjacency.snapshot.minFreeBytes=274877906944
-Drdf4j.lmdb.directAdjacency.snapshot.requireRestore=true
-Drdf4j.lmdb.adjacency.lexicalWorkers=12
-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true
-Drdf4j.lmdb.adjacency.unicodePostings=true
-Drdf4j.lmdb.adjacency.featureFirstPostings=false
-Drdf4j.lmdb.adjacency.digitPostings=false
-Drdf4j.lmdb.janinoCodegen.enabled=true
-Drdf4j.lmdb.kernelInterpreter.enabled=false
```

Before each start, evict the five closed checkpoint files, remap independently
and verify zero residency. Run serial HTTP/1.1 SPARQL POST requests over
loopback, with 300 s deadlines and TSV responses except for ASK in JSON.
Use [upstream manifest order](../../inputs.sha256), dropping lines beginning
with `#`, joining the rest with one space and appending a trailing space.
Send the [extension queries](../inputs.sha256) as stored. Record curl
`time_total` through body consumption and `time_starttransfer` for the first byte.
The timing TSVs give the first byte on pass 0, all four total durations in ms,
and the median of p1–p3. Totals exclude launch, hashing and dispatch gaps.

All 984 requests in the two scored suites completed and matched the archived build and restore references
by body digest and size. Both sessions agreed on request hashes and row counts.
The 144 extension responses also passed bag and query-specific checks, including
the ASK boolean and the unordered slice. These comparisons establish repeatability
against the archived answers. They provide no independent SPARQL oracle for every
query.

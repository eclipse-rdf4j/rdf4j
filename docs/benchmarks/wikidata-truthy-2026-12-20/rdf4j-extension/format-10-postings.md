# Format-10 Truthy label and identifier postings

25 December 2026

A search for `08020` in a 10% sample of Wikidata catalog codes left **331 of
2,877,440 object IDs** to check when digit postings were enabled. Of those
331 IDs, 257 matched and 74 had no classification. A later change intersected
two digit lists for longer searches. For `123456` it reduced the verification
set from 389 IDs to 134 while retaining all 60 matches.

These are component measurements on a format-10 LMDB import of the
[Wikidata Truthy dataset](../README.md). They measure candidate counts and
memory charged to the indexes. **No query speedup was measured.** These probes
are separate from the [RDF4J extension queries](README.md) and the 105-query
SPARQLoscope score. Digit postings remain opt-in through
`-Drdf4j.lmdb.adjacency.digitPostings=true`.

## What a candidate means

A posting lists object IDs associated with a feature such as a five-digit
substring. A candidate still needs the original filter. For example, two
required substrings may occur in the wrong order. IDs without adequate
coverage must also reach verification. When the index declines a probe, the
entire sample remains eligible for that strategy.

An ID can occur in several statements. The replays grouped complete object
runs in predicate–object–subject–context order and used the number of
statements in each run as its weight. Java checked that each emitted ID
belonged to the sample, appeared only once per probe and that the candidates
plus uncovered IDs included every true match. An independent Python scan
checked sample membership, exact hit counts and weighted answers.

## First-use label searches

The full label scan found 695,154,989 distinct object IDs in 741,215,281
statements. The replay took the first 69,515 or 695,155 complete IDs in each
of 100 equal-rank ranges. The smaller sample was nested in the larger one.

| Sample | Object IDs | Statements | Queries with a usable anchor | Queries requiring fallback |
| --- | ---: | ---: | ---: | ---: |
| 1% | 6,951,500 | 7,405,149 | 14 | 5 |
| 10% | 69,515,500 | 74,270,839 | 14 | 5 |

Both builds opened each of the 19 searches once without a learned result.
All 76 checks agreed with the reference, including ordered digests of matching
ID and weight pairs. The following 10% results held for both builds.

| Lowercase substring | Candidate IDs | Matching IDs | Matching statements |
| --- | ---: | ---: | ---: |
| `helmet` | 3,272 | 787 | 803 |
| `helme` | 3,272 | 3,136 | 3,319 |
| `university of` | 7,373 | 7,320 | 7,410 |
| `electroencephalography` | 1,126 | 1,126 | 1,136 |
| `東京` | 603 | 527 | 532 |
| `東京都` | 123 | 122 | 122 |
| 17 consecutive `z` characters | 13 | 0 | 0 |

At the selected sampling threshold, `university`, `new york`, `ation`,
`london` and `the united states` had no usable anchor. For example, `ation`
still had 3,206,646 matching IDs at 10%. Other query strategies could prune
those searches.

Deduplicating repeated anchor events during construction reduced storage
without changing observed candidate counts or weights. Candidate identities
and order were not compared across builds. The arrows run from
`27e3b19538` to `e7d4ffa9d5`. All charges returned to zero after close.

| Sample | Posting events | Published bytes | Peak charged bytes |
| --- | ---: | ---: | ---: |
| 1% | 5,680,845 → 5,642,459 | 23,618,968 → 23,577,812 | 24,939,088 → 24,911,796 |
| 10% | 54,375,014 → 54,028,195 | 191,385,932 → 190,398,508 | 195,254,552 → 194,194,208 |

## Digit postings and storage costs

For each of six properties, the replay selected rotating 128-ID stripes
within groups of 12,800 IDs. It checked nested 1% and 10% samples with all
classifiable literals available, then with first hits and periodic positions
withheld. Each build covered 648 configurations and 11,016 probes, including
smaller simulated domains and memory pressure. No sampled match was lost and
all charges were refunded.

The next two tables use the 10% sample, the actual property populations for
admission, four logical workers, 256 MiB available per property and no
deliberately withheld literals. In the first table, extra bytes are the
difference between the two option settings on `27e3b19538`.

| Property and substring | IDs to verify with option off | IDs to verify with option on | Matching IDs | Extra retained bytes |
| --- | ---: | ---: | ---: | ---: |
| P217 inventory number, `0824` | 152,960 | 129 | 40 | 1,482,144 |
| P528 catalog code, `08020` | 2,877,440 | 331 | 257 | 82,126,464 |
| P496 ORCID, `-7773-` | 190,976 | 44 | 18 | 3,134,715 |

All three declined with 2 MiB available. P528 used five-digit keys, so the
four-digit probe `0824` still required a scan. ISBN-13 (P212), ISBN-10
(P957) and ISSN (P236) fell below the minimum population for digit lists.
Common strings can also exceed the list limit. For P496, `0000` matched
187,712 of 190,976 IDs at 10%, exceeding the 131,072-event limit.

The next table gives **total retained bytes with the option on**. The first
change packed overflow offsets using low bits shared by every ID. The second
encoded gaps between aligned core literal IDs while allowing mixed datatypes.
All three builds agreed on sampled inputs, reference answers, stream counts
and candidate counts.

| Property | Before packing, `e7d4ffa9d5` | Overflow offsets, `afaf65f9bf` | Offsets and gaps, `850685a646` |
| --- | ---: | ---: | ---: |
| P217 | 1,487,624 | 1,487,624 | 1,417,736 |
| P528 | 116,736,902 | 116,736,902 | 104,991,494 |
| P496 | 3,140,195 | 2,763,173 | 2,483,621 |

## Intersecting two digit lists

Revision `d6a1faa95e` can intersect the two smallest distinct required digit
lists when the second has at most twice as many entries as the first and both
decodes fit the existing limit. It still verifies the full substring.

The expanded 36-probe matrix produced 23,328 checks per build. Of these,
1,364 left fewer IDs to verify, all with digit postings enabled. The other
counts were unchanged. Both builds agreed on sample digests, reference
answers, stream receipts and charged index bytes. The matrix repeats probes
across configurations, so the 1,364 reductions do not represent distinct
user queries.

| Sample | Fewer IDs to verify with full literal coverage | Fewer IDs to verify with selected literals withheld |
| --- | ---: | ---: |
| 1% | 339 of 5,832 probes | 338 of 5,832 probes |
| 10% | 361 of 5,832 probes | 326 of 5,832 probes |

Examples use the same 10% conditions as the digit storage tables. Counts
include every uncovered ID. For `08020-00317`, the intersection excluded
all classified P528 objects, leaving the 74 unclassified IDs to verify.

| Property and substring | Before intersection | After intersection | Matching IDs |
| --- | ---: | ---: | ---: |
| P528, `123456` | 389 | 134 | 60 |
| P528, `080201` | 215 | 93 | 19 |
| P528, `08020-00317` | 331 | 74 | 0 |
| P217, `1234/0824` | 128 | 89 | 0 |
| P496, `0421-7194` | 36 | 6 | 0 |

## When numeric and label postings compete

This experiment deliberately introduced memory pressure **after** building
the P528 catalogue-code index. It isolates the cost of admitting one index
before another. The test called the worker implementations directly and
bypassed the coordinator's decision about which indexes to build.

At revision `850685a646`, each replay charged a placeholder to the shared
90 GiB adjacency account, leaving 2 GiB for P528. With the published P528
index pinned, the harness increased the placeholder to leave either 1 GiB
or a smaller amount for P528 and labels combined. The constrained amount
was the midpoint, rounded down, between two observed peaks in the 1 GiB
runs. The upper endpoint was the peak with digits enabled. The lower
endpoint was the larger of the peak with digits disabled and the retained
P528 index size with digits enabled. The placeholder consumed accounting capacity only.

The replay used one or four logical workers, run sequentially. Label workers
received contiguous slices. P528 workers alternated every 1,024 IDs.
The replay used native lexical postings and the default alphabet, with
feature-first layout and successor bits disabled. Sampling thresholds
were 1,607/65,536 for labels and 41,793/65,536 for P528. P528 used a
3,145,729-key text threshold and the original 28,774,662-key domain size for admission.
Each configuration checked the same 19 label and 17 catalogue searches.
A fallback counts every sampled ID as requiring verification.

All 576 probes agreed with the reference. In each 1 GiB control, 14 of
19 label queries used an anchor with digits either on or off. The table
shows the constrained runs. Counts run from digits disabled to enabled.

| Sample | Workers | Shared bytes available | Usable label anchors | IDs to check for `helmet` | IDs to check for `08020` |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1% | 1 | 43,351,802 | 14 → 11 | 308 → 308 | 287,744 → 108 |
| 1% | 4 | 45,866,018 | 14 → 0 | 308 → 6,951,500 | 287,744 → 108 |
| 10% | 1 | 269,400,662 | 14 → 0 | 3,272 → 69,515,500 | 2,877,440 → 331 |
| 10% | 4 | 263,995,174 | 14 → 0 | 3,272 → 69,515,500 | 2,877,440 → 331 |

In the 1% four-worker case, enabling digits left 27,157,262 bytes charged
to P528. Only 18,708,756 bytes remained for the label build, whose peak
without this pressure was 24,911,796 bytes. The worker merge discarded
all anchor buckets. The 10% single-worker case retained 46,384,869 events,
but the `helmet` bucket was incomplete. Two other buckets reached the
frequency limit even in the 1 GiB single-worker control. Neither of those
two saturated buckets affected the 19 control searches.

All charges returned to zero. The experiment shows how competing indexes
can change coverage. It does not measure the incidence of this problem
in a full build. The later coordinator change in `c66175d769` checks the
forecast for other eligible domains before admitting optional digits.
The table predates that change.

## Replaying the admission decision

At `57bd7b2e8a`, the coordinator protected the label index in all four
constrained cases. The cost was more verification for searches on P528.
The table sums IDs to verify across 19 label searches and 17 catalogue
searches. Each row compares enabling digit postings unconditionally with
following the coordinator’s decision. An ID can appear in multiple searches.

| Sample | Logical workers | Shared space | Digit decision | Label checks saved | Extra P528 checks |
| --- | ---: | ---: | --- | ---: | ---: |
| 1% | 1 | 43,351,802 B | Decline | 20,854,409 | 2,013,490 |
| 1% | 4 | 45,866,018 B | Decline | 97,317,303 | 2,013,490 |
| 10% | 1 | 269,400,662 B | Decline | 973,179,238 | 20,139,757 |
| 10% | 4 | 263,995,174 B | Decline | 973,179,238 | 20,139,757 |
| 1% | 1 and 4 | 1 GiB each | Admit | 0 | 0 |
| 10% | 1 and 4 | 1 GiB each | Decline | 0 | 20,139,757 |

At 10% under pressure, the policy brought `helmet` down from 69,515,500 IDs
to 3,272 for either worker count. It raised `08020` from 331 to 2,877,440.
With 1 GiB available the 10% decision was too conservative for this replay.
Both indexes fit at 295,523,894 bytes peak with one worker and 299,185,702
with four. The coordinator forecasts 64 bytes for each competing key before
sampling, so 69,515,500 label keys alone put that estimate above 4 GiB.
The replay sampled fingerprints at the fixed rates described above.

The admission probes ran the real coordinator on small physical fixtures
with the sampled populations supplied as domain sizes. The probes tested
the digit switch both ways, a standalone domain, and competition. A separate
worker replay used the actual sampled IDs, kept the earlier memory limits
and applied each decision. All 24 cells checked both panels against their
oracles, including multiplicities, for 864 query checks. The policy arm
matched its corresponding digits-on or digits-off replay exactly. All
charges returned to zero. The comparison used Temurin 25.0.1, four visible
processors, 4 GiB heap and 6 GiB direct memory. The LMDB jar SHA-256 was
`66f473174a99a70400f946a75b3ed6a8b12c48b90d5c1b86786d89e026863eee`.

The work counts depend on search frequency and which predicates compete.
They cannot predict elapsed time, physical reads or how much memory a full
parallel coordinator build will retain. The original default keeps optional
digit postings disabled.

## Build identity and interpretation

The measured intersection baseline was `tested277.jar` at `850685a646`.
The intervening `tested279.jar` was checked separately. Its 3,568 LMDB
classes matched the frozen class manifest for the regex change at
`c971bd3c00`. Comparing all class files
between those two jars found changes only in `LmdbNativeExpressionCompiler`
and its `$1` and `$StoredString` classes. The component replay bypassed that
compiler. The measured comparison used the same 134 other input hashes.
The following SHA-256 digests identify the frozen LMDB jars.

| Revision | JAR SHA-256 |
| --- | --- |
| `27e3b19538` | `691abe225f78f06d1c95dc93eefc17f60dd9284dfc83d55baac2f9462d3719b2` |
| `e7d4ffa9d5` | `1b21c72cb3d2e7a509320625cd7eb55be875eabdc0710e68eec02a40bb2d0bdf` |
| `afaf65f9bf` | `061e1cd27c47e86ee9cdd66eab2189c5ac9d59b1f54cd8f3599706024380a365` |
| `850685a646` | `6fa1cccb7bc40adcd8dbe0ffefa0bbd54b4a57901e21ba442b8cae239366661f` |
| `c971bd3c00` (class comparison only) | `3aafbdfe1322b4a17330fd7d57cacb4da79617a24717aaccdf4011fc16b5b36e` |
| `d6a1faa95e` | `89c3a505dec0626ffb3d39c0c3c13ca81229dd3a315dde7d52fc34d1ae17c23b` |

The replays used JDK 25, four visible processors, 4 GiB heap and a 6 GiB
direct memory limit. The label experiment used native postings, four logical
workers, a fixed anchor threshold of 1,607/65,536 and an isolated 90 GiB
account. Both builds read the same decoded labels. The digit experiments
used heap postings and one, two or four logical workers with separate
per-property budgets. Their admission model covered six properties only.

Deterministic ranges can reflect local ID clustering. Logical workers ran
sequentially. Charged index bytes exclude verifier arrays and other process
memory. These measurements cannot establish full-store admission, concurrent
reader behavior, disk reads, query latency or a comparison between store
formats. They do not justify changing the default.

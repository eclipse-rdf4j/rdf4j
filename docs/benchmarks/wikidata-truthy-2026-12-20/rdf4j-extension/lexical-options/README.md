# Substring access under memory pressure

The [lowercase mask experiment](lowercase-masks.md) separates fallback page
rejection from the work done by the posting cursor. On the 10% whole-subject
sample, the masks could skip 7.28% of label pages for `helmet`. The selected
posting route needed to verify only 893 of 72.7 million object IDs.

The [write and fold comparison](write-fold/README.md) follows 9,600 graph edits
through pinned readers, consolidation and checkpoint recovery. Six of 24 JVMs
changed the amount of work done during the run. The tables include those cases
and the memory cost of the added postings.

The [Unicode substring study](unicode-precision.md) compares fingerprint width, the
number of object IDs represented by a posting and longer anchors. For `helmet` on a
10% label replay, two five-character windows eliminated only 26 more candidates than
four trigrams, yet reduced the list entries consulted from 1,653,088 to 3,742.
The study separates traversal work from verification and physical page reads.

The [precision and locality check](precision-locality.md) shows how dictionary
placement can reverse which refinement saves more page visits per extra KiB.

The [contextual postings comparison](contextual-postings.md) tests shared
successor sets on 5,944 sampled terms. Sharing saved 6.44% of encoded space,
but direct four-grams read fewer list bytes with the outer keys already decoded.
At half the reference budget, one extra block on P214 accounted for all the
candidate checks that sharing avoided.

The [whole-subject sample tools](sample-cache/README.md) verify the nested 1% and 10% Truthy
inputs. On APFS they can prepare a disposable copy of a matching pre-adjacency store for
each trial. Use a fresh import when measuring the loader.

The [clean restart comparison](checkpoint-readiness.md) includes six matched pairs on
these two samples, with separate results for fresh imports and reuse of verified seeds.
Each restart uses the original files on which that checkpoint was created. Cloning a
store changes file identities, so create the checkpoint **after** cloning the seed.

Keep each completed checkpoint with its original repository until a checkpoint format
change makes it incompatible. Use the [reuse checks](checkpoint-reuse.md) to confirm
that the next session restored the same image and skipped the adjacency scans.

The [structural build comparison](workspace-346.md) checks what happens when
one more SPOC worker would displace every POSC worker. On two synthetic
fixtures the revised scheduler kept all twelve workers busy at the first
scan, with a lower initial reservation. The [10% Truthy index comparison](psoc-823b8a9f.md)
measured a different revision.

The [twelve-worker pressure replay](digit-pressure/README.md) tests whether optional
four-digit postings displace label searches. The later build preserved the work
of all 19 label probes with digits enabled. In the mixed 10% identifier sample,
the `08020` search on P528 verified 331 candidates for 257 hits. The label
population stayed at 1% throughout this experiment.

The [enabled-first run](feature-first-06e42de7.md) and
[control-first run](feature-first-46b2d642.md) each cover 564 matched requests per process
on the same format-10 store. Compare the two layouts within each run, since the two
experiments used different revisions.

See the [two- and four-worker comparison](worker-comparison.md) for the matched server configurations, output differences and the completed two-worker run. Both historical runs exposed eight processors. The [structural scaling and lexical retirement measurements](structural-scaling.md) expose all 16 processors to the JVM and reserve four cores in the builder.

## What failed and what we know

The 25 December 2026 format-10 control at `ea5d75b4cc` used eight visible processors, four lexical workers, 16 GiB heap and a shared 90 GiB adjacency account. Optional digit postings were disabled. First-use lowercase `helmet` returned 8,740 rows in 248.820 s. The server process registered about 122 GiB of reads during the request. The original 105 queries and the RDF4J extension are separate workloads. This is a single request from an incomplete extension run.

The build installed all 6,706,873 eligible pages but reported 6,141,894 search budget refusals, zero search heap refusals and 2,003,102 incomplete buckets summed across indexes. Of these, 1,740,932 recorded refusal, 27 saturation, one both and 262,144 belonged to a discarded directory. Page completion does not establish posting coverage. The build retained 6,356,645,144 anchor bytes, including 1,418,334,388 bytes of unused array capacity. The counters do not identify the rejected key for an individual query.

There are two independent opportunities to prune the lookup.

* The ordinary `hel elm lme met` postings have millions of entries each. The current search at coverage 1,652/65,536 provides one ordinary batch of 4,096 IDs. Raising the bounded result array limit alone would leave the underlying storage problem.
* The longer sampled windows are `helme` and `elmet`. Their three-letter prefix hash scores are 1,203 and 7,080. Only the former passes this threshold. Its 18-bit posting can contain collisions or be incomplete. The same calculation gives **no** sampled five-letter window for `university`, `bergen`, or `london`. Other candidate sources, including phrase and longer features, have separate rules. A lower sampling rate can discard the only useful window, and raising it increases memory demand.

In a separate four-worker format-10 component replay on 69,515,500 sampled labels, the complete anchor returned 3,272 candidates, 787 exact IDs and 803 weighted rows. That fixture omitted competition from the full graph. It demonstrates why preserving coverage matters. It does not identify the cause of a scan in the full server.

## Alternatives and tests

| Design | Benefit and cost | Decision criterion |
|---|---|---|
| Compact mutable writers earlier, seal sparse tails, share equivalent logical domains across page cuts | Frees headroom without changing which features are requested. Compaction consumes bandwidth and transient space. | Compare worker widths, peak live bytes, aggregate slack, shared rows and coverage. Prove ID and weight equality separately. Keep page-specific metadata local. |
| Local completeness and sparse exceptions | One refusal only forces the affected extent to be verified. Needs rank translation, revision-aware fences and a safe budget for gaps. | Inject refusal before worker merge and publication. Require no lost IDs and preserve unrelated complete regions. Fall back more broadly if tracking gaps fails. |
| Sparse, run and dense postings by region | Tiny lists can be inline. Switch sorted 16-bit offsets to bitmap words around 4,096 per 65,536 positions. Runs can beat both. Directory and rank costs can dominate sparse features. | Use actual encoded bytes plus lookup and merge cost. Benchmark streaming above 4,096 separately from bounded arrays. See [Roaring](https://github.com/RoaringBitmap/RoaringFormatSpec) and [ClickHouse](https://clickhouse.com/blog/clickhouse-full-text-search-object-storage). |
| Frequency-selected grams and exceptions for rare characters or pairs | Covers previously unseen searches. Dense common grams still need an efficient representation. Sampling and dictionaries cost build time. | Test exact Unicode keys, whole-gram fingerprints and short selective subgrams under equal total memory. Keep a small demand-driven tier for repeats. Compare [n-gram selection research](https://arxiv.org/pdf/2504.12251). |
| Sparse variable-length grams, successors and selective positions | Extra discrimination for long needles with correlated grams. Positions multiply entries for repeated text. A three-letter search cannot mandate a fourth character. | Compare against simple intersections on long common prefixes, rare tails, repeated grams and short controls. See [Blackbird](https://github.blog/engineering/architecture-optimization/the-technology-behind-githubs-new-code-search/) and [Zoekt](https://github.com/sourcegraph/zoekt/blob/main/doc/design.md). |
| Block signatures or bit-sliced fingerprints | Compact rejection for uncovered areas. Saturation and false positives spread verification across dictionary pages. | Compare against spending the same bytes on exact postings. Record pages with any survivor. See [Doris](https://doris.apache.org/docs/4.x/table-design/index/ngram-bloomfilter-index/). |
| Choose the driving iterator at execution | Stream rare complete candidates, probe a dense set, or begin with a selective structural join. Skip disjoint ranges before reading offsets. | Compare actual candidate and page counts, first result, drain and cancellation with bound and unbound IDs. See [Lucene conjunctions](https://github.com/apache/lucene/blob/main/lucene/core/src/java/org/apache/lucene/search/ConjunctionDISI.java) and [REGSCAN](https://link.springer.com/article/10.1186/1471-2105-12-S2-S6). |
| Bounded local verification and learned results | Coalesce repeated ID reads and group by observed dictionary page proximity. Caching helps repeats only. Reordering can harm LIMIT. | Track distinct pages, transitions, physical reads and latency independently. Verify original values as in [Elasticsearch wildcard](https://www.elastic.co/blog/find-strings-within-strings-faster-with-the-new-elasticsearch-wildcard-field). |

All options must preserve the original SPARQL expression. For each necessary feature use possible matches **union uncovered positions** before intersecting. Union alternatives for OR. Never complement an approximate positive set. Distinguish exact truth, complete supersets and unknown. Keep raw, whole-string lowercase and regex transforms separate. A verified physical ID still has its subject, graph and weight. Protect old snapshots, supersede recycled IDs, include newly visible ones and remap retained membership on splits. Refuse before allocation when builders, publication, old readers and updates cannot fit together. No persistent string copy or extra lexical budget is assumed.

## Reproduce the pressure sensitivity experiment

Run `python3 -B compare.py` here. [work.tsv](work.tsv) contains the 24 aggregate rows used from the earlier format-9 resolution study (panels.tsv, discover and hold, aligned and mix). Each panel used twelve disjoint 65,536-ID bands and 120 searches per length, split between raw and lowercase. Query text came from neighboring ranges. These are two views of one corpus. The groups contain repeated needles. The comparison uses equal 6.5-byte/ID encoded budgets, excluding live builders, translation and auxiliary metadata.

Aligned uses exact keys and aligned regions. Mix combines different coordinates, short features, longer fingerprints and compressed entries. These are bundles of changes. Cost in lookup equivalents is materializations + page price × distinct payload-start pages per request + byte price × encoded posting bytes examined. This is a sensitivity model. Page price represents the incremental cost beyond a lookup. No measured cache miss rate is assumed.

| Workload weights for lengths 3/4/5/6/9/12 | Discovery break-even page price | Confirmation break-even page price |
|---|---:|---:|
| Equal | 3.55 | 149.67 |
| 15/1/1/1/1/1 | 15.39 | 56.27 |
| 1/1/1/5/6/6 | 0 | 440.15 |
| 0/1/1/1/1/1 | 0 | 704.51 |

At an illustrative one lookup per 64 posting bytes, mix wins above each break-even price. At a page price of 16, carrying the discovery winner to confirmation increases modeled cost by 23.90% on the balanced workload. Confirmation used 331,192 versus 364,178 page visits but 15,626,910 versus 12,562,928 lookups and 123,705,386 versus 3,833,198 encoded bytes. This uses the original reader. A separate range-clipping replay reduced the mix traversal to 19,654,608 bytes with identical candidates, moving the crossover to about 100.38. Test clipping before changing placement.

The historical full-label counts in the script describe 695,154,989 physical IDs. Four exact trigram lists intersected to 8,601 candidate IDs versus 8,457 true IDs, or 8,887 versus 8,740 weighted rows. Dense storage for just those four features would take 347,577,496 bytes, regional 16-bit offsets 37,619,592 bytes and an idealized Elias–Fano payload about 20,338,793 bytes. Two five-letter lists require only 78,054 offset bytes but cannot serve shorter needles. These figures exclude navigation, dictionaries, padding, build state and updates. They cannot be extrapolated to all features.

For a hypothetical collision-free `helme` list with 27,242 IDs and exactly one uncovered 65,536-ID region, a candidate upper bound is 92,778 IDs. Tracking one bit per region costs 1,326 bytes per feature before metadata. Allocating that for all 262,144 buckets would cost about 332 MiB per domain. Prefer sparse gap tracking and explicit broad fallback. The script varies extent size. This bound does not apply to a fingerprint without including collisions.

Prioritize useful coverage per peak byte, then tune traversal. Recheck on format-10 1% and 10% samples before full runs, with independent per-needle truth, equal useful coverage, first use and repeats, held-out negatives, commit and fold tails, pinned readers and actual shutdown refunds.

## Format-10 work replay on 25 December

The later replay used Zulu 27.0.1+9 with 16 available processors. It took consecutive ranks from the beginning of each of 100 strata, with 6,951,500 and 69,515,500 sampled label IDs. The small sample is contained in the large one. The input retains each ID's statement weight. Each search verifies candidates against whole-label lowercasing with the root locale. The 71 requests include repeated text. The first 19 have an independent Python check of IDs, weights and a digest. The others use a full-text reference in the replay. Both samples passed all 639 probes each. The temporary clone was removed and source metadata rechecked.

| Lowercase `helmet` | 1% candidate IDs | 10% candidate IDs |
|---|---:|---:|
| Page-level AND, 256 consecutive sampled ranks per artificial page | 238,592 | 2,274,048 |
| Rarest trigram in each region | 7,129 | 65,025 |
| Intersect all four exact trigrams | 87 | 813 |
| Intersect all four 18-bit trigram fingerprints | 87 | 813 |
| Intersect both five-character windows | 85 | 787 |
| True matching IDs | 85 | 787 |
| True matching statements | 85 | 803 |

The 10% exact trigram intersection inspected 1,653,088 list entries. The two longer lists inspected 3,742. Equal candidate counts for exact and hashed trigrams on this needle do not imply collision-free hashes. These are work counts for selected features. They do not establish the cost of retaining every feature or the query time at full scale. The artificial pages cannot establish physical dictionary reads. Local receipts are in `logs/helmet-frequencies/rethink293/live294/` with per-request `report.tsv`, sample manifests, command lines and both oracle logs.

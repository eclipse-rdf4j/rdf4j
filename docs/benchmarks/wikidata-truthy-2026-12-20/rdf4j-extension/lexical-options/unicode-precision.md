# Unicode substring precision and posting work

[Substring access under memory pressure](README.md) · 26 December 2026

Two choices determine how many labels a substring search must verify. A fingerprint can combine unrelated character sequences. A posting can also stand for a whole bin of nearby label IDs. Reducing either source of uncertainty costs space. **The useful choice depends on how surviving IDs share dictionary pages and how much of each posting must be read.**

## What the 10% label replay measured

The [25 December format-10 replay](README.md#format-10-work-replay-on-25-december) took 695,155 consecutive label IDs at the start of each of 100 equal strata over 695,154,989 IDs. It preserved the statement count of every sampled ID. On Zulu 27.0.1+9, it lowercased whole labels with the root locale and built membership bitsets for the requested overlapping Unicode scalar windows. Each region held up to 65,536 sampled ranks. The intersection started with the least populated list in that region and continued in feature order until empty.

| Search for `helmet` on 69,515,500 IDs | Lists consulted | Entries in those lists | Candidate IDs | Candidate statements |
|---|---:|---:|---:|---:|
| Four exact trigrams | 3,288 | 1,653,088 | 813 | 829 |
| Four 18-bit trigram fingerprints | 3,293 | 1,653,265 | 813 | 829 |
| Two exact five-scalar windows | 1,488 | 3,742 | 787 | 803 |

Both trigram variants retained 813 candidate IDs representing 829 statements. An independent truth mask found 787 matching IDs and 803 matching statements. The five-scalar intersection retained exactly those positives. The count of consulted entries fell by a factor of 442. It sums the cardinalities of the lists used in intersections and excludes the scans that selected the first list. It cannot give decoded bytes, CPU cost or the memory needed to index every possible window. The main difference here was how much work preceded verification.

A separate 23 December prototype attached successor information to postings. Its retained 10% traces contain ordered ID lists and verification weights for 14 supported requests out of 19, including seven related variants. Across those requests, each increase in width produced a subset with the same positive IDs and weights, totaling 16,939 ID hits and 17,548 statement matches. The replay checked 42 streams against their recorded weights. The archive lacks the original strings for a fresh truth scan.

| Successor bits | Candidates across 14 requests | Retained charge B | Charged peak B | `helmet` candidates | `helmet` payload start pages |
|---|---:|---:|---:|---:|---:|
| 0 | 37,762 | 168,670,272 | 322,105,988 | 3,272 | 2,092 |
| 3 | 20,816 | 188,936,166 | 348,914,773 | 1,031 | 875 |
| 5 | 18,686 | 202,398,735 | 365,466,879 | 787 | 701 |

Only `helmet` had recorded dictionary page measurements. Forward and reversed trials agreed on distinct 16 KiB pages containing payload starts. Assigning the entire retained increment to that request gives 62.97 fewer pages per additional MiB for the first three bits and 13.55 for the next two. These counts exclude payload continuations and cannot establish physical reads. The two December experiments used different representations. Their counters cannot be combined into a cost per page.

## Separating rank precision from hash precision

The remaining experiments used **clustered prefixes** of the [10% whole-subject sample](sample-cache/README.md). Read complete N-Triples lines, decode escapes and assign ranks to distinct RDFS label pairs in first-seen order, retaining the language spelling and statement weight. The first 4 MiB decompressed yielded 7,885 ranks, 372 tags and 3,146 non-ASCII terms. Every weight was one. Early subjects have many translations. This order does not reconstruct LMDB placement.

For each query, count distinct pages among candidate ranks, then sum over queries. The adjacent model assigns rank `i` to page `floor(i/64)`. The scattered model first sorts all ranks by `D(i,301)` and uses their new positions. Each model has the same page capacities. Neither simulates cache misses.

Pack three scalars as `g = (x << 42) | (y << 21) | z`. Use unsigned 64-bit arithmetic, logical shifts and wraparound.

```text
F(x)
    x = (x xor (x >> 30)) * 0xbf58476d1ce4e5b9
    x = (x xor (x >> 27)) * 0x94d049bb133111eb
    return x xor (x >> 31)
D(g,s) = F(g + s + 0x9e3779b97f4a7c15)
```

The format-10 replay above used the low 18 bits of `F(g)`. The prefix experiments used nested **high** bits of `D(g,s)` with seeds 93 and 4701. Within a seed, refine 12, 16, 18, 20, 24 and 32 bits through to the exact 63-bit key. Independently refine bin widths of 256, 64, 16, 4 and 1 rank. Emit each feature and bin pair once. Intersect distinct posting lists rarest first, stop at empty, expand surviving bins and verify every candidate against a full scalar substring scan. Clip the final bin.

With a fixed 16-byte descriptor and two bytes per bin, the 130-query lowercase panel passed 9,100 oracle checks and 15,080 adjacent refinement subset checks. At 18 bits, moving from 64 ranks to single IDs cost 69,714 extra encoded bytes and 14,000 more posting bytes traversed, averaging both seeds. It eliminated 10,996 candidates but saved only **five adjacent page visits** versus **4,161 scattered visits**. Subset guarantees require fixed coverage, compatible bins and the same hash seed.

### Held-out queries under a byte ceiling

The second codec charges 32 bytes per generation, eight for an unknown interval, and per occupied key a rounded-up whole-byte fingerprint, four-byte offset and two-byte count. Postings use two bytes per bin. The base has 18 bits and 64 ranks per bin. Its mean encoded size was 185,547 bytes raw and 178,737.5 bytes lowercase. Exclude zero-based ranks 4,093 through 4,100 from every index and union them back into every candidate set, even for a missing key. They contributed 22 raw and 25 lowercase hits. Shorter-than-trigram queries scan all ranks.

For each transform and seed, the 24-bit image sets the first total byte ceiling. Both widths fit three key bytes. The last row of each group uses a separate, higher ceiling to test 16-rank bins at 18 bits. All deltas are relative to the base, averaged over seeds and summed across 480 held-out queries per transform. A positive read delta means more traversal. Directory work includes the key bytes for every binary-search probe, the final equality check when applicable and six descriptor bytes on each hit. These logical bytes can overlap in memory.

| Transform and refinement | Added B | Adjacent visits saved | Scattered visits saved | Posting B change | Directory B change |
|---|---:|---:|---:|---:|---:|
| Raw, 24 bits | 3,841.5 | 15.5 | 338.5 | −202 | +70.5 |
| Raw, exact collision exceptions | 2,433 | 2 | 185.5 | +976 | +70,039.5 |
| Raw, split collision buckets, one ID per child bin | 2,808 | 2 | 217.5 | +1,002 | +210 |
| Raw, frequent exact exceptions | 3,826 | 0 | 715 | +2,254 | +83,318 |
| Raw, 16 ranks | 12,341 | 7 | 6,896 | +6,257 | 0 |
| Lowercase, 24 bits | 3,632.5 | 18.5 | 325 | −324 | +126 |
| Lowercase, exact collision exceptions | 2,365 | 2.5 | 295.5 | +1,464 | +70,743.5 |
| Lowercase, split collision buckets, one ID per child bin | 2,661 | 2.5 | 320.5 | +1,462 | +345 |
| Lowercase, frequent exact exceptions | 3,589 | 0 | 711 | +2,443 | +81,482.5 |
| Lowercase, 16 ranks | 12,262 | 10.5 | 7,120 | +6,578 | 0 |

Exact exceptions use a sorted secondary directory with an eight-byte header, 14 bytes per full trigram and two bytes per ID. A miss falls back to the parent. Collision exceptions admit only trained grams sharing a bucket. Frequent exceptions also admit uncollided grams. Splitting flags the parent offset and replaces a whole colliding list with complete exact children, including unrequested grams. Only a complete split can reject a missing child.

Count each distinct gram once per training request. Rank upgrades by the sum of `64 × adjacent visits avoided + IDs avoided` over those single-gram probes, divided by extra encoded bytes. For split buckets, aggregate all probes to the bucket, including absent grams. Freeze the ranked prefix that fits, leaving unused space. This score omits interactions with subsequent intersections. A second control gives every indexed gram one probe, including grams absent from training. For example, at the raw 24-bit ceiling it saved 463.5 scattered visits and two adjacent visits.

## Can a trigram share its neighbors cheaply?

Stop at 6,144 label statements from the same input, giving 6,144 ranks and 2,927 distinct texts. No text exceeded the capture limit of 128 scalars. Use raw scalars. For each four-scalar window store either its direct list, its first triple with a right neighbor, or the lexicographically smaller triple with side and neighbor, preferring the prefix on ties. Retain **all** distinct alternatives per rank. A neighbor uses either its exact scalar or the high five bits of its product with 2,654,435,761 modulo 2³². Zero and two bits provide coarser controls. Three-scalar probes union the primary lists with an exact reverse list for omitted ranks, including terminal occurrences. The smaller-triple orientation spent 61,439 bytes on reverse coverage versus 21,951 for the others.

| Layout | Encoded B including reverse | Posting B read | Rank visits | Candidates for 225 requests of length ≥4 |
|---|---:|---:|---:|---:|
| Direct exact | 219,633 | 5,056 | 4,240 | 2,508 |
| Prefix exact | 227,831 | 12,930 | 7,205 | 2,508 |
| Smaller triple exact | 242,156 | 14,999 | 7,820 | 2,508 |
| Adaptive exact | 216,736 | 10,647 | 6,598 | 2,508 |
| Adaptive five bits | 196,042 | 10,774 | 7,233 | 2,624 |

Serialize a 12-byte header and two counted sections. Prefix-compress sorted UTF-8 keys with byte lengths, varint payload lengths and four-byte restart offsets every 32 entries. Encode counts and positive rank deltas as varints. Try a shared neighbor set, sparse replacements and transposed rank lists. For each prefix the adaptive encoder chooses a group or all direct children by dynamic programming over the 32 restart positions, minimizing total bytes and breaking ties toward fewer groups. Decode before probing, intersect smallest payloads first and include traversed exceptions and columns. Directory expansion is outside the posting count.

The rank column counts decoded entries, including repeated visits across columns. The codec accounts separately for exception positions. An exact singleton ASCII neighbor fits in the tag byte of the adaptive layout.

Adaptive exact grouped 785 of 12,815 prefixes. It saved 2,897 bytes but more than doubled posting traversal. Of the 116 extra five-bit candidates, 115 came from deliberately colliding negatives. In a separate 128-query stress panel, direct and adaptive exact both retained 79 candidates for 78 hits, reading 11,090 and 28,677 posting bytes respectively. Limiting intersections to four smallest records cut those totals to 1,786 and 2,885 bytes but left 125 and 143 candidates. Even exact windows require final verification. For example, `abcdXbcde` contains both four-scalar windows of `abcde`.

## Method and verification limits

Use Python 3.14.4 with Unicode 16.0.0. Apply whole-string lowercase before slicing where specified. Keep raw and lowercase panels separate. No normalization is applied. The historical gzip manifest lists SHA-256 `f4c3ab256eea5b1469ddefedd6a79fb8390c5a5e991d9e7096f126fd4108fb86`. Only size and bounded decompressed prefixes were checked here. Their SHA-256 digests are `f7f46ad1f504c7d91d7154f78e38e580a7d3019f2630149419b33a455479a09c` for 4 MiB and `470bbcd3e81cd532b41a6ce74f28acecadf01ea8e947907c38f1f5b4e07d1818` for the first 3,419,475 bytes. The labels and per-ID traces remain private.

* For the grid, sample 20 distinct fragments at each length 3, 5 and 8. Starting at zero, take eligible rank index `(1597j + 13) mod n`, start `D(j,55) mod (length − k + 1)`, skipping equal trailing pairs. Add final-pair swaps and ten fixed controls.
* For each held-out comparison, train on zero-based ranks below 3,942 and draw evaluation needles from the remaining ranks. Cycle lengths 3, 4, 6 and 9 at index `(1559j + 93) mod n` within each half and offset `D(j,721) mod (length − k + 1)`. Skip short labels and equal trailing pairs. Take 240 distinct fragments, add final-pair swaps and deduplicate, excluding all training requests from evaluation. Each transform gave 478 training and 480 held-out requests, including 150 non-ASCII evaluation needles. The full index spans both halves. The 103,680 checks preserved 10,183 raw and 10,461 lowercase hits per configuration.
* For context, select the first 64 distinct observed windows by SHA-256 of UTF-8 at each length 3, 4 and 7. Add the 16 most frequent per length 3 and 4 by distinct rank count, with lexical ties, and fixed edge cases. For sampled four-grams append the first absent replacement neighbor in U+0400–U+06FF sharing its five-bit code. The 317 requests include 85 triples and seven shorter probes. Stress uses 64 distinct labels of at least ten scalars in digest order and 64 absent strings with all windows observed. Exhaustively check observed triples and four-grams, 31,577 distinct windows here and 683 on a 326-rank weighted synthetic control.
* A separate JDK 27.0.1+9 reference check used synthetic Unicode values and root, Turkish and Lithuanian locales. It covered raw comparison, lowercasing the label alone and converting both operands to lower or upper case. The contextual arm chose the triple with lower training document frequency in a hashed slot, breaking ties lexically. Changing training data can change the chosen owner, so readers must use the same frequency table as the builder. Exact triples and four-grams, 1/18/32-bit triple hashes and 0/2/5/21-bit context were checked with zero, 512 and 1,000,000 bytes of modeled regional storage, with either no unknowns or every seventh rank unknown. All positives survived 12,954,816 rank checks including 920,808 unknowns. A 65,537-row boundary case preserved three matches of total weight nine. Validate inputs separately because the reference accepted duplicate IDs and replaced malformed UTF-8.

<details>
<summary>Fixed probes and deterministic stress selection</summary>

The following are search inputs. JSON escapes preserve control and combining characters.

```json
{
  "grid": ["helmet","com","university of","東京駅","belgium","tion","sch","2020","aaaa","ééé"],
  "context": ["","α","猫","猫β","ab","😀","東京","👩‍🚀","abc","zzz","𐐀ab","xyz",
    "abcde","aaaaaa","ababab","A猫β𐐀","cafe\u0301","café","東京大阪","👩‍🚀𐐀","x\u0000a𐐀",
    "x\udbff\udfffxy","helmet","computer","abcdXbcdeZ","𐐀abc","Istanbul","ıstanbul","東京大阪京"]
}
```

For stress negatives, visit distinct eligible labels in digest order. Try prefixes from length one less than the label down to nine. Append the first alternative successor of the final triple in scalar order that produces an unused string absent from every label. Accept at most one negative per label until 64 are collected.

</details>

The Unicode neighbor model differs from the optional successor tags on sampled five-letter anchors. Existing untagged postings lack the alternatives needed to prove a negative. These encoded sizes establish no spare capacity in the current native layout.

**Decision.** Keep direct exact four-grams as the traversal baseline. Test wider fingerprints where collisions cost pages and finer bins where surviving IDs are physically dispersed. Measure both on the same real page trace before selecting a policy. Encoded sizes omit rank mappings, allocation overhead, builder peaks and pinned generations. These experiments establish candidate and traversal behavior on their stated inputs. They leave live update safety, SPARQL semantics, production memory admission and end-to-end latency open.

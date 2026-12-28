# DBLP scalar query comparisons

Four comparisons measured the 105 SPARQLoscope queries on the same DBLP seed.
The first reduced the average suite total by 13.1%. The second targeted Q51
and reduced its average median from 309.6 to 189.6 ms. The remaining 104
queries together took 46.5 ms longer on average in that second comparison.
The fourth cut the suite total by 11.2%, with the largest gains on chains
of three patterns.

## Paired results

Times are sums of the 105 query medians in milliseconds. Each row is a separate
experiment. Read left to right for execution order. A is the control and B the
candidate. The change compares the means of the two totals for each build.

| Experiment | A1 | B1 | B2 | A2 | Change |
|---|---:|---:|---:|---:|---:|
| 825, joins, grouping and exports | 4017.205 | 3557.733 | 3500.795 | 4101.487 | −13.06% |
| 826, extrema namespace cache | 3502.224 | 3383.916 | 3426.732 | 3455.531 | −2.11% |
| 827, witness page bounds | 3442.031 | 3305.884 | 3294.682 | 3331.153 | −2.55% |
| 828, inverse chain counts | 3317.991 | 2927.460 | 2959.967 | 3310.583 | −11.18% |

[All query medians](scalar-pairs.tsv) include regressions. Two pairs show
direction and run-to-run variation. They do not establish statistical significance.

### 825 — Structural counts and exports

The candidate combined short namespace reuse during UTF-8 export, aligned page
counts, three-input existence and optional counts over membership words, and
one-pass parallel weighted grouping. Q83 alone saved 340 ms on average.
Excluding Q79–83, the total fell from 2078.7 to 1922.0 ms. Across the suite,
28 queries improved in both orders and 32 slowed in both orders.

Separate executed explanations showed Q17, Q18, Q27, Q28, Q37 and Q38 each
went from 129,298,871 copied rows to zero. Q50 processed 8,699 pages and
8,907,259 rows in 15 workers for eight groups. Q51, which also computes
extrema, slowed in both orders. This led to a separate experiment.

### 826 — Q51 namespace reuse

The only code change was a bounded cache for repeated short IRI namespaces
in parallel extrema scans. The candidate reserves up to 1 MiB per participating
worker for the table and falls back to ordinary decoding if unavailable.
The two Q51 comparisons were 280.323 → 204.806 ms and 338.969 → 174.314 ms.
Q51 improved by 38.8% on average. Across all queries, 21 improved in both
orders and 34 slowed in both orders.

Q51 was the only query reporting parallel extrema workers in either set of
105 executed explanations. Both reported 15 workers, 3,775,933 labels examined
and 5,078,940 comparisons skipped. The counters describe the eligible path.
They do not measure cache hits. The other queries' timing changes cannot be
attributed to prefix reuse from these runs.

An independent instrumented control recorded 4,241,569 dictionary seeks
per Q51 execution. Only 4,705 came from backing off after failed forward
walks. These are logical cursor operations. Physical I/O was not isolated.

### 827 — Bounds from the other predicate

For Q51, a subject must occur in both predicates to contribute to the group.
The second predicate can supply tighter lexical bounds when the first page
contains outliers that do not survive the join. The two Q51 comparisons were
252.655 → 148.370 ms and 161.700 → 174.883 ms. The improvement did not repeat
in reverse order. Across all queries, 25 improved and 27 slowed in both orders.
The additional suite improvement outside Q51 cannot be attributed to this
optimization from the timing data.

Q51 alone reported parallel extrema work in the two sets of 105 executed
explanations. With 15 workers in both runs, labels examined fell from
3,775,933 to 2,668,648 (−29.3%). The new bound skipped 1,117,262 comparisons.
Some of these could also have been skipped by later checks. The net reduction
was 1,107,285 labels. These counters measure logical work, not physical reads.

### 828 — Counting chains from the smaller end

For eligible three-pattern counts, the candidate enumerates a small set of
terminal keys and merges ordered runs from the reverse index with batches
of driver keys. It preserves repeated contexts for counts and can stop
looking for witnesses once every key in a batch has a match.

The seven largest savings were all chain queries. Their combined time fell
from 647.928 to 226.183 ms. Each improved in both orders. The table compares
the mean of the two query medians for each build.

| Query | Operation | Control ms | Candidate ms | Speedup |
|---|---|---:|---:|---:|
| Q8 | JOIN | 103.73 | 40.68 | 2.55× |
| Q19 | OPTIONAL | 114.41 | 48.74 | 2.35× |
| Q20 | OPTIONAL | 72.20 | 28.06 | 2.57× |
| Q29 | MINUS | 73.57 | 31.27 | 2.35× |
| Q30 | MINUS | 92.28 | 26.73 | 3.45× |
| Q39 | EXISTS | 97.67 | 26.23 | 3.72× |
| Q40 | EXISTS | 94.06 | 24.47 | 3.84× |

Across the whole suite, 36 queries improved in both orders and 25 slowed
in both. The remaining 98 queries outside the table took 51.2 ms longer
in aggregate on average (+1.9%). Q51 and Q83 both slowed in both orders.

Only the seven queries in the table reported the new inverse scan counters
in the candidate's 105 executed explanations. Each processed 8,837,569
driver roots across 15 workers, with 1,026–2,529 seeks and 40,014,747–93,745,406
neighbor entries copied. The control predates those counters. Q51 examined
2,668,648 labels in each build. These observations leave the slower timings
on Q51 and Q83 unexplained.

## Method and limitations

Each run used a fresh JVM on Java 27 with release-25 classes, 16 visible CPUs,
a 32 GiB heap and a disposable clone of the same POSC/PSOC DBLP repository.
Both builds resolved the incubator module with `rdf4j.lmdb.vector.enabled=false`.
Each query had one warmup followed by three measured HTTP requests. The sum
excludes repository startup and warmups. Filesystem cache state was uncontrolled.

Every timed run checked 420 responses. The strict export comparison flagged
20 responses per run. All 20 matched the previously reviewed scalar 788a
output by size and digest. The other 100 queries used the existing normalized
comparison and SAMPLE policy. Explanations ran separately from query timing.

| Build | Revision | Server JAR SHA-256 |
|---|---|---|
| 825 A | `da224434c1` | `21a13a612488de318c0a495782fe749cf4c1a9a0051d73f86a506a099db32c81` |
| 825 B and 826 A | `dd619d2b9c` | `1af374cb4df8f41042fc91888061afcbee9e3127124a89c8dc82d85f3501a3b1` |
| 826 B and 827 A | `b44e394cf5` | `1c9c655ffa006dcb11b7ef335a139219420a469d72ee87d375ef35f1826e6620` |
| 827 B and 828 A | `11cdde7166` | `1313617c3377e3cbb2ce365c9e35dcb07587fd5c88c9a1b8e9b57668f747927b` |
| 828 B | `812b85d9f0` | `0f8834d0179442c7585a100de5d193be1aed6ea88e443360c5c59a516eb1c491` |

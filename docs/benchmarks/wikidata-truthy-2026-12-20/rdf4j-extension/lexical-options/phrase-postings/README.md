# Phrase postings on sampled Truthy labels

The two slow spacing searches in [run 832](../../checkpoint-832/README.md) had no usable
posting stream in the control replay. With the new phrase keys, both had streams on both
samples. The 10% replay emitted 133 candidate IDs for the truncated phrase and 73 for the
double space, covering zero and two true matches respectively. Both still require exact
lexical verification.

## Isolated placement and work

[Per-query counts and reference hashes](checks.tsv) · [Memory account](memory.tsv)

| Search | 1% control | 1% new | 10% control | 10% new | 10% matching IDs |
|---|---:|---:|---:|---:|---:|
| `universit of` | declined | 0 | declined | 133 | 0 |
| `university  of` (two spaces) | declined | 8 | declined | 73 | 2 |
| `university of` | 1,286 | 1,231 | 11,839 | 11,408 | 11,372 |
| `helmet` | 301 | 299 | 2,868 | 2,827 | 893 |
| `tromsø` | 52 | 52 | 1,156 | 1,156 | 700 |
| `1a2b3c` | 0 | 0 | 0 | 0 | 0 |
| `electroencephalography` | 119 | 119 | 963 | 963 | 961 |
| `abcdefghij xy` | 0 | 4 | 62 | 144 | 0 |

These are candidate entries before the residual filter. A decline leaves the caller to choose
another route. It does not establish how many rows a fallback visits. Changing the hash input
can introduce extra collisions, as the final negative control illustrates.

The label posting account increased by 4,285,140 bytes (2.80%) at 1% and 32,142,432 bytes
(4.17%) at 10%. Both versions had zero search heap refusals, budget refusals or missing
blocks in this isolated check. All four accounts returned to zero on close. The percentage
is for the label posting index alone. It excludes other predicates, the adjacency base,
JVM bookkeeping and the independent oracle.

### Method

- Compare `LmdbLexicalAnchors` from 43a069dca9 (base) and ba231a1d59 (next), each compiled
  for Java 25 against the same ba231a1d59 test classpath. Use separate Java 27 processes,
  16 exposed CPUs and a 32 GiB heap. Run base first at 1% and next first at 10%.
- Use the verified [sample cache](../sample-cache/) with a private APFS clone of each
  closed format-10 SPOC/POSC seed per arm. Read explicit RDFS labels in POSC order.
  For each contiguous physical object ID, decode once, then add the original ID, label
  and statement weight to one production `LmdbTrigramIndex.createWorker`. Use a 2 GiB
  test account, native postings, the default alphabet, Unicode enabled, feature-first
  layout and dedicated digits disabled. Fix `Sampling(2783, 0, 2783, 2783, false)`
  to reproduce the full writer's limited sample. No structural index is needed here.
- During that traversal independently lowercase each label in English and apply
  `String.contains` to each needle. Record every matching ID and weight. Seal and finish
  publication, then drain each available `candidateBatches` stream into a 4,096-ID buffer.
  Require all reference IDs to survive and all weights to be accounted for. Reference
  hashes cover ascending physical ID and weight pairs as UTF-8 `id=weight;`. Compare
  counts and hashes across both runs of each sample. The 10% sample includes the 1%.
- The replay measures work under fixed sampling. Multiple writers, different admission
  decisions, page masks, access path selection and demand can change actual query work.
  These numbers are not a prediction of full-store latency.

## Whole-subject sample queries

Both sample engines used ba231a1d59 with normal admission and all predicates.
Each admitted 65,536 of 65,536 anchor windows by sampling threshold. This differs
from the limited threshold above. Both builds reported zero search refusals,
missing blocks and incomplete buckets. [Query work and result hashes](engine.tsv)
cover a fresh build and a new JVM on its format-8 image.

| Sample | Folded label search | Rows | Fresh (ms) | Reopen (ms) | Roots per execution | Values verified |
|---|---|---:|---:|---:|---:|---:|
| 1% | `universit of` | 0 | 124.613 | 212.552 | 5,355 | 5,355 |
| 1% | `university  of` | 2 | 73.795 | 70.375 | 5,355 | 4,816 |
| 10% | `universit of` | 0 | 137.067 | 161.369 | 1 | 1 |
| 10% | `university  of` | 2 | 76.831 | 63.914 | 2 | 2 |

The 1% plan used trigram postings. The 10% plan used a segmented cursor.
The smaller sample still needs a comparison of alternative access paths at
identical coverage. The fixed replay alone cannot establish which path wins.

We prepared a SELECT of subject and label with `CONTAINS(LCASE(STR(?o)), needle)`
and LIMIT 25, with result caching off. Each duration includes evaluation, drain
and checking each returned label. Work counters come from a separate telemetry
explanation. Missing mask rejection counters are shown as zero. We checked
counts against the label replay and compared result hashes across opens.
Only the helmet controls also checked full bindings against an independent
POSC traversal. Those returned 77 folded and 46 raw rows at 1%, and 899 folded
and 489 raw rows at 10%.

| Sample | Structural ready (s) | Lexical ready (s) | Reopen ready (s) | Peak build charge (bytes) | Restored charge (bytes) |
|---|---:|---:|---:|---:|---:|
| 1% | 7.487 | 42.185 | 8.686 | 7,846,976,767 | 3,155,159,595 |
| 10% | 45.021 | 367.995 | 45.346 | 22,492,142,872 | 17,665,812,719 |

Readiness is cumulative from opening each store. Both reopens had zero primary
scan visits. All four closes refunded the account in full. The disposable clones
were removed and both original seeds passed revalidation. Java 27 ran with
16 processors, 12 workers, Janino, a 32 GiB heap, 90 GiB shared allowance and
a 15% mapped page charge. Charges measure budget use, not resident memory.
These are single observations with uncontrolled filesystem cache and concurrent
test activity. The full-store spacing queries still need remeasurement.

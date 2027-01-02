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

## Letting a phrase compete with folded trigrams

The 1% sample exposed a selection threshold. With at least two bounded folded
lists the old selector considered packed alternatives but skipped ordinary
segmented phrases. It could also fill its four slots before reaching the
space in the needle. On the same sample, pricing the phrase against just the
driver's reads and sorting still gave 5,355 probes for each query.

The revised selector looks for a complete phrase separately and prices it
against the full folded intersection, including peer searches. Planning and
cursor opening use the same decision. The bound counts actual entries,
including collisions. Frequency estimates only rank alternatives. Large
eligible directories can request a 524,544-byte table or a 33,024-byte
fallback from the shared account. If neither fits, the previous route
remains available. The tables are reconstructed in memory. No persisted
layout or sampling change is required.

[Per-execution evidence](selection.tsv) covers the original 1% observations,
the driver-only trial and the final selection on separate verified clones.
Each run used the same engine settings described above. Page runs count
consecutive logical root-page visits in the executed explanation. They do
not measure physical reads. The telemetry counter `UnpricedCursorsActual`
identifies streams without the separate driver visitation interface. A
segmented cursor can still have a bounded planning profile.

| Folded label | Original roots | Revised roots | Revised verifications | Fresh (ms) | Reopen (ms) |
|---|---:|---:|---:|---:|---:|
| `universit of` | 5,355 | 2 | 2 | 42.802 | 44.440 |
| `university  of` | 5,355 | 9 | 8 | 14.495 | 19.670 |

The revised engine used e8d4a20010. Both opens returned the same result hashes
as the control for both phrases and both helmet controls. The restored charge
rose from 3,155,159,595 to 3,156,713,612 bytes across builds. The difference
includes changes in worker placement. All restored arms reported zero primary
scan visits and every close released its charges. Individual times varied
substantially, especially on the driver-only trial. These observations support
a reduction in query work on this sample. They do not establish a timing ratio
or the full-store outcome.

### 10% control

On the [10% whole-subject sample](selection-ten.tsv), both revisions already
used segmented postings. The same e8d4a20010 JAR used at 1% preserved one
probe for the truncated search and two for the double space, with the same
four result hashes on fresh build and mapped restore. The two searches took
110 and 62 ms after building, then 143 and 59 ms after reopening. The restored
charge increased by 8,607,873 bytes to 17,674,420,592 bytes. Neither run
scanned primary statements on reopen. Both returned the full charge on close.

Structural readiness varied from 45 to 126 seconds. Lexical readiness varied
from 368 to 371 seconds and the image was observable at 423 versus 650
seconds from opening. A thread dump during the second save caught the
node-predicate writer in a filesystem write. This single observation does
not explain the elapsed difference. The controlled finding here is preserved
query work and result parity. Save throughput needs separate investigation.

### Full label replay

[All twelve searches](full.tsv) used the same e8d4a20010 module as the
10% control. A single worker read the entire explicit POSC range for
rdfs:label on a disposable format-10 clone. It indexed 695,154,989 physical
objects with 741,215,281 statements. The run used Java 27, a 32 GiB heap,
a 90 GiB shared limit, native Unicode postings, feature-first and digit
postings off, and fixed sampling inputs (2783, 0, 2783, 2783, false).
Other predicates and the structural index were absent from this memory test.

An independent English-locale lowercase substring check accumulated exact
statement weights by object ID. Ten searches opened candidate streams. Each
contained every matching ID and preserved the expected weight. The TSV counts
stream entries before residual verification. Its SHA-256 covers the ordered
decimal ID=weight pairs terminated by semicolons, using signed Java long order.
The two rare spacing cases also matched independently archived sorted result
rows, including subject, label and language.

* `universit of` yielded 814 candidates and two matching rows.
* `university  of` yielded 857 candidates and seven matching rows. Three
  spaces produced the same candidate count with zero matches.
* `helmet` yielded 28,007 candidates, 8,457 matching IDs and 8,740 rows.
* `nassau på bahamas` and `bergen` declined streaming. Their exact scans
  found one and 97,925 matching statements respectively.

The posting account peaked at 7,210,887,902 bytes and retained 6,775,592,302
bytes before close. There were zero heap refusals, shared-budget refusals or
missing blocks. Close returned the entire charge and the source inventory
was unchanged after clone cleanup.

Both spacing searches and helmet had no posting cost profile in this replay.
An available stream alone does not establish that the planner selects it.
The full HTTP route, elapsed time and combined memory pressure still need
measurement.

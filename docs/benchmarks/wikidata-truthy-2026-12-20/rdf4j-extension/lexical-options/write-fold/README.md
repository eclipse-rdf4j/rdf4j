# Lexical posting maintenance under pinned reads

For the subsequent whole-subject samples, see [reopening after edits and merging parallel postings](sample-recovery.md). The 1% and 10% checks cover reader visibility and replay. The separate 1% worker comparison checks candidate coverage against all label rows.

These synthetic runs do not establish a write-speed improvement or regression. They expose a measurement problem. A fold can lose an optional lexical summary and retain two correction IDs while a query still returns the expected count. In one control the route continued to decline and the original candidate check missed this change in maintenance work.

## What ran

The control A is `5509a49427f4b7ef93e45afaf65805e04e8b2577`. B is its successor `9a552b1b9df2b281d32b8847996aac18515452c9`, which repairs refused posting windows and streams ordered folded runs. These are paired changes. Both used the same 131 dependencies, Java release 25 bytecode and Zulu 27.0.1+9 on macOS with 16 visible processors, G1, 1 GiB initial and 4 GiB maximum heap, 512 MiB adjacency limit, full coverage, spoc and posc, two build workers, native feature-first postings, forceSync and synchronous maintenance.

Each condition ran three ABBA blocks, each letter a fresh isolated store and edit JVM. No image crossed versions.

* Gap had 2,579 statements, no snapshot, inline literals or value overlay, and no automatic lexical worker. The fixture deliberately refused one Tokyo pair posting and verified a normal reopen.
* Mapped had 1,048,594 statements and one lexical worker. The fixture primed an image, restored it for editing and checked replay on reopening. The candidate can use a posting for com where the control declines. Both have postings for cog. The two store sizes and configurations are separate experiments.

Each JVM moved one graph edge per transaction between two existing literals, with 16 graph slots. The first edit flipped slot zero. Each later slot was 1 + SplittableRandom(3610347).nextInt(15) using one generator per sequence. Two historical roots stayed pinned across folds. A short pin spanned each edit. Every transaction produced a single three-row overlay and an explicit full fold. Checks included the fresh 18-statement graph bag, old-root weights and degree squares, inclusion of true candidate IDs without duplicates on admitted routes, weighted count, reopening, release and zero closing charge. All 24 cells are included, even when their external work checks failed.

## Reading the files

Run `python3 -ISB check.py` here to validate the aggregate tables and reproduce descriptive summaries. The tables omit machine paths and individual edit records. This checks internal consistency and cannot independently replay the raw logs. The six manifest digests identify the retained source receipts.

* `latencies.tsv` reports milliseconds per JVM after discarding the first 32 of 400 edits. Quantiles use nearest rank. The p99 is the fourth largest of 368 observations. The summary takes medians of six JVM quantiles per condition and revision. Transactions within a JVM are correlated.
* Commit starts after staging the change. It includes synchronous publication, which may include work by the committing thread. The apply wait measures only the residual check after return. Fold times explicit consolidation. First and drain start at fresh dataset acquisition. Return to drain includes fold and read. These intervals overlap. Short release measures the per-edit pin.
* `work.tsv` gives the run order 1A, 2B, 3B, 4A. Fold numbers start at one. The accepted field repeats the original whole-block work audit for all four rows. The gate field reports a separate retrospective screen. Missing counts folds affected and rebuilt counts pages. The changed search column compares lexical search charges after the second pin against the stable reference for that condition and arm. Commit over 100 counts measured commits above 100 ms. Safepoint totals cover the whole edit JVM.

* [All 400 edits](all400.tsv) includes the first 32 transactions in each JVM. Compare the maximum and p99 against [the 368-edit window](latencies.tsv) to see how much the exclusion matters.
* [Reader lifetime and checkpoint sizes](lifecycle.tsv) records charged bytes with two pins held, after the first release, after the last release and at shutdown. It includes search bytes within the total and the account peak for that edit process. Release durations are in nanoseconds. File columns use logical lengths in bytes, with zeroes for the condition without a snapshot.

## What the posting coverage cost

The mapped fixture traded memory for a usable `com` stream. The median charge with two readers pinned rose by 19,372,224 bytes (18.47 MiB). In both revisions the final pin release still left the current generation live. Closing the repository returned the account to zero in all 24 edit JVMs.

| Mapped workload | Control A | Candidate B |
|---|---:|---:|
| Median charged bytes with two pins | 19,319,150 | 38,691,374 |
| Median peak charged bytes | 36,153,406 | 55,525,630 |
| Image file bytes | 10,846,208 | 10,846,208 |
| Descriptor file bytes | 7,702,911 | 26,518,815 |
| Replay file bytes | 26,408 | 26,408 |

The descriptor grew by 18,815,904 bytes. That matters when pricing restart and validation work even though the image file length stayed constant. The logical CSF payload was 7,845,765 bytes inside the image. Neither file lengths nor adjacency charges measure physical resident memory.

## Why candidate counts changed

A dictionary admission timeout or a worker stopping during publication can leave changed pages uncovered. The conservative correction path retains both changed IDs. A 208-byte charge increase matches the 192-byte overhead and two 64-bit IDs. The correction batch comes first, with duplicate IDs removed from older postings. For Tokyo and com one correction was already a true match, so one extra ID and one extra batch appeared. For cog both were extra. These are candidate counts before exact verification. The logs do not identify individual false positives.

A future matched-work screen should require the original audit, complete fold summaries and the expected charge at every pin stage. Refusals, worker stops and corrected routes remain useful resilience observations. A clear work screen alone does not establish timing isolation.

## Observed tails

The six runs per condition and version include all failed work checks. Each number below is in milliseconds. The range shows the smallest and largest JVM p99.

| Condition | Revision | Median commit p50 | Median commit p99 | Commit p99 range | Median fold p99 | Fold p99 range |
|---|---|---:|---:|---:|---:|---:|
| Gap | A | 6.708 | 12.918 | 8.721–283.475 | 12.183 | 8.622–19.565 |
| Gap | B | 6.513 | 14.247 | 8.399–262.962 | 13.621 | 8.840–236.620 |
| Mapped | A | 6.806 | 10.871 | 8.585–259.551 | 12.009 | 8.961–258.861 |
| Mapped | B | 6.689 | 10.956 | 9.106–282.834 | 13.126 | 8.785–23.877 |

The original comparison passed map400a and gap400b. The other four blocks failed a candidate work check. In map400c the initial comparison stopped on the changed cog count before the external audit. All six manifests and every listed digest were checked independently. The separate maintenance check flagged six cells across five blocks. That includes gap400b control 4A with one incomplete fold and 84 edits retaining extra search memory despite unchanged candidate behavior. In all, 30 of 9,600 folds recorded missing summaries. Only map400a cleared the maintenance screen across all four JVMs. Other active Java processes and a five-commit burst in that block prevent a clean comparison.

Bursts above 100 ms appeared on both revisions. Consecutive observed starts were approximately 63, 58 and 73 seconds apart in the last four blocks. The edit windows were discontinuous, so the spacing cannot establish a periodic cause. In map400c candidate 3B, five of seven consecutive long commits fell in the excluded first 32 edits. Commit p99 was 11.385 ms while the maximum reached 287.072 ms. Whole-JVM safepoint totals were too short to explain these long commits. The measurements do not isolate storage flush time, scheduler delay or publication waits. A new comparison needs separate phase timings and machine isolation.

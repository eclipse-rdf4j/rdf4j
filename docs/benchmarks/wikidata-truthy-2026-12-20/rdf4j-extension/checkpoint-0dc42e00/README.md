# First-build paging and lexical workers on full Truthy

RDF4J `0dc42e0032b952450558bf676999390258b4a196` built both adjacency directions
and the reverse node–predicate index in **5,098 verified file mappings**.
It admitted **seven lexical workers**. The [HTTP benchmark](http.md) used the same
checkpoint to run all 105 upstream queries and 18 RDF4J queries four times.

In the [previous run](../checkpoint-24dc978f/README.md) a 27 GiB temporary disk quota
filled during primary construction and the builder admitted four lexical workers.

## Which bytes were charged?

The new run mapped **78.95 GiB** during construction. It charged the 17.18 GiB
of routing prefixes in full and the 61.77 GiB of pageable bodies at 25%.
That came to **32.63 GiB**. Including other structural charges, publication used
**33.33 GiB** of the 90 GiB account, down from **62.71 GiB** in the previous run.
This left an additional 29.39 GiB of headroom at that point. The limit on
temporary heap allocations still applies independently.

[Per-direction placement and charges](placement.tsv) include only sealed mapping
windows. The older run's zero projection windows mean the projection was built in
native memory. Use the `Sealed adjacency construction complete` log entry to
sum bytes and charges separately. With these aligned windows at the 25% rate,
the pageable size equals four thirds of the difference between the two sums.
Use `memoryUsedBytes` at structural publication for the complete charge.

## Did pages leave memory before the first build finished?

Yes. During the structural scan, a [macOS VM inspection](mapping.tsv) found
**13.06 GiB resident out of 41.73 GiB** in 2,656 read-only construction mappings.
Of these, 1,350 had no resident pages. The builder forces each backing file
and reads the mapped bytes for integrity verification. The files are temporary
and stay available through their mappings. The durable restart checkpoint is a
separate operation.

We selected every tenth fully resident mapping in address order, starting
with the first. Two [repeat counts](panel.tsv) on this same group of 83 mappings
21.26 seconds apart showed a net decline of [126.08 MiB](changes.tsv). Five
mappings went from fully resident to empty, and six regained some residency.
The sample deliberately favors initially resident mappings. The operating
system can discard clean file-backed pages and fault them back in. We observed
zero dirty or swapped pages in the sealed mappings. These counts do not tell us
how much data came from physical storage or remained in the file cache.

The inspection may have affected build time. All 14 observed LMDB threads had
[unchanged CPU counters for 78.36 seconds](inspection.tsv) near that inspection.
We kept the full wall time. No adjustment for a presumed pause was made.

## How much work did the seven workers do?

Over the first [71 two-second intervals](lexical.tsv), each of the seven workers
accumulated CPU time in every interval. Across [all 144 complete intervals](workers.tsv)
with seven live workers, they used **1,523.24 CPU seconds in 289.83 wall seconds**,
averaging **5.26 cores** and peaking at 6.70 cores in a single interval. The
sample excludes the publisher and intervals where the worker count changed.
As pressure rose the builder retired workers one at a time down to two. A
single worker then finished the page work.

## Where did the build time go?

The structural index was available after **733.307 seconds**. The first
observation of lexical readiness was at **3,445.707 seconds** from startup,
590.449 seconds earlier than the previous run. The end of page processing
and the publication of searchable postings were separate events. The last
worker page timestamp was 1,853.309 seconds from the builder's origin.
About 26½ minutes elapsed between that milestone and observed readiness.

A 15-second [CPU sample of the publisher](merge.tsv) during this interval
found 2,946 of 2,957 samples inside `LmdbTrigramIndex.Block.mergeWorkers`.
Reading input IDs accounted for 46.5% of publisher samples. Recording output
accounted for another 44.7%. Releasing old postings accounted for 0.4%.
These are mutually exclusive groups in a single sample. They cannot be
extrapolated to the entire build. The merge consumed about one CPU core
while the page workers had already finished.

The [construction counters](construction.tsv) show how admission changed.

| Measurement | 24dc978f | 0dc42e00 |
|---|---:|---:|
| Peak concurrent lexical workers | 4 | 7 |
| Installed / eligible pages | 6,715,763 / 6,715,763 | 6,715,856 / 6,715,856 |
| Successful literal rows | 2,680,232,239 | 2,680,232,330 |
| Heap admission refusals for search | 3,778 | 478 |
| Shared budget refusals for search | 788,179 | 0 |
| Incomplete posting buckets | 784,415 | 0 |
| Longer-anchor sample threshold out of 65,536 | 1,435 | 3,026 |

The [charge reconciliation](reconciliation.tsv) accounts for the memory released when
the publisher replaced some of the structural metadata and released build counters.

The census counted 2,887,992,552 literal roots across 12,124 predicate
ordinals, including 216,596,848 inline roots. Each predicate counts its own
objects once. The same literal can contribute to several predicates.

An admission refusal counts an allocation attempt. Zero incomplete buckets
means no gaps were reported for the admitted posting buckets. A predicate
can still be ineligible, or a longer anchor can be outside the sample.
The sample threshold is a construction parameter. It does not measure the
fraction of strings that can be searched. We therefore inspected the ID
lists and ran the original expression on surviving values.

## What survived the restart?

The [checkpoint files](files.tsv) occupied 140.11 GiB in total by logical length.
The original build reported a full refund. Its process sampler lost the JVM
before the supervisor recorded its exit status. That status remains unknown.
The supervisor retained the original native pair. A separate check established
the CLEAN transaction, the native file identities and the hashes of all five
files before reopening. The second JVM required a valid checkpoint and existing
postings. It could not start a replacement build.

| Observation | Fresh build | Strict reopen |
|---|---:|---:|
| Structural ready | 733.307 s | 293.575 s |
| Lexical ready | 3,445.707 s | 293.580 s |
| Final adjacency charge | 77.25 GiB | 63.74 GiB |
| First binding for `helmet` | 99.61 ms | 104.72 ms |
| All 8,740 bindings | 6.104 s | 5.989 s |
| Close | 17.147 s | 12.806 s |

[Phase accounting](account.tsv) includes the direct charge, high-water mark and
sampled process RSS. Strict restore reported zero scans, seeks or build ranges.
It took longer than the previous checkpoint's 114.956 seconds. That checkpoint
had fewer usable posting lists. The two runs also differed in heap size,
competing work and filesystem cache state.

All four [trigram lists](postings.tsv) for `helmet` could enumerate candidates
on both opens. The previous build had declined `elm` and `met`. The combined
search offered **28,235 IDs**, down from 35,302. On both opens [the masks](telemetry.tsv)
rejected one candidate, leaving 28,234 for verification. The cursor visited
17,765 page runs. Page runs count logical visits. The matching
8,457 distinct IDs produced the same 8,740 bindings, including duplicates.
The standalone probe measures the connection directly. See [HTTP timing](http.md) for the server measurements.

| Successful literal row milestone | [Earlier run](../checkpoint-24dc978f/README.md) | This run |
|---|---:|---:|
| 600 million | 406.498 s | 220.583 s |
| 1 billion | 756.362 s | 346.305 s |
| 2 billion | 2,249.206 s | 799.256 s |

[Milestone times](milestones.tsv) run from the lexical launch log message to the
first progress message reaching that count. The row counter reports successful
physical work. It can omit unproven pages, count a continuation on another page
and count the same value under several predicates. Statement multiplicities do
not multiply the counter. Counts of literal objects per predicate, physical
rows processed and installed posting memberships answer different questions.

## Reproduction and limitations

Follow the [full format-10 instructions](../checkpoint-24dc978f/README.md#reproduction)
on revision `0dc42e0032`. Use the same Apple M3 Max with 16 visible cores, 128 GiB
of unified memory, macOS 26.7.2, APFS, Zulu 27.0.1.1.1+1 and Java 25 bytecode.
For both fresh and restore JVMs change the maximum heap to `-Xmx24g` and omit
`rdf4j.lmdb.directAdjacency.snapshot.streamBuildBytes`. Keep the 120 GiB disk
reserve and 90 GiB adjacency budget. The earlier run used 16 GiB of heap and
a 27 GiB temporary file quota. Other builds ran concurrently. The differences in
timing and admission cannot be attributed to an individual change.

For residency measurements on macOS, use `vmmap -wide -pages -noCoalesce`
during a separate diagnostic build. Restrict the census to read-only sealed
construction mappings in the trial directory. Multiply resident page counts
by the reported page size (16,384 bytes on this host). For repeat readings,
check address, mapped length and file identity before comparing resident counts.
Sample per-thread user and system CPU deltas about every two seconds and exclude
the lexical publisher when calculating worker CPU.

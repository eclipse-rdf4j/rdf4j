# Full Truthy HTTP benchmark on a restored checkpoint

On 27 December 2026, run 702 completed all **492 timed requests**. The first
105 queries took **88.709 seconds**, 29.4% longer than [run 675](../checkpoint-24dc978f/http.md).
The sum of the 105 warm medians fell 10.7% to **15.193 seconds**. The separate
18-query RDF4J extension improved markedly on the long substring searches.

[All 105 queries](upstream105.tsv) · [All 18 RDF4J queries](extension18.tsv) ·
[Passes and groups](totals.tsv) · [Differences](comparisons.tsv) ·
[Response checks](proofs.tsv) · [Process samples](activity.tsv)

## How much of the checkpoint used mmap?

The server restored the [same five files](files.tsv) written during the
[first build](README.md) on the original native pair. Both the primary index and
the node–predicate projection were restored. The server reported **zero primary
scan visits, zero replay bytes and no posting extension**. It restored
6,938,192 of 6,938,192 lexical pages. Some predicates lack postings. Installing
all the pages does not establish complete coverage for every needle.

The logical file lengths add up to **140.11 GiB**. Of that, about **87.52 GiB**
holds read-only mapped payload, including compressed adjacency pages, projection
pages and native lexical slabs. The other **52.59 GiB** is mostly framed
descriptors for the base and posting companion. Their length measures serialized
data. RAM use depends on the representation the reader builds.

The server spent 308.717 seconds restoring, including 308.415 seconds in the
image phase. Two kinds of work help explain the startup cost.

* The [adjacency reader](https://github.com/eclipse-rdf4j/rdf4j/blob/60cbf1b977b8b8f48245563f1c2cc1aab6327c7c/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/csf/CsfCheckpoint.java#L522-L544)
  and [lexical slab reader](https://github.com/eclipse-rdf4j/rdf4j/blob/60cbf1b977b8b8f48245563f1c2cc1aab6327c7c/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbSnapshotInput.java#L77-L101)
  explicitly load and checksum every mapped chunk before use.
* The reader reconstructs runtime structures including root lookup arrays,
  posting tails and [complete trigram batches](https://github.com/eclipse-rdf4j/rdf4j/blob/60cbf1b977b8b8f48245563f1c2cc1aab6327c7c/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbLexicalPostingBlock.java#L352-L381).
  For a batch it decodes the stored offsets into scratch space and seals a new block.

Launch to verified readiness took **324.020 seconds**. The closest process sample
was 0.30 seconds before readiness. It recorded 119.07 GiB of cumulative reads,
4,349,697 page-ins and 56.13 GiB resident. The adjacency account charged
**63.74 GiB of 90 GiB** at publication. The 25% mapped page charge is an
admission rule. It neither limits residency to a quarter nor reduces the bytes
the integrity check visits. The samples do not isolate time spent on checksums,
I/O and reconstruction.

## Response times

Pass 0 is the first execution of each query in this server JVM. All four upstream
passes preceded the first extension request. Warm means the median of passes
1–3 for each query. Sum, means and percentiles use one result per query. The
median averages the middle two for an even sample. Percentiles use nearest rank.
With 18 queries, p95 and p99 both select the longest time.

| Queries | Run | Phase | Sum (s) | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 105 | 675 | first | 68.570 | 653.045 | 46.794 | 48.616 | 561.067 | 14906.724 |
| 105 | 702 | first | 88.709 | 844.846 | 53.475 | 47.554 | 7979.812 | 12000.809 |
| 105 | 675 | warm | 17.014 | 162.034 | 16.538 | 7.370 | 340.056 | 4921.690 |
| 105 | 702 | warm | 15.193 | 144.692 | 15.379 | 5.635 | 288.647 | 3893.926 |
| 18 | 675 | first | 95.013 | 5278.495 | 224.839 | 164.207 | 69742.154 | 69742.154 |
| 18 | 702 | first | 21.977 | 1220.918 | 134.695 | 160.950 | 8243.871 | 8243.871 |
| 18 | 675 | warm | 108.133 | 6007.411 | 118.912 | 119.978 | 91619.582 | 91619.582 |
| 18 | 702 | warm | 1.818 | 100.981 | 39.207 | 112.106 | 333.390 | 333.390 |

The individual repeat passes took 17.603, 14.741 and 15.358 seconds upstream
and 1.914, 1.820 and 1.775 seconds on the extension. Of the 105 upstream
queries, 40 improved on the first pass and 68 improved warm. Excluding the five
exports, the other 100 queries went from 18.350 to 52.910 seconds on the first
pass and from 11.459 to 9.622 seconds warm.

## Where the time changed

| Query | 675 first (ms) | 702 first (ms) | 675 warm (ms) | 702 warm (ms) |
|---|---:|---:|---:|---:|
| `number-of-blank-nodes` | 495.295 | 10353.986 | 304.610 | 288.647 |
| `group-by-count-object-low-multiplicity` | 294.186 | 8225.203 | 247.591 | 245.439 |
| `exists-join-2-large-large-with-large-result` | 480.040 | 7979.812 | 103.361 | 86.977 |
| `multicolumn-join-large` | 4346.144 | 8670.834 | 5063.725 | 3893.926 |
| `result-size-xlarge` | 35195.214 | 23705.446 | 4921.690 | 4936.475 |
| `01-helmet-select` | 3997.337 | 3849.432 | 206.402 | 156.296 |
| `11-com-company` | 7351.828 | 6929.339 | 5076.618 | 187.305 |
| `12-common-long` | 8841.513 | 8243.871 | 6180.569 | 333.390 |
| `13-rare-long` | 69742.154 | 1113.607 | 91619.582 | 123.135 |
| `14-unicode` | 1464.331 | 511.478 | 303.925 | 83.693 |

The first-pass median barely moved. Several large outliers raised the total.
During a 7.103-second interval entirely inside the first large EXISTS request,
the server process recorded 731,484 page-ins and 12,733 MiB read. The first
blank-node count had 167,403 page-ins in its sampled interval. Both queries
completed in under 300 ms warm. Paging merits investigation, especially on
first use. These process counters cannot identify the file, tell whether an
access was random or prove repeated eviction.

The [activity table](activity.tsv) includes only requests containing at least
two process samples. Subtract the first from the last inside each request,
without extrapolating to the unobserved ends. The other-Java column gives the
highest sampled sum of CPU percentages for other Java processes. A missing
sample is marked `NA`. Other jobs consumed multiple cores during some queries.

On the extension, 9 of 18 first passes and 12 of 18 warm medians improved.
The `electroencephalography` count returned **9,274** each time. It alone
accounted for 68.629 seconds of the 73.036-second first-pass saving and
91.496 seconds of the 106.316-second warm saving. Excluding that query,
the warm total went from 16.514 to 1.695 seconds. For the unordered
[`helmet` search](../queries/01-helmet-select.rq), the first response became
readable after 124.754 ms. Receiving all 8,740 rows took 3.849 seconds.

## What was checked

All 420 upstream requests matched their archived byte counts and digests.
For the medium, large and extra-large exports we have recorded counts and
digests only, covering 12 of the 420 responses. Of the 72 extension responses,
44 matched run 675 byte for byte and 24 returned the same rows with the same
multiplicities in a different order. The four remaining responses were valid
alternative sets of 25 rows for an unordered LIMIT. Each was checked against
the complete result from that pass. The [checks](proofs.tsv) also cover the
ordered language groups and the ASK result. Agreement with an earlier execution
alone cannot prove SPARQL correctness.

The diagnostic searches followed both timed suites. Their results and any
timeouts are separate from these totals.

## Reproduction and limits

Use the [full format-10 store and first-build instructions](README.md#reproduction-and-limitations)
for 7,919,157,949 statements. Keep the sealed files with the original SPOC/POSC
native pair. Build RDF4J Server Boot 6.2.0-SNAPSHOT at
`60cbf1b977b8b8f48245563f1c2cc1aab6327c7c` with JDK 27 targeting 25. The
server JAR had SHA-256
`56a427fc9157e5eba0b76e56e2cc829c68d36b7b3d1ab92c93e09d6a750dc6ed`.
Its LMDB module contained 3,731 classes. Use the second-open settings with
`-Xmx24g`, 16 visible processors, a 90 GiB shared adjacency allowance,
`requireRestore=true` and `requireExistingPostings=true`. Keep query result
caching disabled. Bind to loopback on port 8080.

Run the [same HTTP protocol, query bytes, checks and ordering as run 675](../checkpoint-24dc978f/http.md#validation-and-reproduction).
Check the repository size, restored components and zero source visits before
starting. The first timed request began 2.400 seconds after readiness. Send
one request at a time with a reusable HTTP/1.1 connection and a 300-second
server deadline. Measure through the final body read.

The filesystem cache was uncontrolled. An earlier strict reopen and a server
attempt that failed in the client before query one had already read the files.
A post-close check on that attempt reported a change during hashing. A separate
audit verified the clean transaction, identities and all five file digests before
run 702. The reason for the original report remains unresolved. Run 675 used a
different revision, a 16 GiB heap and a checkpoint with fewer usable posting
lists. These two observations cannot isolate the effect of a single change.

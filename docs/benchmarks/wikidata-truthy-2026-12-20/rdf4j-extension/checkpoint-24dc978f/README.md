# Full Truthy on a freshly built and reopened adjacency index

On 27 December 2026, RDF4J `24dc978f77a6a36adcccc526421c37002ad4c355` restored
6,938,099 pages in **114.96 seconds** with zero source scans or seeks. The two JVMs
used the same 90 GiB budget. After the fresh build, the account held **82.18 GiB**.
After reopening the same files it held **38.56 GiB**. The two JVMs returned the
same 8,740 label bindings for `helmet`.

[Exact charges and timings](account.tsv) · [File lengths and SHA-256 digests](files.tsv)

The [HTTP benchmark on this checkpoint](http.md) covers all 105 SPARQLoscope
queries and the 18 RDF4J extensions. It includes the slow repeated search for
`electroencephalography` and per-request result checks.

## What the 25% setting covers

The benchmark revision defaulted `rdf4j.lmdb.directAdjacency.mappedPageChargePercent`
to 25. It applies to eligible pageable adjacency bytes. Protected routing data,
ordinary native allocations and lexical search structures keep their own charges.
The operating system can cache more mapped pages than the budget charges.

| GiB, rounded independently | Fresh build | Mapped reopen |
|---|---:|---:|
| Main adjacency, BASE | 46.313 | 15.509 |
| Node–predicate native storage | 15.903 | 3.967 |
| Lexical structures | 19.472 | 18.636 |
| Remaining metadata and statistics | 0.496 | 0.445 |
| **Retained charge** | **82.184** | **38.557** |
| Peak charge | 89.172 | 38.564 |
| Peak sampled process RSS | 107.314 | 85.631 |

The retained charge is the total after the query and diagnostic checks. The lexical
row uses the reported lexical footprint, including its own metadata. The remaining
row subtracts the first three rows from the total in bytes to avoid double counting.
RSS covers the entire process, including the heap, mapped files and other native memory.
The five checkpoint files total **107,596,912,633 bytes (100.21 GiB)** by logical length.
That includes descriptors, lexical state and journaling. File length, RSS and budget
charge measure different things.

During construction the historical 27 GiB private disk quota filled after 1,717
verified windows. The builder reported `fallback=quota`. It continued in memory,
including the entire node–predicate projection. Saving the image left the first
JVM serving those allocations. The second JVM opened the sealed mappings.

The first JVM reported 28,983,083,008 bytes of private mappings and a charge of
11,970,691,072 bytes for them. The savings divided by 0.75 give the pageable
portion. These aligned windows divide exactly at the configured rate.

| Construction mapping | File bytes | Budget bytes |
|---|---:|---:|
| Pageable bodies | 22,683,189,248 | 5,670,797,312 |
| Protected prefixes | 6,299,893,760 | 6,299,893,760 |
| Total already included in BASE | 28,983,083,008 | 11,970,691,072 |

This run did not measure first construction with enough temporary disk allowance
to map every window. Full mapping could change posting admission. The first build
selected four lexical writers from a ceiling of twelve, later reducing to one.
It recorded 788,179 shared-budget refusals, 3,778 heap refusals and 784,415
incomplete posting buckets. These count events or coverage gaps. They cannot
identify which individual trigrams failed or how many statements were affected.

## Startup and label lookup

| Observation | Fresh build | Mapped reopen |
|---|---:|---:|
| Structural readiness from opening the connection | 865.387 s | 114.952 s |
| Lexical completion from the same start | 4,036.155 s | 114.956 s |
| Saved image observed from the same start | 4,334.267 s | 115.008 s |
| Source statement visits across both directions | 15,838,315,898 | 0 |
| First result | 178.662 ms | 93.045 ms |
| All rows including binding checks | 4,470.374 ms | 4,761.097 ms |
| Shutdown and full refund | 13.670 s | 4.048 s |

The startup observations are cumulative. Structural service was available while
lexical work continued. The fresh checkpoint save took 298.037 seconds. The reopen
verified the same five file digests, replayed zero bytes and did no posting repair.
Both processes ran with other activity on the host. These are single observations
in fresh JVMs with uncontrolled filesystem cache state.

```sparql
SELECT ?s ?o WHERE {
  ?s <http://www.w3.org/2000/01/rdf-schema#label> ?o .
  FILTER(CONTAINS(LCASE(STR(?o)), "helmet"))
}
```

On both opens the incoming label domain contained 695,154,989 object IDs and
741,215,281 statements. The folded postings for `hel` and `lme` streamed 6,297,654
and 807,187 candidates respectively. The single-window probes for `elm` and `met`
declined. Both available streams contained all 8,457 matching IDs. The full
needle offered 35,302 candidates. The query selected `nestedLoop(lexical)` and
a separate telemetry execution verified 35,302 values in one candidate scan.
The original filter determined the matches, preserving all 8,740 rows.

## Reproduction

Use the [format-10 Truthy import](../../format-10-load.md#reproduction) with
7,919,157,949 statements, SPOC and POSC. Start with a new copy of the closed native
pair without any adjacency files. Keep that pair in place between the two opens.
The checkpoint checks native file identity. An existing compatible checkpoint
can be used directly for the restore measurement.

The host was an Apple M3 Max with 16 cores, 128 GiB unified memory, APFS and macOS
26.7.2 (25G332). The probe used Zulu 27.0.1.1.1+1, G1 and Java 25 bytecode. Use
`LmdbStore` through `SailRepository`, native evaluation, full direct adjacency in
PREFER mode, build on start and a limit of 96,636,764,160 bytes. Disable the value
overlay, value hash cache and query result cache. Match the imported store's
inline literals, ordered numeric IDs and triple-term indexes. The historical
27 GiB limit below reproduces this particular partial construction.

```text
-XX:ActiveProcessorCount=16 -Xmx16g -XX:MaxDirectMemorySize=94g -Duser.language=en
--enable-native-access=ALL-UNNAMED --add-modules=jdk.incubator.vector
-Drdf4j.lmdb.directAdjacency.snapshot.enabled=true
-Drdf4j.lmdb.directAdjacency.snapshot.minFreeBytes=128849018880
-Drdf4j.lmdb.directAdjacency.snapshot.streamBuildBytes=28991029248
-Drdf4j.lmdb.directAdjacency.mappedPageChargePercent=25
-Drdf4j.lmdb.adjacency.lexicalCoverage=true
-Drdf4j.lmdb.adjacency.lexicalWorkers=12
-Drdf4j.lmdb.adjacency.featureFirstPostings=false
-Drdf4j.lmdb.adjacency.unicodePostings=true
-Drdf4j.lmdb.adjacency.digitPostings=false
-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true
-Drdf4j.lmdb.janinoCodegen.enabled=true
-Drdf4j.lmdb.kernelInterpreter.enabled=false
```

On the second open also set `rdf4j.lmdb.directAdjacency.snapshot.requireRestore=true`
and `rdf4j.lmdb.directAdjacency.snapshot.requireExistingPostings=true`.
Check the startup log for the restored page total and zero source visits.
After lexical completion and image verification, check that a candidate stream
is available before timing the prepared query. This can warm metadata. Start the
timer immediately before execution. Record the first binding, validate and collect
the rows, then stop the timer before sorting or hashing. Run telemetry separately.

For the duplicate-sensitive result check, encode each of the subject IRI, literal
label, language tag (empty when absent) and datatype IRI as UTF-8 with standard
Base64 padding. Join the encoded fields with `|` and append LF. Sort the resulting
ASCII lines, retaining duplicates. Their concatenated SHA-256 was
`45c7299a6378b07a059fc2fbb881ad709b2207fd790e77345ee7db30acb2b6ca`.

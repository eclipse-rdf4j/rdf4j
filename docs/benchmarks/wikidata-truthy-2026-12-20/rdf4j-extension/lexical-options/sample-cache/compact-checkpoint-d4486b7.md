# Reopening Truthy sample checkpoints with compact postings

On 27 December 2026 the 1% and 10% whole-subject samples each opened in three fresh
JVMs. The first built a checkpoint on a private copy of the native files. The
second required a mapped restore and allowed a posting extension. The third
required a mapped restore with no further work on the postings. Both reopens
of both samples visited **zero** source statements. The 10% sample had partial
posting coverage and did not pass the strict coverage check.

## What the reopens saved

| Sample | Statements | Build visits | Build, structure ready | Build, lexical observed | First reopen, structure ready | First reopen, lexical observed | Final reopen, structure ready | Final reopen, lexical observed |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | 79,047,355 | 158,094,710 | 8.196 s | 32.854 s | 5.659 s | 5.820 s | 5.613 s | 5.784 s |
| 10% | 791,424,263 | 1,582,848,526 | 121.006 s | 174.605 s | 18.919 s | 32.040 s | 17.451 s | 17.588 s |

Build visits count the statement visits for the two directions in
`pass3SourceVisits`. The lower-level cursor scanned 158,103,921 rows at 1%
and 1,582,859,693 rows at 10%. Both counters were zero on each reopen.

Each time starts just before opening the repository connection. The observer
checked structural readiness, ran a two-predicate count and then checked
lexical readiness. The lexical times include the count and are upper bounds on
when the summaries became available. The times exclude JVM startup, seed
validation, checkpoint finalization and shutdown. There was one trial per
size, with concurrent work on the host and a potentially warm file cache.
Use the visit counts for regressions. The times cannot predict cold full-store
performance.

| Sample | Initial five files | Final five files | Posting owners added | Keys examined in extension | Dictionary reads in extension | Unresolved buckets on final reopen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | 3,628,861,380 B | 3,628,861,380 B | 0 | 0 | 0 | 0 |
| 10% | 13,856,867,789 B | 15,489,961,230 B | 9 | 13,680,856 | 13,489,341 | 14 |

The five files include the primary payload and descriptor, posting payload and
descriptor, and the clean reference in `adjacency.snapshot.redo`. The totals
measure logical file lengths. A replacement temporarily coexists with its
predecessor. The primary files remained unchanged. Neither final reopen
needed a repair. Both stores returned their charged bytes on shutdown. The
original seeds were unchanged and both disposable copies were removed.

## Search coverage

On a scale of 65,536, the anchor sampling threshold was 65,536 for the 1%
build and 46,707 for the 10% build. The 10% build saturated eleven posting
buckets in one physical index shared by
`schema:name`, `rdfs:label` and `skos:prefLabel`. The first 10% reopen
added nine indexes. One, for `schema:description`, had three more saturated
buckets. Summing the per-predicate diagnostics gives 36, since the three
aliases each report the same eleven. The owner count gives **14**. There were
no refused or discarded buckets and no missing blocks.

On the 10% sample, predicates with a posting index covered 247,787,772 of
285,172,049 dictionary literal memberships on the initial build and 261,277,113
on the final reopen. Each object counts once per predicate, including aliases.
A predicate with an index can still have incomplete buckets. Nine remaining
predicates accounted for 21,024,497 memberships. Each had one page where the
engine could not certify that every object was a literal.

The query result cache was disabled. The observer counted the union of
birth and death dates first, obtaining 99,492 and 1,001,864 rows respectively.
After lexical readiness it requested telemetry on the case-sensitive label
query, then evaluated it to completion. The result multiset matched across
all three processes at each size.

```sparql
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
SELECT (COUNT(*) AS ?n) WHERE {
  { ?s wdt:P569 ?o } UNION { ?s wdt:P570 ?o }
}
```

```sparql
SELECT ?s ?o WHERE {
  ?s <http://www.w3.org/2000/01/rdf-schema#label> ?o .
  FILTER(CONTAINS(STR(?o), "helmet"))
}
```

| Sample | Candidate IDs | Distinct matching IDs | Rows | SHA-256 of sorted bindings |
| --- | ---: | ---: | ---: | --- |
| 1% | 291 | 46 | 46 | `902c2fd4d68f4b7fdf82b5f0b28064ff204b9836b699c1c68172c3ab2be2bfa8` |
| 10% | 893 | 487 | 489 | `a83400a01fc1ad5c94d7108488dbfc5f85cdd5f0e4d788b6d0d184e71451c036` |

Encode the subject string, label, language tag or empty string, and datatype
IRI separately as UTF-8 followed by standard Base64. Join the four fields
with `|`, append LF, sort the resulting ASCII records lexicographically,
preserve duplicates and hash the concatenation.

## Reproduction details

Use the [whole-subject sample and seed procedure](README.md) and the
[reference host and dataset](../../../README.md). The Apple M3 Max had 128 GiB
of unified memory, APFS and macOS 26.7.2. The reader was RDF4J
`6.2.0-SNAPSHOT`, commit `d4486b72bc1f29571299701d3d96679386782609`,
compiled for Java 25 and run on Zulu 27.0.1.1.1+1. The local boot JAR had
SHA-256 `e238d8d44fb68ae4c181e940e5ee1e36f9196b23efc49f985f1eda49af6066d7`.
Independent builds and native files need their own verified hashes.

Use format 10, SPOC and POSC, full direct adjacency in prefer mode, startup
build enabled, native evaluation and Janino enabled, value overlay and value
hash cache disabled. Match the seed's inline literals and ordered numeric IDs.
The JVM saw 16 processors with 12 build workers, `-Xmx16g`,
`-XX:MaxDirectMemorySize=94g`, native access and the incubator vector module.
The shared adjacency allowance was 90 GiB. The build allowed 32 GiB of
streaming space and charged eligible mapped pages at 25%. Unicode and native
lexical postings were enabled. Feature-first and dedicated digit postings
were disabled.

Use the verifier's preparation option to check both reopens. The 10% case
requires explicit partial coverage acknowledgement at this revision. The
historical observer also ran the queries above. Use that same order for
result checks. The fixture verifier itself checks
checkpoint and posting reuse separately from these query results.

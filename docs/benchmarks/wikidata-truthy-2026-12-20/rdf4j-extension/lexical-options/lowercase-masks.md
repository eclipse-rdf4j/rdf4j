# Lowercase substring masks on Truthy

On 27 December 2026, the 10% whole-subject sample had 71,035 incoming
`rdfs:label` pages. For `helmet`, length alone ruled out 3,412 pages.
Lowercase character checks added 1,656 pages. Adjacent lowercase pairs
added another 102. **92.72% of the pages still needed consideration.**
Retaining usable ID lists is essential for this query.

## What the query used

```sparql
SELECT ?s ?o WHERE {
  ?s <http://www.w3.org/2000/01/rdf-schema#label> ?o .
  FILTER(CONTAINS(LCASE(STR(?o)), "helmet"))
}
```

The native nested loop selected a posting cursor on both samples. The
engine checked the filter on the surviving IDs and expanded the matching
statements. First execution and mapped reopen gave identical counts.

| Sample | Label IDs | Cursor | IDs verified | Matching IDs | Result rows | Pages containing matches |
|---|---:|---|---:|---:|---:|---:|
| 1% | 7,362,751 | Trigram | 291 | 77 | 77 | 72 |
| 10% | 72,736,116 | Segment | 893 | 893 | 899 | 861 |

The case-sensitive control used `STR(?o)` and returned 46 and 489 rows.
An independent POSC traversal decoded labels and verified both complete
result bags. The 10% folded query found multiple subjects for some labels.
Counting distinct object IDs would have undercounted the answers.

On the 1% sample the `met` list was available, but the execution profile
corresponded to a three-list intersection of `lme`, `elm` and `hel`.
The fourth list fit the cost threshold. At least one shorter list did
not satisfy the strict order check required for the four-way merge.
Both the fresh build and the mapped reopen showed this behavior.

## What a scan could skip

These counts come from a separate probe of every physical label page.
They measure rejection opportunities if a scan needs the page. They do
not measure disk reads, operating system page faults or query latency.
Only `helmet` was also executed as a query and checked exhaustively.

The middle columns are cumulative. Start with the minimum possible original
length, then add lowercase character hashes at shard and page-group level,
then lowercase pair hashes at shard level. The full probe also checks the
possible original spellings where safe. All counts matched after restore.

| Needle | 10% length | + characters | + pairs | Full probe | Share of 71,035 pages | Full probe on 1% of subjects (7,191 pages) |
|---|---:|---:|---:|---:|---:|---:|
| `helmet` | 3,412 | 5,068 | 5,170 | 5,170 | 7.28% | 462 |
| `bergen` | 3,412 | 5,087 | 5,169 | 5,169 | 7.28% | 462 |
| `tromsø` | 3,412 | 11,914 | 15,679 | 15,679 | 22.07% | 896 |
| `ж` | 0 | 39,360 | 39,360 | 65,554 | 92.28% | 6,511 |
| `жa` | 3,062 | 39,757 | 66,720 | 70,388 | 99.09% | 7,141 |
| `東京` | 3,062 | 63,742 | 64,473 | 65,989 | 92.90% | 6,539 |
| `߆` | 0 | 69,558 | 69,558 | 71,021 | 99.98% | 7,185 |
| `1234` | 3,309 | 5,012 | 5,820 | 5,820 | 8.19% | 500 |
| `zzqxvjkq` | 3,732 | 5,773 | 58,433 | 58,433 | 82.26% | 4,766 |

For example, the pair test alone could reject 4,012 pages for `helmet`,
but 3,910 of those pages were already covered by length or character checks.
For `жa` (Cyrillic followed by Latin), the pair test added 26,963 pages.
An absent bit can rule out a match. Bits can also collide or come from
different values, so positive probes still require verification.

## Reproduction conditions

* RDF4J `719e413fbe2f7144d6ce5b76488ec892880b5c32` on an Apple M3 Max
  (Mac15,9, 128 GiB, macOS 26.7.2 build 25G332). Zulu 27.0.1.1.1+1
  targeting Java 25, English locale, Vector API enabled, 16 visible
  processors and 12 build workers. Other processes ran concurrently.
* Use the [verified whole-subject samples](sample-cache/README.md) and a
  disposable copy of each format-10 SPOC/POSC seed. The samples contained
  79,047,355 and 791,424,263 statements. Keep the native files in place
  between the fresh build and mapped reopen. Both version-7 restores
  reported zero primary scan visits.
* Use a 16 GiB heap, 90 GiB shared adjacency allowance, mapped page charge
  of 25%, native evaluation, Janino, native postings and Unicode postings.
  Build full direct adjacency on startup in `PREFER` mode. Disable the
  value overlay, value hash cache, query result cache, feature-first
  postings and separate digit postings. Wait for lexical completion and
  checkpoint persistence before querying.
* Record `lexicalProbeValuesVerifiedActual` and the trigram or segment
  cursor in execution telemetry. Compare all returned subject, label,
  language and datatype bindings as a bag with the ordered POSC reference.
* To repeat the page probe, bind the explicit incoming label plane on
  the same exact view. Walk partition-local pages, passing a limit of one
  to `lexicalMaskGap`. Use the raw minimum length with a no-op
  `NativeLexicalProbe.WordTest`, then add the lowercase scalar words,
  then the pair words. Compare with `NativeFoldedProbe.gap` on each page.
  Map every matching object through `KeyDomain.findPageRow` and check
  that none of its pages were rejected. The experiment used a local
  diagnostic harness. The sample tools supply the inputs.

The smaller samples had enough memory to retain selective postings.
They do not establish coverage or timing for the full Truthy store.

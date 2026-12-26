# Multilingual substring coverage on full Truthy

On 26 December 2026, **151 of 235 unrestricted label searches completed** on
[the second mapped start of f66eceaff4](../checkpoint-f66eceaf/README.md).
There were 103 nonempty results, 48 complete empty results and 84 interrupted
responses. All 84 interrupted searches used the batch path. The engine could
often exploit a small part of a mixed-script needle even when the rest of it
had no useful posting.

This diagnostic ran after the official 105 and separate 18 queries. It used
the full 7,919,157,949-statement SPOC/POSC store, with the same Java 27 runtime,
Java 25 bytecode, 16 processors, 90 GiB adjacency budget and 16 GiB heap.
The long-anchor and Han-pair index was available. Feature-first and dedicated
digit postings were disabled. The server and filesystem caches had already
served other queries. These are sequential observations at differing deadlines.
Keep the results separate from the scored workloads.

## Where execution changed

The [case list](cases.tsv) preserves the exact UTF-8 spelling, including combining
marks, spaces and joiners. [Request times](labels.tsv) measure complete HTTP
response bodies for `SELECT ?item ?label` with `LIMIT 25`. Every returned row was
checked against the original condition. The count column below comes from a separate
unbounded `COUNT(*)` request. [Execution work](telemetry.tsv) comes from subsequent
telemetry requests. K and M retain RDF4J's displayed precision. An asterisk marks a
partial four-second profile. The evaluation count is the row term domain counter.

| Search | Operand | SELECT ms | Rows | Full count | Observed strategy | Evaluations |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| `hel` | Lowercase | 6.3 | 25 | — | Batch | 3.5K |
| `helm` | Lowercase | 61.0 | 25 | — | Batch | 54.1K |
| `helme` | Lowercase | 15.5 | 25 | — | Nested loop | 33 |
| `helmet` | Lowercase | 14.2 | 25 | 8,740 | Nested loop | 69 |
| `hElMeT` | Raw | 787.9 | 0 | 0 | Nested loop | 28.2K |
| `loǥ` | Lowercase | ≥5,000 | — | — | Batch | 4.5M* |
| `loǥh` | Lowercase | 2.2 | 0 | 0 | Nested loop | 0 |
| `helmǥt` | Lowercase | ≥5,000 | — | — | Batch | 4.5M* |
| `hǥlmet` | Lowercase | 5.2 | 0 | 0 | Nested loop | 13 |
| `東京` | Raw | 72.1 | 25 | 11,804 | Nested loop | 26 |
| `東1京` | Raw | ≥5,000 | — | — | Batch | 4.7M* |
| `Москва東京` | Raw | 91.6 | 0 | 0 | Nested loop | 12.3K |
| `北京🚀` | Raw | 117.7 | 0 | 0 | Nested loop | 27.5K |
| `qxz` | Lowercase | 4.1 | 19 | 19 | Nested loop | 19 |
| `qxzv` | Lowercase | 1.2 | 0 | 0 | Nested loop | 0 |

Three different costs matter here.

* **Finding a usable anchor.** The five-letter prefix of `helmet` opened a posting.
  `loǥh` could prove absence with no row evaluations, while dropping the last character
  caused a scan. An adjacent Han pair survived the addition of punctuation and emoji.
  Inserting a digit between the characters lost that pair.
* **Rejecting false positives.** The mixed-case spelling `hElMeT` sent about 28,200
  candidates through verification without a match. Likewise the Han pair in
  `北京🚀` was useful for pruning, yet the surviving values still needed verification.
  Extra precision is valuable in this situation.
* **Paging during scans.** A search for lowercase `tromsø` timed out at 50 s.
  The process counters measured 27.35 GiB of reads and 1,773,906 page-ins over
  48.39 s strictly inside that request. The count finished in 49.833 s with 3,027
  matches and 76.51 GiB of process reads over a 49.12 s sample. In companion
  profiles both batch and forced nested loop lacked a posting. They evaluated
  approximately 4.3 million and 102,300 terms respectively in four seconds.
  The process counters include background activity and cannot distinguish sequential
  reads, random reads or repeated reads of the same pages.

These results motivate a common Unicode scalar index for letters, digits,
punctuation, combining sequences and supplementary characters. Preserve selective
longer anchors and allow one useful part of a needle to narrow a query. Any
hashed or partial candidate set still needs a check against the actual literal.
Missing coverage must retain all possible matches.

## What was checked

| Population | Queries | Completed | Timed out | Complete empty |
| --- | ---: | ---: | ---: | ---: |
| Initial unrestricted, 50 s each | 6 | 3 | 3 | 0 |
| Remaining original, 12 s each | 66 | 35 | 31 | 2 |
| Boundary probes, 5 s each | 163 | 113 | 50 | 46 |
| Known-positive held-out labels, 3 s each | 56 | 41 | 15 | 0 |
| Fixed 110 subjects, complete bags | 235 | 235 | 0 | 180 |
| Fixed 110 subjects, tagged counts | 434 | 434 | 0 | 0 |

Timeouts produced incomplete bodies even when the HTTP status was 200. The
unrestricted screen checked the server interruption records. A dash in a result
column means unavailable. Results with fewer than 25 rows received an additional
count check. All 48 complete misses, seven short positives and nine full slices
agreed with `min(25, COUNT(*))`. The two query shapes can share an index, so this
comparison cannot rule out a common omission. Without `ORDER BY`, a matching
25-row slice can legitimately differ between executions.

The [held-out searches](held-out.tsv) use complete labels present in the subject
fixture as new raw needles. The first 56 in the interleaved order fit the time
window. Each returned row was checked. For each completed response shorter than
25 rows the source binding was also required. All 28 needles with adjacent Han
characters finished. Of 28 other non-ASCII strings containing a run of at least
five ASCII letters, 13 completed. These selected strings describe coverage edges
and do not estimate the language distribution of the dataset.

The [unfiltered subject query](subjects.rq) returned 26,452 full label bindings
in 434 language tags. Applying ordinary substring tests to those bindings in
Python and comparing multisets verified all 14,980 returned bindings from the
[235 constrained searches](restricted.tsv). For lowercase, the check used
whole-string Python lowercasing with no normalization. The agreement is specific
to this corpus and runtime. The [tagged cases](languages.tsv) use one positive
needle from every observed language tag, including 48 tags with subtags. All 689
expected occurrences matched using language-compatible operands. An early additional
pass accidentally inherited the subject constraint and is excluded from these tables.

The [33 identifier controls](identifiers.tsv) compare inventory and catalog
numbers, ISBN, ISSN and ORCID with archived references. Every response matched
as a multiset. The order changed on `19-inventory-folded`. Query 21 matched 2,646
rows on the P528 substring `08020`. Use these controls to test Unicode coverage
across predicates with different character distributions.

## Replay a query

Run these commands from this directory. The helper verifies the request hashes
before emitting UTF-8 SPARQL to standard output. Omit the case name to list choices.
It performs no network activity.

```sh
python3 -B -m unittest test_contains
python3 -B contains_queries.py unrestricted e096-gap
python3 -B contains_queries.py bound accent-decomposed
python3 -B contains_queries.py languages zh-tw
python3 -B contains_queries.py held-out u000
```

Use HTTP/1.1 POST with `application/sparql-query`, request
`application/sparql-results+json` and read to the end of each response.
The identifier controls used TSV. For unrestricted runs, use the order and
timeout in `labels.tsv`. For the bound and language panels use 10 s per request.
Start from the unfiltered subjects for the independent reference. Each bound SELECT
returns all results. Compare the multiset of item and label together, including
language tags. To repeat a count check replace the projection with
`SELECT (COUNT(*) AS ?count)` and remove the limit. Use 65 s for `tromsø` and
5 s for the other count checks.

In the timing file, `first_ms` measures the first complete binding visible to the
HTTP client. Buffering can move this close to the drain time. `log_strategy`
is the dispatch event, when present. For the independent plan pass use the same
query text with `explain=Telemetry`. The 104 fast-case profiles used 7 s, the
22 targeted profiles used 4 s, including forced `lmdb-forced-strategy=nestedLoop`.
Eleven targeted profiles stopped at the deadline. Counter columns use a dash when
the engine emitted no measurement. Read and page-in deltas use interior pairs of
one-second process samples. Short queries often have no such interval.

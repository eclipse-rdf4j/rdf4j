# RDF4J extension

The [format-8 HTTP comparison](checkpoint-format8/README.md) covers all 492 scored
requests and 48 separate diagnostics. It records the first-pass gains, warm
regressions and gaps in the restored posting lists.

The [full Truthy run on 27 December](checkpoint-0dc42e00/http.md) includes all 105
upstream queries and 18 extension queries over four passes. The [first build and
reopen](checkpoint-0dc42e00/README.md) show how the OS reclaimed mapped pages during
construction, how seven lexical workers used the available cores and which parts of
the checkpoint the reader still reconstructs at startup.

The [format-7 checkpoint measurement](checkpoint-24dc978f/README.md) compares a fresh
adjacency build with a verified mapped reopen on full Truthy. It breaks down the 90 GiB
budget, explains which mapped pages received the 25% charge and checks the ID lists
used by the case-insensitive `helmet` search.

The [27 December checkpoint comparison](checkpoint-d72192ce/README.md) covers two more
complete runs of the 105 queries and 18 extension queries. It also reports the separate
ordered searches, including an initial 160.431 s title search for `Ж` that finished in
428.905 ms on repeat. All three JVMs reused the same five files. Filesystem cache state varied.

The [two cold checkpoint starts on c20f11a1](checkpoint-c20f11a1/README.md) compare
the same executable and the same five checkpoint files. They include the original 105
queries, all 18 extension queries and separate multilingual searches. The report
distinguishes the first request from warm repeats and records the searches that timed out.

The [two checkpoint starts on f66eceaff4](checkpoint-f66eceaf/README.md) include
the original 105 queries and all 18 extension queries. The separate
[multilingual substring panel](contains/README.md) tests Unicode coverage,
case handling, punctuation and known misses on Wikidata labels and identifiers.

The [cold checkpoint benchmark](cold-105.md) measures all 105 upstream queries
after a verified eviction and restart, with three more full passes for comparison.
It includes [per-query timings and digests](cold-105.tsv) and a
[checkpoint reuse check](lexical-options/checkpoint-reuse.md).

The [enabled-first comparison](lexical-options/feature-first-06e42de7.md) and the
[control-first comparison](lexical-options/feature-first-46b2d642.md) report initial and
repeated requests for each query. They used separate RDF4J revisions on format 10.

Earlier runs include [Truthy readiness and search](native-69e07545.md),
[lexical search and reader reuse](native-a3fa0917.md),
[search under memory pressure](native-df269441.md),
[repeated catalogue searches](native-326c890b.md)
and [native postings and identifiers](native-c786ac98.md) for all 141 queries,
including first-use and repeat times. See the [16 GiB heap results](coverage-ce537c67.md) and the
[earlier 22 December run](routes-2026-12-22.md) for all 18 results.

See [format-10 label and identifier postings](format-10-postings.md) for
separate candidate counts and memory measurements on the new import.
The [dictionary crossover study](lexical-crossover.md) compares direct reads,
character counts and postings on synthetic values.

These 18 Wikidata Truthy queries measure label search in different SPARQL
contexts. Score them separately from [SPARQLoscope's 105 queries](../README.md).
The extension has its own [ordered SHA-256 manifest](inputs.sha256). No upstream
score, denominator or comparison with Fluree includes these queries.

| IDs | What they exercise |
| --- | --- |
| 01–04 | Project labels containing `helmet` after `LCASE(STR(?label))`, then restrict to companies, English language ranges or the first 25 matches |
| 05–07 | Keep matches without a country and expand multiple countries with OPTIONAL, test existence with ASK, then return companies with at least one matching label |
| 08–09 | Count matches with lowercase folding and compare with case-sensitive `Helmet` |
| 10–11 | Count case-sensitive `com` matches across all labels and within companies |
| 12–14 | Compare longer folded needles `university of` and `electroencephalography`, then search for `東京` |
| 15 | Count folded helmet matches per language, including the empty language tag, ordered by language |
| 16 | Count `com` with `LCASE(STR(?label))` for comparison with query 10 |
| 17 | Return up to 100 matching company and label rows for an interactive search |
| 18 | Count folded `loǥhg` with a character outside the default alphabet |

Company means the direct triple `wdt:P31 wd:Q4830453`. The long needles target
common and rare text. Report actual counts to establish their selectivity.
COUNT(*) preserves solution multiplicity. EXISTS returns each qualifying
company once even if several labels match.

## Run

Use Python 3.9+ and curl. Follow the [dataset and server instructions](../README.md)
and wait for structural and lexical readiness. Record the data digest, server
revision, configuration, locale and cache state. Run the original workload
separately and record its order relative to the extension. Prior searches can
affect learned results. From this directory run

```sh
python3 -B -m unittest test_extension
python3 -B extension.py extension-runs.tsv --port 18897 --repeats 3
```

Use a fresh output path. The client verifies the manifest before any requests
and checks the same 7,919,157,949-statement repository and empty ASK as the
original runner before and after measurement. Each query runs consecutively
in manifest order. Run 0 records the first request for that file and is excluded
from scoring. It may already benefit from earlier queries. The next three runs
by default each have a 300-second timeout. Curl times HTTP/1.1 POST through
complete download. ASK requests SPARQL JSON, all other queries request TSV.
Temporary responses are removed on normal completion and exceptions.

On macOS, optionally append `--server-pid "$SERVER_PID"` with the local RDF4J
JVM's PID. This adds `pageins`, `read_bytes` and `written_bytes` to each row.
The client samples process counters immediately before and after curl, outside
curl's timer. Verify the PID belongs to the endpoint and keep the server idle
apart from the benchmark. Background JVM work contributes to these deltas.
They cannot distinguish random from sequential I/O or identify the file read.
Sampling stops with an error if the process changes or a counter decreases.
Omit the option for the original six-column format.

The output records milliseconds, bytes, response SHA-256 and the Boolean,
scalar count or number of data rows. Repeats must match run 0 on unordered
TSV row multisets, ordered grouped output, counts and Boolean answers.
Unordered LIMIT compares only row count because the subset can vary.
These are repeatability checks, not a correctness oracle. An error stops
the run and leaves the partial log without a score. Report first requests
separately from the per-query upper medians of measured repeats. The extension
summary gives each query one vote and reports sum, arithmetic mean, geometric
mean and median of those medians in milliseconds.

## Identifier searches

Run [19–24](identifiers.sha256) separately to test digits, punctuation and
mixed case on five Wikidata properties. The default command still runs only
the 18 label queries. Score each suite independently of the upstream 105 queries. Record execution order and the configured trigram alphabet.

```sh
python3 -B extension.py identifiers.tsv --identifiers --port 18897 --repeats 3
```

| Query | Direct property | Substring | Result | Expected rows or count | Example matching item |
| --- | --- | --- | --- | ---: | --- |
| [19](identifiers/19-inventory-folded.rq) | Inventory number P217 | `gro0824` after LCASE | Item and identifier | 3 | Q122922936 |
| [20](identifiers/20-inventory-mixed.rq) | Inventory number P217 | `3RJ00` | Count | 92 | Q114897659 |
| [21](identifiers/21-catalogue-digits.rq) | Catalogue code P528 | `08020` | Item and identifier | 2,646 | Q111338670 |
| [22](identifiers/22-isbn-13.rq) | ISBN-13 P212 | `978-80-2` | Count | 39,835 | Q122100755 |
| [23](identifiers/23-issn.rq) | ISSN P236 | `90-02` | Item and identifier | 26 | Q96326275 |
| [24](identifiers/24-orcid.rq) | ORCID P496 | `-7773-` | Count | 199 | Q87609356 |

The runner validates each response against a direct POSC scan of the five
properties on the pinned snapshot. The scan counts matching statements and
skips blank nodes. For nonempty two-column results in queries 19–36, the
runner also checks the SHA-256 of the complete TSV bindings sorted by byte
value. It excludes the header, preserves duplicates and joins rows with LF
without a trailing LF. This check assumes RDF4J's TSV serialization.
Validation runs after the timed HTTP request.

The example items come from the benchmark snapshot. Query 19 matches
`0022.GRO0824.III`. Queries 20–24 use case-sensitive CONTAINS over STR.
Preserve leading zeros and separators. Some objects are blank nodes, so
the filter must preserve expression errors. Check projected answers as
unordered multisets of complete TSV rows and compare counts exactly.

For an alphabet comparison, run once with the default configuration and
again on a fresh build with `-Drdf4j.lmdb.adjacency.trigramExtraCharacters=0123456789.-`.
Compare answers, candidate counts, fallback routes, build cost and memory
as well as timings. A matching result alone does not prove index use.

## Verified misses and searches outside the alphabet

Run these optional workloads separately. Neither changes the existing manifests.
The runner checks the expected counts on every response, including
first use. These expectations refer to the pinned Truthy snapshot. A newer
dataset could contain a previously absent string.

```sh
python3 -B extension.py misses.tsv --misses --port 18897 --repeats 3
python3 -B extension.py outside.tsv --outside --port 18897 --repeats 3
```

The [misses](misses.sha256) distinguish three reasons for a zero result.
The checks below used a direct scan of the corresponding POSC object IDs,
including 1,528,985 inventory IDs, 218,173 ISSN IDs and 253,591 ISBN-13 IDs.
Blank nodes give no STR match. Count each trigram once per ID.

| Query | Substring | What the scan established |
| --- | --- | --- |
| [25](misses/25-inventory-repeated.rq) | `0022.gro0824.iiii` | One lowercased inventory value contains all the distinct trigrams but ends with three i’s. Check the complete needle after intersection. |
| [26](misses/26-inventory-unseen.rq) | `013RJ009048ZQX` | Inventory number `013RJ009048` exists, but the case-sensitive trigram `ZQX` is absent. |
| [27](misses/27-issn-near.rq) | `0090-0215` | One digit differs from `0090-0214`. Every trigram occurs somewhere, with no common ID. |
| [28](misses/28-isbn-near.rq) | `978-80-249-4534-8` | One digit differs from `978-80-249-4534-7`. Every trigram occurs somewhere, with no common ID. |

The [outside-alphabet workload](outside.sha256) uses only Cyrillic letters,
spaces, colons, slashes and en dashes. None of these characters belongs to the default alphabet
or the digit and punctuation extensions shown here. The needles also avoid
Han pairs and ASCII-letter anchors. Record any custom alphabet that changes
this coverage.

For predicates admitted to trigram indexing with at most 2,097,152 object
keys at build time, three consecutive unconfigured non-ASCII letters can
share a 14-bit candidate bucket with other trigrams. Check the executed
plan for queries 29 and 31. A bucket can include unrelated identifiers,
so the original filter must verify candidates. Queries 30, 32 and 33–36 remain
fallback controls for these alphabets. Missing coverage or a saturated
bucket cannot prove absence.

| Query | Inventory substring | Distinct matching object IDs | Expected rows or COUNT(*) |
| --- | --- | ---: | ---: |
| [29](outside/29-inventory-cyrillic.rq) | `ЭРЖ` | 1,711 | 1,712 |
| [30](outside/30-inventory-punctuation.rq) | ` : ` (one space on each side) | 9,774 | 9,894 |
| [31](outside/31-inventory-cyrillic-miss.rq) | `ЭРЖЖ` | 0 | 0 |
| [32](outside/32-inventory-punctuation-miss.rq) | ` : : ` (three spaces and two colons) | 0 | 0 |
| [33](outside/33-inventory-slash.rq) | ` / ` | 560 | 663 |
| [34](outside/34-inventory-dash.rq) | ` – ` | 346 | 346 |
| [35](outside/35-inventory-slash-miss.rq) | ` / / / ` | 0 | 0 |
| [36](outside/36-inventory-dash-miss.rq) | ` – – ` | 0 | 0 |

Queries 33–36 return item and identifier bindings. Every slash or en dash
(U+2013) has a space on each side, including at the ends of the needle.
Query 33 checks that repeated identifiers retain all their items. Compare
queries 29–32 separately when using results from the original four queries.

The runner checks the last column on every request. A direct scan of all
1,732,780 P217 statements in this Truthy snapshot tested the original strings
with case-sensitive substring matching. It skipped blank nodes, for which
`STR` raises an error. Counting each matching statement preserves items
that share an inventory number.

## Configuring the in-memory trigram alphabet

The default alphabet includes ASCII a–z and A–Z. To extend it, set the following
JVM property before building adjacency and keep it fixed throughout the run.

```sh
'-Drdf4j.lmdb.adjacency.trigramExtraCharacters=0123456789.,-æøåÆØÅǥ'
```

The value is a literal sequence of Unicode code points. Spaces and commas are
characters, and repetitions have no additional effect. Include both cases
for case-sensitive counts. The folded index uses the lowercase class. Record
the exact setting with results. Up to 76 extra distinct characters fit the
bounded directory. More characters increase its size roughly cubically.
Changing the property requires a new adjacency build to cover existing data.
No change to the on-disk store or bulk load is needed.

With the default alphabet, query 18 can use the three overlapping patterns
`lo*`, `o*h` and `*hg`. Here `*` means one scalar, including a newline. A hit
is only a candidate. The query still checks the complete expression. With
`ǥ` included all three triples can be indexed directly. Missing or saturated
lists cannot exclude values. When no complete anchor survives, the ordinary
scan remains available. Record both the query plan and result count. An
absent needle alone does not demonstrate search performance on positive hits.

## Coverage and verification

A rejection can use a partial summary when it covers the particular ID or
page and proves that a necessary condition fails. Other positions remain
unknown and continue through normal evaluation. A missing entry in an
incomplete table gives no evidence of absence.

Driving a scan from IDs requires a complete superset for the visible
snapshot. The engine may skip a saturated list and intersect other complete
mandatory lists. It falls back if none is available. Only a complete empty
list or intersection proves that there are no matches. A possible match
does not prove a filter and cannot be complemented to implement negation.

For a candidate scan, the engine checks visibility before reading the
dictionary, evaluates the original expression on each surviving value and
uses the visible statement multiplicity. For example, `loXhg` passes all
three wildcard checks for query 18 and fails the full comparison. This
differs from exact counts or previously verified page results, which can
answer their original expression directly.

Lists grow to 4,096 IDs. Above that bound they lose coverage and release
their payload. An alphabet exceeding 76 extra code points declines the
optional index. The other adjacency paths remain available.

Lexical search and the rest of the in-memory adjacency index draw from
the same configured `directAdjacencyMaxBytes` account. Builders, resident
lists, growth and old versions held by readers consume the balance. There
is no separate lexical byte limit or fixed reservation. A larger repository
limit can allow more lists to be built, while complete coverage and the
per-list bound still govern whether an individual search can use them.

### Monitoring lexical builds

The lexical build coordinator logs INFO progress every 10 million
successfully summarized literal rows by default. Set the JVM option
`-Drdf4j.lmdb.adjacency.lexicalProgressValues=1000000` for one million,
or set it to zero to keep just the final total. Workers report completed
pages or batches, so crossing several thresholds can produce one message.

`literalRows` counts physical literal roots on accepted pages. Multiple
statements in one row count once. A literal in different predicates or
continuation rows can count more than once. This measures work completed
during the build. Check `installedEligible`, `refusals` and `discarded`
in the final log to confirm publication and coverage. The older `keys`
counter includes visits to other kinds of terms as well.

### Full Truthy run, 21 December 2026

The [label sample](sample.md) improved, but the full-store extension
**did not finish**. After the upstream suite, the first request for
[01-helmet-select](queries/01-helmet-select.rq) hit the 300 s deadline.
The client received 965,478 bytes before timeout. The server reported
`QueryInterruptedException`. Dispatch chose `irKernelInterpreted` while
compilation was pending. This records the selected strategy but does
not establish the cause of the timeout or how many IDs it pruned.
The partial body has no validated answer. No repeat, queries 02–18 or
post-run telemetry requests ran. There is no extension score.

The upstream 105 queries completed separately. All 420 responses matched
the [previous run](../semantic-rerun.md) in row count and SHA-256.
The [measurements](upstream-90.tsv) include the first request and three
immediate repeats per query. Each query has one digest across all four.

| Upstream only | Total (s) | Mean (ms) | Geometric mean (ms) | Median (ms) |
| --- | ---: | ---: | ---: | ---: |
| First request | 38.316 | 364.912 | 37.200 | 52.802 |
| Median of repeats | 18.800 | 179.050 | 17.560 | 8.281 |
| Previous RDF4J medians | 18.446 | 175.676 | 17.162 | 7.338 |
| Published Fluree 5.0.1 | 444.024 | 4,228.800 | 148.128 | 373.857 |

49 of 105 medians improved over the previous run and 73 were lower than
[Fluree's published times](https://github.com/fluree/benchmark-db/blob/19fba6b57086ff7d1e33a320b0b29cd5eae78605/benchmarks/sparqloscope/reports/wikidata-truthy/REPORT.md).
The 1.92% increase in summed RDF4J medians comes from one run with both
code and budget changes. Hardware, datasets and protocols differ for
Fluree. First use follows index construction without flushing OS caches.

Use the [previous reproduction procedure](../semantic-rerun.md) on the
same 7,919,157,949-statement SPOC/POSC dataset and M3 Max with 128 GiB,
macOS 26.7.2, Temurin 25.0.1+8, eight active processors and 16 GiB heap.
Use revision `63417e3b028c9732035fa362b8cf7d12bd6a164f`, set
`directAdjacencyMaxBytes` to 96636764160 and use
`-XX:MaxDirectMemorySize=94g`. Keep the default trigram alphabet.
The Boot JAR SHA-256 was
`69735add5677ec09d5a01feaa2f3bf881b680cf989cb97f2536cd31e5e9670ca`.
All 3,481 LMDB classes matched. A focused test build ran separately
during lexical construction and finished before query measurement.

Structural publication took 11 min 47 s from build start. The ten-row
native probe succeeded then. Lexical completion took 34 min 6 s from
the same start, with 6,706,960 of 6,706,960 eligible pages installed
and zero refusals. This revision predates the literal row counter.
Run the original suite after lexical completion, then the extension
against the same process.

## Independent check of the first search

On 22 December 2026 I scanned the explicit POSC label partition on a
disposable clone of the same dataset with adjacency disabled. This gives
a target of **8,740 result rows** for query 01 and a count of **8,740**
for query 08. The scan did not run the HTTP queries or validate the
projected bindings.

To reproduce the counts, use the same store and JDK as above. Select
`rdfs:label` in predicate-object-subject-context order and group consecutive
equal object IDs across page boundaries. Count each group once in the ID
column and add its size to the statement column. Decode the label once per
group, apply Java `String.toLowerCase(Locale.ROOT)` to the whole label,
and check contiguous substrings. The last row uses the original spelling.

| Condition | Object IDs | Statements |
| --- | ---: | ---: |
| All labels | 695,154,989 | 741,215,281 |
| `hel` | 6,297,654 | 6,568,118 |
| `elm` | 1,411,717 | 1,521,498 |
| `lme` | 807,187 | 875,676 |
| `met` | 10,293,238 | 10,534,799 |
| All four trigrams anywhere | 8,601 | 8,887 |
| `helme` | 27,242 | 29,154 |
| `elmet` | 11,785 | 12,192 |
| `helmet` | 8,457 | 8,740 |
| Case-sensitive `com` | 8,892,719 | 8,987,729 |

Every individual trigram exceeds the timed revision's 4,096-ID posting
capacity. Even the final match set exceeds its single candidate buffer.
Intersecting all four lists would still leave 144 nonmatching IDs, so a
search must verify the full expression before returning or counting rows.
These counts explain why the bounded access path was unavailable. They
do not apportion the timeout among scanning, dictionary reads and output.

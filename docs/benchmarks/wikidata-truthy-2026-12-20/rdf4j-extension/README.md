# RDF4J extension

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

The output records milliseconds, bytes, response SHA-256 and the Boolean,
scalar count or number of data rows. Repeats must match run 0 on unordered
TSV row multisets, ordered grouped output, counts and Boolean answers.
Unordered LIMIT compares only row count because the subset can vary.
These are repeatability checks, not a correctness oracle. An error stops
the run and leaves the partial log without a score. Report first requests
separately from the per-query upper medians of measured repeats. The extension
summary gives each query one vote and reports sum, arithmetic mean, geometric
mean and median of those medians in milliseconds.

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

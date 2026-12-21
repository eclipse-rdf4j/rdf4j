# RDF4J extension

These 17 Wikidata Truthy queries measure label search in different SPARQL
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

# External Wikidata workloads

Run each suite independently. Keep these results separate from SPARQLoscope,
the RDF4J extension, DBLP, and diagnostic runs. The runner uses Python 3.10+
and only the standard library. The optional parser check uses JDK 25 and a
local RDF4J build. No external query text or dataset is redistributed here.

| Suite | Rows | Unique query texts | Projection |
| --- | ---: | ---: | --- |
| single_pattern | 399 | 399 | DISTINCT * |
| multiple_pattern | 436 | 436 | DISTINCT * |
| synthetic_bgps | 850 | 849 | DISTINCT * |
| property_paths | 1,683 | 1,680 | DISTINCT ?x |
| wdqs | 298 | 296 | Original Freiburg SELECT |

[MillenniumDB](https://github.com/MillenniumDB/benchmark/tree/39fd57a1aa7c8d7ca9dd5943ea7d0fab9b375be5)
uses Wikidata Truthy from 23 June 2021 filtered to direct properties.
Use that data for upstream comparisons. Mark full Truthy runs as adaptations.
We follow the [BGP](https://github.com/MillenniumDB/benchmark/blob/39fd57a1aa7c8d7ca9dd5943ea7d0fab9b375be5/src/benchmarking/benchmark_bgps.py)
and [path](https://github.com/MillenniumDB/benchmark/blob/39fd57a1aa7c8d7ca9dd5943ea7d0fab9b375be5/src/benchmarking/benchmark_property_paths.py)
wrappers, trimming outer pattern whitespace and choosing LIMIT 100000.
The [Freiburg comparison](https://github.com/ad-freiburg/qlever/wiki/QLever-performance-evaluation-and-comparison-to-other-SPARQL-engines)
uses [named TSV rows](https://ad-research.cs.uni-freiburg.de/benchmarks/wdqs-queries/wikidata-queries.tsv).
Keep every character after the first tab except the line ending. Preserve
source order, IDs, names and duplicates. The pinned MillenniumDB tree has
no license file and we have no redistribution grant for the Freiburg TSV.
Check upstream terms before obtaining or sharing inputs.

## Prepare and validate

From this directory, use new paths for inputs and outputs. Only `fetch`
downloads five static files. The supplied directory is a persistent input
archive. [sources.json](sources.json) pins the raw SHA-256 and SHA-256 of
the compact Python JSON array of [ID, query] pairs with ASCII escaping.
Every operation checks hashes, total rows and unique texts.

```sh
python3 -B -m unittest test_external
python3 -B external.py fetch /path/to/new-inputs
python3 -B external.py audit /path/to/new-inputs > audit.jsonl
python3 -B external.py smoke /path/to/new-inputs /path/to/local/lmdb/target/surefire-reports/TEST-example.xml
```

Supply a trusted local LMDB Surefire XML with java.home and java.class.path
from a JDK 25 build. The smoke parses all 3,666 inputs, checks every wrapped
projection and uses a temporary in-memory graph for cyclic paths, joins and
duplicate elimination. With RDF4J 6.2.0-SNAPSHOT, 3,665 parsed. Freiburg
ordinal 133 repeats the identical `pr:` declaration for
`http://www.wikidata.org/prop/reference/`. The runner records this unchanged
query as unsupported, even if a newer parser accepts it.

Review audit.jsonl before execution. The conservative lexical screen removes
declarations and literals, then flags uses of statement, qualifier, reference
and SERVICE vocabulary for these pinned queries. Of 298 Freiburg texts,
58 contain the statement namespace including declarations. The screen flags
59 statement, 35 qualifier and 11 reference uses, with overlap and zero SERVICE.
On Truthy, 65 rows are excluded for coverage in addition to unsupported #133,
leaving 232 eligible. This screen cannot establish that all other facts are
present. Check ontology and sitelink coverage, variable predicates and empty
answers against the intended dataset before drawing conclusions.

## Local measurement

Run on a dedicated, ready local RDF4J server with result caching disabled.
The client posts only to 127.0.0.1 without redirects, rejects SERVICE, and
requests complete SPARQL Results JSON. Prepare a metadata JSON object with
the following fields for each build. Replace the placeholders.

```json
{
  "build": "exact revision and artifact digest",
  "dataset": "truthy",
  "dataset_sha256": "replace with 64 lowercase hex digits",
  "statements": 7919157949,
  "cache": "warm OS cache, no result cache, record preceding workload",
  "resources": "record host, JDK, CPU, heap and adjacency budget",
  "telemetry": "path to timestamped server route and work evidence"
}
```

Choose `truthy`, `full-wikidata` or `millennium-filtered`. Verify the digest
and explicit count independently. The metadata is supplied by the operator.
Capture server traces externally and align each request by ordinal and
start_ns/end_ns. If unavailable, report route and work as unknown.

```sh
python3 -B external.py run /path/to/new-inputs wdqs control.json control.jsonl --port 18897 --timeout 300
# Switch to the matched candidate on the same snapshot and under the same conditions.
python3 -B external.py run /path/to/new-inputs wdqs candidate.json candidate.jsonl --port 18897 --timeout 300
python3 -B external.py report /path/to/new-inputs control.jsonl candidate.jsonl
```

Use one new output per pass and alternate control and candidate order across
fresh pairs. The runner makes one request per eligible ordinal without retries.
The timeout sets the server limit and socket timeout, with elapsed checks on
reads. first_ms is the client observation of the chunk containing the first
complete binding, null for empty results. ms includes connection, transfer,
and first-binding detection through EOF. JSON parsing for validation and
hashing follow the timer. Allow RAM for the largest full JSON body and its
decoded rows. Bodies stay in memory for one request. Logs retain byte counts,
body and result digests, statuses and errors. Treat interrupted logs as
incomplete. The report rejects truncated runs.

The report gives counts for every status, then successful drain times in ms
for all rows and separately for the first occurrence of each query text.
Bins are ≤1 s, >1 through 5 s, and >5 s. It includes sum, arithmetic and
geometric means, median and nearest-rank p95/p99. Never compare successful
means across different coverage. Compare per-ordinal decisions first.

The digest preserves RDF term JSON and multiplicity. ORDER BY triggers a
sequence check as well as a bag check. Inspect ties and subquery ordering
manually. Blank nodes, SAMPLE, GROUP_CONCAT and potentially binding LIMITs
require independent validation. For unordered cuts verify cardinality,
distinctness where required, and membership against an independent complete
oracle on the same snapshot. For ordered cuts also verify the boundary and
tie group. Do not infer equivalence from matching counts, or from raw byte
hashes alone. No matched performance or full dataset validation is claimed.

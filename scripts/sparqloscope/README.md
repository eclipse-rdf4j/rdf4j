# DBLP SPARQLoscope benchmark

The HTTP runner fetches the published workloads from pinned revisions and
checks their SHA-256 hashes. It sends queries sequentially to a SPARQL endpoint
and requests TSV results. You need Python 3.8 or later, curl, and a populated DBLP
repository. The DBLP SPARQLoscope workload contains 105 queries.

## Run against a running server

Run these commands from the RDF4J checkout. Set the endpoint to the RDF4J Server
repository containing DBLP. Repeat with a fresh results directory for each
server or configuration you want to compare.

```bash
workdir=$(mktemp -d)
runner=scripts/sparqloscope/benchmark-with-archive.py
python3 "$runner" fetch --work-dir "$workdir"
python3 "$runner" run --work-dir "$workdir" --suite sparqloscope-dblp \
    --endpoint 'http://127.0.0.1:8080/rdf4j-server/repositories/dblp?timeout=180' \
    --output-dir "$workdir/results" --timeout 180 --repetitions 1
```

Use `--query-id` to select queries by label or 1-based position. Apply it more
than once to select multiple queries. The same runner supports the published
QLever DBLP workload with `--suite qlever-dblp`; the `fetch` command downloads
both workloads.

Each run writes `results.csv` with status, time to first byte, complete download
time, and row and byte counts. It also saves run metadata and each raw response.
Full download time includes server evaluation, serialization, and HTTP transfer.
The runner records failed and timed-out requests and reports a nonzero exit
status if any request fails.

## Run with LMDB native evaluation and direct adjacency

The launcher requires Bash, Java, `rg`, `lsof`, and `shasum` in addition to the
HTTP runner's dependencies. Supply an RDF4J Server Boot JAR and a dedicated RDF4J
appdata directory containing a preloaded LMDB repository named `dblp`. The
original run used Java 27, an 8 GiB heap, and the 613,629,327-statement DBLP
snapshot. In `Server/repositories/dblp/config.ttl`, declare `ns:` as
`http://rdf4j.org/config/sail/lmdb#` and set `ns:nativeEvaluationEnabled` and
`ns:directAdjacencyEnabled` to `true`.

```bash
workdir=$(mktemp -d)
python3 scripts/sparqloscope/benchmark-with-archive.py fetch --work-dir "$workdir"
scripts/sparqloscope/run-native-suite.sh /path/to/server-boot.jar \
    /path/to/benchmark-appdata 18765 "$workdir"
```

The launcher starts the server on loopback, checks the repository size, and waits
for in-memory adjacency. It confirms native adjacency use with an explain query
before running the full workload once with a 180-second timeout per query. It
stops the server on exit and saves the startup, calibration, and benchmark
evidence in the supplied work directory.

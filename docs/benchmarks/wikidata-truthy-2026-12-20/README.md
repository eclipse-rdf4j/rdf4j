# SPARQLoscope on Wikidata Truthy with RDF4J LMDB

The [RDF4J extension](rdf4j-extension/README.md) adds 18 separately scored label-search queries.

The [enabled-first run](rdf4j-extension/lexical-options/feature-first-06e42de7.md) and
[earlier control-first run](rdf4j-extension/lexical-options/feature-first-46b2d642.md)
compare feature-first postings on the same format-10 dataset. Each comparison includes
the original queries, the extension and 18 additional search controls.

See the [fresh format-10 bulk load](format-10-load.md) for import times and storage costs.

See the [later Truthy rerun with held-out filters](semantic-rerun.md).

See also the [numeric range profile](range-results.md) and the
[21 December semantic summary results](semantic-results.md).

On 20 December 2026 a 6.2.0-SNAPSHOT development build completed **105 of 105 queries**
over 7,919,157,949 explicit statements. The geometric mean of the per-query times was
**133.225 ms**. Six full-label operations consumed 629.044 seconds of the 828.596 seconds
of summed medians. This run measures read-only HTTP queries after index publication.

| Measure | RDF4J LMDB | Fluree 5.0.1 |
| --- | ---: | ---: |
| Completed | 105/105 | 105/105 |
| Lower time on the same query name | 63 | 42 |
| Geometric mean, including P2 and P10 | 133.225 ms | 148.128 ms |
| Median | 128.777 ms | 373.857 ms |
| Arithmetic mean | 7,891.390 ms | 4,228.800 ms |
| Sum of medians | 828.596 s | 444.024 s |
| 10 million rows, full response | 5.253 s | 4.513 s |

These are **different machines and snapshots**. Fluree's [3 December report](https://github.com/fluree/benchmark-db/blob/19fba6b57086ff7d1e33a320b0b29cd5eae78605/benchmarks/sparqloscope/reports/wikidata-truthy/REPORT.md)
uses 8,180,602,084 triples from May 2026 on AWS r7a.16xlarge, 64 AMD EPYC cores,
512 GB RAM and Ubuntu 24.04. The table compares observed latencies without adjusting
for hardware or data. Even selectivity differs. For example, the 95% numeric threshold
exceeds this RDF4J dataset's maximum version. No cross-engine answer equivalence is implied.

## Evidence and timing

* [Per-request TSV](runs.tsv) records all 418 requests including 105 warmups (run 0),
  HTTP and curl status, milliseconds, body bytes, data lines, SHA-256 and local start/end
  times. All returned HTTP 200 with curl exit 0. Response hashes were stable within
  each query, including warmup. The client checked the TSV header and export row counts.
  Hash stability alone does not establish semantic correctness.
* [Per-query TSV](comparison.tsv) pairs all 105 names with the medians from
  [Fluree's raw data](https://github.com/fluree/benchmark-db/blob/19fba6b57086ff7d1e33a320b0b29cd5eae78605/benchmarks/sparqloscope/reports/wikidata-truthy/engines/fluree.tsv).
  A ratio above one means higher RDF4J latency. Delta is RDF4J minus Fluree in ms.
* The client used the filename order in [the manifest](inputs.sha256), one request at a time.
  Keep the extension when sorting filenames. For example, `regex-3-contains.sparql` and
  `regex-3-fixed.sparql` preceded `regex-3.sparql`. Each query had one warmup then
  up to three timed requests. Before another timed request it stopped if elapsed timed
  milliseconds plus the last duration would exceed 300,000 (each rounded to whole ms).
  Only `strbefore` had one measured run (196.061 s). All others had three.
  Use the upper middle sorted time, then weight each query once. Failures would count
  as 600 s for P2 or 3,000 s for P10. There were none.
* Each request used a fresh curl process, loopback HTTP/1.1 POST, raw SPARQL and TSV.
  The timeout was 300 seconds on both sides. Timings use curl time_total through body
  download to a local file. Hashing and counting followed the timer. The client took
  about 52m25s including warmups, repeats and checks (18:03:56–18:56:21 CET).
  It did not flush operating system caches. This is one run with uncontrolled cache state.
* The six costly queries were `strbefore`, `strends`, `strafter`, `regex-3`,
  `regex-3-fixed` and `regex-3-contains`. Each selected the native parallel aggregate
  route. In contrast, `strlen` used the adjacency length summary and took 2.417 ms.
  RDF4J had the lower median on 39 of 42 JOIN, OPTIONAL, MINUS and EXISTS queries.

## Environment and input identity

| Component | Recorded value |
| --- | --- |
| Host | Mac15,9, Apple M3 Max, 12 performance and 4 efficiency cores, 128 GiB unified memory |
| Storage | Internal 8 TB Apple SSD, APFS. The server used a local copy-on-write clone of the closed store. |
| System | macOS 26.7.2 (25G332), arm64, Europe/Oslo, en_US, UTF-8 |
| Java | Eclipse Temurin 25.0.1+8 LTS, macOS aarch64, 64-bit Server VM |
| Build and client | Maven 3.10.0 for reconstruction, Spring Boot 4.1.2, LWJGL LMDB 3.4.2, Python 3.14.4, curl 8.7.1 (x86_64) |
| Input | Wikidata `latest-truthy.nt.gz`, 66,239,062,587 bytes, file mtime 2024-12-06 14:46:24 CET |
| Gzip SHA-256 | `84e9880cb2a50e43a6f5f59015d6e261601cab478303940a40f788ba712667d7` |
| Import | 7,923,563,616 parsed, 7,919,157,949 stored, 1,560,873,637 persisted values, 184,595,151 inline values, 23,456.545 s loader elapsed |
| Loader JAR SHA-256 | `f7eb77e57777899f9208a77dbcb0fd2570f508c22f06f1abccc764bad15925aa` |
| Server JAR SHA-256 | `02c4cc71bb8796db5f08079825df8b2fcc6f10031017d71537282fa6d0db1c05` |

The filename is a rolling alias. The mtime is not a verified dump date. The input is
not redistributed here. Obtain the matching archived file and verify its hash for an
exact data rerun. Report a different digest and count as a separate experiment.
Allow ample space for the import and scratch files. The finished triple and value
data files had apparent sizes of about 375 and 215 GiB respectively.

## Reconstruct the measured sources

The original binaries included local edits. The loader predates the status API, and
both predate the parallel block assembly commit. The following reconstruction matched
**3,382/3,382** loader and LMDB classes in the executable loader and **3,375/3,375**
LMDB classes inside the running server byte for byte. Rebuilt JARs have different
archive hashes, including build timestamps. The commands use the seven production
files from the published source delta and exclude subsequent optimizations.

From a checkout with the referenced history, set JAVA_HOME to Temurin 25.0.1,
put its bin first on PATH and set INPUT to the absolute gzip path. Use a new working
directory on a sufficiently large volume. The commands use Bash and macOS utilities.

```bash
set -euo pipefail
D="$PWD/docs/benchmarks/wikidata-truthy-2026-12-20"
R=$(mktemp -d "${HOME}/truthy-replay.XXXXXXXX")
printf '%s  %s\n' 84e9880cb2a50e43a6f5f59015d6e261601cab478303940a40f788ba712667d7 "$INPUT" | shasum -a 256 -c -
git diff 2695dd2782f88305495d1eff608457e0a03f5deb bcafe6ecb0eaf75dec94c648f8e3f39ae11b0376 \
  -- core/sail/lmdb/src/main > "$R/engine.patch"
build() {
  mkdir "$R/$1"
  git archive "$2" | tar -x -C "$R/$1"
  (cd "$R/$1"
   git apply "$R/engine.patch"
   mvn -B -ntp -T 1C -Dmaven.repo.local=.m2_repo -Pquick clean install)
}
build loader 6e58764a4b5c19a5d2c1a982acf544f172f66f95
build server 0ad60a9deac534bd8f29286d41e01426684e5cf8
```

The builds can use a populated workspace-local Maven cache and `-o`. The trusted
parser is for known-valid data only. Keep the default validation for untrusted input.
Import once, then put the config in the server copy only. The server's map capacities
in [config.ttl](config.ttl) are specific to this import. LMDB format 9 used SPOC and
POSC for statements and SPOC and CSPO for triple terms. Value overlay was off.

```bash
mkdir "$R/tmp" "$R/client"
java -Djava.io.tmpdir="$R/tmp" -Xmx28g --enable-native-access=ALL-UNNAMED \
  -jar "$R/loader/tools/lmdb-bulk-load/target/rdf4j-lmdb-bulk-load-6.2.0-SNAPSHOT-executable.jar" \
  --store "$R/store" --input "$INPUT" --parser trusted --format application/n-triples \
  --statement-indexes spoc,posc --compression fastest --workers 8 --memory 8GiB \
  --partitions 256 --max-open-files 1024 --progress plain
repo="$R/appdata/Server/repositories/truthy"
mkdir -p "$(dirname "$repo")"
cp -cR "$R/store" "$repo"
cp "$D/config.ttl" "$repo/config.ttl"
java -Xmx16g -XX:MaxDirectMemorySize=84g -XX:ActiveProcessorCount=8 \
  --enable-native-access=ALL-UNNAMED -Drdf4j.lmdb.janinoCodegen.enabled=true \
  -Drdf4j.lmdb.kernelInterpreter.enabled=false \
  -Dorg.eclipse.rdf4j.appdata.basedir="$R/appdata" -Djava.io.tmpdir="$R/tmp" \
  -jar "$R/server/tools/server-boot/target/rdf4j-server-boot-6.2.0-SNAPSHOT.jar" \
  --server.address=127.0.0.1 --server.port=18897 > "$R/server.log" 2>&1 &
echo $! > "$R/server.pid"
```

After HTTP startup, issue the readiness requests. Allow time for repository initialization.
Use an unused port and a fresh server directory. Never copy a store open for writes.

```bash
endpoint=http://127.0.0.1:18897/rdf4j-server/repositories/truthy
curl -fsSG "$endpoint" --data-urlencode 'query=ASK {}' -H 'Accept: application/sparql-results+json'
curl -fsS "$endpoint/size"
grep -E 'Adjacency lexical: workers=|Published in-memory adjacency structures:' "$R/server.log"
```

Require true and 7,919,157,949. Wait for the publication line before timing. Native
evaluation and direct adjacency were enabled, with FULL coverage, PREFER mode, build
on start and an 85,899,345,920-byte budget. Both snapshot and applied revisions were
zero. Construction began at 17:22:58.666 CET. Node-predicate projection finished at
17:35:59.494. Two lexical workers installed all 6,706,960 eligible pages with no
refusals. Publication at 18:03:51.586 took 40m52.920s from build start. The adjacency
account peaked at 83,170,872,171 bytes and held 82,279,624,499 at publication.
These figures exclude other process and OS memory.

## Replay the workload

Use the [pinned query set](https://github.com/fluree/benchmark-db/tree/19fba6b57086ff7d1e33a320b0b29cd5eae78605/benchmarks/sparqloscope/datasets/wikidata-truthy/queries).
The [replay client](measure.py) checks [all query hashes](inputs.sha256), drops
lines starting with `#`, joins the remaining lines with spaces and appends a space.
It checks size and ASK again before and after the run. It sends read requests only
and leaves the server running. Keep the results separately from the original run.

```bash
git clone --filter=blob:none --no-checkout https://github.com/fluree/benchmark-db.git "$R/workload"
git -C "$R/workload" checkout 19fba6b57086ff7d1e33a320b0b29cd5eae78605 -- benchmarks/sparqloscope/datasets/wikidata-truthy/queries
python3 "$D/measure.py" "$R/workload/benchmarks/sparqloscope/datasets/wikidata-truthy" "$R/client/runs.tsv"
```

The replay client mirrors the original timing and budget logic. It omits the local
PID check, log polling and retention of small response bodies. Keep the server log
with any new measurements. Retire the disposable working directory only after the
server owner has shut down that instance and saved the results.

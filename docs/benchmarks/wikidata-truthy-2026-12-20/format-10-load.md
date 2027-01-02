# Fresh Wikidata Truthy import into LMDB format 10

The 25 December 2026 import took **3 h 01 min 55.45 s** from process launch
through successful exit. It stored **7,919,157,949 statements** in SPOC and POSC.
No workspace was resumed. This measures bulk loading only. The server,
adjacency build, lexical indexes and query benchmarks are separate.

| Measurement | Result |
| --- | ---: |
| Start and finish, CET | 16:08:54.896 – 19:10:50.429 |
| Monotonic elapsed time | 10,915.451 s |
| CLI elapsed time through validation | 10,598.214 s |
| Remaining time including publication and cleanup | 317.237 s |
| Parsed statements | 7,923,563,616 |
| Parsed statements per second, end to end | 725,903 |
| Stored statements per second, end to end | 725,500 |
| Persisted values | 1,560,873,637 |
| Inline values | 184,595,151 |
| Triple and value data files | 385.71 GiB + 216.82 GiB |
| Minimum free space observed at 30-second intervals | 984.8 GiB |

The CLI captures elapsed time before publishing the generation. Publication
includes hashing the artifacts for recovery. A supervisor sampled the last
reported phase about once per second, so these phase durations are approximate.

| Phase | Seconds |
| --- | ---: |
| Preflight and input staging | 1,204 |
| Value analysis and deduplication | 428 |
| ID planning and dictionary construction | 1,947 |
| ID resolution | 2,229 |
| Native run construction | 1,454 |
| Generation writes | 3,335 |
| Generation validation | 1 |
| Publication and cleanup | 317 |

The [20 December format-9 run](README.md) took 6 h 36 min 18 s by its shell
timestamps and reported 23,456.545 s internally. The new wall time was
54.1% shorter on the same input with identical parsed, stored, persisted and
inline counts. This is a historical comparison. The software, format and JVM
options changed. Serialized builds and focused tests overlapped generation
writes from around 18:11 CET. Neither run isolates the effect of one change.

## Reproduction

Use the [original input](README.md) of 66,239,062,587 bytes with SHA-256
`84e9880cb2a50e43a6f5f59015d6e261601cab478303940a40f788ba712667d7`.
The machine was a Mac15,9 with Apple M3 Max, 16 CPU cores, 128 GiB RAM,
macOS 26.7.2 (25G332) and Temurin 25.0.1+8. The frozen executable came
from the format-10 sync at `9d1bcdabfe97b50d3ec29be1956c52d7938802da`.
Its SHA-256 was `649139f4f24bfaf397a3d0bca326da930b2a3fae69e7a49fbc59c1fd278062d9`.

Build from a clean checkout of that revision without the original report’s
format-9 engine patch. With a populated local Maven cache run

```bash
mvn -B -ntp -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install
JAR="$PWD/tools/lmdb-bulk-load/target/rdf4j-lmdb-bulk-load-6.2.0-SNAPSHOT-executable.jar"
```

Set `INPUT` to the verified gzip file, `JAR` to the executable and `R` to
a fresh directory on a volume with sufficient headroom. The run began with
about 1.66 TiB free and the supervisor checked a 256 GiB stop threshold
every second. Use the trusted parser only for validated input.

```bash
mkdir "$R/tmp"
time java -Djava.io.tmpdir="$R/tmp" -Xmx28g --enable-native-access=ALL-UNNAMED \
  --add-modules=jdk.incubator.vector -jar "$JAR" --store "$R/store" --input "$INPUT" \
  --parser trusted --format application/n-triples --statement-indexes spoc,posc --compression fastest \
  --workers 8 --queue-batches 16 --memory 8GiB --partitions 256 --max-open-files 1024 \
  --inline-literals true --value-hash-cache false --write-transaction-records 100000 --write-transaction-bytes 64MiB \
  --progress plain
```

All ten phases completed. The published store reported format 10, `core-v1`
literal references and ordered numeric IDs. An independent JVM reopened an
APFS clone with native evaluation enabled and adjacency disabled. It reported
7,919,157,949 explicit and zero inferred statements. All ten bindings from
`SELECT * WHERE { ?a a ?type } LIMIT 10` passed point lookups. This samples
the published data. It does not establish full graph equality. The temporary
clone was removed after shutdown.

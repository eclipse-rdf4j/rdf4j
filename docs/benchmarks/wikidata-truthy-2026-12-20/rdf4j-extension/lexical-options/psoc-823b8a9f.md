# Predicate-first adjacency on a 10% Wikidata Truthy sample

On 26 December 2026, using just **POSC and PSOC** reduced mean time to
structural readiness from **43.11 s to 35.47 s** across two paired builds.
That saved 7.64 s (17.7%). Both run orders favored the predicate-first
layout. The initial bulk load took about 12 minutes longer with that layout.
Keep the import and rebuild costs separate when choosing indexes.

## Structural readiness

The same [format-10 input](../../format-10-load.md) supplied 791,424,263
stored statements in each sample store. A used SPOC and POSC. B used POSC and
PSOC. S, P, O and C stand for subject, predicate, object and
context. B can therefore stream both directions grouped by predicate. Each
run used a fresh JVM, a fresh copy of a closed store and 12 build workers.
The primary measurement ends when the structural index can serve queries.
Lexical work was disabled for these four runs.

| Order | A time | B time | B change |
| --- | ---: | ---: | ---: |
| A1 then B1 | 45.372 s | 34.281 s | −24.4% |
| B2 then A2 | 40.840 s | 36.653 s | −10.3% |
| Arithmetic mean | 43.106 s | 35.467 s | −17.7% |
| Geometric mean | 43.046 s | 35.447 s | −17.7% |

The [six-run measurements](psoc-823b8a9f.tsv) include the index selected
for each direction, worker counts, phase times, memory charges, query
checks and the SHA-256 of each run log.

| Structural phase or measure | A mean | B mean |
| --- | ---: | ---: |
| First range start to last finish | 36.954 s | 28.723 s |
| Merge | 1.278 s | 1.368 s |
| Node-predicate projection | 4.469 s | 4.960 s |
| Combined range worker time | 310.334 s | 309.622 s |
| Range thread CPU time | 160.742 s | 133.143 s |

Outgoing scans split into five SPOC ranges or 15 PSOC ranges. The incoming
side used 15 POSC ranges throughout. Each direction visited every statement
once. The shorter range interval accounted for all the improvement. Merge
and node-predicate projection each took slightly longer. The amount of time
workers spent inside ranges summed across all workers was almost unchanged.
The difference was how much of that work overlapped.

The mean share of available worker time inside a range was 70.1% for A
and 89.9% for B. A worker waiting on memory or I/O still counts as occupied.
The CPU counters cover just the range threads. Most of the measured CPU
decrease occurred on the common POSC side, so the measurements do not
establish faster per-row decoding of PSOC.

The adjacency account's high-water mark fell from about 15.2 GiB to 8.0 GiB.
The builder reserves workspace for concurrently open predicates. It can
retire earlier predicates as an ordered stream advances. Peak scratch
charges fell from 9.00 GiB to 1.09 GiB. This is a reservation model.
The finished structural indexes retained 7.96 GiB and 7.89 GiB respectively.
Process residency and operating system file cache can differ considerably.

## End-to-end readiness

With 12 lexical workers requested, both builds reached 12 active workers.
The structural snapshot could serve before the lexical work completed.
The additional lexical phase took almost the same time on each layout.
The total fell by **7.90 s (10.7%)** in this single A-then-B pair.

| Measure | A (SPOC, POSC) | B (POSC, PSOC) |
| --- | ---: | ---: |
| Request to serving | 41.573 s | 33.605 s |
| Additional lexical time | 32.012 s | 32.079 s |
| Request to lexical completion | 73.585 s | 65.684 s |
| Physical adjacency pages | 769,269 | 735,307 |
| Eligible pages installed | 740,955 / 740,955 | 706,993 / 706,993 |
| Dictionary read attempts | 373,902,598 | 374,895,067 |
| Incomplete posting buckets | 1 | 1 |
| Search heap or budget refusals | 0 | 0 |
| Retained at lexical completion | 10.89 GiB | 10.86 GiB |
| Peak charged through completion | 15.20 GiB | 12.52 GiB |

Range boundaries affect page packing, so the physical page counts differ.
Each layout had 28,314 incompatible pages. A completed page table does
not imply that every posting list was complete. The dictionary counts
measure attempts, which can repeat the same value or hit cached data.

## Bulk load and checks

A took 1,442.111 s on the bulk loader's internal timer and 1,479.343 s
of process wall time. B took 2,176.070 s and 2,207.777 s respectively.
The difference on the internal timer was 12 min 14 s. The specialized
block assembler at the tested loader revision accepts SPOC and POSC.
B followed the general sort path. There was one import of each, A first,
outside the quiet window with other development activity. These numbers
describe the cost of preparing the two stores. They cannot isolate how
much of the difference the sorter caused.

Both stores contained 193,058,730 persisted value IDs and reported 24,384,885
inline values. A read-only ordered comparison found identical bytes for
every POSC entry, every persisted ID record and all 1,094,701 reference
counts. The differing outgoing indexes were checked through the build
counters and targeted probes. Every run returned 1,001,864 from the
structural UNION, matching the physical counts of 660,873 and 340,991.
These are targeted checks, with no general query throughput conclusion.

The six reopens ran sequentially in a coordinated window. The guard found
no competing builds, test JVMs or running containers. macOS background
activity remained visible, especially `fseventsd`. The filesystem cache
was left intact after the imports and validation. There are only two
structural pairs and one lexical pair, so these timings are directional.
No full-scale extrapolation or change of default indexes follows from them.

## Repeat the comparison

The machine was a Mac15,9 with an Apple M3 Max, 16 CPU cores and 128 GiB RAM,
running macOS 26.7.2 (25G332). All JVMs used Azul Zulu 27.0.1+9 with all 16
processors visible. The input was the [same Truthy dump](../../format-10-load.md)
as the full format-10 import. Its compressed length was 66,239,062,587 bytes and
its SHA-256 was `84e9880cb2a50e43a6f5f59015d6e261601cab478303940a40f788ba712667d7`.

### Select complete subjects

Read N-Triples records in source order, ignoring blanks and comments. Select by
subject so that repeated, nonadjacent occurrences get the same decision. For
an IRI, hash the byte `<` followed by the UTF-8 encoding of the unescaped IRI
without the closing `>`. For a blank node, hash `_` followed by the UTF-8 label
after `_:`. Preserve the original records byte for byte. The selection rule in
Python, with `key` as the bytes described above, is

```python
def keep(key):
    mask = (1 << 64) - 1
    h = 14695981039346656037 ^ 6662320
    for byte in key:
        h = ((h ^ byte) * 1099511628211) & mask
    h = ((h ^ (h >> 30)) * 0xbf58476d1ce4e5b9) & mask
    h = ((h ^ (h >> 27)) * 0x94d049bb133111eb) & mask
    return (h ^ (h >> 31)) < 1844674407370955161
```

A streaming C implementation processed 7,923,563,616 statements. It selected
791,860,524 (9.9937%), totaling 101,829,108,681 uncompressed bytes. With
macOS `/usr/bin/gzip -n -1 -c`, the file was 9,507,368,676 bytes with SHA-256
`f4c3ab256eea5b1469ddefedd6a79fb8390c5a5e991d9e7096f126fd4108fb86`.
The gzip stream can differ across compressors. Sampling by subject preserves
outgoing degree for retained subjects. Incoming degrees, dictionary IDs, page
occupancy and cache pressure can differ from the full store.

### Load each store once

Use RDF4J 6.2.0-SNAPSHOT at `46b2d642eff165cd1dba7e06a26ab3e85aec4acd`
for the loader. The executable JAR had SHA-256
`5804f70d128a45eec5d4b054f9e4aeaa9daf77e3e79603eb7455711d04fa2c66`.
Use the [bulk-load build instructions](../../format-10-load.md) and set
`INPUT` to the validated sample. Give each invocation its own empty
directory `R` with room for temporary files. Run first with `INDEXES=spoc,posc`
and then with `INDEXES=posc,psoc`.

```bash
mkdir "$R/tmp" "$R/tmp/spill"
java -Djava.io.tmpdir="$R/tmp" -Duser.home="$R/tmp" \
  --enable-native-access=ALL-UNNAMED --add-modules=jdk.incubator.vector \
  -Xmx28g -Xlog:gc+init=info:stdout:uptime,level,tags,pid -jar "$JAR" \
  --store "$R/store" --input "$INPUT" --parser trusted --format application/n-triples \
  --statement-indexes "$INDEXES" --compression fastest --workers 8 --queue-batches 16 \
  --memory 8GiB --partitions 256 --max-open-files 1024 --inline-literals true \
  --value-hash-cache false --write-transaction-records 100000 --write-transaction-bytes 64MiB \
  --temporary-directory "$R/tmp/spill" --progress plain
```

### Time fresh builds

Use RDF4J `823b8a9f141ecc3c73b43fa27354417603d08cc0` for every reopen.
The boot JAR had SHA-256
`c231b0399128e5abc270064f8c0397c7630061397a6c29f7d450edd7578bb85d`.
The probe ran in process against the unpacked libraries. All 3,574 LMDB
classes matched the build. Use a fresh copy of a closed store for each
fresh JVM. Run A, B, B, A with `LEXICAL=0` followed by A, B with
`LEXICAL=12`. The latter pair measures end-to-end readiness with lexical
summaries, including any change in range scheduling.

```text
-Xmx16g -XX:MaxDirectMemorySize=94g
--enable-native-access=ALL-UNNAMED --add-modules=jdk.incubator.vector
-Drdf4j.lmdb.nativeQueryEngine.enabled=true
-Drdf4j.lmdb.directAdjacency.buildThreads=12
-Drdf4j.lmdb.directAdjacency.scanAggregates.enabled=true
-Drdf4j.lmdb.adjacency.lexicalWorkers=LEXICAL
-Drdf4j.lmdb.janinoCodegen.enabled=true
-Drdf4j.lmdb.kernelInterpreter.enabled=false
```

Retain the persisted indexes and literal settings. Enable native evaluation
and full direct adjacency in PREFER mode. Disable build on start and the value
overlay. Set the shared adjacency limit to 96,636,764,160 bytes (90 GiB).
Open one connection, confirm the two explicit source planes and zero previous
builds, then time `requestRebuild()` through the first successful
`awaitServingForTest` using a monotonic clock. Capture range diagnostics at
DEBUG on the adjacency source scanner and paged CSF builder. Record the
node-predicate projection time at INFO. Check the visible revision,
completed build count and both source scans before the first query.

After the requested readiness point, disable the result cache, enable
telemetry and force `structuralCount(serial)` for the following check.

```sparql
SELECT (COUNT(*) AS ?n) WHERE {
  { ?s <http://www.wikidata.org/prop/direct/P569> ?o }
  UNION
  { ?s <http://www.wikidata.org/prop/direct/P570> ?o }
}
```

Check one actual dispatch, direct metadata hits, no additional fallback,
and the sum of independent LMDB counts. For P569 and P570, use a full POSC
scan to verify the outgoing key count, statement count and sum of squared
degrees. Compare complete object and context lists for sampled subjects,
including the endpoints and a subject with maximum degree. Shut down each
repository, await the arena reaper and verify the entire account was refunded
before removing its disposable copy.

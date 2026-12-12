# Actual store publication capture

This example records `LmdbAdjacencyBuildStoreJfrTest` constructing, replaying and publishing a real store adjacency base.
The integration test copied the recording only after every assertion passed. It is a small functional example with
complete build boundaries; it does not measure production throughput or periodic diagnostic overhead.

The binary is the original 133,993-byte recording. Its SHA-256 is
`e2333fb69629de07cebd909f89af3c3dfee204785c7ecb2ceef36a540d1e74f0`.
`manifest.json` records the fixture, matching source checkpoint, runtime, settings, missing measurements and exact hashes.
`SHA256SUMS` covers the binary, manifest and decoded tables.

## What it demonstrates

The deterministic fixture contains 4,096 explicit statements: 512 subjects, one predicate, 4,096 objects, and 2,048
statements in a named context. It uses `spoc,posc` indexes, an adjacency budget of 512 MiB and the normal `PREFER` store
path. The test verifies total and named-context cardinality, a full fixed-predicate query, publication, both explicit
plane closing counts and zero active diagnostic attempts after shutdown.

| Recorded evidence | Value |
| --- | --- |
| Build identity | `1`, repository label `repo-42c837eb938488df034177ae4fe300fa` |
| Terminal result | `PUBLISHED`, `candidateBuilt=true`, known snapshot revision `0` |
| Actual elapsed time in terminal sample | 108,185,803 ns, approximately 108 ms |
| Build samples | 11 aggregate records and 4 plane records |
| Completed inclusive slow spans | 41, with a zero threshold used by the test |
| Outgoing explicit plane | 4,096 source visits over a 13,802,804 ns closing count window |
| Incoming explicit plane | 4,096 source visits over an 8,496,564 ns closing count window |
| Aggregate terminal source visits | 8,192: the two directions are alternative to this aggregate, not additional work |
| Configured and admitted readers | 8 and 8 |
| Claimed and completed ranges | 17 and 17 |
| Adjacency memory-account observation at terminal | 61,648 bytes |
| Pressure records | 0; both pressure references are absent in every build sample |

The phase samples retain admission, source opening, preparation, scanning, finalization, replay, candidate-ready,
publication and terminal boundaries. No invented progress sample is needed for a short plane: each plane baseline and
end form a valid count window. The recorded slow operations include `OPEN_SOURCE`, `PREPARE`, `SCAN_BUILD`,
`RANGE_FINALIZE`, `BUILD_FINALIZE`, `REPLAY` and `PUBLISH`. These spans are inclusive and can overlap.

All three custom event types were enabled programmatically. This build completed before the first one-second pressure
acquisition, so the empty pressure table establishes no pressure availability or resource consumption. No ordinary JVM
event preset was enabled in this test recording. The zero SlowWork threshold checks all coarse operations and differs
from the 100 ms operator preset. Heap/allocation measurements, final memory-account release and a canonical output hash
were not retained by this fixture; their manifest fields remain unknown.

The CSV files preserve `RecordingFile` thread-buffer order. This places some earlier observations after the terminal in
physical file order. The decoder derives count windows using producer sequence within each build/plane/epoch and the
actual observation timestamps. Sort by `observationEpochMillis`, then `buildElapsedNanos`, for a chronological display.
The coverage report contains zero missing references, invalid counts, stale windows, inconsistent observation orders,
resets or count gaps.

## Verify and decode

From this directory, verify the complete checked-in example:

```bash
sha256sum --check SHA256SUMS
```

From the repository root with JDK 25 or later, inspect the original binary and decode it into a new directory:

```bash
example=docs/lmdb-adjacency-observability/examples/store-publication
jfr summary "$example/store-publication.jfr"
java scripts/AdjacencyBuildJfr.java "$example/store-publication.jfr" /absolute/path/to/new-decoded-output
```

The decoder refuses to overwrite existing outputs. `decoded/` contains the result produced for this exact recording:
aggregate and plane tables, completed slow spans, shared pressure rows, the reference-joined timeline and a coverage
report. Unknown numeric values are blank. A blank pressure reference is not a zero reading.

The original recording was decoded again with the source identified by `code.decoderSourceSha256` in the manifest.
All five CSV files remain byte-for-byte unchanged. Only the coverage report's interpretation note changed to explain
that stale or unknown-age counts require a fresh baseline before rates resume. The capture revision and identity are
preserved independently of this decoder refresh.

## Reproduce the fixture

After the repository's required quick reactor install, run the integration test from the repository root:

```bash
capture_dir=/absolute/path/to/new-publication-capture
mkdir -p "$capture_dir"
mvn -o -Dmaven.repo.local=.m2_repo -DskipITs -pl core/sail/lmdb \
  -Dtest=LmdbAdjacencyBuildStoreJfrTest \
  -Drdf4j.lmdb.adjacency.observability.capture="$capture_dir/store-publication.jfr" verify
java scripts/AdjacencyBuildJfr.java "$capture_dir/store-publication.jfr" "$capture_dir/decoded"
```

Use the same tested source checkpoint from the manifest to reproduce the fixture's code. A new recording has different
timestamps, repository label, timings and binary hash; those are expected run-specific values. Its statement counts and
publication assertions remain deterministic. Use the longer paired benchmark workflow in the
[operator guide](../../operator-guide.md) for overhead evidence.

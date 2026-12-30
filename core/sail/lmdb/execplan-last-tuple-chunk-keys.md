# Key every LMDB chunk by its last tuple instead of its first

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.


## Purpose / Big Picture

The LMDB store (module `core/sail/lmdb`) keeps every statement index as a sequence of "chunks". A chunk is one LMDB entry that holds up to 32 sorted index tuples (`Chunks.MAX_CHUNK_SIZE`). Today the LMDB key of a chunk is its first (smallest) tuple, called the anchor, and the value holds the remaining tuples delta-encoded. To find the first tuple that is greater than or equal to a target tuple, a reader must find the chunk whose anchor is the largest key at or below the target. LMDB has no "floor" lookup, so every reader does an exact-match probe (`MDB_SET_KEY`), a ceiling lookup (`MDB_SET_RANGE`), a step back (`MDB_PREV`), decodes that whole previous chunk, and often finds nothing there and steps forward again (`MDB_NEXT`) to decode the next chunk's anchor.

A JFR profile of `QueryBenchmark.complexQuery` (direct adjacency disabled) showed that this is why the chunked store is about 44% slower than the unchunked `develop` branch on that query (18.9 ms/op versus 13.2 ms/op). About 5.4 ms/op are spent in `ChunkInput` decoding, almost all of it under `LmdbRecordIterator.position()` -> `ChunkInput.seek`, decoding the previous chunk's columns only to find that the target lies in the next chunk.

After this change the LMDB key of a chunk is its last (greatest) tuple. Then a single `MDB_SET_RANGE(target)` lands on the only chunk that can contain the first tuple at or above the target, and a seek inside that chunk can first compare the target against the key (the chunk's maximum) and skip the chunk without decoding anything when the target is larger. A user sees faster bound lookups. To see it, run `QueryBenchmark.complexQuery` with `-Drdf4j.lmdb.benchmark.directAdjacencyMode=DISABLED` before and after; the score must drop clearly (target: close to the `develop` branch's 13.2 ms/op on the reference machine), and a JFR profile must no longer show `ChunkInput.seek` decoding columns under `LmdbRecordIterator.position()` as the main cost.

The user stated that backwards compatibility with stores written in the old chunk format is not required, because the chunked format is not used in production. This plan therefore changes the on-disk format in place, with no migration and no version flag. Stores written by the unchunked `develop` format and discovered by `LegacyStoreDiscovery` must keep working, because that code reads the old unchunked layout and writes new chunks through the normal writers.


## Progress

- [x] (2026-12-23 18:40Z) Research and inventory done; plan written. Baseline module verify started (`logs/lmdb-lastkey/baseline-verify.log`).
- [x] (2026-12-23) Baseline module verify at 9e88d86d7e: 15063 tests, 16 failures, all in `LmdbMutationDatasetGrowthTest` (5 methods), `LmdbPreflightGrowthTest.preparedClosureForecastCoversSharedNestedValues` and `LmdbNativeHeavyRowWindowCancellationTest` (list in `logs/lmdb-lastkey/baseline-failures.txt`).
- [x] Milestone 1: codec (`ChunkOutput`, `ChunkInput`) writes and reads the last tuple as key; codec unit tests updated and green.
- [x] Milestone 2: single-tuple writers (`Chunks.mergeChunk`, `Chunks.deleteFromChunk` and helpers) and the removing iterator (`LmdbRecordIterator.remove/flush`).
- [x] Milestone 3: batch writers (`ChunkUpdater`, `ChunkRemover`, `TripleStoreIndexUpdater` paths, `TripleStore` bulk append, `PartialIndex` pair chunks, `ValueStore` term indexes).
- [x] Milestone 4: readers (`LmdbRecordIterator.position`, `LogicalIndexCursor`, `ChunkedExactIndexCounter`, `PartialIndex` readers, `ValueStore.findTermQuad`, `TripleStore` planners and probes, estimators).
- [ ] Milestone 5 (partial, 2026-12-23): formatter, copyright check and benchmark/JFR comparison done. Module verify has 17151 tests and 18 failures: the baseline classes plus `LmdbNativeIrAggregateParallelTest.slicedSubqueryPartitionsItsInputBeforeTheOuterKernelStarts` (resolved on 2026-12-24, see Surprises). `ValueStoreTermIndexRecoveryTest` was fixed by making its raw-key check chunk-aware.


## Surprises & Discoveries

- Observation: the encoder already seeds each column's delta chain from the key tuple and supports negative deltas through per-column sign bits, so a key that is the chunk's last tuple needs no new encoding mode.
  Evidence: `ChunkOutput.write` starts each column with `long prevValue = keyTuple[splitPoint + element];` and records sign bits; `ChunkInput.initValues` sets `running[e] = keyTuple[splitPoint + e]`.

- Observation: triple indexes use split position 0 (`TripleStore.splitPosition = 0`), so chunks share no prefix and `ChunkInput.comparePrefix` can never rule a chunk out today. Context-leading indexes (`c...`) use split position 1 (`TripleIndex` constructor adds one).
  Evidence: `TripleStore.java`, `private final int splitPosition = 0;` and `TripleIndex` line 111.


## Decision Log

- Decision: key each chunk by its last tuple; the value section holds the other tuples in ascending order, delta-encoded with the first value tuple relative to the key tuple.
  Rationale: this is the smallest change to the byte format. The encoder and decoder already start the delta chain at the key tuple and already support signed deltas. The only format consequence is that the first delta of a column is usually negative (first tuple minus last tuple), which can add the column's sign bytes (one bit per value tuple, at most 4 bytes) and can widen a bit-packed column. The size effect is measured in Milestone 5 and recorded here.
  Date/Author: 2026-12-23 / Claude.

- Decision: change the format in place without a format version or migration.
  Rationale: the user stated that backwards compatibility is not required because the chunked format is not used in production.
  Date/Author: 2026-12-23 / Claude.

- Decision: when the key of a chunk changes (the last tuple is removed or a larger tuple is appended), the writer deletes the old entry and puts the new one. Writers decide this by comparing the newly encoded key with the key under the cursor, not by tracking which tuple was removed.
  Rationale: one rule covers every writer and cannot drift from the codec. `MDB_CURRENT` is only valid when the key is unchanged.
  Date/Author: 2026-12-23 / Claude.

- Decision: an insertion goes into the chunk found by `MDB_SET_RANGE(tuple)` (the first chunk whose key is at or above the tuple) when that chunk exists and has the same key prefix; otherwise it is appended to the preceding chunk with the same prefix if that one is not full (its key becomes the new tuple), or starts a new single-tuple chunk.
  Rationale: a tuple that is smaller than a chunk's key but larger than some of its tuples can only go into that chunk, so the ceiling chunk is the only correct target when it exists. Appending to the predecessor is the only option above every key. Ascending single-tuple insertion therefore now changes the last chunk's key on every append (one delete and one put instead of one in-place put); bulk paths encode whole chunks and are unaffected.
  Date/Author: 2026-12-23 / Claude.


## Outcomes & Retrospective

Not started.


## Outcomes (2026-12-23)

`QueryBenchmark.complexQuery`, adjacency DISABLED, `-wi 5 -i 10 -f 2`, all three runs in one session:

- develop: 13.063 ± 0.649 ms/op
- lmdb-chunks, first-tuple keys: 19.457 ± 0.475 ms/op
- lmdb-chunks, last-tuple keys: 17.775 ± 0.722 ms/op (about 9% faster than first-tuple keys)

JFR CPU-time (ms/op inside the profiled runs):

- `nmdb_cursor_get`: 2.97 ms with first-tuple keys, 1.67 ms with last-tuple keys. The extra SET_KEY, PREV and NEXT calls are gone.
- `ChunkInput` decoding: 5.4 ms before, 5.85 ms after, so unchanged. `decodeColumn` alone is 3.6 ms. Every positioned lookup still decodes a whole value block (one varint column per field) before comparing.
- Most of the remaining gap to develop is this decode cost.
- Next lever: block-local skip headers or binary search inside `ChunkInput.seek`, so a lookup does not decode every column (option 2 of the earlier list).

## Surprises (added 2026-12-23)

- `LmdbNativeIrAggregateParallelTest.slicedSubqueryPartitionsItsInputBeforeTheOuterKernelStarts` now fails (0 parallel kernel row runs, at least 2 expected). Query results are still correct.
  - The native plan for `?s e:p ?m . ?m e:q ?v ORDER BY DESC(?v) OFFSET 200 LIMIT 80` switches from the nested IR kernel to FACTORIZED_ROWS with an ordered top-K rooted at `?m e:q ?v`.
  - Chunk counts per index are identical on both layouts: 135, 136 and 140 chunks for 4200 rows.
  - A new `LogicalIndexCursorTest` shows that ceiling, strict floor, last and successor match a sorted set.
  - So the flip comes from a cost input that reads raw key values; the algebra cost estimates moved by +1 (591 to 592, 34 to 35). The exact input is not yet identified.
  - Resolved (2026-12-24): the input is `TripleStore.cardinality`. The page walker finds chunks by their keys and so misses the one chunk that reaches across an end of the range. With first-tuple keys that was the chunk before the range, with last-tuple keys it is the chunk after it. Both predicates of the test hold 1200 statements, but were estimated at 1176 and 1185 before and at 1189 and 1179 after the change, which swapped their order. `LogicalIndexCursor.countRowsOfChunkEndingAfter` now counts the rows of that chunk. Test: `CardinalityTest.cardinalityCountsRowsOfTheChunkThatReachesBeyondTheRange`.

## Context and Orientation

All paths are relative to the repository root. The module is `core/sail/lmdb`; production sources live under `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb` (below abbreviated `lmdb/`), tests under `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb`.

An index tuple is an array of four non-negative `long` identifiers in the order of the index's field sequence (for example `spoc`: subject, predicate, object, context). LMDB compares keys as unsigned bytes. Identifiers are written with `lmdb/Varint.writeUnsigned`, whose byte order equals numeric order, so comparing encoded keys equals comparing tuples field by field.

A chunk is one LMDB entry. The split point (`TripleIndex.getIndexSplitPosition()`) is the number of leading fields shared by every tuple of one chunk; it is 0 for triple indexes, 1 for context-leading triple indexes, and other values for pair indexes in `lmdb/PartialIndex.java`. The encoder `lmdb/util/ChunkOutput.java` receives tuples in ascending order and writes the key tuple in full (varints) to the key buffer; the value buffer holds, per suffix column, the deltas of the value tuples (bit-packed, varint, or constant), optional sign bytes, and a footer with section lengths, mode flags, and the value-tuple count. `lmdb/Chunks.tupleCount` reads that count without decoding. The decoder `lmdb/util/ChunkInput.java` hands out tuples one by one (`next()`), seeks to the first tuple at or above a target (`seek(target)`, optionally passing skipped tuples to a consumer), and can replay the chunk (`rewind()`).

Under the new format the decoder hands out the value tuples first and the key tuple last. The invariant every reader and writer relies on becomes: the chunk with key K, whose predecessor entry has key P, holds exactly the stored tuples t with P < t <= K (for the first chunk, all t <= K). The ceiling lookup `MDB_SET_RANGE(t)` therefore returns the only chunk that can hold the first tuple >= t.

The code that depends on the old "key is the first tuple" rule, found by searching for `ChunkInput`, `ChunkOutput`, `Chunks.`, `MDB_PREV`, `MDB_SET_RANGE` and "anchor", is:

The codec in `lmdb/util/ChunkOutput.java` and `lmdb/util/ChunkInput.java`. Single-tuple writers in `lmdb/Chunks.java` (`mergeChunk`, `deleteFromChunk` and its helpers for anchor removal and merging small chunks). The removing iterator in `lmdb/LmdbRecordIterator.java` (`remove()`, `flush()`, `state.removeAnchor`). Batch writers in `lmdb/ChunkUpdater.java`, `lmdb/ChunkRemover.java`, `lmdb/TripleStore.java` (sorted-run bulk append around `ChunkOutput output = new ChunkOutput(Chunks.MAX_CHUNK_SIZE, LmdbSortedRuns.ROW_LONGS, splitPoint)` and the chunk walk around `MDB_SET` / `MDB_SET_RANGE` / `MDB_PREV` near `chunkInput.reset(keyVal.mv_data(), dataVal.mv_data(), 4, splitPoint)`), pair-chunk writers in `lmdb/PartialIndex.java`, and term-index writers in `lmdb/ValueStore.java` (calls to `Chunks.mergeChunk` and `Chunks.deleteFromChunk`). Readers in `lmdb/LmdbRecordIterator.java` (`position()`), `lmdb/LogicalIndexCursor.java` (`seekCeiling`, `floorBelow`, `last`), `lmdb/ChunkedExactIndexCounter.java` (footer-only counting between anchors), `lmdb/PartialIndex.java` (pair-chunk lookups), `lmdb/ValueStore.java` (`findTermQuad` and its twin), `lmdb/TripleStore.java` (range and partition planners near `planScanRanges` and `alignRuns`, predicate-count probes), `lmdb/LmdbExactPrefixRunCursor.java`, the estimators under `lmdb/estimate/`, and `lmdb/LegacyStoreDiscovery.java` (`indexChunk`).

Readers that start at the chunk before the ceiling and then walk forward with `seek` and `MDB_NEXT` stay correct under the new rule (they only do needless work) and are simplified to start at the ceiling. Code that breaks is code that (a) picks the insertion chunk as "largest key at or below the tuple", (b) stops a walk because a chunk key is above an upper bound (under the new rule that chunk can still hold tuples below the bound), (c) counts or classifies rows by treating a key as the chunk's first row, or (d) assumes the found predecessor chunk holds a floor answer.


## Plan of Work

Milestone 1 changes the codec. In `ChunkOutput`, `addTuple` keeps all tuples in order (the first one is no longer special), and `write` emits the last tuple as key and the first `size - 1` tuples as value tuples, with each column's delta chain starting at the key tuple. A single-tuple chunk still has an empty value buffer. In `ChunkInput`, the key tuple is decoded on first use (it seeds the delta chain and supplies the shared prefix); `next()` hands out the value tuples from the block and then the key tuple; `seek(target)` first compares the target's prefix with the key's prefix, then compares the whole target with the key tuple: if the key is smaller, the whole remaining chunk is smaller and is skipped (or passed to the consumer) without decoding columns; if the key equals the target and no consumer is given, the decoder positions on the key directly; otherwise it searches the value block as today and falls back to the key tuple. `rewind()` replays the value block and the key. The codec tests (`util/ChunkInputRoundTripTest`, `util/ChunkCodecTest`, `util/PairChunkCodecTest`, `util/ChunkOutputGoldenTest` with its frozen `util/ReferenceChunkOutput`) are updated: the golden reference encoder is updated to the new layout on purpose, and a new test asserts that the encoded key is the last tuple.

Milestone 2 changes the single-tuple writers in `Chunks` following the Decision Log rules, and makes `LmdbRecordIterator.flush()` compare the new key bytes with the cursor key to choose between `MDB_CURRENT` and delete plus put.

Milestone 3 updates the batch writers listed above to the same rules: a chunk is located by `MDB_SET_RANGE`, a key change is a delete plus put, and splitting a full chunk writes the upper half under the old key (in place) and the lower half under its new, smaller key.

Milestone 4 updates the readers: `LmdbRecordIterator.position()` drops `MDB_SET_KEY` and `MDB_PREV` and uses only `MDB_SET_RANGE` (or `MDB_FIRST` for unbounded scans); `LogicalIndexCursor.seekCeiling` uses the ceiling chunk; `floorBelow` scans the ceiling chunk for tuples below the target and otherwise returns the predecessor's key tuple; `last()` returns the last key; `ChunkedExactIndexCounter` counts a chunk from its footer when its predecessor key is at or above the lower bound, its own key is below the upper bound, and both keys share the group prefix, and stops once a predecessor key reaches the upper bound. Every other reader in the inventory is reviewed and either simplified or fixed by the same reasoning.

Milestone 5 runs the whole module, the formatter, the benchmark and JFR, and records results.


## Concrete Steps

All commands run from the repository root `/home/ken/Projects/rdf4j`.

Build without tests (the root install also builds the npm-based workbench, which fails on machines without `npm`; LMDB and its dependencies are installed before that failure):

    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install 2>&1 | tee maven-build.log | awk '/\[WARNING\]/ { next } /\[ERROR\]/ { print; next } /Reactor Summary/ { summary=1 } summary { print }'

Run one test class (manual fallback, because `mvnf`'s root install stops at the workbench without `npm`):

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -Dtest=ChunkInputRoundTripTest -Dsurefire.failIfNoSpecifiedTests=false verify -DskipITs

Run the module:

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb verify > logs/lmdb-lastkey/<name>.log 2>&1

Benchmark and profile (build the JMH jar, then run with adjacency disabled):

    mvn -B -ntp -T 2C -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -am -P benchmarks,quick package
    java -jar core/sail/lmdb/target/jmh-benchmarks.jar -wi 5 -i 10 -f 2 -jvmArgsAppend -Drdf4j.lmdb.benchmark.directAdjacencyMode=DISABLED 'org.eclipse.rdf4j.sail.lmdb.benchmark.QueryBenchmark.complexQuery$'


## Validation and Acceptance

The codec tests must pass and the new test must show that the key of an encoded chunk is its last tuple. The full module verify must show no failures beyond those recorded in the baseline. `QueryBenchmark.complexQuery` (adjacency disabled) must be clearly faster than the baseline 18.94 +- 0.43 ms/op on the reference machine, and the JFR profile must show `ChunkInput` time under `LmdbRecordIterator.position()` largely gone. The result count printed by the benchmark on its first call must stay 1485.


## Idempotence and Recovery

All steps are source edits and test runs and can be repeated. No migration exists: a store written before this change cannot be read after it (accepted by the user); tests create fresh temporary stores. To roll back, revert the commits of this plan.


## Artifacts and Notes

Baseline benchmark (lmdb-chunks at `9e88d86d7e`, adjacency disabled, 5 warmup, 10 measurement iterations, 2 forks): `QueryBenchmark.complexQuery avgt 20 18.937 +- 0.431 ms/op`. `develop` (`0ad3fe4e65`): `13.184 +- 0.654 ms/op`.


## Interfaces and Dependencies

No new dependencies and no public API change. `ChunkInput` and `ChunkOutput` keep their method signatures; only the meaning of the key changes. `Chunks.mergeChunk` and `Chunks.deleteFromChunk` keep their signatures and return codes.


Revision note (2026-12-23): initial version, written after the profiling investigation and the code inventory.

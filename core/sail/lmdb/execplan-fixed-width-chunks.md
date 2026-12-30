# Read LMDB index chunks by position instead of decoding them front to back

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.


## Purpose / Big Picture

The LMDB store (module `core/sail/lmdb`) keeps every statement index as a sequence of chunks. A chunk is one LMDB entry holding up to 32 sorted index tuples (`Chunks.MAX_CHUNK_SIZE`); its LMDB key is the chunk's last tuple and its value holds the other tuples, column by column. Chunks make the store much smaller than the `develop` branch, which stores one LMDB entry per statement, but they made joins slower: a join performs thousands of small lookups, and each one had to decode a chunk from its start to find one row.

After this change a chunk can be read at any position, so a lookup binary-searches it, and consecutive lookups that fall into the same chunk do not search the LMDB tree again. A user sees join queries on a chunked store run at about the speed of an unchunked one, on a smaller store. To see it working, run the JMH benchmark `QueryBenchmark.complexQuery` with `-Drdf4j.lmdb.benchmark.directAdjacencyMode=DISABLED`, which makes the query read the LMDB indexes rather than the in-memory adjacency index.

Compatibility with stores written in an earlier chunk layout is not required: the chunked format is not used in production. There is no version marker, so such a store must be loaded again.


## Progress

- [x] (2026-12-24) Milestone 1, prototype: the fixed-width column layout, binary-searching decoder and chunk reuse inside one iterator, committed as 65fa2533e3.
- [x] (2026-12-24) Profile the prototype against `develop` on the same execution plan and record the query's real lookup sequence.
- [x] (2026-12-24) Milestone 2, faster search in `ChunkInput` and cheaper iterator setup.
- [x] (2026-12-24) Milestone 3, chunk reuse across iterators of a read transaction (`TxnManager.Txn.takeState` and `parkState`).
- [x] (2026-12-24) Milestone 4, tests: new `LmdbRecordIteratorChunkReuseTest`, extended codec test, two tests that depended on the size of the old layout. Fixed the cursor bug the new tests found.
- [x] (2026-12-24) Milestone 5, validation: codec fuzzing, module test suite, comparison with `develop`, chunk encoding and update benchmarks.


## Surprises & Discoveries

- Observation: the same query runs on a different execution plan when the store was reopened than when it was just loaded, on every build. A fresh load selects `irKernel` (expected price 7.7 ms), a reopened store `factorizedRows` (expected price 19.8 s). JMH always loads the store in its own process. An early profile compared a reopened prototype store with a freshly loaded `develop` store and wrongly suggested that chunking had changed the plan.
  Evidence: `LMDB strategy selected: ... strategy=factorizedRows ... Lowest expected price (19820270983 ns)` for both builds on reopened stores, `strategy=irKernel ... (7742938 ns)` for all builds on fresh ones.

- Observation: with equal plans, the prototype's remaining gap was entirely in `LmdbRecordIterator.position`. The query issues about 7,474 lookups per execution, every one with two bound leading fields, and opens a new iterator for each, so the prototype's reuse inside one iterator never applied.
  Evidence: counters in a temporary copy of the iterator: 515,706 seeks in 69 executions, all with exactly two non-zero target fields, 0 reuse hits.

- Observation: consecutive lookups have strong locality across iterators. The query asks one subject for several predicates and returns to another subject every fifth lookup. Remembering the last chunk per index would serve 34% of the lookups, the last two 49%, the last three 53%.

- Observation: a benchmark with random lookups shows almost no difference between the builds, because cache misses in the LMDB tree dominate. Replaying the recorded lookup sequence reproduces the query's gap.

- Observation: a reader could return wrong rows after a commit. `LmdbRecordIterator.releaseCursor` put the cursor of an iterator that was still open during the commit back into the transaction's pool without renewing it, so a later lookup could search a page of the old snapshot. The bug is older than this plan.
  Evidence: `LmdbRecordIteratorSnapshotCursorTest` fails on 39428c86aa and 65fa2533e3 with unexpected rows, and passes now.


## Decision Log

- Decision: store every element of a column with the same number of bits, as its offset from the column's minimum, with common low zero bits removed.
  Rationale: the position of an element then follows from its index, which allows binary search. Delta encoding is denser in principle, but has to be decoded from the start of the chunk.
  Date/Author: 2026-12-24 / Claude.

- Decision: search one column after the other and stop at the target's last non-zero field.
  Rationale: the unbound trailing fields of a lookup are zero and element values are never negative, so those fields cannot make a tuple smaller than the target. A typical lookup then searches a single column. The loop compares packed offsets and does not branch on the comparison, whose outcome is unpredictable.
  Date/Author: 2026-12-24 / Claude.

- Decision: keep up to four finished iterator states per read transaction, each with its cursor still on the decoded chunk, and hand a new iterator the state whose chunk covers its first target.
  Rationale: keeping cursor and chunk together means a scan that continues past the chunk works unchanged. The parked cursors are closed in `Txn.closeCursors()`, which already runs wherever the transaction's native snapshot ends, so a parked chunk cannot outlive the memory it points to; the transaction's version is compared as well. Four states cover the indexes and subjects a star join alternates between; the simulation showed no gain beyond three per index.
  Date/Author: 2026-12-24 / Claude.

- Decision: only read-only transactions park states.
  Rationale: a write transaction changes chunks under its own cursors.
  Date/Author: 2026-12-24 / Claude.

- Decision: read the system property `rdf4j.lmdb.skipScan.enabled` once per process, as `develop` does, instead of once per iterator.
  Rationale: the lookup took about 16 ns of a 530 ns lookup. Nothing in the repository changes the property at run time.
  Date/Author: 2026-12-24 / Claude.

- Decision: give the two tests that broke more data instead of changing what they assert.
  Rationale: `LmdbIdleWriterGrowthTest.scheduledReleaseDoesNotWaitOnAPreparedPublisher` needs data that outgrows a 1 MiB map, and the same data now fits. `TripleStoreRangePartitionTest.weightsFollowMembersAndCutsRespectPermutationsResidualsAndContextZero` asks for 15 partitions of 500 rows, which are only about 16 chunks; cuts fall between chunks, so two of them can coincide.
  Date/Author: 2026-12-24 / Claude.

- Decision: `releaseCursor` closes a cursor of an earlier snapshot instead of pooling it.
  Rationale: `develop` pools only cursors of the current snapshot too, and this happens at most once per open iterator and commit.
  Date/Author: 2026-12-24 / Claude.


## Outcomes & Retrospective

A lookup now costs about the same as on `develop`. Replaying the query's recorded lookups in three runs gave medians of 667, 686 and 634 ns on `develop`, 699, 657 and 609 ns with this change, and 927, 887 and 897 ns with the prototype. The triple file of the benchmark data is 10.7 MB instead of 55.7 MB.

`QueryBenchmark.complexQuery` with direct adjacency disabled took 14.99 ms on average in three rounds, against 14.37 ms on `develop` and 16.95 ms with the prototype. Eight later rounds of `develop` and this change ran on a disturbed machine, on which both builds were 30 to 70% slower; they show no clear order either. With default settings two rounds gave 5.29 ms against 5.66 ms on `develop`, which is within the noise.

Writing did not get slower. Encoding a full chunk takes about 0.73 to 0.94 microseconds instead of 0.86 to 1.56 on the parent commit, and `ChunkUpdaterBenchmark` runs in roughly half the time.

The module's unit tests ran 17,157 tests with 16 failures, all of which also fail on the parent commit: `LmdbMutationDatasetGrowthTest` (12), `LmdbPreflightGrowthTest.preparedClosureForecastCoversSharedNestedValues` (3) and `LmdbNativeIrAggregateParallelTest.slicedSubqueryPartitionsItsInputBeforeTheOuterKernelStarts` (1). The last one does not fail on `lmdb-chunks`; it came with the last-tuple keys and has been fixed since, see `execplan-last-tuple-chunk-keys.md`. One test process was killed, most likely for lack of memory, while running `LmdbMapGrowthReplayLifecycleTest`; that class passes when run again.

The module's integration tests ran 162 tests, of which 107 are skipped by default, with one error: `LmdbPharmaNativeRegressionInvestigationIT` exceeded the disk quota of `/tmp` while loading its data. It passes with `java.io.tmpdir` on a larger disk.

Not measured: larger chunks with the new layout, and queries other than `complexQuery`.

The main lesson is to compare profiles only after checking that both builds chose the same execution plan.


## Context and Orientation

All paths are below `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb` unless stated otherwise.

A tuple is a statement's four numeric ids in the field order of an index; the index `spoc` orders subject, predicate, object, context. `util/ChunkOutput.java` encodes sorted tuples into a chunk's key and value; its class comment defines the layout. `util/ChunkInput.java` decodes them. `src/test/.../util/ReferenceChunkOutput.java` is a second, deliberately simple encoder that pins the layout for `ChunkOutputGoldenTest`.

`LmdbRecordIterator.java` scans an index for the statements matching a pattern. Its nested class `State` holds what is expensive to create: native buffers, the decoder, and the LMDB cursor (LMDB's handle for a position in an index). `position()` moves the cursor to the first chunk that can contain a match, using the LMDB operation `MDB_SET_RANGE`, which finds the first key at or above a given one.

`TxnManager.java` contains `Txn`, a read transaction. It sees one fixed snapshot of the store until it is reset, for example because a commit happened or because the memory map had to grow; `version()` then changes and every pointer into the old snapshot becomes invalid. `closeCursors()` runs before every such reset. Iterators use a transaction only while holding its monitor.


## Plan of Work

Milestone 1 replaces the delta-encoded columns of `ChunkOutput` and `ChunkInput` with fixed-width columns. At its end the golden test, which compares every chunk with the reference encoder, passes on the new layout.

Milestone 2 makes a single lookup cheaper. In `ChunkInput`, `seek` calls `lowerBound(int, long[])`, which narrows a range of rows column by column, and `read` returns the minimum of a constant column without loading anything. In `LmdbRecordIterator`, `position()` encodes the search key only when it needs LMDB, and `initialize` derives the lower and upper bound of the scan from the permuted pattern instead of permuting it three times.

Milestone 3 lets lookups share chunks. `State.covers(long[])` tells whether a target's first row lies in the chunk the cursor is on: from the chunk's first tuple, or the target of the last LMDB seek if that is smaller, up to its key. `LmdbRecordIterator.freeResources` offers a finished state to `Txn.parkState`; the constructor obtains one from `Txn.takeState`, which prefers a parked state that covers the target.

Milestone 4 adds the tests and Milestone 5 validates the whole, as described below.


## Concrete Steps

Run everything from the repository root. Never use `-am` or `-q` when running tests. The `mvnf` helper needs `npm` for an unrelated module; where that is missing, run the module directly:

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -Dtest='Chunk*Test,PairChunk*Test,LmdbRecordIterator*Test,TripleStore*Test,TxnManager*Test' -DskipITs verify

Omit `-Dtest` for the whole module, which takes about 20 minutes with the default of two test processes. Each may use 4 GB of heap, so do not run more than three on a machine with 16 GB.

Build the benchmarks and compare two builds by running each jar in turn, several times, with nothing else running:

    java --enable-native-access=ALL-UNNAMED -jar core/sail/lmdb/target/jmh-benchmarks.jar 'QueryBenchmark.complexQuery$' -wi 4 -w 5 -i 6 -r 5 -f 1 -jvmArgsAppend -Drdf4j.lmdb.benchmark.directAdjacencyMode=DISABLED


## Validation and Acceptance

`LmdbRecordIteratorChunkReuseTest` must pass. It checks that a second lookup finds the first one's chunk, compares many interleaved, abandoned and repositioned iterators with a model, and checks lookups across commits and growth of the memory map. `ChunkInputRoundTripTest` and `ChunkOutputGoldenTest` must pass.

The module's test suite must not fail in any test that passes on the parent commit 39428c86aa.

`QueryBenchmark.complexQuery` with direct adjacency disabled must return 1,485 rows and must be clearly faster than the prototype; the aim is the time of `develop`.


## Idempotence and Recovery

All steps can be repeated. Nothing here migrates or deletes data. A store written with an earlier chunk layout cannot be read and has to be loaded again.


## Artifacts and Notes

Replay of the lookups of one query execution on one thread, median nanoseconds per lookup in two runs. Builds A to E add the changes one after the other.

    develop                                             532  525    506  497
    prototype                                           779  786
    A  column-wise search                               737  756
    C  A, lazy key encoding and parked states           577  593    562  557
    D  C and cheaper iterator setup                                 547  528
    E  D and a search without unpredictable branches                534  517

Profile of the replay: `mdb_cursor_get` takes 259 ns per lookup on `develop` and 71 ns in build C.


## Interfaces and Dependencies

No dependency is added. `ChunkInput.compareKeyTo(long[])` and `ChunkInput.compareFirstTo(long[])` are public because `LmdbRecordIterator` lives in the parent package; both are annotated `@InternalUseOnly`. `Txn.takeState(int, long[])`, `Txn.parkState(LmdbRecordIterator.State)` and the methods of `LmdbRecordIterator.State` are package-private.


Revision note (2026-12-24): first version, written after the prototype and the profiling that shaped Milestones 2 and 3.

Revision note (2026-12-24, second): recorded the cursor bug, the test results and the measurements, and closed the last two milestones.

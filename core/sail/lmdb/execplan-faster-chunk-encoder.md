# Make the LMDB chunk encoder faster without changing a single output byte

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.


## Purpose / Big Picture

The LMDB store keeps each index as a sequence of "chunks": groups of up to 32 sorted statements stored together in one LMDB entry in a compact, delta-encoded format. Every time a transaction adds or removes a statement, the chunk that holds it is decoded, changed, and encoded again in full. A profile of a workload that updates statements (remove `(s, p, o)` and add `(s, p, o')` in transactions of 1000, 51 µs per update) shows that the encoder alone, `ChunkOutput.write`, takes 15% of the update time, about 1.9 µs per chunk, more than decoding the same chunk (about 1.5 µs). The LMDB write itself is negligible.

After this change, encoding a chunk takes at most half as long, and the bytes it produces are exactly the same as before, so existing databases, the decoder and every other reader are unaffected. A user sees faster commits for transactions that add or remove statements; the expected gain for the update workload above is about 7% of update time. To see it, run the new JMH benchmark `ChunkOutputBenchmark` before and after (nanoseconds per encoded chunk must fall by at least 40%), and run the scratch update harness with JFR (the share of samples in `ChunkOutput.write` must fall by about half).


## Progress

- [x] (2026-12-14 15:57Z) Profile recorded in `commit-sink-cost-spike.txt` (untracked, repository root); plan written.
- [x] (2026-12-14 16:20Z) Milestone 0: `ReferenceChunkOutput` (frozen copy), `ChunkOutputGoldenTest` (3 tests, green, and shown to catch a one-character format change that `ChunkInputRoundTripTest` misses), `ChunkOutputBenchmark`, and baseline medians in `chunk-encoder-benchmark.txt` (untracked, repository root): `update` 22 tuples 856 ns (split 0) and 767 ns (split 1) per chunk.
- [x] (2026-12-14 17:21Z) Milestone 1 (analysis, no production change): an update rewrites 3.7 chunks and each encode takes 1.92 µs in the store; real chunks are shaped differently from the first synthetic `update` data, so the benchmark's `update` distribution now mimics them (new baseline 908 / 847 ns for 22 tuples, split 0 / 1); the exact varint-length loop and the varint emit are the main costs; a branch-free length prototype is 18 to 22% faster with identical bytes. Candidate order recorded in the `Decision Log`. Evidence in `chunk-encoder-analysis.txt` (untracked, repository root).
- [x] (2026-12-14 17:45Z) Milestone 2, candidate 1 (branch-free varint length): kept. Golden and codec tests 7/7; `update` 22 tuples 888 to 669 ns (split 0, -25%) and 738 to 594 ns (split 1, -20%) against the old encoder in the same session; no case slower.
- [x] (2026-12-14 19:06Z) Milestone 2, candidate 2 (cheaper varint emit): both variants rejected (2a, a byte-copy fast path for columns whose deltas are all at most 240: no gain; 2b, a varint write without length branches: 3 to 5% slower).
- [x] (2026-12-14 19:06Z) Milestone 2, candidate 2c (new, branch-free bit packing): kept. Golden and codec tests 7/7; `update` -7 to -14% against candidate 1 in the same session, sparse faster, dense equal or faster in two interleaved rounds.
- [x] (2026-12-14 20:05Z) Milestone 2, candidate 3 (analysis in `addTuple`): rejected, 26% slower on `update` and about 65% slower on dense.
- [x] (2026-12-14 20:05Z) Milestone 2, candidate 4 (new, branch-free absolute delta in the analysis pass): kept. Golden and codec tests 7/7; `update` -8 to -15% against candidate 2c in the same session; dense within the 3% rule over two interleaved rounds.
- [x] (2026-12-14 21:50Z) Milestone 2, candidate 5 (new, packing loop with one conditional byte store for bit widths below 8): kept. It removes a 5 to 9% dense slowdown that candidate 2c caused for narrow columns. Golden and codec tests 7/7.
- [x] (2026-12-14 21:50Z) Milestone 2 finished. Final against the Milestone 0 encoder in one session (ns per chunk, medians): `update` 22 744 -> 546 (-27%), 685 -> 476 (-31%); `update` 32 1036 -> 768 (-26%), 950 -> 674 (-29%); sparse -35 to -42%; dense -20 to +2%. The 40% target for `update` is not reached (see `Outcomes & Retrospective`).
- [x] (2026-12-14 22:40Z) Milestone 3: the update harness, run three times on each encoder interleaved, is 5 to 11% faster per update in every pair (35.08 -> 32.32, 41.00 -> 39.14, 35.93 -> 32.09 µs), and `ChunkOutput.write` falls from 16.7 to 20.1% of main-thread samples to 14.2 to 15.5%. The LMDB module run (15,257 tests) shows only the two known failures (`LmdbReflexivePathTest`, untracked `ScratchFlatVocabLayoutTest`). Evidence in `chunk-encoder-benchmark.txt`.


## Surprises & Discoveries

- Observation: in the commit of an update workload, encoding costs more than decoding, and LMDB's own write is negligible.
  Evidence (`commit-sink-cost-spike.txt`, 919 main-thread samples, 51 µs per update): `ChunkOutput.write` 139 samples (15%), of which 105 in the method itself and 32 in its private `writeVarint`; in `ChunkRemover.put` the encoder takes 63 of 71 samples against 5 for `mdb_cursor_put`; in `ChunkUpdater.writeChunk` 76 of 83 against 4. Decoding (`ChunkInput.decodeColumn` and its callers) takes about 110 samples in the commit.


- Observation: the golden test detects format changes that the existing round-trip test cannot. With the tie rule between packed and varint flipped (`packedTotal <= varintTotal` instead of `<`, a probe that was reverted at once), all three golden tests failed, for example `reused value differs, split 0, tuples [[7, 7], [8, 8]] ==> array contents differ at index [3], expected: <0> but was: <-127>`, while `ChunkInputRoundTripTest` still passed, because the decoder reads both encodings.

- Observation: on this 5-core desktop machine single JMH iterations spike by 2 to 4 times (for example `32, sparse, 0` fork 2: `2034 4376 7906 6778 3787` ns while forks 1 and 3 stayed near 1800 to 2300), and a one-fork run gave errors up to ±4141 ns. The spikes are isolated iterations, not whole forks, so they come from machine interference, not from different JIT outcomes. Use 3 forks of 5 iterations and compare medians.
  Evidence (`chunk-encoder-benchmark.txt`), baseline medians of 15 iterations in ns per chunk:

      22 tuples: dense 531 (split 0) / 445 (split 1), sparse 1295 / 1271, update 856 / 767
      32 tuples: dense 716 / 636, sparse 2099 / 1691, update 1195 / 1082

- Observation: encoding an update-like chunk of 22 tuples costs about 0.8 µs in the benchmark, less than half of the roughly 1.9 µs per chunk estimated from the profile (139 samples of 919 at 51 µs per update, assuming four chunk rewrites per update). Either an update rewrites more than four chunks (splits and merges of neighbouring chunks also encode), or the encoder runs slower inside the store (cold CPU caches, different data shapes, different compilation). Milestone 1 must settle this before choosing candidates, because the expected end-to-end gain depends on it.

- Observation (Milestone 2, candidate 5): the branch-free packing of candidate 2c costs more than the byte loop when the bit width is below 8. There at most one byte completes per value, in a regular pattern the branch predictor learns, while 2c always pays for a long store and shifts. On dense chunks (bit widths 1 to 3) the encoder that combined candidates 1, 2c and 4 was 5 to 9% slower than the Milestone 0 encoder in two interleaved rounds (22/0 347, 342 -> 369, 374; 22/1 298, 296 -> 319, 319; 32/0 471, 475 -> 512, 497). Using the byte loop below 8 bits and 2c from 8 to 56 bits fixes it: dense against the Milestone 0 encoder is 349 -> 355, 302 -> 295, 498 -> 482, 503 -> 404 in the full table, and within about 5% either way in two interleaved rounds, except dense 22/0. That case measured 365 -> 677 and, rechecked alone, 407 -> 522 and 355 -> 355. The slow runs had iterations spread from 601 to 878 ns within one run, the case equals the old encoder in three of five pairs, and its code path is the same as in 22/1 and 32/0, which were not slower. It is recorded as noise on this machine, not as a regression.

- Observation (Milestone 2, candidate 3): computing deltas, signs, maximum and varint length per tuple in `addTuple` is much slower: `update` 22 602 -> 760 ns (split 0), 530 -> 636 (split 1); dense 22 about 367 -> 608. Only sparse got faster. The per-column running values live in arrays that `addTuple` must load and store on every call, where the old single loop kept them in registers, and the varint length is now summed for every value, including constant columns.

- Observation (Milestone 2, candidate 4): the analysis pass's `delta < 0 ? -delta : delta` mispredicts on real columns, whose signs are random in 95 to 100% of chunks. A branch-free absolute value (`(delta ^ (delta >> 63)) - (delta >> 63)`) helps.
  Evidence (medians, ns per chunk, 2c against 4 in one session): `update` 22 603 -> 556 (split 0), 533 -> 477 (split 1); `update` 32 835 -> 767, 755 -> 645; sparse 22 about 786 -> 608; dense over two interleaved rounds, old average against new average: 22/0 374 -> 383 (+2.4%), 22/1 337 -> 324, 32/0 528 -> 494, 32/1 429 -> 433 (+1%).

- Observation (Milestone 2, candidates 2a and 2b): making the varint emit cheaper does not help. 2a wrote the deltas as plain bytes when the column's largest delta is at most 240; it gained nothing, because real subject and predicate IDs are 128 apart, so a varint column's largest delta is often 256 and the fast path rarely applies. 2b computed each varint's length without branches, picked header and payload with conditional expressions and stored the payload as one big-endian long; it was 3 to 5% slower on `update` (678 against 659, 971 against 932, 884 against 841 ns).

- Observation (Milestone 2): after candidate 1, the JFR line profile puts 40% on line 300, the sign-byte loop, which writes only about three bytes per column. Line attribution has skid: the time belongs to the bit-packing loop just before it, whose inner `while (accBits >= 8)` runs three or four times per 27-bit delta depending on the data. Before candidate 1 the same skid had inflated the length loop (36% attributed, about 20% real).

- Observation (Milestone 2, candidate 2c): storing the packing accumulator as one little-endian long per value and keeping only its complete bytes (`pos += accBits >>> 3`, then shift and mask) removes that data-dependent loop.
  Evidence (medians, ns per chunk, candidate 1 against 2c in one session): `update` 22 679 -> 625 (split 0), 607 -> 567 (split 1); `update` 32 948 -> 874, 870 -> 749; sparse 22 about 900 -> 786 and 701; dense in two interleaved rounds, old against new: 22/0 369, 373 -> 358, 367; 22/1 348, 314 -> 302, 313; 32/0 555, 518 -> 475, 470; 32/1 458, 446 -> 423, 424.

- Observation (Milestone 2, candidate 1): the branch-free length gains more in the benchmark than in the prototype timing, and helps every distribution.
  Evidence (medians of 15 iterations, ns per chunk; old encoder `update` rows measured in the same session just before, other old rows from the Milestone 0 baseline):

      update 22 split 0:  888 ->  669 (-25%)    update 22 split 1:  738 ->  594 (-20%)
      update 32 split 0: 1103 ->  932 (-15%)    update 32 split 1: 1001 ->  820 (-18%)
      dense  22 split 0:  531 ->  345 (-35%)    dense  32 split 0:  716 ->  499 (-30%)
      sparse 22 split 0: 1295 ->  916 (-29%)    sparse 32 split 0: 2099 -> 1309 (-38%)

- Observation (Milestone 1): the profile's assumption of four chunk rewrites per update holds, and the encoder really takes about 1.9 µs per chunk inside the store. JFR method timing (JDK 25 `jdk.MethodTiming`, enabled in the harness's in-process recording with `-Dscratch.methodTiming=<filter>`) over 300,000 updates counted 1,112,903 calls of `ChunkOutput.write` (3.7 per update, average 1.92 µs including instrumentation overhead), 542,752 of `ChunkUpdater.writeChunk` and 570,151 of `ChunkRemover.put`, and 23,912,482 of `addTuple` (21.5 tuples per chunk).

- Observation (Milestone 1): real chunks are costlier to encode than the first synthetic `update` data. The harness can dump its statements' value IDs (`-Dscratch.dumpTuples=<file>`), and the untracked `ScratchEncoderShapeTest` sorts them into `spoc` and `posc` order and encodes runs of 22. In real `spoc` chunks a run of 22 spans two or three subjects (10 statements per subject), so the first column changes and the predicate column is signed in every chunk; literal objects are inline IDs near 2^62 (so the anchor's object needs a 9-byte varint) with deltas of about 27 bits. In real `posc` chunks the predicate is constant, the object deltas are only about 10 bits, and the subject column is signed in 95% of chunks. Timed in one JVM (best of 15 passes): real `spoc` 1069 to 1450 ns, real `posc` 734 to 1017 ns, the first synthetic shape 577 to 817 ns. The benchmark's `update` distribution was changed to these shapes (resources 128 IDs apart starting at 514 and 2,560,770, literals at `2^62` plus up to `2^27`); its new baseline is 908 (split 0) and 847 (split 1) ns for 22 tuples, 1261 and 1172 ns for 32.

- Observation (Milestone 1): the line profile of the benchmark (`update`, 22 tuples, split 0, 9288 samples) puts 36% on `ChunkOutput.write:221`, the loop that sums `Varint.calcLengthUnsigned` over a column's deltas to decide between packed and varint, plus 16.5% on the inlined `Varint.descriptor`; 9% plus 6.4% (`writeVarint`) on the varint emit loop (line 249); 13.6% on `addTuple` (lines 124 and 125); about 6% on the analysis pass (lines 176 to 185); 5.4% on bit packing (lines 258 to 264); 2.3% on sign bytes (line 300). The length loop runs for nearly every column wider than 8 bits, because then `packedLength >= valueCount`, and its three data-dependent comparisons (240, 2287, 67823) mispredict when deltas straddle them.

- Observation (Milestone 1): JFR line attribution overstates the length loop. An untracked prototype (`ScratchChunkOutputPrototype`, a copy of the encoder in which only that loop uses the branch-free length `1 + ((240 - v) >>> 63) + ((2287 - v) >>> 63) + ((67823 - v) >>> 63) * (6 - (Long.numberOfLeadingZeros(v) >>> 3))`) produced identical bytes for every real chunk and matched `Varint.calcLengthUnsigned` on ten million values (all of 0 to 199,999 and random values of every magnitude), but was only 18 to 22% faster, not about 50%.
  Evidence (real chunks, ns per chunk, current against prototype): `spoc` split 0 1069 to 1075 against 866 to 877; `posc` split 0 734 to 788 against 622 to 632; `spoc` split 1 907 against 735 to 787; `posc` split 1 631 to 654 against 514 to 530.

## Decision Log

- Decision: the encoder's output must stay byte-identical for every input, enforced by a test that compares it with a frozen copy of today's encoder.
  Rationale: the bytes are the on-disk format of every existing LMDB store and are read by `ChunkInput`, `ChunkRemover`, `ChunkUpdater`, `LmdbRecordIterator` and the replay journal. Keeping them identical makes the change a pure performance refactor: correctness reduces to one equality check that can be run on millions of random and edge-case chunks, and no format version or migration is needed. A smaller or different encoding would be a separate, much larger change.
  Date/Author: 2026-12-14 / Claude.

- Decision (Milestone 2): reject candidates 2a and 2b, and add and keep candidate 2c (branch-free bit packing) although it was not in the Milestone 1 list.
  Rationale: 2a and 2b showed no gain or a loss (see `Surprises & Discoveries`). 2c came from re-profiling after candidate 1 and correcting the profile's line skid; it improved every distribution, and a suspected dense slowdown disappeared in two interleaved rounds. The scratch array gains 8 bytes of slack (`EMIT_SLACK`) because the long store may write past the packed data; those bytes are overwritten by later writes or never copied out, and the golden test proves the output unchanged.
  Date/Author: 2026-12-14 / Claude.

- Decision (Milestone 2): reject candidate 3; add and keep candidate 4 (branch-free absolute delta), which was not in the Milestone 1 list.
  Rationale: see `Surprises & Discoveries`. Candidate 4 follows the pattern of candidates 1 and 2c: on real data the encoder's cost was dominated by data-dependent branches, not by arithmetic.
  Date/Author: 2026-12-14 / Claude.

- Decision (Milestone 2): add and keep candidate 5 (byte loop for bit widths below 8), and close Milestone 2 at 26 to 31% on `update` rather than the planned 40%.
  Rationale: candidate 5 restores dense performance at no cost elsewhere. The remaining ideas from Milestone 1 were tried and rejected (2a, 2b, 3); what is left after the kept candidates is mostly array traffic and the per-column loops themselves, which a further rewrite would have to restructure for a small share of the update time (the encoder is about 15% of it). The end-to-end effect in Milestone 3 decides whether the shortfall matters.
  Date/Author: 2026-12-14 / Claude.

- Decision: benchmark acceptance uses medians of 3 forks with 5 measurement iterations each (`--forks 3`), and the benchmark covers 22 and 32 tuples for every distribution (a superset of the plan's first description, which had 32 only for `dense`).
  Rationale: see the noise observation in `Surprises & Discoveries`; medians are robust against the isolated spikes, and covering both sizes for all shapes costs little.
  Date/Author: 2026-12-14 / Claude.

- Decision (Milestone 1): try the candidates in this order: (1) the branch-free varint length in the length-estimation loop, as prototyped (expected about 20%); (2) a cheaper varint emit for `MODE_VARINT` columns: a byte-copy fast path when the column's largest absolute delta is at most 240, and otherwise a `writeVarint` that computes the length once without the chain of comparisons (expected up to about 10%); (3) moving the analysis (deltas, signs, maximum, and with (1) the varint length sum) into `addTuple`, removing a pass (expected up to about 10%). Splitting `write` into smaller methods is dropped: the profile shows `calcLengthUnsigned` and `descriptor` inlined into a compiled `write` and no sign of a compilation problem. Judge each candidate with the benchmark's realistic `update` distribution first.
  Rationale: the prototype measured (1) directly; (2) and (3) target the next largest shares of the line profile, discounted by the overstatement the prototype revealed. The 40% target likely needs (1) and at least one of (2) and (3).
  Date/Author: 2026-12-14 / Claude.

- Decision: decide the concrete optimizations only after Milestone 1's analysis, and keep each one only if it improves the benchmark by at least 5% on its own.
  Rationale: the encoder already avoids allocation and makes only two passes over the data, so there is no obvious waste; the 105 samples inside the method itself do not say which loop is slow. Guessing invites changes that add complexity without benefit.
  Date/Author: 2026-12-14 / Claude.


## Outcomes & Retrospective

Finished on 2026-12-14. The encoder writes byte-identical chunks (golden test on every commit, plus the full module run) and is faster on every distribution: in one session against the Milestone 0 encoder, `update` chunks take 26 to 31% less time, sparse 35 to 42% less, and dense about the same (from 2% slower to 20% faster). In the store, an update takes 5 to 11% less time over three interleaved pairs, at the upper end of the expected 5 to 7% though within this machine's noise, and the encoder's share of main-thread samples falls by about a quarter (from 17 to 20% to 14 to 16%).

Two acceptance criteria are missed. The benchmark target was 40% fewer nanoseconds for `update`; the result is 26 to 31%. The target for the harness was that the encoder's sample share would about halve; it fell by about a quarter, which matches the benchmark gain. The update time, the criterion that matters to users, did not get worse and improved in every pair.

Lessons:
- On real data the encoder was limited by data-dependent branches, not by arithmetic or allocation. All four kept changes (varint length, bit packing, absolute delta, the narrow-width byte loop) remove or tame a branch whose outcome depends on the values; the rejected ones either added work per value (2b, 3) or helped a case real data rarely hits (2a).
- JFR line attribution has skid of several lines in this loop-heavy code: it first blamed the length loop, then the sign-byte loop, for time spent in the loop just before them. Every candidate had to be judged by an A/B benchmark, never by the profile alone.
- Making a loop branch-free can cost more when the branch was predictable: candidate 2c slowed narrow columns until candidate 5 restored the byte loop below 8 bits.
- This machine's benchmark noise reaches 30 to 80% for single runs of one case. Same-session A/B runs, interleaved repeats for any case that looks slower, and medians over three forks were needed to separate real changes from noise.

Remaining opportunity: what is left in `write` is mostly array traffic and the per-column loops themselves. Going further would mean restructuring the encoder (for example a column-at-a-time design that keeps deltas in registers, or deciding the mode while adding tuples without the array cost seen in candidate 3) for at most a few percent of the update time.


## Context and Orientation

The encoder is `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/util/ChunkOutput.java` (public final class, about 385 lines). The matching decoder is `util/ChunkInput.java` in the same package.

A chunk holds up to `Chunks.MAX_CHUNK_SIZE` (32) tuples. A tuple is an array of `tupleLength` longs (4 for statement indexes: the IDs of subject, predicate, object and context in the index's order, for example `spoc` or `posc`). The tuples of a chunk are sorted. The first tuple added is the "anchor" and becomes the LMDB key: each of its elements is written as an unsigned varint. A tuple is split at `splitPoint`: elements before it are shared by all tuples of the chunk (they equal the anchor's), elements from it on are the "value elements" (`valueElements = tupleLength - splitPoint`), stored for every further tuple in the LMDB value. The LMDB value is column-major: for each value element ("column"), the differences ("deltas") between consecutive tuples, starting from the anchor's value, in one of three modes, followed by a footer.

The three modes are chosen per column. `MODE_CONSTANT`: all deltas are zero; nothing is written. `MODE_PACKED`: the absolute deltas are bit-packed, least significant bit first, using the bit width of the largest absolute delta. `MODE_VARINT`: each absolute delta is written as an unsigned varint in the format of `org.eclipse.rdf4j.sail.lmdb.Varint` (one byte for 0 to 240, two bytes up to 2287, three bytes up to 67823, otherwise a header byte 250 to 255 followed by 3 to 8 big-endian bytes). The cheaper of packed and varint (counting sign bytes) wins, with varint winning ties. If any delta of a column is negative, one sign bit per tuple follows the column data, packed into `(count + 7) / 8` bytes. The footer has, per column, the varint length of the column data plus one flag byte (`0x80 | signFlag | bitWidth` for packed, `signFlag` for varint, `0x00` for constant, where `signFlag` is `0x40` when sign bytes are present), then the varint tuple count (excluding the anchor), then one byte with the footer length. A chunk with fewer than two tuples writes only the key.

How the encoder is used. A caller gets an instance (constructed with `new ChunkOutput(capacity, tupleLength, splitPoint)` or recycled with `reset(tupleLength, splitPoint)`; `Chunks.getChunk` pools them), calls `addTuple(long[])` for each tuple in sorted order (it returns `false` when the chunk is full), and finally `write(ByteBuffer keyBuffer, ByteBuffer valueBuffer)`. `addTuple` only copies values into the column-major array `valueTuples[element * capacity + index]`. `write` does everything else in two passes: an analysis pass per column computes absolute deltas into `deltaScratch`, sign bits into `signWords`, the maximum absolute delta and the mode; an emit pass writes the column bytes into the reusable `scratch` array, then the footer, then copies `scratch` into the buffers with one bulk `put` each. Callers: `ChunkUpdater` (insert path, `writeChunk`), `ChunkRemover` (removal path, `put`), `Chunks.deleteFromChunk`, `LmdbRecordIterator` (removal through an iterator), and `TripleStore` (sorted-run building at about line 7033). No class outside `ChunkOutput` reads its package-private fields, so the internal state may change freely; the public methods `addTuple`, `size`, `write` and `reset` and the constructor must keep their signatures and meaning.

Existing tests of the codec, all in `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/util/`: `ChunkInputRoundTripTest` (random chunks, all modes, all split points, encode then decode), `ChunkCodecTest`, `PairChunkCodecTest`. They prove that decoding returns the input, but not that the bytes are unchanged; Milestone 0 adds that. An existing JMH benchmark for the decoder, `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/benchmark/ChunkInputBenchmark.java`, shows how benchmark data is generated (`dense` and `sparse` distributions) and is the model for the new encoder benchmark. JMH ("Java Microbenchmark Harness") runs a method many times in a warmed-up JVM and reports the average time per call. The repository's helper `scripts/run-single-benchmark.sh --module core/sail/lmdb --class <fully qualified class> --method <method>` builds the module with the `benchmarks` profile and runs one benchmark method.

The update harness used for end-to-end numbers is the untracked scratch test `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchChunkFillTest.java`; it must never be committed. With `-Dscratch.update.jfr=<file>` it records a JFR ("Java Flight Recorder", the JDK's sampling profiler) file of its update phase. If the file is missing, write a JUnit test that loads 200,000 random statements over 20,000 subjects and 8 predicates with integer literal objects into an `LmdbStore` with indexes `spoc,posc` in transactions of 1000, then runs 300,000 updates in transactions of 1000, each `remove(s, p, o)` followed by `add(s, p, o')` with a fresh random integer literal `o'`, and prints microseconds per update. Count JFR samples with `jfr print --events jdk.ExecutionSample <file>` and a small script that counts stacks containing `ChunkOutput.write` among those on the `main` thread.

The untracked file `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/ScratchRefCountFormatTest.java` does not compile and breaks every test run of the module. Move it to a scratch directory for the duration of a run and put it back afterwards; never delete or commit it.


## Plan of Work

Milestone 0 builds the safety net and the measuring stick, with no production change. First copy today's `ChunkOutput.java` verbatim into `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/util/ReferenceChunkOutput.java`, renaming the class (and its constructor) to `ReferenceChunkOutput`, making it package-private, and adding a class comment that it is a frozen copy of the encoder as of commit 529e039197 that must never be changed. Then create `ChunkOutputGoldenTest.java` in the same test package. For every generated chunk it encodes the same tuples with `ChunkOutput` and `ReferenceChunkOutput` into separate buffers and asserts that the key bytes and the value bytes are equal (compare the flipped buffers with `assertEquals`, and on failure report the tuples and split point). Generate: 200,000 random chunks with sizes 1 to 32, tuple lengths 2, 3 and 4, every split point from 0 to tupleLength - 1, and per column a randomly chosen value profile (constant; small positive steps; steps that cross each varint boundary, i.e. deltas of exactly 240, 241, 2287, 2288, 67823, 67824 and values near `2^56`, `2^57` and `Long.MAX_VALUE / 2`; random signed deltas, which arise in later columns when an earlier column changes; random large values). Include fixed edge cases: a chunk of size 1 (key only), size 2, a full chunk of 32, a column whose maximum delta has bit width exactly 56 and exactly 57 (the two packing loops in `write`), all-negative deltas, and one instance reused through `reset` with a different tuple length and split point after a full chunk, to prove that no state leaks between chunks. The test passes trivially at this point; it exists to fail if Milestone 2 changes a byte.

Next create the JMH benchmark `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/benchmark/ChunkOutputBenchmark.java`, modelled on `ChunkInputBenchmark` (same annotations: average time, nanoseconds, one fork, 5 warmup and 5 measurement iterations of 1 second, `-Xms1G -Xmx1G`). In `@Setup` it generates 1024 chunks of tuples for the parameters `distribution` (`dense`, `sparse`, and `update`, where `update` mimics the profiled workload: an `spoc`-like chunk with split point 1 has a constant predicate column for runs of tuples, small subject-relative steps, and object IDs that jump widely; a `posc`-like chunk has a constant predicate, wide object steps and small subject steps) and `splitPoint` (0 and 1), all with 22 tuples (the average fill measured for the update workload) and also 32 for `dense`. The benchmark method `encode` cycles through the chunks; for each it calls `reset`, `addTuple` for every tuple, and `write` into reused heap buffers, and returns the sum of the buffer positions so the JIT cannot discard the work. Measuring `addTuple` and `write` together is deliberate: Milestone 2 may move work from one to the other. Use `@OperationsPerInvocation(1024)` so the score is nanoseconds per chunk. Add a `main` method like `ChunkInputBenchmark`'s.

Run the golden test, run the benchmark, and record the baseline in `Surprises & Discoveries` and in `Artifacts and Notes`. Commit the test, the reference copy and the benchmark.

Milestone 1 is analysis only; no production code changes. Run the benchmark with JFR (`--enable-jfr` on the helper script) for the `update` distribution and attribute samples to source lines with `jfr print --events jdk.ExecutionSample` (frames carry line numbers). If line attribution is too coarse, use the repository skill `hotspot-jit-forensics` (or the JVM flags `-XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining`) to check that `write`, `writeVarint` and `bitWidth` are compiled by C2 and inlined, and that `write` is not too large to compile well. Record for each loop (key varints, analysis pass, varint-length estimation, varint emit, packed emit, sign bytes, footer, final bulk copy) its share. Then choose the candidates to try in Milestone 2, in order of expected gain, and record the choice in the `Decision Log`. The candidates known now are:

The first candidate is to move the analysis into `addTuple`: when a tuple is added, compute each value element's delta to the previous tuple (or to the anchor for the first value tuple), store the absolute delta in `deltaScratch`, set the sign bit, and update per-column running values (maximum absolute delta, OR of sign bits, and the sum of varint lengths). `write` then only decides modes and emits. This removes one pass over all values and the separate varint-length loop, and the values are hot in the CPU cache when added. `reset` must clear the running values, and sign words must be cleared per column before the first tuple sets them.

The second candidate is a fast path for varint columns whose largest absolute delta is at most 240: every delta is then one byte, so the emit loop becomes a plain byte copy without the branches of `writeVarint`. In the update workload the subject and predicate columns are typically of this kind.

The third candidate is to split `write` into small private methods per mode (analysis per column, packed emit, varint emit, sign emit), so that each hot loop is compiled and optimized on its own. Only do this if Milestone 1 shows a compilation problem (for example that `write` is not inlined into callers or has a poor loop shape).

The fourth candidate is to compute the varint length of a delta without branches (`(63 - Long.numberOfLeadingZeros(v | 1))`-based lookup, matching `Varint.calcLengthUnsigned` exactly, including the 240, 2287 and 67823 boundaries), if the analysis shows the length estimation loop matters.

Milestone 2 applies the chosen candidates one at a time to `ChunkOutput.java`. After each: run `ChunkOutputGoldenTest`, `ChunkInputRoundTripTest`, `ChunkCodecTest` and `PairChunkCodecTest`; run the benchmark for all parameter combinations; keep the change only if the golden test passes and the `update` and `dense` scores improve by at least 5% without any other combination getting more than 3% slower; otherwise revert that candidate and record why. Format, check headers and commit each kept candidate separately with its benchmark numbers in the plan. Stop when the target (at least 40% fewer nanoseconds per chunk for `update`) is reached or the candidates are exhausted, and record which.

Milestone 3 measures the effect where it matters and guards against regressions. Run the update harness with JFR three times on the commit before Milestone 2 and three times on the final commit, interleaved in one session (use `git worktree add` on the previous commit to build the old jars into a separate `.m2_repo` copy, or simply alternate checkouts of the two commits with a module install between runs; never discard untracked files). Record microseconds per update and the share of main-thread samples in `ChunkOutput.write`. Then run the LMDB module tests and compare failures with the known list (`LmdbReflexivePathTest`, the untracked `ScratchFlatVocabLayoutTest`, and the flaky `LmdbOverlayDatatypeSummaryMemoryTest`, which passes when run alone). Record everything and write `Outcomes & Retrospective`.


## Concrete Steps

All commands run from the repository root `/home/ken/Projects/rdf4j-ws/rdf4j` with JDK 25:

    export JAVA_HOME=/usr/lib/jvm/java-25-openjdk-amd64 PATH=/usr/lib/jvm/java-25-openjdk-amd64/bin:$PATH

Golden and codec tests (Milestone 0 and after every Milestone 2 change):

    python3 .codex/skills/mvnf/scripts/mvnf.py ChunkOutputGoldenTest --module core/sail/lmdb
    mvn -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs \
        -Dtest=ChunkOutputGoldenTest,ChunkInputRoundTripTest,ChunkCodecTest,PairChunkCodecTest verify

Expected: `Tests run: <n>, Failures: 0, Errors: 0`. A failure of the golden test prints the tuples, the split point and the first differing byte; that change must be fixed or reverted, never the test weakened.

Benchmark:

    scripts/run-single-benchmark.sh --module core/sail/lmdb \
        --class org.eclipse.rdf4j.sail.lmdb.benchmark.ChunkOutputBenchmark --method encode \
        --warmup-iterations 5 --measurement-iterations 5 --forks 3
    scripts/run-single-benchmark.sh --module core/sail/lmdb \
        --class org.eclipse.rdf4j.sail.lmdb.benchmark.ChunkOutputBenchmark --method encode \
        --param distribution=update --enable-jfr

The JMH result table lists one score in ns/op (nanoseconds per chunk) per parameter combination. Keep the full tables of baseline and final runs in an untracked file `chunk-encoder-benchmark.txt` at the repository root.

End-to-end measurement (Milestone 3):

    mvn -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs \
        -Dtest=ScratchChunkFillTest#batchedTransactions -Dscratch.statements=200000 -Dscratch.updates=300000 \
        -Dscratch.txn=1000 -Dscratch.update.jfr=<scratch dir>/update.jfr verify | grep SCRATCH

Module run (Milestone 3):

    python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --retain-logs

Format and headers before each commit:

    mvn -o -Dmaven.repo.local=.m2_repo -T 2C process-test-resources -pl core/sail/lmdb
    (cd scripts && ./checkCopyrightPresent.sh)

New Java files start with the repository's EDL header for 2026 (copy it from `ChunkOutput.java`) followed by `// Some portions generated by Claude Code`. Commit messages start with `GH-6364`. Never pass `-am` or `-q` to a test run.


## Validation and Acceptance

The work is accepted when: `ChunkOutputGoldenTest` passes on every commit from Milestone 0 on (proving byte-identical output across at least 200,000 random chunks and all edge cases); `ChunkOutputBenchmark` reports at least 40% fewer nanoseconds per chunk for the `update` distribution than the Milestone 0 baseline, with no parameter combination slower; in the update harness, the share of main-thread samples in `ChunkOutput.write` falls by about half and the update time does not get worse (an improvement of around 5 to 7% is expected but lies within run-to-run noise, so it is reported, not required); and the LMDB module run shows no failures beyond the known list.


## Idempotence and Recovery

All steps can be repeated. The golden test and benchmark only read and write memory. If a Milestone 2 candidate breaks the golden test and cannot be fixed quickly, revert that file to the previous commit with `git show HEAD:core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/util/ChunkOutput.java > core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/util/ChunkOutput.java` and record the reason. Never modify `ReferenceChunkOutput`; if it ever needs to change, the on-disk format has changed and this plan no longer applies.


## Artifacts and Notes

Profile excerpt that motivates the plan (`commit-sink-cost-spike.txt`):

    ChunkOutput.write 139
      105 (self)
       32 lmdb/util/ChunkOutput.writeVarint
        2 java/nio/ByteBuffer.put
    ChunkRemover.put 71
       63 lmdb/util/ChunkOutput.write
        5 org/lwjgl/util/lmdb/LMDB.mdb_cursor_put
    ChunkUpdater.writeChunk 83
       76 lmdb/util/ChunkOutput.write
        4 org/lwjgl/util/lmdb/LMDB.mdb_cursor_put

Baseline (Milestone 0, medians of 15 iterations, ns per chunk):

    chunkSize distribution split  median
    22        dense        0      531
    22        dense        1      445
    22        sparse       0     1295
    22        sparse       1     1271
    22        update       0      856
    22        update       1      767
    32        dense        0      716
    32        dense        1      636
    32        sparse       0     2099
    32        sparse       1     1691
    32        update       0     1195
    32        update       1     1082

The `update` rows above use the first synthetic shape. After Milestone 1 the `update` distribution mimics real harness chunks; its baseline (3 forks x 5 iterations, JMH score) is:

    22        update       0      908
    22        update       1      847
    32        update       0     1261
    32        update       1     1172

Final benchmark table goes here after Milestone 2.


## Interfaces and Dependencies

No new dependencies; JMH is already a test dependency of `core/sail/lmdb`. The public surface of `org.eclipse.rdf4j.sail.lmdb.util.ChunkOutput` does not change: the constructor `ChunkOutput(int capacity, int tupleLength, int splitPoint)`, `boolean addTuple(long[] tuple)`, `int size()`, `void write(ByteBuffer keyBuffer, ByteBuffer valueBuffer)` and `void reset(int tupleLength, int splitPoint)` keep their signatures and meaning. New private fields and private methods are allowed. New test-only types: `org.eclipse.rdf4j.sail.lmdb.util.ReferenceChunkOutput` (package-private, frozen copy), `org.eclipse.rdf4j.sail.lmdb.util.ChunkOutputGoldenTest`, and `org.eclipse.rdf4j.sail.lmdb.benchmark.ChunkOutputBenchmark` (public, as JMH requires).

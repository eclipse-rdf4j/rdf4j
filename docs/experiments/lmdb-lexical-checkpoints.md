# Experiment: grow the lexical dictionary without rewinding the quad stream

Base: `ec079ec72f86bcd266a932af45c838fcef347cfa`. Enable with
`-Drdf4j.lmdb.experimental.lexicalCheckpoints=true` when constructing the store.
**This is an opt-in experiment, not a changed default.**

The ordinary bulk writer can finish a healthy lexical dictionary prefix when the
next batch's native reservation proves the mapping is too small. The prefix
commit happens before remapping, at an existing copied-input reservation
boundary, with no dictionary batch cursor open. Earlier IDs can therefore still
be used by the still-uncommitted TripleStore transaction. Triple-map sizing,
capacity recovery and the authoritative quad commit are unchanged.

The opt-in lane requires one proven, frozen, large, explicit add-only input.
Metadata changes, removes, alternate fresh-import routes and indeterminate input
decline. No batch containing an RDF 1.2 triple term, or any later batch in that
writer lineage, can take the early-commit path. The native writer must own the
certified continuation and have no provisional/reused-ID or retirement state that
would make committing the prefix unsafe.

This is preemptive relative to the next native put, not a recovery that commits
an already failed LMDB writer. A real `MDB_MAP_FULL` during the checkpoint
commit is converted back to the existing certified frozen statement replay. The
independent review reproduced that fault on the first prototype, then confirmed
the corrected version retried and reopened with exact results. A true hard
failure can therefore still cause a full statement replay in this candidate.

## Cleanup and crash boundary

With value eviction enabled, an early lexical commit records each nonempty
allocation range in the dictionary environment's `gc_meta` database. Format 10
tracks separate ranges for namespaces, IRIs, literals and blank nodes. The key
starts with byte `0x04`, followed by the first allocated ordinal and a one-byte
family code. Format 2 uses one counter and omits the family code. The payload
holds the exclusive upper bound, the next reverse-key seek ID and a one-byte
scan phase. Ordinals and IDs use eight bytes in big-endian order. The ranges
and dictionary entries share a native transaction. A full map while recording
them uses certified replay.

The range survives rollback, successful publication and restart, including
reopening with lexical checkpoints disabled. The existing cleanup worker
checks the range under publication exclusion after readers and lazy-value
protections have cleared. In synchronous stores without an existing backlog
the worker starts only after a checkpoint leaves work. Ordinary commits do
not enqueue these candidates or drain the range inline.

Each batch visits at most the worker's candidate limit of reverse keys. A
second pass over the literal range covers packed core literals. Six datatype bits
below their ordinal give the same ordinal a different physical key range.
Only the indicated family and ordinal interval qualify. The
worker checks current statements, active mappings and reference counts,
including dependencies such as namespaces and datatypes. Uncertain IDs
and newly unreferenced dependencies enter the durable retirement queue.
The cursor update, forward deletions and retirement frontier commit together.
A capacity failure rolls back this batch before growth and retry. Numeric
recycling at or above the oldest outstanding range waits until the scan
advances. Physical removal still follows the existing unused-ID protections.

This covers early lexical prefixes. It does not attempt to discover rows left
by older builds or by a failure after the separate final dictionary commit.

The review also found a pre-existing restriction: a stock
`ec079ec` transaction failed between final dictionary commit and triple
publication left an unpublished RDF-star term visible through the raw Sail
`getTriples`/TripleRef interfaces after reopen while the RDF quad store
remained empty. This is not a result of the opt-in change. It is a reason not
to expand scalar checkpointing to RDF-star terms without a separate visibility
design.

## Reproduction

Build the reactor with Java 25 and run `LmdbLexicalCheckpointTest` for the
opt-in and disabled paths. Its small-map workload includes a late large Unicode
suffix, held statement reader, a consumed native checkpoint failure, two
publication failure boundaries, and a late RDF-star term after a legal lexical checkpoint. It checks
exact quads and RDF-star terms visible through the reader and after reopening. A
checkpoint-commit failure must be consumed and replayed; it may not surface as
an ordinary I/O failure. The cleanup regression forces several prefixes,
aborts statement publication and interrupts the first maintenance commit.
It checks both cleanup modes, reopens the store and reinserts reclaimed values.

For throughput/latency use the three-transaction `Sequence.java` harness with
`-DtripleMiB=10 -DvalueMiB=10`. Warm the JVM before comparing medians. Report
map capacity separately from file occupancy or resident memory.

## Measured on cloud Linux

Corretto 25.0.5.1+2, G1 with 768 MiB, four active CPUs, lock tracking off,
`forceSync=false`. Two serial forks per version in release / base / candidate /
candidate / base / release order; three warmups and five scored cycles per fork.
All 30 scored cycles passed the exact reopen oracle. Median milliseconds:

| 200,000 rows per transaction; both maps initially 10 MiB | RDF4J 6.1.0 | Sampling only | Lexical checkpoints enabled |
| --- | ---: | ---: | ---: |
| First add + prepare + rollback | 41.001 | 43.726 | 34.952 |
| Add + commit | 827.420 | 485.480 | 498.432 |
| Last add + prepare + rollback | 36.734 | 37.910 | 42.625 |
| Whole cycle | 900.986 | 580.897 | 578.210 |

The short-IRI workload did not need lexical checkpoints; the whole-cycle
difference between the experiment builds is negligible. The final leg in this
run was about 16% slower than 6.1.0, just outside the 15% per-leg target.

The benefit is on the late-literal fixture. With 8,192 rows, 768 distinct
late Unicode values of about 144 KiB each, a 10 MiB starting value map and a
64 MiB triple map, certified statement replays dropped from two to zero.
Both arms performed three value resizes, did not resize the triple map,
and reopened with every exact quad. Post-commit value map capacity went
from 200.09 MiB to 218.83 MiB across arms; occupancy stayed near 113 MiB.

The eight targeted checkpoint cases passed on the reactor-compiled classes.
The first broader selected run completed 327 green cases (including seven
initial checkpoint cases and two existing process-stop recovery cases). An
additional AdaptiveReplayIntegrationTest fork exited with status 137 under the
default 4 GiB heap limit; that class is being checked separately. True
process-stop controls on the experimental route also preserved the exact old
store at the first successful dictionary checkpoint, final dictionary boundary,
and immediately before the triple commit. These are JVM process-stop controls,
not power-loss tests.

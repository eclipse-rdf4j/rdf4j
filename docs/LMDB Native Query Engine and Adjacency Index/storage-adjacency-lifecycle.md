# Direct-adjacency storage lifecycle

This guide describes the direct-adjacency subsystem checked against current
source revision `a678d9a369deded63520cd86b6c30152485b7f6d`. Its historical
feature inventory covers merge base
`4aec7e9a2223d873b1c1a7703aad4c87bf8354df` through inventory snapshot
`a869fe298dc4700ce956bcaf9fece3745c57fe05`; see the branch README for revision
roles. It covers how the derived in-memory index is built, updated and
retained. It does not describe the query planner's routing decisions; see the
sibling query guides for those consumers. The triple store remains authoritative
throughout.

**Branch delta and prerequisites:** the branch adds direct-adjacency capture, paged-CSF base construction, delta/run overlays, immutable generation publication, leases, consolidation and recovery to the existing LMDB statement store. The existing statement indexes remain the source for startup/rebuild scans and the fallback authority; this lifecycle guide describes when newly added derived state may claim a complete snapshot.

## What the index represents

The current base is an immutable, paged CSF index. There is no legacy native-arena/CSR base implementation selected at runtime: the four CSF planes are the base representation, while the run codecs described below encode committed changes and composite row sources. All of these structures are derived from the statement indexes and are rebuilt from them after a gap or restart. They are not part of the durable repository format. In particular, `PERSISTENT_COMPOSITE_VERSION` is a version for an in-memory run-graph representation, not a second set of repository files. The separate page header version belongs to the CSF page codec; it is not `LmdbStore.VERSION`.

There are two different features called an **overlay**. This guide's `LmdbAdjacencyOverlaySet` stores committed statement-row replacements/deletions above the CSF base. The [value overlay](storage-value-overlay.md) accelerates the dictionary's term-to-ID and ID-to-term lookups. A dictionary hit can resolve `:alice` without making its statements adjacency-servable, and a complete adjacency row can contain IDs whose RDF values still need the durable dictionary. Neither overlay is an extra durable source of RDF statements.

The four planes are outgoing-explicit, outgoing-inferred, incoming-explicit and incoming-inferred. Each plane groups rows by predicate and root key: subject for outgoing, object for incoming. Neighbors are objects in outgoing planes and subjects in incoming planes. Raw context IDs, with zero denoting the default context, participate in the row's `(neighbor, context)` ordering. A context catalog maps raw IDs to compact ordinals for storage but retains the raw pair order. [`LmdbAdjacencyPlane`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyPlane.java), [`LmdbAdjacencyTripleStoreScanner`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyTripleStoreScanner.java), and the [CSF layout guide](storage-csf-format.md) define the storage representation.

`FULL` coverage allows all predicates to be represented, subject to plane support. `SELECTED` coverage means the configured predicate set is represented; it requires at least one selected IRI. A predicate introduced after a selected-coverage base can be classified as selected in a later delta generation, while an unselected predicate still lacks a coverage proof. The store must not turn absent-from-base into absent-from-repository unless coverage says that predicate's full domain was captured.

## Build, catch-up, and cutover

```mermaid
sequenceDiagram
  participant W as Writers
  participant T as TripleStore snapshot
  participant B as CSF base builder
  participant Q as Captured delta queue
  participant P as PublishedState
  W->>T: commit statements at revision r
  W->>Q: capture row replacements / deletes
  B->>T: scan a pinned base revision b
  B->>P: publish BUILDING/unavailable metadata
  loop contiguous revisions b+1 ... target
    Q->>B: sealed commit deltas
    B->>B: apply in revision order
  end
  B->>W: close write admission for cutover
  W-->>B: finish already-admitted handoffs
  B->>T: fence and verify exact target revision
  B->>P: atomically publish base + generations + cleared gap
  B-->>W: reopen writes; subsequent commits update synchronously
```

`triggerBuild()` schedules local maintenance and returns without waiting for the full build. A build takes a statement snapshot, scans the required planes and captures writes that commit while scanning. It applies only contiguous sealed revisions after the scanned base. At cutover it closes new write admission, lets already-admitted writers finish handoff without holding the physical-commit fence they need, then fences commits long enough to check the final target and publish one immutable state. If the observed gap sequence or revision continuity changed, that candidate is discarded and recovery is retried instead of exposing a mixed state.

There is one startup distinction. For a truly empty store, `triggerBuild()` checks emptiness under the transaction manager's read lock and enables synchronous update publication immediately. This makes the first inserts wait for their adjacency publication. A populated store does not enable that barrier until its scan and catch-up reach the exact cutover; the cutover's first post-release commit is the first synchronous update. This avoids making imported/reopened data look ready merely because background work was scheduled. The existing [LMDB store operations page](../../../site/content/documentation/programming/lmdb-store.md) describes this behavior; source anchors are [`triggerBuild()` and cutover in `LmdbDirectAdjacencyStore`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore.java) and the [startup concurrency contract source](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyStartupConcurrencyTest.java).

Build failure, memory refusal, incomplete selected coverage, an unsupported requested plane, an old snapshot below the currently retained floor, a pending row touched by that snapshot, or a recorded gap prevents the direct representation from claiming a complete answer. Those are derived-index states; the corresponding persistent LMDB statement indexes remain available to the caller. `SHADOW` builds and can sample comparisons but does not answer the request. `PREFER` serves only shapes with the required coverage and snapshot proof, otherwise the query layer falls back. `DISABLED` does not schedule the index.

## Reopening an immutable adjacency checkpoint

An eligible persistent format-10 repository with full direct adjacency can reuse a completed
index across process restarts. Saving and loading are enabled by default. The
[checkpoint settings](query-configuration.md#reusing-a-saved-adjacency-index) include the
JVM opt-out `-Drdf4j.lmdb.directAdjacency.snapshot.enabled=false`. Selected-predicate
coverage, private temporary repositories and overflow stores skip checkpointing.

1. The store publishes a usable structural index. Background work completes the lexical
   pass when enabled. An eligible nonempty base with no overlays can then be saved. Readers
   can continue to query the repository. The writer retains the base until it finishes.
2. The applier records a bounded sequence of confirmed changes after that base. A clean
   close can seal a completed image and its remaining changes together with the native
   transaction identifiers. A `Saved LMDB adjacency checkpoint` log entry confirms the
   background write only. Reuse requires the matching seal from a clean close. Closing
   interrupts an unfinished write and never starts a synchronous full image write.
   If the writer still owns the store after the five-second wait, shutdown reports an
   error and retains the lock. Retry close after the writer releases its lease.
3. At startup the builder pins the native snapshot and checks the clean-close record,
   both file identities, dictionary generation, settings and format. It maps the large
   native extents read-only, checks routing data and descriptors, reconstructs the
   directories and applies verified changes privately before publication.
   Primary extents with separate routing and body digests defer body verification
   until the first page access. Mapped posting slabs in a checksummed section
   are verified together on first use. Older single-digest adjacency extents,
   projection sections and protected mappings still require upfront verification.
   A failed deferred check aborts access before returning data from that extent.
   Use `-Drdf4j.lmdb.directAdjacency.snapshot.lazyVerification=false` for eager checks.
   The restore log reports `deferredCsfBytes` and `deferredLexicalBytes` as subsets
   of the mapped byte counts. First access may pay the deferred cost.
4. Missing evidence, an unclean exit, a gap or overflow in the change log, corruption,
   reused dictionary IDs or insufficient resources can require a fresh build. Queries
   continue to use the normal availability and fallback rules.

The identities of both `triples/data.mdb` and `values/data.mdb` must match the saved
generation. Outside the controlled APFS copy procedure below, replacing either file or restoring a backup under new file identities requires
a new checkpoint, even if the paths and statement counts match. On 64-bit Windows the store
identifies files by the volume serial number and 128-bit file ID. If the
filesystem or runtime cannot provide a stable identity, the store rebuilds adjacency
from LMDB and skips checkpointing. Changes to the effective adjacency limit, maximum heap,
lexical heap reserve or structural tuning properties can also invalidate an image.
Changing the Java version or vendor alone preserves the structural identity. Lexical
postings have a separate compatibility check. The regular index fingerprints scalar
lowercasing and letter classification. Compact postings also check the runtime and vendor.
When a posting section is unavailable, ordinary evaluation remains available during repair.

The derived files are `adjacency.snapshot` (payload), `adjacency.snapshot.meta` (descriptor)
and, when needed, `adjacency.snapshot.redo` (confirmed changes). The optional posting files are
`adjacency.snapshot.postings` and `adjacency.snapshot.postings.meta`. Protect them with the
same permissions as the store. Never edit or truncate a file while any reader might
have it mapped. The online backup skips recognized checkpoint files. The authoritative
data remains in LMDB. Keep the repository root and `triples/` on the same filesystem
so the writer can atomically rename each staged file from `triples/`. A conflicting
file with an unrecognized header can block a save. Leave disk space for the new generation,
the previous generation held by readers and ongoing LMDB growth. Mapped extents remain
charged to the shared adjacency memory account until their last owner releases them.

On Windows a reader can keep an earlier image mapped during a refresh. If the normal
atomic move is denied, the writer requests a replacement that leaves existing handles
on the old file. If the filesystem does not support this operation, the writer logs the
failure and skips the refresh. The next open may need to rebuild the index from LMDB.

Restore a complete, consistent backup in a fresh directory while the repository is
closed. Never overwrite a native file in place or mix files from separate backups.
An in-place rewrite can preserve a file identity and transaction number even when
the statements have changed. Those checks cannot establish consistency after such
an external edit.

#### Offline APFS copies for restore benchmarks

For a trusted, cleanly closed local repository on APFS, the internal helper can
clone the native databases and checkpoint together. Use the LMDB runtime classpath,
the repository directory containing `store.properties` and an absent destination
under an existing, private directory on the same volume.

```sh
java --enable-native-access=ALL-UNNAMED -cp "$CLASSPATH" \
  org.eclipse.rdf4j.sail.lmdb.LmdbSnapshotClone "$SOURCE" "$DESTINATION"
```

The helper locks the source during copying, checks its file inventory before and
after, omits transient LMDB lock files and publishes the staged copy with a
`snapshot.clone` receipt. Keep this file with the destination. Its checksum and
destination identities detect accidental substitution. A writer with access to
the directory can forge a receipt. Use trusted inputs and keep both repositories
closed during the operation. The helper rejects unknown files and never falls
back to a plain copy. A successful copy still needs a valid CLEAN seal, matching
transactions, dictionary generation, settings and checkpoint checks at open.
For strict measurements set both `-Drdf4j.lmdb.directAdjacency.snapshot.requireRestore=true`
and `-Drdf4j.lmdb.directAdjacency.snapshot.requireExistingPostings=true` on the
destination JVM. Verify zero primary visits and no posting repair.

Alternatively, build the image on the disposable repository used for that arm,
wait for the save to finish and close cleanly. Reopen **the same repository** without
replacing its files. Check for `Restored LMDB adjacency checkpoint` and record the replay
byte count. A fresh process restoring a nonempty base should report `pass3SourceVisits=0`
in the first `Built in-memory adjacency structures` entry. For construction benchmarks,
disable checkpointing in every arm and verify positive source visits on the same nonempty
dataset. Measure structural publication, the first successful native query, lexical
readiness and shutdown separately. Distinguish unchanged from edited restarts and record
the filesystem cache state independently. Restarting the JVM can leave the file cache warm.

## Commit capture and immutable publication

Before the physical commit, `TripleStore` stages a record with the result of sealing the transaction’s changes. Sealing can finish on a worker. The writer retracts the staged record if the transaction aborts. After the physical commit succeeds, it confirms the record or records a gap before making the new revision visible. An empty delta can advance the revision without creating a generation. A failed seal or missing capture prevents direct serving across that revision until a rebuild recovers it.

The applier publishes an immutable `AdjacencyState` containing the base, overlays and revision bounds. A reader retains one state and captures the pending-key tables from just above its applied revision through the requested snapshot. Those tables identify changed rows that must use the same LMDB snapshot for their answer. Empty revisions need no table. If publication overtakes acquisition and a required table has disappeared, the reader releases its partial acquisition and retries at the original snapshot. Incomplete coverage causes fallback. A new reader below the consolidation floor also falls back.

Each `LmdbAdjacencyReadView` projects that acquisition into a `LmdbAdjacencyPublishedState`. Datasets and their iterators share the view. Its last lease releases the acquired tables and state. An old view can keep an old base or overlay generation alive, but a view at revision 10 has no use for a commit at revision 11.

A rebuild pins an LMDB snapshot and protects the log above its pin while it replays later commits. The applier trims through the lesser of its applied revision and the oldest such hold. Workers preparing a generation keep the input event rows alive until they finish, including when a newer build supersedes the preparation. Releasing a build hold immediately rechecks the trimming boundary.

## Which row a snapshot actually reads

Take the [five-quad dataset](query-physical-access.md#a-dataset-and-the-ids-used-below) at base revision `10`, using the same symbolic IDs. The outgoing-explicit `knows` row keyed by `a` contains pairs `{(b,0),(b,t),(c,0)}`; the incoming-explicit `knows` row keyed by `c` contains `{(a,0)}`. Each row key is the triple **`(root ID, plane, predicate ID)`**. Context belongs to a pair inside that row, so deleting one graph's incidence does not delete the other graph's incidence.

Now suppose revision `11` deletes `(a,k,c,0)` and inserts `(a,k,d,0)`, where `d` is the ID of a new `:dave` resource. Revision `12` inserts `(a,k,c,0)` again and deletes `(a,k,b,0)`. The team-graph quad remains throughout. Once those commits are fully applied, the logical versions are:

| Reader snapshot | Chosen outgoing row `(a, outgoing-explicit, k)` | Context-0 result | Incoming row `(c, incoming-explicit, k)` |
|---|---|---|---|
| `10` | Base: `{(b,0),(b,t),(c,0)}` | `b,c` | Base: `{(a,0)}`. |
| `11` | Generation 11: `{(b,0),(b,t),(d,0)}` | `b,d` | Generation 11 row tombstone: exact empty. |
| `12` | Generation 12: `{(b,t),(c,0),(d,0)}` | `c,d` | Generation 12: `{(a,0)}`. |

The pair sets in the table are logical contents, not a promise of that display order; actual runs use unsigned `(neighbor,rawContext)` order. An old snapshot reads its applicable version, even if a newer generation is already published. Context `t` yields `b` at every revision. At revision `12`, an incoming Bob lookup still returns the team-graph incidence and rejects it for a context-0 request; the entire incoming Bob row is not empty.

The implementation performs two different merges:

1. **At delta application**, [`LmdbAdjacencyDeltaApplier.mergeDirection()` / `mergeRow()`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyDeltaApplier.java) sort each direction's events by row and pair, merge them with the previous complete row, and let the last event for an equal pair determine add/remove. Removing an absent pair or adding an already-present pair is a no-op. A changed row produces a complete replacement run, potentially reusing immutable base/delta slices; a row whose last pair disappears produces `ROW_TOMBSTONE`. The new generation is therefore not just an append-only list of additions.
2. **At lookup**, [`LmdbDirectAdjacencyStore.resolveRow()`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore.java) checks pending tables visible to the snapshot, searches generations newest first while skipping revisions newer than the reader, and selects the first row version. A tombstone terminates the search with exact absence. Only `NO_VERSION` continues to an older generation or the base. It does not union generation 12's pairs with generation 11's pairs or resurrect deleted pairs from CSF.

A complete native adjacency adapter uses the same visibility rule. [`LmdbDirectNativeAdjacency.findUnmemoized()`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectNativeAdjacency.java) can use the overlay's latest-row directory when all generations apply, or search only the applicable prefix for an older snapshot. Its key enumeration reconciles base keys with visible inserted/replaced/tombstoned rows, so a join that enumerates roots must not use the unchanged base domain as the current domain.

For a base hit, `LmdbInMemoryAdjacencyIndex.findRun()` checks predicate coverage, binds the catalog ordinal, and enters the [CSF shard/page/root lookup](storage-csf-format.md). For a generation hit, the handle selects its arena catalog and run codec; a composite handle can resolve shared CSF slices as well as delta slices. Context catalogs translate ordinals back to raw IDs before matching/output. A row served from an overlay still belongs to the same retained `LmdbAdjacencyReadView` and published-state ownership graph as its base.

During the interval when revision `11` is authoritative in LMDB but has only a **pending table**, a revision-11 lookup of Alice's `knows` row returns a decline: the table proves that the old row is unsafe, not what the completed replacement will contain. The source falls back to the revision-11 LMDB transaction and gets `b,d`. An unrelated unchanged row may still pass a row-local check. A kernel that will probe unknown roots later has a stronger gate: `completeBasePredicateOrdinal()` requires an applied revision and no visible pending tables before it returns a complete predicate view. `exactFullSnapshot()` adds FULL coverage for universal/wildcard access. Such a kernel cannot start from a partial domain and hope to repair it after emitting rows.

These refusal/absence distinctions are necessary for joins:

| State encountered | Meaning | Consumer action |
|---|---|---|
| Covered predicate/root absent, or visible row tombstone | Complete proof that this row has no quads at the snapshot. | Empty iterator / `NOT_FOUND`; a dependent inner join produces no row, EXISTS is false. |
| Unselected predicate or missing coverage | The base does not know that predicate's complete repository domain. | `NOT_COVERED` / declined view; use the implemented LMDB probe or decline the enclosing proposal. |
| Visible pending row | The row was changed but its replacement is not yet applied. | Row-local LMDB fallback; complete-view consumers decline their stronger gate. |
| Gap, old snapshot below retained floor, build/capacity refusal, incompatible route | The derived representation cannot certify the requested access. | Use the persistent source for an eligible fallback; do not treat it as empty. |

Uncommitted writer visibility follows the connection's transaction path: committed adjacency generations do not incorporate private writes. `writeTransactionBlocksAdjacency()` and view admission reject incompatible read-your-writes use. Resolving a new dictionary ID `d` through the value overlay is also insufficient to publish `(a,k,d,0)` in adjacency. The authoritative statement commit, capture handoff, revision continuity, and immutable publication must all complete.

No query-level restart is implied by these fallbacks. A statement probe can decline before supplying that probe's rows, and a packed operator may have a built-in statement route for a leaf; an error after published output cannot restart the whole result stream through another physical candidate. [Physical access](query-physical-access.md) and [join examples](query-joins-and-factors.md#worked-joins-over-the-same-ids) show where those boundaries occur.

The current edge-run codec uses a tag byte plus one of: `SMALL_VARINT` for 1–15 incidences, `BLOCK_FOR` for ordinary runs through 1,048,575 incidences (and the 64 MiB run limit), or `CHUNK_DIRECTORY` for larger rows. Chunks target at most 65,536 edges and 64 MiB. Composite runs can refer to base-CSF slices or delta run slices; the current persistent-composite graph uses fan-out 64. The word “persistent” here names a run-graph codec version retained in the in-process arena/catalog model: the CSF pages and run bytes are not written into `values/` or `triples/`. See [`LmdbAdjacencyRunCodec`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyRunCodec.java), [`LmdbAdjacencyDeltaGeneration`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyDeltaGeneration.java), and [`LmdbAdjacencyOverlaySet`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyOverlaySet.java).

## Consolidation, gaps, and capability-local failure

Maintenance can consolidate generations or rebuild the base. Consolidation merges visible row versions into a replacement source graph, publishes the new owner atomically, and retires replaced arenas only when no published state or read lease still refers to them. Generation-count policy can trigger maintenance; it does not make a generation's rows durable. Quiescent rebuild closes admission at cutover, rescans authoritative indexes, catches up and either publishes a gap-free state or leaves the accelerator unavailable. A later query cannot heal an unprovable revision by reading from stale CSF.

The node-to-predicate projection is an optional capability attached to the base, distinct from direct adjacency's core row representation. At construction, `rdf4j.lmdb.directAdjacency.nodePredicateProjection.enabled` chooses whether to build the outgoing projection; incoming projection defaults off and is only enabled when the outgoing projection is enabled. An inconsistency disables this projection, logs the condition, and schedules a rebuild. That failure is contained to bound-node/unbound-predicate enumeration: other adjacency rows remain independently servable, and the query path falls back for the declined projection shape. A runtime kill switch, `rdf4j.lmdb.directAdjacency.nodePredicateProjection.serve.enabled`, is deliberately re-read on each serving call; setting it false makes consumers decline immediately without waiting for rebuild. It does not remove the projection from memory.

`failOnMaintenanceError=false` is the default. Ordinary derived-maintenance failures therefore leave the authoritative store open and permit its fallback behavior; setting it true causes certain unexpected maintenance failures to be surfaced by guarded paths. This is not a general durability switch and does not make adjacency part of a transaction. A capacity refusal has its own `MEMORY_REFUSED` path; it keeps the LMDB store usable and is not an OOME recovery guarantee. The current source's capability-local behavior and recovery scheduling are in [`onNodePredicateInconsistency()` and `nodePredicateDecline()`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore.java) and [`LmdbNodePredicateRowCursor`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbNodePredicateRowCursor.java).

## Memory, admission, and runtime controls

The adjacency byte limit covers allocations charged through `LmdbAdjacencyMemoryAccount`; it is not a process-RSS, JVM-heap, or OS-resident-page limit. Reservations happen before tracked native arena growth. The ledger distinguishes base, delta, pending and retained-snapshot data, build counters/output, preparation/consolidation output, Java metadata, node-predicate native/Java memory, label synopsis, and domain synopsis. Its `highWaterBytes` and refusal counters describe that ledger only. Unmodeled heap objects, JVM overhead, temporary Java arrays, unrelated query state, LMDB mappings, and the operating system's page cache are different resources and may coexist with it.

By default, 20 GiB of eligible read-only checkpoint pages consumes 3 GiB of the adjacency budget (15%).
To change the percentage, set `-Drdf4j.lmdb.directAdjacency.mappedPageChargePercent` on the server JVM.
Use `100` for full accounting. The store captures the setting when it creates its
memory account. Changing it on restart preserves checkpoint compatibility and can change which index components fit.

The reader reserves the configured fraction for clean, read-only adjacency and node-to-predicate mappings.
It verifies each extent before use. Embedded headers and lookup tables can page out with the data.
Separately protected routing pages, other metadata allocations, lexical postings and new write buffers
retain their full charge. Leave room for the OS to read the checkpoint during verification.
Readers sharing an extent retain its charge until the last reader releases it. The OS reclaims clean pages
as needed. A smaller charge can allow more postings to fit, but may increase page faults when queries reuse
evicted data. All mapped bytes may still be resident at once.

`directAdjacencyMaxBytes=0` means AUTO: at store construction, the source asks HotSpot's extended `OperatingSystemMXBean` for the container-aware total-memory limit and resolves exactly half, rounded down to an eight-byte boundary. A positive explicit value is used verbatim and must be at least 256 MiB. If the extended bean is unavailable, AUTO resolves to zero and the non-disabled derived index is refused; the LMDB store remains usable. Positive explicit cap bypasses AUTO and is not clamped to detected memory, so operators own that headroom decision. An effective cap below 256 MiB refuses the accelerator. The source computes an 86% `steadyLimitBytes` value, but the pinned store/account allocation path does not consume it as an admission limit; do not document it as a second active cap. The actual memory-account reservation uses `effectiveMaxBytes`.

Writer admission is bounded during build/catch-up, active asynchronous apply and consolidation. `directAdjacencyBacklogMaxBytes=0` resolves to `clamp(effectiveMaxBytes / 100, 8 MiB, 2 GiB)`. While the applier is consuming, admission uses `AdjacencyCommitLog.unappliedBytes()`, the logical bytes of confirmed, sealed rows still awaiting release. A build hold may extend that interval. A table of pending keys shared by multiple views is charged once for its allocated array capacity. After the log drops its reference, any surviving table counts against the memory cap under `RETAINED_PENDING_KEYS` until its final owner closes. Those keys do not add to the writer backlog.

Asynchronous capture has a child budget. By default `rdf4j.lmdb.directAdjacency.commitMaxBytes` is `clamp(effectiveMaxBytes / 1000, 8 MiB, 64 MiB)`. An explicit positive value can raise or lower this default but may not exceed the absolute backlog ceiling. If capture exceeds its child budget, the import can still commit to the authoritative store, but the adjacency path records a gap and recovery is required. The [operations page](../../../site/content/documentation/programming/lmdb-store.md#background-adjacency-indexes) already gives the operator-facing admission story; the configuration and implementation are [`LmdbStoreConfig`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/config/LmdbStoreConfig.java), [`LmdbDirectAdjacencyOptions`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyOptions.java), and [`LmdbAdjacencyMemoryAccount`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyMemoryAccount.java).

Direct-adjacency activation is controlled by the persisted `LmdbStoreConfig.directAdjacencyEnabled` startup setting, which defaults to `false`. Legacy `directAdjacencyMode`, `directAdjacencyBuildOnStart`, and JVM tuning properties do not enable the feature on their own and remain dormant while this flag is false. When enabled, the default mode is `PREFER` and startup building defaults on; `SHADOW` remains an explicit active mode, and combining `directAdjacencyEnabled=true` with `DISABLED` is rejected. To migrate an existing configuration that relied on the former implicit default, add `directAdjacencyEnabled=true` beside its existing mode/build settings.

The remaining runtime options below are JVM system properties read once when `LmdbDirectAdjacencyOptions.resolve()` runs during store construction, unless called out otherwise. Byte values are bytes; `Millis` values are milliseconds; edge/count values are counts.

| Property / config | Default | Meaning and scope |
| --- | --- | --- |
| `LmdbStoreConfig.directAdjacencyEnabled` | `false` | Store startup gate; when false, no adjacency index or background/commit maintenance is created. |
| `LmdbStoreConfig.directAdjacencyMode` | `PREFER` | `DISABLED`, `SHADOW`, or `PREFER`; effective only when `directAdjacencyEnabled=true`. |
| `directAdjacencyCoverage` | `FULL` | `SELECTED` requires at least one predicate IRI; `FULL` requires no selected predicate list. |
| `directAdjacencyBuildOnStart` | true when enabled unless explicitly false | Schedules the background build at store open; it does not mean the populated store is ready synchronously. The flag is suppressed when adjacency is disabled. |
| `directAdjacencyMaxBytes` | `0` / AUTO | Explicit positive bytes must be at least 256 MiB. |
| `rdf4j.lmdb.directAdjacency.mappedPageChargePercent` | `15` | Integer from 1 to 100 inclusive. Applies to unprotected, read-only checkpoint adjacency mappings. |
| `directAdjacencyBacklogMaxBytes` | `0` / AUTO | Positive bytes or derived 1% cap with 8 MiB–2 GiB bounds. |
| `rdf4j.lmdb.directAdjacency.commitMaxBytes` | 8–64 MiB formula | Per admitted connection capture budget; explicit positive bytes cannot exceed absolute ceiling. |
| `.sealWarnMillis` | 1,000 ms | Positive elapsed-time threshold for commit sealing diagnostics. |
| `.maxDeltaGenerations` | 8 (range 1–64) | Generation-count maintenance policy. |
| `.supernodeEdges` | 4,096 edges | Supernode/chunk sizing input. |
| `.supernodeChunkEdges` | 4,096 edges | Chunk sizing input for supernode construction. |
| `.supernodeTargetBytes` | 65,536 bytes | Target byte size used by supernode/chunk construction. |
| `.buildThreads` | JVM-visible processors minus foreground capacity, minimum 1 | Reserve one processor below 12, two at 12–15, and four at 16 or more. Explicit requests obey the same ceiling. Reader slots, useful ranges and workspace memory can further reduce parallelism. |
| `rdf4j.lmdb.adjacency.lexicalWorkers` | 4 | Zero disables lexical construction. The same CPU ceiling applies. Lexical workers are also limited to one fewer than the effective structural worker count, with a minimum of one when enabled. |
| `.buildTargetMillis` | 43,200,000 ms (12 hours) | Positive target duration input to build policy. |
| `.buildRetryMillis` | 60,000 ms | Positive retry delay after recoverable build failure. |
| `.shadowSampleEvery` | 10,000 probes | Compare cadence in `SHADOW`; source can only sample requests with a transaction. |
| `.nodePredicateProjection.enabled` | true | Build-time outgoing node-predicate capability. |
| `.nodePredicateProjection.incoming.enabled` | false | Build-time incoming capability, additionally gated by the outgoing projection switch. |
| `.synchronousMaintenance` | true | Build/cutover publication-wait behavior for admitted writes. |
| `.failOnMaintenanceError` | false | Whether selected unexpected maintenance failures are surfaced rather than remaining on fallback path. |
| `.nodePredicateProjection.serve.enabled` | true | **Read on every serving call**, so it is an immediate serving kill switch, not a memory-release control. |

The names/defaults are resolved in [`LmdbDirectAdjacencyOptions.resolve()`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyOptions.java). CSF shard allocation and retained ownership are described in [CSF allocation and ownership](storage-csf-format.md#shards-allocation-classes-and-retained-page-ownership). Query and experiment toggles under `LmdbDirectAdjacencyStore` are documented with their query consumers, rather than treated as storage contracts here. Exact property mapping to public Sail config is in [`LmdbStoreConfig`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/config/LmdbStoreConfig.java); adjacency tuning system properties are not themselves serialized into `store.properties`.

### Reading lexical posting coverage

The `Adjacency lexical` completion line reports page installation separately from search coverage. A fully installed page can contain values whose search fingerprints have incomplete posting lists. The engine skips those fingerprints when choosing search candidates. It can use another complete fingerprint or evaluate the original filter directly. Surviving candidates still require verification.

- `saturatedBuckets` counts buckets where a worker reached 262,144 tracked posting events and stopped recording entries. Tracking starts when a builder grows large enough to allocate counters. Repeated values and colliding features can contribute. Combining complete worker lists preserves coverage even when their total exceeds the cutoff.
- `refusedBuckets` counts buckets where a worker could not reserve space to grow the list. `bothCauses` counts buckets affected by both causes across workers.
- `discardedBuckets` counts all 262,144 buckets for each entirely discarded anchor index. Individual reasons are unavailable after discard.
- `incompleteBuckets` sums saturated, refused and discarded buckets across indexes, subtracting the overlap once. The separate `anchorCoverage` fraction describes feature sampling.

For an executed query with runtime telemetry, `lexicalBatchAttemptsActual` counts completed attempts to open a candidate stream. `lexicalBatchUnavailableActual` counts the attempts that returned no stream. Planning, small arrays and interrupted opens do not increment either metric.

When the search skips incomplete fingerprint windows, `lexicalIncompleteWindowsActual` counts each skipped occurrence examined during selection, including repeats. `lexicalSaturatedWindowsActual` and `lexicalRefusedWindowsActual` can overlap. `lexicalIncompleteWithStreamActual` and `lexicalIncompleteWithoutStreamActual` count the affected opens by outcome. A successful open may still lose to another strategy. An unavailable stream alone does not prove a dictionary scan. Check the selected route and actual row and ID counts alongside these metrics.

## Developer checklist and contract sources

When changing this subsystem, preserve the invariants that one publication is snapshot-coherent, a missing revision becomes a gap, row absence requires a coverage proof, and every native allocation has one memory-charge owner with an explicit final-release path. For new optional projections, state whether inconsistency invalidates only that projection or the whole base; do not let a projection-level mismatch leak into unrelated rows. For new codecs, validate counts, ordinals, references and lengths before native access, and keep format-version scope explicit.

Tests that specify these contracts include [`LmdbDirectAdjacencyCommitTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyCommitTest.java), [`LmdbAdjacencyStartupConcurrencyTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyStartupConcurrencyTest.java), [`LmdbDirectAdjacencySnapshotTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencySnapshotTest.java), [`LmdbDirectAdjacencyConsolidationTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyConsolidationTest.java), [`LmdbNodePredicateKernelFaultTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbNodePredicateKernelFaultTest.java), [`LmdbNodePredicateRecoveryTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbNodePredicateRecoveryTest.java), and [`LmdbNodePredicateLifetimeTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbNodePredicateLifetimeTest.java).

Related detail: [overview](storage-overview.md), [CSF page layout](storage-csf-format.md), [transaction/commit bridge](storage-transactions-and-async-writes.md), and [query routing](query-routing-and-hosts.md).

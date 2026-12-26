# Verifying checkpoint reuse across benchmark revisions

Use [checkpoint_reuse.py](checkpoint_reuse.py) beside [checkpoint readiness](checkpoint-readiness.md) for **closed, read-only benchmark sessions**. This checker reads receipts only. It cannot authorize a JAR, determine which database migrations are safe or inspect the current store.

## Keep the original file pair

1. Keep an independent unopened seed for recovery. [Sample cache](sample-cache/README.md) stores image-free seeds. Clone a closed seed once into a dedicated writable benchmark repository. Open that same directory on every subsequent trial with exclusive ownership. A clone made after checkpoint creation has different native identities. Never transplant an image, hard-link databases, or start a second process against the directory.
2. Record the commit, verified package SHA-256 and effective runtime configuration for each JVM. Keep checkpointing enabled, full coverage, the projection mask, locale, JDK build, heap maximum, lexical heap reserve, adjacency budget and explicit adjacency properties unchanged. Even explicitly setting an otherwise default property can change the descriptor. The engine excludes the snapshot control prefix from this fingerprint. Turning checkpointing off for one open can still cost the next restore its valid native seal.
3. On the initial build wait for full lexical installation, the revision-zero save and writer completion. Stop gracefully and wait for process exit. Retain both files directly in the repository root. Record their identities, sizes, timestamps and content digests after close. Hold both file descriptors throughout hashing. Recheck descriptors and paths after both reads. Keep this work outside timings and before any cold preparation. Preserve device and file IDs of the repository directory, `triples/data.mdb` and `values/data.mdb`. The values transaction changes on clean close, so native database byte equality is not a reuse condition.
4. For another executable, first review the store formats, checkpoint reader and writer, CSF encoding, value IDs, lexical and projection semantics and compatibility of the return path. An unchanged checkpoint version alone cannot establish semantic compatibility. Exercise a separately primed disposable repository with the old writer, then the proposed reader twice. If rollback is needed, also test opening with the old reader after the new close. Compare query answers against an independent oracle and check actual routes. Keep a permanent owner's digest pin intact. Use a separately reviewed launch policy for any rotation. If uncertain, leave the original closed and use a freshly primed repository.
5. On each reopen require an actual restore, zero replay bytes, zero pass-three source visits, full restored lexical pages, no rebuild or new save, and graceful close. A failed restore may automatically rebuild and replace the files. Stop the comparison on any mismatch and retain failure evidence. A successful restore demonstrates acceptance of the **preceding** close. The last close remains unproven until another successful reopen.

## Offline check

Supply ordered session receipt directories on the same boot's monotonic clock. Use trusted package hashes from independent build receipts.

```sh
python3 -B checkpoint_reuse.py --writer "$SHA_A" "$BUILD" "$RESTORE"
python3 -B checkpoint_reuse.py --writer "$SHA_A" --reader "$SHA_B" "$BUILD" "$B_FIRST" "$B_SECOND"
python3 -B -m unittest -v test_checkpoint_reuse
```

A changed reader requires a second reopen with that reader. The JSON result reports observed restores and always returns `last_seal_verified=false`. The checker covers one unchanged image generation with an empty redo suffix. It deliberately rejects rebuilds, edited images, nonempty journals and replacement saves even when those are legitimate service operations. A passing chain documents a specific tested sequence. It cannot rule out omitted sessions or establish correctness for other executables.

The [synthetic test](test_checkpoint_reuse.py) defines a small receipt example. A supervisor retains four files per session.

* `session.json` records the unique token, mode, JAR SHA-256, closed phase, exit code, monotonic nanosecond boundaries, native identity pairs in directory/triples/values order, before and final image inventories, and a report with population, total pages, lexical bytes, pass-three visits, restore flag and save count.
* `complete.json` independently records the token, mode, exit code, native identities, end and duration, final image inventory and digests, change flag, coverage and work. Each image entry contains device, inode, logical bytes, allocated bytes and modification time in nanoseconds. Allocation can change independently of contents.
* `post-close.json` records the prior inventory, exit code, exit timestamp and per-file hash receipts. Both final path and open descriptor observations must equal the starting device, inode, length, modification and change times. The checker compares hashes across sessions without reopening the underlying files.
* `server.log` supplies the engine's save, restore, publication, visit and shutdown observations. A trusted supervisor must still bind this log to the measured child and independently check service answers.

## Engine authority

In this implementation, `LmdbSnapshotFiles.configuration` and `bindFiles` include the dictionary generation, byte order, runtime, options and native identities. The commit and JAR hashes are absent. `ValueStore.verifiedAdjacencyDigest` requires a valid clean marker and exact paired transaction IDs. `LmdbAdjacencyCheckpoint.restore` checks the descriptor and journal and verifies native counts before publication. `LmdbSailStore` supplies the trusted pair at shutdown. `ValueStore.writeCleanRefCountMarker` can retry without the optional seal after a map-full error. File presence, unchanged hashes and ordinary shutdown messages alone cannot substitute for a later successful engine restore.

# Reuse a closed LMDB seed in a focused test or benchmark

[The fixture helper](lmdb_fixture.py) gives each arm its own APFS clone of a verified format-10
`spoc,posc` seed. An arm can build a checkpoint, stop, and require a scan-free restore on **that
same native pair**. Use a new arm for each test, implementation or configuration. No shared writeable
cache, global Maven property or change to ordinary test selection is needed.

Use Python 3.10+ on macOS, a trusted foreground command and a dedicated single-threaded coordinator.
The coordinator needs permission to run `/usr/sbin/lsof`. Keep the cache and work directory on the
same APFS volume, using separate absolute paths without symlinks. The example assumes a script
beside this helper, a frozen benchmark JAR and independent trusted pins. Never compute the expected
pins from the cache being checked.

```python
from lmdb_fixture import Seed, fixture

seed = Seed(dose, manifest_sha256, loader_identity, sample_sha256,
            parsed_statements, stored_statements, persisted_values) if reuse else None
with fixture(cache, work, seed) as arm:
    if arm is None:
        run_fresh_import_test()
    else:
        # The harness takes the store as its last argument and waits for a clean repository shutdown.
        command = [java, '--enable-native-access=ALL-UNNAMED', '{snapshot}',
                   '-jar', harness, '{store}']
        runtime = {harness: harness_sha256, jdk_release: release_sha256}
        arm.run(command, reports / 'first.log', mode='build', runtime=runtime, timeout=600)
        arm.run(command, reports / 'reopen.log', mode='restore', runtime=runtime, timeout=120)
```

Use the `one` or `ten` seed under `cache/seeds/<dose>/` described by the
[whole-subject preparation guide](../docs/benchmarks/wikidata-truthy-2026-12-20/rdf4j-extension/lexical-options/sample-cache/README.md).
Keep the manifest SHA-256 and loader identity from the approved capture alongside the independently
pinned sample digest and counts. The manifest covers the exact load options and repository inventory.
The helper checks the identity and checksums on the private copy without opening the original in RDF4J.
An advisory directory lock serializes just the open-handle check on the seed, so independent
coordinators using the helper can validate it concurrently. The check still rejects another reader
or writer. Each coordinator gets a separate scratch root. Cloning can warm the filesystem cache.
Measure input preparation separately.

Pass `None` to skip all reuse and run your own fresh import. An invalid requested seed or runtime
raises an error. Never silently switch a failed restore to a fresh build. Use `mode='seed'` for a
single command with snapshots disabled. In that mode the helper verifies process exit and closed
files. The test itself must assert results and perform its own route checks. For a focused
`mvnf` run, select exactly one fixture-aware method, retain the verify log, and pass the two
expanded system properties after `--`. A wrapper must forward the store path to that method,
stream its Java logs and await every fork. Ordinary tests do not consume this fixture automatically.
Switching the required-restore property can invalidate the build receipt. Keep both checks intact.
The sample preparation CLI compiles once and runs the JVMs directly without a Maven reinstall.

## Contract for the caller

* Use a dedicated process group without daemons, background writers or detached children. Supply an
  argument list, never a shell string. Supply one `{store}` argument and one `{snapshot}` argument.
  The latter expands into two Java system properties controlling snapshot creation and required restore.
  Avoid hidden overrides from argument files or environment variables. Pin all relevant reader artifacts,
  runtime release files and external configuration in the nonempty `runtime` map using absolute paths
  and SHA-256. The helper verifies these before and after the command.
* Use fresh absolute log paths outside the cache and the private trial. Enable INFO logs for
  `LmdbDirectAdjacencyStore` and `LmdbAdjacencyCheckpoint`. Wait for publication and save before
  shutting down. Require a zero exit code. Test query answers independently. Keep the seed content
  unchanged in paired runs. The helper accepts a base image and descriptor with zero replay. A fresh
  build can also seal a posting payload and descriptor. In that case the helper requires both files,
  their matching 48-byte clean reference, and a confirmed posting restore on each subsequent open.
  LMDB stores the clean reference under the redo filename and can replace it atomically on shutdown.
  By default its contents must stay identical. Replay events, missing or rewritten posting files and background
  repairs invalidate the trial, including a logged repair that stops before saving. Keep
  `LmdbPostingRepair` INFO logs enabled. Use separate supervisors for write workloads and permanent
  full datasets.
* A successful first process yields only a candidate image. The next open requires the engine's own
  clean-close proof, matching file identities, settings, descriptor and payload hashes, one restore
  and zero source visits. Any failed command ends reuse. No checkpoint is copied between native pairs.
* Leave more than 256 GiB free. The helper checks the disk floor around cloning and while the child
  runs. Use storage limits appropriate to the workload. Keep all work within the context manager.
  Normal return, failure, timeout and ordinary termination dispose of owned temporary files after the
  child group exits. The helper sends TERM first so a supervisor can close its forks. It escalates
  to KILL after a bounded grace period and checks the store again before cleanup. Unknown group
  status, open files after termination or replaced directory identity prevents deletion. A forced
  kill of the coordinator cannot execute cleanup. Inspect that individual trial before recovery.

### Optional posting preparation

Prefer the sample CLI's `preparePostingExtension` profile setting for this check. To use it
directly, supply `prepare_log=reports / 'prepare.log'` on the first `mode='restore'` call.
Use the same pinned command on every open, with lexical coverage logging and the sample CLI's
posting observer. This call runs two required restores in sequence and returns evidence only
after the second succeeds. The timeout applies to each process. A failed attempt ends reuse.

Only the preparatory process can replace both companion files and update their clean
reference. It must preserve both primary files and all existing compact content. Newly
installed owners must have been omitted at build and marked unfunded on the first restore.
In addition to entirely literal domains, the verifier accepts a regular domain with one
proven exceptional page. It checks the identities of the excluded resource IDs, literal
weight and covered range across both opens. Only literal roots count as repaired keys.
When a repair includes a mixed domain, the reported dictionary reads must equal the
reference-backed literal count across all additions. Packed strings require an independent
repair record. The final process must confirm the
exact additions and restore the closed image without repair. Omitting `prepare_log` retains
the usual single strict restore per call.

The preparatory call can additionally pass `allow_partial_postings=True` to acknowledge
saturation or reduced sampling. The returned proof keeps `qualified` false for partial
coverage and reports saturated buckets once per owner. Missing blocks, refusals and
disagreement between aliases still invalidate the arm. The sample CLI exposes this as
the profile field `allowPartialPostings`.

Run `python3 -I -B scripts/test_lmdb_fixture.py -v` from the repository root for disposable checks.
The cloning tests require APFS and run against tiny synthetic files.

## Keep one pair across developer runs

Use [lmdb_retained_fixture.py](lmdb_retained_fixture.py) only for an explicit series of
read-only checks by a trusted foreground reader. Ordinary fixtures remain disposable.
Use a new absolute path for `managed` on the same APFS volume as the seed. Keep that path
separate from the seed cache, runtime, logs and all existing repositories. Its parent must
already exist. Only this helper should open files in the managed directory.

Supply the same verified `seed` and Java command as above. Pin the absolute Java executable
itself as well as the JDK release file, reader JAR, workload and every runtime input. The
reader must check its answers on each invocation, fail on any discrepancy and close cleanly.
Keep the environment and working directory fixed. Use direct arguments without a shell,
argument files or implicit configuration. The helper can only verify the inputs you declare.

```python
from lmdb_retained_fixture import run

runtime = {java: java_sha256, jdk_release: release_sha256, harness: harness_sha256}
command = [java, '--enable-native-access=ALL-UNNAMED', '{snapshot}', '-jar', harness, '{store}']

# Create once. Both opens run the command on the private clone.
pin = run(cache, managed, seed, command, reports / 'initial-restore.log',
          runtime=runtime, timeout=600, create_log=reports / 'initial-build.log')

# In a later process, supply the previous pin from your independent experiment record.
next_pin = run(cache, managed, seed, command, reports / 'repeat.log',
               runtime=runtime, timeout=600, expected_sha256=pin)
```

Retain each returned SHA-256 outside the managed root. Never derive the expected pin
from the candidate receipt. The first call builds once and requires a successful restore.
Each later call runs the command once with mandatory restore and fresh output. It checks
the seed and every retained file, so validation can warm the filesystem cache. Keep that
cost separate from query timings. New commands, changed runtime inputs and changed
settings need their own root.

The native pair, lock files and bulk-loader marker can change during a clean close.
The marker records the updated value transaction. A seeded marker must remain present.
The next open checks the post-close identity and digest of all files, including the
marker. A change between opens makes the old receipt unusable.

The private directory lock covers the entire open and close. A concurrent applicant fails.
Keep the INFO records for checkpoint restore, publication and work enabled. The reader must
restore the original revision with zero replay, zero primary visits, complete lexical pages
and restored projection, with no repairs or replacement save. If a posting companion
is present, the helper also sets `requireExistingPostings=true` and requires the reader
to confirm that it admitted those postings without extension. Leave that switch to the
helper. A reader that cannot confirm admission fails the check even if every lexical
page was restored. Start a separate series with a compatible reader before upgrading
a series created with an older reader. Primary-only images still use ordinary mandatory
restore. The last close remains provisional until the next successful mandatory restore.

An incompatible request leaves the old pair alone. The helper claims the current receipt
before launching a repeat. A crash or failure after that point leaves the pair unavailable
for further automatic use. Keep the evidence for inspection and start a new trial elsewhere.
A failed new trial is removed only after confirming ownership and reader exit. Successful
managed roots are retained intentionally. Retire them separately after the series ends
and all readers have stopped.

Run `python3 -I -B scripts/test_lmdb_retained_fixture.py -v` for the tiny macOS checks.

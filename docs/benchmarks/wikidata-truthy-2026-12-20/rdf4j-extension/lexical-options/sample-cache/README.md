# Reuse whole-subject Truthy samples and closed stores

These helpers prepare **private inputs** for the [format-10 load](../../../format-10-load.md).
They include no dataset or repository. Run `python3 -B -m unittest -v` here with Python 3.10+
for tiny synthetic checks. The clone test requires macOS and APFS.

The [1% and 10% checkpoint trials](compact-checkpoint-d4486b7.md) report
source visits, posting repairs, coverage gaps and verified query results
for an initial build followed by two mapped reopens on the same native files.
The [mixed-language comparison](mixed-checkpoint-d72192ce.md) adds first-use
author and title searches on the final reopen, with a separate work trace.

## Reuse a sample

Use immutable inputs and trusted, disjoint directories with no concurrent writers. Pass absolute
paths without symlinks. Keep the trial and receipts outside the cache. The cache holds
`truthy-whole-subject-10pct.nt.gz` and `ten-sample.json`, or
`truthy-whole-subject-1pct.nt.gz` and `one-sample.json`. Each receipt must match every field
in [PINS](truthy_samples.py), including the compressed file digest, count, source and scanner.
Extra fields are allowed. Supply those published pins independently of the cache contents.

Run from this directory with `cc` and `gzip` on a trusted PATH. Supply absolute paths.
Choose a **new** trial directory outside the cache. Set `LOADER_PIN` to an independently
approved JSON loader identity file and `SEED_SHA` to the selected dose's manifest SHA-256.

```bash
python3 -B prepare.py "$CACHE" "$NEW_TRIAL" one --loader-pin "$LOADER_PIN" --seed-sha256 "$SEED_SHA"
python3 -B prepare.py "$CACHE" "$OTHER_NEW_TRIAL" ten --fresh-import
```

Require exit zero and read `handoff.json`. The CLI leaves the requested private trial for
its caller to consume and remove after closing all users. It removes intermediate files and
failed trials automatically. For automatic cleanup of successful trials too, use the library.

```python
import json
from prepare import trial

with trial(cache, new_trial, dose, loader=loader, seed_sha256=manifest_sha) as target:
    status = json.loads((target / 'handoff.json').read_text())
    if status['store'] == 'import-required':
        load_and_close(target / 'sample.nt.gz', target / 'spoc-posc/store')
    benchmark_and_close(target / 'spoc-posc/store')
```

Supply your own synchronous loader and benchmark functions. Omit both pins for a fresh
import. A missing dose seed also requests import. An existing invalid or incompatible seed,
a failed clone or a bad gzip stops preparation. Choose fresh import explicitly to bypass
a stale seed. No repository is opened by the helper. Keep validation and historical import
times separate from the benchmark. Hashing can warm the file cache.

## Regenerate 1% from 10%

When the 1% gzip is absent, requesting `one` automatically obtains a verified private 10%
gzip and regenerates the missing child in scratch. A valid 1% hit works independently.
A missing 10% input requires separate preparation from the original dump.

The helper checks [sample.c](sample.c) against the 10% source digest, replaces its one
unsigned cutoff with `floor(2^64 / 100)`, checks the resulting 1% scanner digest and compiles
with `cc -std=c17 -O3`. It streams `gzip -dc` through the scanner into `gzip -n -1 -c`.
Keep the same gzip implementation as the reference. A different compressor can change the
digest even when counts agree. The scanner hashes the same subject across nonadjacent lines,
decodes IRI escapes for hashing and preserves every selected input record and terminator.
Expect 791,860,524 records in and 79,091,011 out. The private gzip and `sample.json`
can be preserved separately as the one-dose inputs in a new cache. Existing inputs are
never repaired in place.

## Capture a seed once

Independently validate a fresh successful bulk import of the pinned gzip. Verify the loader
artifact digest and exact options, format 10, `spoc,posc`, parsed count and stored/value counts
from the loader receipt. Wait for the importer to close. Preserve the pristine closed store
before any query, server startup or adjacency build. Use a fresh `cache/seeds/<dose>/store`.
Never point a server at this directory. In that trusted capture step only, construct a manifest
from the validated load receipt and the exact loader identity used at import.

```python
import seed_cache as seeds

folder = cache / 'seeds' / dose
manifest = dict(format=10, dose=dose, beforeControlClone=True, indexes='spoc,posc',
                loader=loader, sampleSha256=meta['sample_sha256'], parsedStatements=meta['selected'],
                storedStatements=load['storedStatements'], persistedValues=load['persistedValues'],
                inlineValues=load['inlineValues'], files=seeds.fingerprints(folder / 'store'))
seeds.emit(folder / 'manifest.json', manifest)
print(seeds.sha(folder / 'manifest.json'))
```

Keep the digest and loader identity, including `jarSha256`, in a separate immutable experiment
record. Supply them to future trials from that record. Never derive the expected pin from
the cache under test. No seed digest is universal across independently built repositories.

Only same-volume APFS directory clones qualify. The helper needs local `/usr/sbin/lsof`
access to reject open native files before cloning. The library also checks each reused store
before disposal. An open handle or an uncertain check preserves the private trial for inspection.
The helper checks free space above 256 GiB
before and after cloning, requires distinct file identities and hashes every private file
against the pinned manifest. It rejects linked files, adjacency sidecars and partial stores.
It writes `<dose>-load/seed.json` and `load.json` for successful clones. No full-copy fallback
is attempted for repositories. Monitor free space throughout subsequent writes separately.

## Verify adjacency on a private seed clone

The optional qualification mode of [prepare.py](prepare.py) uses the
[fixture helper](../../../../../../scripts/lmdb_fixture.md). Run it from this directory
in a full source checkout. Ordinary sample preparation and CI keep their existing defaults.
The qualifying process needs local `lsof` access and an independently pinned JDK 25 or later.
By default the APFS volume must have more than 256 GiB free. For an approved disposable
`--verify-adjacency` run, set `"diskFloorGiB": 100` in the profile to require more than
100 GiB instead. Only the integers 100 and 256 are accepted. Equality fails at preflight,
around cloning and during supervised opens. The receipt records `validation.diskFloorGiB`.
No server or HTTP port is involved.

Select an approved RDF4J server boot JAR with mandatory checkpoint restore support. Use a
trusted JSON profile outside the candidate cache. This example shows the reference 1% counts.
Choose memory and time limits for your machine. The timeout applies separately to each open.

```json
{
  "schema": 1,
  "bootJar": "/absolute/path/to/boot.jar",
  "bootSha256": "<verified package SHA-256>",
  "jdk": "/absolute/path/to/jdk",
  "jdkReleaseSha256": "<verified SHA-256 of the JDK release file>",
  "storedStatements": 79047355,
  "persistedValues": 22454024,
  "processors": 3,
  "heapMiB": 4096,
  "adjacencyMiB": 4096,
  "timeoutSeconds": 900
}
```

```bash
python3 -B prepare.py "$CACHE" "$NEW_REPORT" one \
  --loader-pin "$LOADER_PIN" --seed-sha256 "$SEED_SHA" --verify-adjacency "$PROFILE"
```

**Reuse an existing LMDB compile.** For a disposable run, choose a successful named
`mvnf` run with retained logs, JDK 27 and release 25. An unchanged direct rerun qualifies
if the original compile and packaging evidence is still available. Keep the same shell
environment, absolute `JAVA_HOME` and working directory as verification. Leave Java option
environment variables unset throughout. From the checkout root, supply the run ID and
full commit IDs for the current checkout and the independently approved boot JAR.

```bash
samples=docs/benchmarks/wikidata-truthy-2026-12-20/rdf4j-extension/lexical-options/sample-cache
python3 -B "$samples/verified_reader.py" --workspace "$workspace" --run "$run" \
  --commit "$candidate_commit" --boot-commit "$boot_commit"
```

Review the two JSON keys printed and merge them into the profile above, replacing
`schema` with `2` and adding `verifiedLmdb`. Keep the original `bootJar` and `bootSha256`
from that same capture. The command checks the workspace and prints pins without building
or opening a store. Run `python3 -B "$samples/prepare.py"` from the same directory
with the usual arguments. It rechecks the pins and archive compatibility, replaces only the temporary LMDB
classes and prepares the probes. A mismatch stops the run. In schema 2, `checkpoint.json`
identifies the effective classpath in `reader` and records the base and module digests in
`verifiedLmdb`. Schema 1 continues to use the original reader.

You may set `"unicodePostings": true` or `false` in the profile to request that policy from all
JVMs. The reader must support the setting. Omit it to retain the pinned reader's default policy.
The receipt's `unicodePostings` records the request (`null` for the default). This setting does
not guarantee admission of a particular predicate. Check the image hashes and restore log for
evidence of an actual posting companion.

For ordinary profiles, set `"nativeLexicalPostings": true` or `false` to select posting
placement independently of heap size and Unicode indexing. The runner checks the pinned
reader for the property and records explicit requests in `checkpoint.json`. Omit the key
to keep the reader default. The historical `521n` preset keeps its fixed arguments.

The command validates the selected native manifest using the published sample digest and
record count. The loader identity, seed manifest SHA-256, stored count and value count come
from the independently verified capture. No gzip is regenerated. For `ten` supply its own
pins, counts and appropriate limits. Keep the new report directory separate from the cache.
A stale reader, incompatible seed or failed restore ends the check without an import retry.

The command extracts the pinned package libraries into scratch and prepares the local
[probe](SampleAdjacency.java) for Java 25. By default two JVMs with the configured processor count (default two) run
sequentially on the same disposable pair. The probe checks the statement count, a nonempty
ASK result, and one source visit per statement in each direction on the initial build.
The second open must restore with zero replay bytes, zero source visits and every eligible
lexical page installed. The helper checks file identities and image digests around both
sessions. The success receipt is `checkpoint.json` alongside compile, build and restore logs.
Its `hashes` include every verified file. A primary image has two files. A posting companion adds two
immutable files and the clean reference in `adjacency.snapshot.redo`. Each session records the
reference identity separately because a clean close can replace it while retaining identical bytes.
Each session records the native and image identities, CPU count, source visits, elapsed
nanoseconds from store construction through close, and four intervals. The intervals cover
structural readiness, readiness checks plus size and ASK, remaining writer wait, and close.
They exclude process startup, clone validation and digest checks.
A successful reopen verifies the preceding close. The final close is unproven, so the receipt
keeps `lastSealVerified` false. All stores, images and extracted libraries are disposable.
This is a correctness check. Preparation and hashing can warm the cache.

For consecutive 1% and 10% trials, use sibling report directories under a directory you
own that other users cannot write. The first successful probe compile can populate a
private `.sample-probes` directory there. Reuse checks the probe sources, ordered library
hashes, compiler settings and JDK files. The cached class bytes are verified and copied into
each fresh reader directory. Every trial still checks the seed, runs the requested JVMs
and verifies the restored image. Leave `JDK_JAVAC_OPTIONS` unset. An unsafe or damaged
matching entry stops the trial. Use a fresh report parent to compile independently.

The receipt separates the supervisor's verification work in `validation`. `probeCache` reports
`miss`, `hit` or `bypass`. A hit and its original miss share a `probeKey`. `compileNs` is
zero on a hit. `probePreparationNs` includes cache checks, any compilation and copying.
A full cache (16 entries up to 1 MiB each), an unsupported toolchain layout or an external
manifest classpath bypasses new additions. Existing verified entries remain available.
`seed.logicalBytes` counts the files hashed on the private clone,
and `seed.validationAndCloneNs` includes inventory checks and cloning. Each entry in
`opens` identifies the phase and reports `runtimeBeforeNs` and `runtimeAfterNs`. Each of these
checks processes `runtimeBytesPerCheck` bytes of pinned files. `imageAfter` covers the closed
image. Each reopen also checks `imageBefore`. Both record `elapsedNs` and `logicalBytes`
for hashing the complete image, including any companion and clean reference. Sum these
entries to count repeated checks. Byte totals describe logical inputs. Physical disk reads,
JVM-internal verification and the observer's own digest are outside these measurements.


### Qualify a one-time posting extension

Set `"preparePostingExtension": true` in the qualification profile to insert a preparatory
JVM between the build and the required final restore. Both reopens require the checkpoint
on the same clone. Use a compatible reader with detailed lexical coverage and a compact
posting companion. The [optional observer](SamplePostingExtension.java) compiles against
the pinned reader for the extension or the substring panel. Extension checks run only
when requested. The setting leaves admission policy and limits unchanged.

The preparatory open may add only previously unoffered regular postings for incoming
literal domains. The fixture checks the owner records, expected repair work, compact content
digest, primary files and final restored coverage. A fully funded companion may pass through
preparation unchanged. Replay, unrelated repair, missing evidence, a changed primary or further
posting work on the final open fails qualification. Use a fresh trial after a failure.

Inspect `prepare.log`, `restore.log` and the receipt's `sessions.prepare`, `observedRestores`
and `postingExtension` fields. The latter records the added owner ordinals, keys, reads and
compact SHA-256. The per-open timeout also covers the observer's wait and content checks.
In this mode `writerWaitNs` includes those checks. Use this trial for correctness only.

The preparatory check rejects partial posting coverage by default. If the comparison
explicitly allows saturation or reduced anchor sampling, also set
`"allowPartialPostings": true`. The receipt then records `postingExtension.qualified` as
`false` and `partialPostingsAcknowledged` as `true` when coverage is partial. Inspect
`saturatedBucketsByOwner` for the final count per physical owner. Aliases share that count.
`initialAnchorCoverage` is null for a compact-only build. The repair coverage counters
use a scale of 65,536 and are null without a repair. Missing blocks, refusals, discarded
buckets, inconsistent aliases and unexpected writes remain errors. Qualification here
covers this fixture's posting checks only.

For a predicate containing both resources and literals the observer also records a digest
of the excluded IDs, their count, the literal weight and the origin of the posting.
One exceptional page may be repaired when the coverage and weight proofs agree. The
observer checks the result again on the final restore. An existing primary owner must
retain its original corrections. A missing or inconsistent proof invalidates the run.

### Measure substring searches on the final restore

Add `"benchmarkMixedLexical": true` to a pinned sample profile. The optional reader
uses the verified whole-subject sample and [eleven cases per sample](mixed-panel.tsv).
It runs an uncached `SELECT ?s ?o` with `CONTAINS(STR(?o), needle)` on author name
strings (P2093) and titles (P1476). Cases include Tromsø, Cyrillic and Greek text,
punctuation, a single character and deliberate misses. The query is case-sensitive.
This diagnostic is separate from the original 105 queries and the RDF4J extension.

Only the final restore runs the panel. All eleven timed executions finish before the
separate telemetry executions begin. The reader prepares each query before timing,
then measures first result or exhaustion, and the full drain. The controller checks
bag digests, row counts and distinct terms. See `mixedLexical.cases` in `checkpoint.json`.
Use the recorded dispatch for each execution. Counters belong to the telemetry execution.
Root page transitions count logical work. They cannot establish disk reads or page faults.

For comparison with the December 2026 521n trials, include these fields alongside the
reader, JDK, sample counts and timeout in the existing profile.

```json
{
  "jvmPreset": "521n",
  "processors": 16,
  "heapMiB": 16384,
  "adjacencyMiB": 92160,
  "unicodePostings": true,
  "preparePostingExtension": true,
  "benchmarkMixedLexical": true
}
```

This preset requires JDK 27 with the Vector module for the experiment. It sets a 25%
charge on mapped pages, 12 lexical workers, native Unicode postings, a 32 GiB streaming
build allowance and a 94 GiB direct-memory limit. It disables feature-first and digit-only
postings. See `jvmOptions` in the receipt for the exact options. Omit `jvmPreset` to keep
the ordinary sample JVM settings. Qualifying partial coverage still requires the explicit
acknowledgement above.

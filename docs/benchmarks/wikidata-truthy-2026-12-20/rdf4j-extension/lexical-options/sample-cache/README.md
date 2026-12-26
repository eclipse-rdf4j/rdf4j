# Reuse whole-subject Truthy samples and closed stores

These helpers prepare **private inputs** for the [format-10 load](../../../format-10-load.md).
They include no dataset or repository. Run `python3 -B -m unittest -v` here with Python 3.10+
for tiny synthetic checks. The clone test requires macOS and APFS.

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

Only same-volume APFS directory clones qualify. The helper checks free space above 256 GiB
before and after cloning, requires distinct file identities and hashes every private file
against the pinned manifest. It rejects linked files, adjacency sidecars and partial stores.
It writes `<dose>-load/seed.json` and `load.json` for successful clones. No full-copy fallback
is attempted for repositories. Monitor free space throughout subsequent writes separately.

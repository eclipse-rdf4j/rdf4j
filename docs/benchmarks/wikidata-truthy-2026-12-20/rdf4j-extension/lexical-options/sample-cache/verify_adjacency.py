# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Optional stopped-pair qualification for sample-cache/prepare.py."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import seed_cache as seeds
import truthy_samples as samples
from truthy_samples import require

_HERE = Path(__file__).resolve().parent
_UNICODE_POSTINGS = 'rdf4j.lmdb.adjacency.unicodePostings'
sys.path.insert(0, str(_HERE.parents[5] / 'scripts'))
try:
    from lmdb_fixture import Seed, check_seed, fixture
finally:
    sys.path.pop(0)


def _posting_options(plan):
    extend = plan.get('preparePostingExtension', False)
    require(type(extend) is bool, 'preparePostingExtension must be a JSON boolean')
    partial = plan.get('allowPartialPostings', False)
    require(type(partial) is bool and (not partial or extend),
            'allowPartialPostings requires a JSON boolean and explicit posting preparation')
    options = ['-Drdf4j.lmdb.adjacency.lexicalCoverage=true'] if extend else []
    if 'unicodePostings' not in plan:
        return options
    value = plan['unicodePostings']
    require(type(value) is bool, 'unicodePostings must be a JSON boolean')
    return options + [f'-D{_UNICODE_POSTINGS}={str(value).lower()}']


def _extract(boot, folder, *, require_unicode_option=False):
    # Unpack only the independently pinned reader's library jars. No server process is started.
    jars = []
    with zipfile.ZipFile(boot) as archive:
        for name in archive.namelist():
            if re.fullmatch(r'BOOT-INF/lib/[^/]+\.jar', name):
                path = folder / Path(name).name
                require(os.pathsep not in str(path), 'invalid classpath entry')
                with archive.open(name) as source, path.open('xb') as dest:
                    shutil.copyfileobj(source, dest)
                jars.append(path)
    lmdb = [p for p in jars if re.fullmatch(r'rdf4j-sail-lmdb-[0-9].*\.jar', p.name)]
    require(len(lmdb) == 1, 'missing or ambiguous LMDB reader')
    with zipfile.ZipFile(lmdb[0]) as module:
        ns = 'org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore'
        require(b'rdf4j.lmdb.directAdjacency.snapshot.requireRestore' in module.read(ns + '.class')
                and b'Required LMDB adjacency checkpoint unavailable' in module.read(ns + '$IndexOps.class'),
                'reader lacks mandatory restore support')
        if require_unicode_option:
            owner = 'org/eclipse/rdf4j/sail/lmdb/LmdbTrigramIndex.class'
            require(owner in module.namelist() and _UNICODE_POSTINGS.encode() in module.read(owner),
                    'reader lacks unicodePostings support')
    return jars


def _coverage(log):
    with log.open(errors='replace') as stream:
        publications = [line for line in stream if 'Published in-memory adjacency structures:' in line]
    require(len(publications) == 1 and 'lexical=restored,' in publications[0], 'no restored lexical publication')
    counts = re.findall(r'\blexicalPages=(\d+)/(\d+)\b', publications[0])
    require(len(counts) == 1 and int(counts[0][0]) == int(counts[0][1]) > 0, 'incomplete lexical restore')
    return int(counts[0][0])


def _session(db, log, count, processors, restore):
    with log.open(errors='replace') as stream:
        rows = [line for line in stream if line.startswith('Verified closed sample ')]
    require(len(rows) == 1, 'missing closed sample evidence')
    row = dict(re.findall(r'([a-zA-Z]+)=(\d+)\b', rows[0]))
    metrics = {k: int(row[k]) for k in ('statements', 'processors', 'visits', 'readyNs', 'queryNs',
                                        'writerWaitNs', 'closeNs', 'elapsedNs')}
    require(re.findall(r'\brestored=(\S+)', rows[0]) == [str(restore).lower()]
            and metrics['statements'] == count and metrics['processors'] == processors
            and metrics['visits'] == (0 if restore else 2 * count)
            and metrics['elapsedNs'] == sum(metrics[k] for k in ('readyNs', 'queryNs', 'writerWaitNs', 'closeNs')),
            'unexpected sample observations')
    native = [db, db / 'triples/data.mdb', db / 'values/data.mdb']
    metrics['native'] = [[p.stat().st_dev, p.stat().st_ino] for p in native]
    bodies = ['adjacency.snapshot', 'adjacency.snapshot.meta']
    reference = db / 'adjacency.snapshot.redo'
    if reference.exists():
        bodies.extend(['adjacency.snapshot.postings', 'adjacency.snapshot.postings.meta'])
        # A fresh clean seal can replace this file atomically while keeping its digest identical.
        metrics['reference'] = seeds.identity(reference)
    metrics['image'] = {k: seeds.identity(db / k) for k in bodies}
    return metrics


def _validation(receipt, runtime, compile_ns):
    # The fixture already hashed the private clone. The seed interval includes cloning and inventory checks.
    record = json.loads(receipt.read_bytes(), object_pairs_hook=samples.unique)
    seed = dict(logicalBytes=sum(f['bytes'] for f in record['hashes'].values()),
                validationAndCloneNs=record['validationAndCloneNs'])
    return dict(seed=seed, compileNs=compile_ns, runtimeBytesPerCheck=sum(p.stat().st_size for p in runtime))


def verify(args, sample, loader):
    profile = args.verify_adjacency
    require(0 < seeds.identity(profile)[2] < 65536, 'qualification profile size')
    plan = json.loads(profile.read_bytes(), object_pairs_hook=samples.unique)
    require(isinstance(plan, dict) and plan.get('schema') == 1, 'unsupported qualification profile')
    require(all(type(plan[k]) is int and plan[k] > 0 for k in
                ('storedStatements', 'persistedValues', 'heapMiB', 'adjacencyMiB', 'timeoutSeconds')),
            'missing qualification limit or count')
    posting_options = _posting_options(plan)
    processors = plan.get('processors', 2)
    require(type(processors) is int and processors > 0, 'positive processor count required')
    require(not any(os.getenv(k) for k in ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS')),
            'unexpected JVM option override')
    seed = Seed(args.dose, args.seed_sha256, loader, sample['sample_sha256'], sample['selected'],
                plan['storedStatements'], plan['persistedValues'])
    check_seed(args.cache, seed)
    boot, jdk = Path(plan['bootJar']), Path(plan['jdk'])
    extend = plan.get('preparePostingExtension', False)
    main = 'SamplePostingExtension' if extend else 'SampleAdjacency'
    probes = [_HERE / 'SampleAdjacency.java']
    if extend:
        probes.append(_HERE / 'SamplePostingExtension.java')
    runtime = {boot: plan['bootSha256'], jdk / 'release': plan['jdkReleaseSha256']}
    runtime.update((probe, seeds.sha(probe)) for probe in probes)
    require(all(seeds.sha(p) == sha for p, sha in runtime.items()), 'wrong benchmark reader or runtime')
    out = args.new_trial
    require(args.cache.resolve(strict=True) == args.cache and out.parent.resolve(strict=True) == out.parent
            and samples.disjoint(args.cache, out), 'independent output directory required')
    require(shutil.disk_usage(out.parent).free > 256 * seeds.GIB, 'disk headroom')
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=out, prefix='reader-') as tmp:
        folder = Path(tmp)
        jars = _extract(boot, folder, require_unicode_option=extend or 'unicodePostings' in plan)
        runtime.update((jar, seeds.sha(jar)) for jar in jars)
        cp = os.pathsep.join(map(str, [folder, *jars]))
        with (out / 'compile.log').open('xb') as log:
            start = time.monotonic_ns()
            subprocess.run([jdk / 'bin/javac', '--release', '25', '-proc:none', '-J-XX:ActiveProcessorCount=2',
                            '-J-Djava.io.tmpdir=' + tmp, '-cp', cp, '-d', folder, *probes],
                           check=True, timeout=90, stdout=log, stderr=subprocess.STDOUT)
            compile_ns = time.monotonic_ns() - start
        for probe in probes:
            compiled = folder / 'org/eclipse/rdf4j/sail/lmdb' / (probe.stem + '.class')
            runtime[compiled] = seeds.sha(compiled)
        command = [jdk / 'bin/java', f'-Xmx{plan["heapMiB"]}m', f'-XX:ActiveProcessorCount={processors}',
                   '--enable-native-access=ALL-UNNAMED', *posting_options,
                   '-Djava.io.tmpdir=' + tmp, '{snapshot}', '-cp', cp, 'org.eclipse.rdf4j.sail.lmdb.' + main,
                   '{store}', seed.stored, plan['adjacencyMiB'], plan['timeoutSeconds'], processors]
        sessions, extra = {}, {}
        with fixture(args.cache, out, seed) as arm:
            validation = _validation(arm.root / (seed.dose + '-load') / 'seed.json', runtime, compile_ns)
            for mode in ('build', 'restore'):
                prep = out / 'prepare.log' if extend and mode == 'restore' else None
                proof = arm.run(command, out / (mode + '.log'), mode=mode, runtime=runtime,
                                timeout=plan['timeoutSeconds'], prepare_log=prep,
                                allow_partial_postings=bool(prep) and plan.get('allowPartialPostings', False))
                if prep:
                    # The required final open proved the same payloads. Its clean reference may have a new inode.
                    sessions['prepare'] = _session(arm.store, prep, seed.stored, processors, True)
                    sessions['prepare']['reference'] = proof.pop('reference')
                    extra['postingExtension'] = proof
                sessions[mode] = _session(arm.store, out / (mode + '.log'), seed.stored, processors, mode == 'restore')
            require(sessions['build']['native'] == sessions['restore']['native']
                    and (extend or sessions['build']['image'] == sessions['restore']['image']),
                    'different native pair or image')
            pages = _coverage(out / 'restore.log')
            # The fixture has already hashed and rechecked every closed body and clean reference.
            hashes = dict(arm.image)
            validation['opens'] = arm.validation
    seeds.emit(out / 'checkpoint.json', dict(dose=args.dose, manifest=seed.manifest_sha256,
               reader=plan['bootSha256'], statements=seed.stored, restoredPages=pages, hashes=hashes,
               processors=processors, sessions=sessions, observedRestores=len(sessions) - 1, lastSealVerified=False,
               unicodePostings=plan.get('unicodePostings'), validation=validation, **extra))
    print(out / 'checkpoint.json')

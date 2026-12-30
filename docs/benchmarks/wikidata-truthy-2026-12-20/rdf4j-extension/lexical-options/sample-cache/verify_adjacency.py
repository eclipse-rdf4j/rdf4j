# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Optional stopped-pair qualification for sample-cache/prepare.py."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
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
_NATIVE_POSTINGS = 'rdf4j.lmdb.adjacency.nativeLexicalPostings'
sys.path.insert(0, str(_HERE.parents[5] / 'scripts'))
try:
    from lmdb_fixture import Seed, _fixture, check_seed
finally:
    sys.path.pop(0)


def _disk_floor(plan):
    floor = plan.get('diskFloorGiB', 256)
    require(type(floor) is int and floor in (100, 256), 'diskFloorGiB must be 100 or 256')
    return floor * seeds.GIB


def _posting_options(plan):
    if 'verifiedLmdb' in plan or plan.get('schema') == 2:
        import verified_reader
        verified_reader.profile(plan)
        plan = {k: v for k, v in plan.items() if k != 'verifiedLmdb'}
    if 'jvmPreset' in plan:
        require(plan['jvmPreset'] == '521n', 'unknown jvmPreset')
        required = dict(processors=16, heapMiB=16384, adjacencyMiB=92160,
                        preparePostingExtension=True, benchmarkMixedLexical=True, unicodePostings=True)
        allowed = {'jvmPreset', 'schema', 'jdk', 'jdkReleaseSha256', 'bootJar', 'bootSha256', 'storedStatements',
                   'persistedValues', 'timeoutSeconds', 'allowPartialPostings', 'diskFloorGiB'} | required.keys()
        require(plan.keys() <= allowed and all(type(plan.get(k)) is type(v) and plan[k] == v
                                               for k, v in required.items()), 'incompatible 521n profile')
    require(type(plan.get('benchmarkMixedLexical', False)) is bool, 'benchmarkMixedLexical must be a JSON boolean')
    extend = plan.get('preparePostingExtension', False)
    require(type(extend) is bool, 'preparePostingExtension must be a JSON boolean')
    partial = plan.get('allowPartialPostings', False)
    require(type(partial) is bool and (not partial or extend),
            'allowPartialPostings requires a JSON boolean and explicit posting preparation')
    options = ['-Drdf4j.lmdb.adjacency.lexicalCoverage=true'] if extend else []
    if 'nativeLexicalPostings' in plan:
        native = plan['nativeLexicalPostings']
        require(type(native) is bool, 'nativeLexicalPostings must be a JSON boolean')
        options.append(f'-D{_NATIVE_POSTINGS}={str(native).lower()}')
    if 'unicodePostings' not in plan:
        return options
    value = plan['unicodePostings']
    require(type(value) is bool, 'unicodePostings must be a JSON boolean')
    return options + [f'-D{_UNICODE_POSTINGS}={str(value).lower()}']


def _jvm_options(plan):
    """Expand only the closed preset. The fixture owns checkpoint admission and the two mode flags."""
    options = _posting_options(plan)
    if 'jvmPreset' not in plan:
        return [f'-Xmx{plan["heapMiB"]}m', f'-XX:ActiveProcessorCount={plan.get("processors", 2)}',
                '--enable-native-access=ALL-UNNAMED', *options, '-Djava.io.tmpdir={reader}', '{snapshot}']
    return [
        '-XX:ActiveProcessorCount=16', '-Xmx16g', '-XX:MaxDirectMemorySize=94g',
        '--enable-native-access=ALL-UNNAMED', '--add-modules=jdk.incubator.vector',
        '-Xlog:gc+init=info:stdout:uptime,level,tags,pid',
        '-Djava.io.tmpdir={reader}', '-Duser.home={reader}', '-Dorg.eclipse.rdf4j.appdata.basedir={reader}/app',
        '-Drdf4j.lmdb.janinoCodegen.enabled=true', '-Drdf4j.lmdb.kernelInterpreter.enabled=false',
        '-Drdf4j.lmdb.directAdjacency.mappedPageChargePercent=25',
        '-Drdf4j.lmdb.directAdjacency.snapshot.minFreeBytes=214748364800',
        '-Drdf4j.lmdb.directAdjacency.snapshot.streamBuildBytes=34359738368',
        '-Drdf4j.lmdb.adjacency.lexicalWorkers=12', '-Drdf4j.lmdb.adjacency.lexicalCoverage=true',
        '-Drdf4j.lmdb.adjacency.nativeLexicalPostings=true', '-Drdf4j.lmdb.adjacency.unicodePostings=true',
        '-Drdf4j.lmdb.adjacency.featureFirstPostings=false', '-Drdf4j.lmdb.adjacency.digitPostings=false',
        '{snapshot}', '-Drdf4j.benchmark.mixedOracle=true',
    ]


def _check_521n_release(release):
    versions = re.findall(r'^JAVA_VERSION="([^"]+)"$', release, re.MULTILINE)
    modules = re.findall(r'^MODULES="([^"]+)"$', release, re.MULTILINE)
    require(len(versions) == 1 and re.fullmatch(r'27(?:[.+-].*)?', versions[0])
            and len(modules) == 1 and 'jdk.incubator.vector' in modules[0].split(), '521n requires JDK 27 with Vector')


def _extract(boot, folder, *, require_unicode_option=False, require_native_option=False,
             mixed=False, replacement=None, runtime=None):
    # Unpack only the independently pinned reader's library jars. No server process is started.
    # Bind each pin to bytes from the archive, before any workspace checks can run.
    expected = {}
    with zipfile.ZipFile(boot) as archive:
        for name in archive.namelist():
            if re.fullmatch(r'BOOT-INF/lib/[^/]+\.jar', name):
                path = folder / Path(name).name
                require(os.pathsep not in str(path), 'invalid classpath entry')
                digest = hashlib.sha256()
                with archive.open(name) as source, path.open('xb') as dest:
                    for block in iter(lambda: source.read(1 << 20), b''):
                        dest.write(block)
                        digest.update(block)
                expected[path] = digest.hexdigest()
    jars = list(expected)
    lmdb = [p for p in jars if re.fullmatch(r'rdf4j-sail-lmdb-[0-9].*\.jar', p.name)]
    require(len(lmdb) == 1, 'missing or ambiguous LMDB reader')
    if replacement is not None:
        import verified_reader
        expected[lmdb[0]] = verified_reader.replace(jars, lmdb[0], replacement, expected[lmdb[0]])
    with zipfile.ZipFile(lmdb[0]) as module:
        ns = 'org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore'
        require(b'rdf4j.lmdb.directAdjacency.snapshot.requireRestore' in module.read(ns + '.class')
                and b'Required LMDB adjacency checkpoint unavailable' in module.read(ns + '$IndexOps.class'),
                'reader lacks mandatory restore support')
        if mixed:
            import mixed_panel
            mixed_panel.check_reader(module)
        if require_unicode_option:
            owner = 'org/eclipse/rdf4j/sail/lmdb/LmdbTrigramIndex.class'
            require(owner in module.namelist() and _UNICODE_POSTINGS.encode() in module.read(owner),
                    'reader lacks unicodePostings support')
        if require_native_option:
            owner = 'org/eclipse/rdf4j/sail/lmdb/LmdbLexicalAnchors.class'
            require(owner in module.namelist() and _NATIVE_POSTINGS.encode() in module.read(owner),
                    'reader lacks nativeLexicalPostings support')
    require(all(seeds.sha(p) == digest for p, digest in expected.items()), 'classpath changed during extraction')
    if runtime is not None:
        require(all(seeds.sha(p) == digest for p, digest in runtime.items()), 'reader changed during extraction')
        runtime.update(expected)
    return jars


def _closed_classpath(jars):
    # Javac follows manifest Class-Path. Simple sibling names stay in the fresh, pinned library directory.
    for jar in jars:
        with zipfile.ZipFile(jar) as archive:
            for info in archive.infolist():
                if info.filename.upper() == 'META-INF/MANIFEST.MF':
                    raw = re.sub(rb'(?:\r\n?|\n) ', b'', archive.read(info))
                    for line in raw.splitlines():
                        if line.lower().startswith(b'class-path:') and any(
                                not re.fullmatch(rb'[a-zA-Z0-9_.+-]+\.jar', name) for name in line[11:].split()):
                            return False
    return True


@contextmanager
def _probe_lock(out, seed):
    if os.name != 'posix':
        yield None
        return
    import fcntl

    parent = out.parent.stat()
    cache = out.parent / '.sample-probes'
    if parent.st_uid != os.geteuid() or parent.st_mode & 0o022 or not samples.disjoint(seed, cache):
        yield None
        return
    cache.mkdir(mode=0o700, exist_ok=True)
    info = cache.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700
            and not cache.samefile(out), 'unsafe probe cache')
    fd = os.open(cache, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        require(os.path.samestat(info, os.fstat(fd)) and os.path.samestat(info, cache.lstat()), 'changed probe cache')
        yield cache
    finally:
        os.close(fd)


def _load_probes(entry, key):
    info = entry.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.geteuid()
            and stat.S_IMODE(info.st_mode) == 0o400 and 0 < info.st_size <= 1 << 20,
            'unsafe probe cache payload')
    with os.fdopen(os.open(entry, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        require(os.path.samestat(os.fstat(f.fileno()), info), 'changed probe cache entry')
        payload = f.read((1 << 20) + 1)
    require(entry.name == key + '.' + hashlib.sha256(key.encode() + payload).hexdigest()
            and len(payload) == info.st_size, 'corrupt probe cache payload')
    return [bytes.fromhex(row.decode('ascii')) for row in payload.splitlines()]


def _compile_probes(folder, jdk, jars, probes, runtime, seed):
    started = time.monotonic_ns()
    out = folder.parent
    package = folder / 'org/eclipse/rdf4j/sail/lmdb'
    classes = [(package / 'evaluation' if p.stem == 'MixedRoutes' else package) / (p.stem + '.class')
               for p in probes]
    if (package / 'SampleMixed.class') in classes:
        classes.append(package / 'SampleMixed$Case.class')
    flags = ['--release', '25', '-proc:none', '-J-XX:ActiveProcessorCount=2']
    env = {k: os.environ[k] for k in ('PATH', 'LANG', 'LC_ALL', 'LC_CTYPE') if k in os.environ}
    require(not any(os.getenv(k) for k in ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS',
                                           'JDK_JAVAC_OPTIONS')), 'unexpected compiler option override')
    require(os.access(jdk / 'bin/javac', os.X_OK), 'unavailable probe compiler')
    vm = 'lib/server/libjvm.dylib' if sys.platform == 'darwin' else 'lib/server/libjvm.so'
    toolchain = [jdk / name for name in ('release', 'bin/java', 'bin/javac', 'lib/modules', 'lib/ct.sym', vm)]
    elapsed = 0
    status = 'bypass'
    with (out / 'compile.log').open('xb') as log, _probe_lock(out, seed) as cache:
        require(set(folder.iterdir()) == set(jars), 'unexpected entry in probe classpath')
        if cache and all(p.is_file() and p.resolve() == p for p in toolchain):
            # Extraction has already pinned the ordered classpath, including any verified LMDB substitution.
            inputs = {p: runtime[p] for p in [*probes, *jars]}
            inputs.update((p, seeds.sha(p)) for p in toolchain)
            require(all(runtime.get(p, digest) == digest for p, digest in inputs.items()), 'probe toolchain changed')
            key = hashlib.sha256(json.dumps([1, str(jdk), flags, env, [(p.name, h) for p, h in inputs.items()],
                                             [p.name for p in classes]]).encode()).hexdigest()
            entries = list(cache.iterdir())
            matches = [p for p in entries if p.name.startswith(key + '.')]
            require(len(matches) <= 1, 'ambiguous probe cache entry')
            if matches:
                entry, = matches
                data = _load_probes(entry, key)
                require(len(data) == len(classes), 'incomplete probe cache')
                status = 'hit'
                log.write(b'Reused verified Java 25 probe classes.\n')
            elif len(entries) < 16 and _closed_classpath(jars):
                status = 'miss'
        if status != 'hit':
            cp = os.pathsep.join(map(str, [folder, *jars]))
            start = time.monotonic_ns()
            subprocess.run([jdk / 'bin/javac', *flags, '-J-Djava.io.tmpdir=' + str(folder),
                            '-cp', cp, '-d', folder, *probes], env=dict(env, HOME=str(folder), TMPDIR=str(folder)),
                           check=True, timeout=90, stdout=log, stderr=subprocess.STDOUT)
            elapsed = time.monotonic_ns() - start
            data = [p.read_bytes() for p in classes]
        require(all(blob.startswith(bytes.fromhex('cafebabe00000045')) for blob in data), 'invalid Java 25 probe')
        for path, blob in zip(classes, data):
            if status == 'hit':
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open('xb') as dest:
                    dest.write(blob)
            runtime[path] = hashlib.sha256(blob).hexdigest()
            require(seeds.sha(path) == runtime[path], 'probe class changed')
        require(set(folder.rglob('*.class')) == set(classes), 'unexpected probe class inventory')
        if status == 'miss':
            require(all(seeds.sha(p) == h for p, h in inputs.items()), 'inputs changed during probe compilation')
            payload = b'\n'.join(blob.hex().encode() for blob in data)
            require(len(payload) <= 1 << 20, 'oversized probe cache entry')
            entry = cache / (key + '.' + hashlib.sha256(key.encode() + payload).hexdigest())
            with tempfile.TemporaryDirectory(dir=cache) as work:
                stage = Path(work) / 'classes'
                stage.write_bytes(payload)
                stage.chmod(0o400)
                stage.rename(entry)
    stats = dict(compileNs=elapsed, probeCache=status, probePreparationNs=time.monotonic_ns() - started)
    if status != 'bypass':
        stats['probeKey'] = key
    return classes, stats


def _coverage(log):
    with log.open(errors='replace') as stream:
        publications = [line for line in stream if 'Published in-memory adjacency structures:' in line]
    require(len(publications) == 1 and 'lexical=restored,' in publications[0], 'no restored lexical publication')
    counts = re.findall(r'\blexicalPages=(\d+)/(\d+)\b', publications[0])
    require(len(counts) == 1 and int(counts[0][0]) == int(counts[0][1]) > 0, 'incomplete lexical restore')
    return int(counts[0][0])


def _session(db, log, count, processors, restore, *, benchmark=False):
    with log.open(errors='replace') as stream:
        rows = []
        for line in stream:
            require(benchmark or not line.startswith('MIXED '), 'unexpected mixed panel')
            if line.startswith('Verified closed sample '):
                rows.append(line)
    require(len(rows) == 1, 'missing closed sample evidence')
    row = dict(re.findall(r'([a-zA-Z]+)=(\d+)\b', rows[0]))
    metrics = {k: int(row[k]) for k in ('statements', 'processors', 'visits', 'readyNs', 'queryNs',
                                        'writerWaitNs', 'closeNs', 'elapsedNs')}
    require(rows[0].count('benchmarkNs=') == int(benchmark), 'unexpected benchmark phase')
    if benchmark:
        require(restore and int(row['benchmarkNs']) > 0, 'benchmark requires restore')
        metrics['benchmarkNs'] = int(row['benchmarkNs'])
    require(re.findall(r'\brestored=(\S+)', rows[0]) == [str(restore).lower()]
            and metrics['statements'] == count and metrics['processors'] == processors
            and metrics['visits'] == (0 if restore else 2 * count)
            and metrics['elapsedNs'] == metrics.get('benchmarkNs', 0)
            + sum(metrics[k] for k in ('readyNs', 'queryNs', 'writerWaitNs', 'closeNs')),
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
    raw_profile = profile.read_bytes()
    plan = json.loads(raw_profile, object_pairs_hook=samples.unique)
    require(isinstance(plan, dict) and type(plan.get('schema')) is int and plan['schema'] in (1, 2),
            'unsupported qualification profile')
    require(all(type(plan[k]) is int and plan[k] > 0 for k in
                ('storedStatements', 'persistedValues', 'heapMiB', 'adjacencyMiB', 'timeoutSeconds')),
            'missing qualification limit or count')
    floor = _disk_floor(plan)
    jvm_options = _jvm_options(plan)
    processors = plan.get('processors', 2)
    require(type(processors) is int and processors > 0, 'positive processor count required')
    require(not any(os.getenv(k) for k in ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS')),
            'unexpected JVM option override')
    seed = Seed(args.dose, args.seed_sha256, loader, sample['sample_sha256'], sample['selected'],
                plan['storedStatements'], plan['persistedValues'])
    mixed = plan.get('benchmarkMixedLexical', False)
    if mixed:
        import mixed_panel
        mixed_panel.cases(seed)
    check_seed(args.cache, seed)
    boot, jdk = Path(plan['bootJar']), Path(plan['jdk'])
    extend = plan.get('preparePostingExtension', False)
    main = 'SamplePostingExtension' if extend else 'SampleAdjacency'
    probes = [_HERE / 'SampleAdjacency.java']
    if extend or mixed:
        probes.append(_HERE / 'SamplePostingExtension.java')
    if mixed:
        main = 'SampleMixed'
        probes.extend([_HERE / 'MixedRoutes.java', _HERE / 'SampleMixed.java'])
    runtime = {boot: plan['bootSha256'], jdk / 'release': plan['jdkReleaseSha256']}
    runtime.update((probe, seeds.sha(probe)) for probe in probes)
    if mixed:
        runtime[mixed_panel.ORACLE] = mixed_panel.SHA
        runtime[profile] = hashlib.sha256(raw_profile).hexdigest()
        extra_inputs = [_HERE / 'mixed_panel.py', _HERE / 'verify_adjacency.py', jdk / 'bin/java', jdk / 'bin/javac']
        runtime.update((p, seeds.sha(p)) for p in extra_inputs)
    replacement = None
    if plan['schema'] == 2:
        import verified_reader
        runtime[profile] = hashlib.sha256(raw_profile).hexdigest()
        for path in (_HERE / 'verified_reader.py', _HERE / 'verify_adjacency.py', jdk / 'bin/java', jdk / 'bin/javac'):
            runtime[path] = seeds.sha(path)

        def replacement(base):
            return verified_reader.from_workspace(base, plan)

    require(all(seeds.sha(p) == sha for p, sha in runtime.items()), 'wrong benchmark reader or runtime')
    if 'jvmPreset' in plan:
        _check_521n_release((jdk / 'release').read_text(encoding='utf-8'))
    out = args.new_trial
    require(args.cache.resolve(strict=True) == args.cache and out.parent.resolve(strict=True) == out.parent
            and samples.disjoint(args.cache, out), 'independent output directory required')
    require(shutil.disk_usage(out.parent).free > floor, 'disk headroom')
    out.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(dir=out, prefix='reader-') as tmp:
        folder = Path(tmp)
        jars = _extract(boot, folder, require_unicode_option=extend or 'unicodePostings' in plan, mixed=mixed,
                        require_native_option='nativeLexicalPostings' in plan,
                        replacement=replacement, runtime=runtime)
        cp = os.pathsep.join(map(str, [folder, *jars]))
        compiled, preparation = _compile_probes(folder, jdk, jars, probes, runtime, args.cache)
        reader = plan['bootSha256']
        if replacement is not None:
            reader, reader_proof = verified_reader.evidence(plan, jars, runtime, compiled, folder)
        command = [jdk / 'bin/java', *(arg.replace('{reader}', tmp) for arg in jvm_options),
                   '-cp', cp, 'org.eclipse.rdf4j.sail.lmdb.' + main,
                   '{store}', seed.stored, plan['adjacencyMiB'], plan['timeoutSeconds'], processors]
        if mixed:
            # The fixture creates restore.log exclusively just before the required final open.
            command.extend([mixed_panel.ORACLE, out / 'restore.log', str(extend).lower()])
        sessions, extra = {}, {}
        if 'jvmPreset' in plan:
            extra.update(jvmPreset=plan['jvmPreset'], jvmOptions=jvm_options)
        with _fixture(args.cache, out, seed, floor=floor) as arm:
            receipt = arm.root / (seed.dose + '-load') / 'seed.json'
            validation = _validation(receipt, runtime, preparation.pop('compileNs'))
            validation.update(preparation, diskFloorGiB=floor // seeds.GIB)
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
                sessions[mode] = _session(arm.store, out / (mode + '.log'), seed.stored, processors,
                                          mode == 'restore', benchmark=mixed and mode == 'restore')
            if mixed:
                panel = mixed_panel.report(out / 'restore.log', seed, sessions['restore']['benchmarkNs'])
                panel['profileSha256'] = runtime[profile]
                panel['inputs'] = {p.name: runtime[p] for p in [*probes, *extra_inputs, jdk / 'release']}
                panel['classes'] = {str(p.relative_to(folder)): runtime[p] for p in compiled}
                extra['mixedLexical'] = panel
            require(sessions['build']['native'] == sessions['restore']['native']
                    and (extend or sessions['build']['image'] == sessions['restore']['image']),
                    'different native pair or image')
            pages = _coverage(out / 'restore.log')
            # The fixture has already hashed and rechecked every closed body and clean reference.
            hashes = dict(arm.image)
            validation['opens'] = arm.validation
    if replacement is not None:
        extra['verifiedLmdb'] = reader_proof
    if 'nativeLexicalPostings' in plan:
        extra['nativeLexicalPostings'] = plan['nativeLexicalPostings']
    seeds.emit(out / 'checkpoint.json', dict(dose=args.dose, manifest=seed.manifest_sha256,
               reader=reader, statements=seed.stored, restoredPages=pages, hashes=hashes,
               processors=processors, sessions=sessions, observedRestores=len(sessions) - 1, lastSealVerified=False,
               unicodePostings=plan.get('unicodePostings'), validation=validation, **extra))
    print(out / 'checkpoint.json')

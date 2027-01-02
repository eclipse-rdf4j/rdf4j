# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Opt-in stopped-pair reuse for trusted, synchronous, read-only developer checks on APFS."""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import uuid
import zipfile

import lmdb_fixture as fixtures
from lmdb_fixture import samples, seeds


def run(cache, root, seed, command, log, *, runtime, timeout, create_log=None, expected_sha256=None,
        selector=None, allowed_selectors=()):
    """Build once with create_log, or strictly reopen with the last returned independent pin."""
    if selector is not None or allowed_selectors:
        home = Path(os.environ.get('JAVA_HOME', '')).resolve(strict=True)
        seeds.require(os.environ.get('JAVA_HOME') and isinstance(command, list) and len(command) >= 7
                      and str(command[0]) == str(home / 'bin/java')
                      and command[-3] == 'org.eclipse.rdf4j.sail.lmdb.RetainedLmdbCheck',
                      'expected the trusted JDK and retained launcher')
        paths = {Path(p) for p in runtime}
        seeds.require(all(home / name in paths for name in ('release', 'lib/modules', 'lib/libjli.dylib',
                                                           'lib/server/libjvm.dylib'))
                      and re.search(r'^JAVA_VERSION="27[.][^"]+"$', (home / 'release').read_text(), re.MULTILINE),
                      'pin the JDK 27 runtime')
    return _run(cache, root, seed, command, log, runtime=runtime, timeout=timeout, floor=fixtures._FLOOR,
                create_log=create_log, expected_sha256=expected_sha256,
                selector=selector, allowed_selectors=allowed_selectors)


def _inventory(arm):
    # The normal mandatory restore hashes each image before and after the child. Reuse those digests
    # here, checking file identities as well. Hash native data, lock files and provenance independently.
    entries = {}
    for path in (arm.root, *sorted(arm.root.rglob('*'))):
        name = str(path.relative_to(arm.root))
        if name in ('closed.json', 'claimed.json'):
            continue
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            entries[name] = [info.st_dev, info.st_ino]
        else:
            image = arm.image.get(path.name) if path.parent == arm.store else None
            entries[name] = [*seeds.identity(path), info.st_ctime_ns, image or seeds.sha(path)]
    seeds.require(arm.state == fixtures._state(arm.store, True), 'retained files changed during validation')
    return entries


def _restored(log, store, companion):
    # A zero primary visit count alone does not rule out a derived rebuild.
    opening, served, admitted = [], [], []
    with log.open() as lines:
        for line in lines:
            if 'Restored LMDB adjacency checkpoint for ' in line:
                opening.append(line)
            if 'Published in-memory adjacency structures:' in line:
                served.append(line)
            if 'Verified existing LMDB adjacency postings for ' in line:
                admitted.append(line.rstrip())
    seeds.require(len(admitted) == int(companion)
                  and all(line.endswith(f'for {store} without extension') for line in admitted),
                  'retained posting admission unproven')
    seeds.require(len(opening) == len(served) == 1 and f'repository={store},' in served[0],
                  'missing unique restore evidence')
    pages = re.findall(r'\blexicalPages=([1-9]\d*)/([1-9]\d*)\b', opening[0])
    seeds.require(len(pages) == 1 and pages[0][0] == pages[0][1], 'incomplete lexical restore')
    common = dict(lexical='restored', lexicalPages='/'.join(pages[0]))
    for line, expected in ((opening[0], dict(common, projection='restored', projectionRepair='skipped',
                                            momentRepair='skipped', numericRepair='skipped', replayBytes='0')),
                           (served[0], dict(common, snapshotRevision='0', appliedRevision='0'))):
        seeds.require(all(re.findall(rf'\b{key}=([^,\s]*)', line) == [value] for key, value in expected.items()),
                      'unproven restore or additional repair')


def _focused(argv, pins, selector, allowed):
    # Only the final reader arguments may vary, never a VM option, entry point or classpath.
    name = r'(?:[A-Za-z_]\w*\.)*[A-Za-z_]\w*'
    seeds.require(isinstance(allowed, (tuple, list)) and 1 <= len(allowed) <= 64
                  and all(isinstance(s, str) and re.fullmatch(name + r'#[A-Za-z_]\w*', s, re.ASCII) for s in allowed)
                  and len(set(allowed)) == len(allowed) and selector in allowed, 'invalid focused test selection')
    seeds.require(len(argv) >= 7 and argv[-5] == '-cp' and re.fullmatch(name, argv[-3], re.ASCII)
                  and argv[-2:] == ('{selector}', '{store}') and argv.count('{selector}') == 1
                  and argv[1:-5].count('{snapshot}') == 1
                  and all(s in ('{snapshot}', '-ea') or s.startswith((
                      '-Drdf4j.', '-Djava.io.tmpdir=', '-Xmx', '-Xms', '-XX:ActiveProcessorCount=',
                      '--enable-native-access=')) for s in argv[1:-5]), 'expected a fixed focused reader')
    jars = argv[-4].split(os.pathsep)
    paths = dict(pins)
    seeds.require(all(s.endswith('.jar') and Path(s) in paths for s in jars), 'pin every focused classpath jar')
    # A manifest or legacy JAR index can bring in classes outside the pinned list.
    for jar in jars:
        with zipfile.ZipFile(jar) as archive:
            for entry in archive.infolist():
                name = entry.filename.upper()
                if name == 'META-INF/INDEX.LIST':
                    seeds.require(entry.file_size <= 1 << 20, 'oversized JAR index')
                    names = [s for s in archive.read(entry).splitlines() if s.endswith(b'.jar')]
                    seeds.require(names == [os.fsencode(Path(jar).name)], 'implicit classpath via JAR index')
                if name == 'META-INF/MANIFEST.MF':
                    seeds.require(entry.file_size <= 1 << 20 and not any(
                        line.lower().startswith(b'class-path:') for line in archive.read(entry).splitlines()),
                        'implicit classpath or oversized JAR manifest')
    return (*argv[:-2], selector, '{store}')


def _verified(log, selector):
    if selector is not None:
        marker = 'Verified focused LMDB test '
        with log.open() as lines:
            proofs = [line.rstrip() for line in lines if line.startswith(marker)]
        seeds.require(proofs == [marker + selector], 'missing or ambiguous focused test proof')


def _run(cache, root, seed, command, log, *, runtime, timeout, floor, create_log=None, expected_sha256=None,
         selector=None, allowed_selectors=()):
    import fcntl

    cache, root = Path(cache), Path(root)
    creating = create_log is not None
    seeds.require(sys.platform == 'darwin' and cache.resolve(strict=True) == cache
                  and root.parent.resolve(strict=True) == root.parent and samples.disjoint(cache, root)
                  and (creating == (expected_sha256 is None)), 'use separate absolute APFS roots and one mode')
    seeds.require(isinstance(command, list) and command and timeout > 0 and not any(os.getenv(k) for k in
                  ('JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS', '_JAVA_OPTIONS')), 'expected a fixed foreground command')
    argv = tuple(map(str, command))
    seeds.require(not any(arg.startswith(fixtures._PREFIX + 'requireExistingPostings') for arg in argv),
                  'retained fixtures control requireExistingPostings')
    logs = [Path(log), Path(create_log)] if creating else [Path(log)]
    seeds.require(len(set(logs)) == len(logs) and all(p.parent.resolve(strict=True) == p.parent
                  and not os.path.lexists(p) and p != root and root not in p.parents and samples.disjoint(cache, p)
                  for p in logs), 'supply fresh independent logs')
    manifest = fixtures.check_seed(cache, seed)
    fixtures._room(root.parent, floor)
    pins = fixtures._runtime(runtime, {}, 'before')
    seeds.require(Path(argv[0]) in dict(pins), 'pin the absolute executable')
    seeds.require(os.access(argv[0], os.X_OK), 'reader is not executable')
    contract = [str(cache), str(root), asdict(seed), argv, [(str(p), h) for p, h in pins]]
    if selector is not None or allowed_selectors or '{selector}' in argv:
        argv = _focused(argv, pins, selector, allowed_selectors)
        contract.append(sorted(allowed_selectors))
    settings = hashlib.sha256(json.dumps(contract, sort_keys=True).encode()).hexdigest()
    closed, claimed = root / 'closed.json', root / 'claimed.json'
    with fixtures._interrupts() as check:
        if creating:
            root.mkdir(mode=0o700)
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        arm = None
        retire = False
        try:
            owner = os.fstat(fd)
            seeds.require(owner.st_uid == os.getuid() and stat.S_IMODE(owner.st_mode) == 0o700
                          and root.resolve(strict=True) == root, 'private owned directory required')
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            seeds.require(os.path.samestat(owner, root.lstat()) and not os.path.lexists(claimed),
                          'changed root or incomplete retained trial')
            if creating:
                seeds.require(not any(root.iterdir()), 'not an empty private root')
                retire = True
            check()  # The owned empty root must also be retired on cancellation.
            if creating:
                meta = dict(sample_sha256=seed.sample_sha256, selected=seed.parsed)
                seeds.require(seeds.admit(cache, seed.dose, root, root, meta, seed.loader, seed.manifest_sha256,
                                          floor=floor), 'cannot validate seed clone')
                arm = fixtures._Arm(root, cache, seed, check, floor)
            else:
                prior = seeds.identity(closed)
                seeds.require(0 < prior[2] < 1 << 20, 'invalid retained receipt')
                raw = closed.read_bytes()
                seeds.require(hashlib.sha256(raw).hexdigest() == expected_sha256, 'wrong retained receipt')
                receipt = json.loads(raw, object_pairs_hook=samples.unique)
                seeds.require(receipt['settings'] == settings, 'incompatible retained request')
                source = cache / 'seeds' / seed.dose / 'store'
                seeds.require_stopped(source)
                seeds.require(seeds.fingerprints(source) == manifest['files'], 'seed contents changed')
                arm = fixtures._Arm(root, cache, seed, check, floor, prior=((pins, argv), receipt['image']))
                seeds.require(_inventory(arm) == receipt['files'], 'retained pair changed')
            provenance = {seed.dose + '-load/' + name: seeds.sha(root / (seed.dose + '-load') / name)
                          for name in ('load.json', 'seed.json')}
            # PreparedBulkStore.refreshAfterCleanClose also replaces its native transaction marker.
            # The full inventory still pins that file, including its identity, between opens.
            prepared = '.lmdb-bulk-prepared'
            mutable = (*fixtures._PAIR, 'triples/lock.mdb', 'values/lock.mdb', prepared)
            provenance.update({'spoc-posc/store/' + name: record['sha256']
                               for name, record in manifest['files'].items() if name not in mutable})
            if creating:
                arm.run(argv, logs[1], mode='build', runtime=runtime, timeout=timeout)
                _verified(logs[1], selector)
                arm._run(argv, runtime, timeout, logs[0], 'restore', retain_postings=True)
            else:
                def verify_claim(path):
                    seeds.require(os.path.samestat(owner, root.lstat()) and seeds.identity(path) == prior
                                  and seeds.sha(path) == expected_sha256, 'retained claim changed')

                def claim():
                    # Finish preflight under the lease. Never undo the claim on a possible launch.
                    verify_claim(closed)
                    seeds.require(not os.path.lexists(claimed) and os.access(argv[0], os.X_OK),
                                  'unexpected claim or unavailable reader')
                    fixtures._room(root, floor)
                    check()
                    os.rename(closed.name, claimed.name, src_dir_fd=fd, dst_dir_fd=fd)
                    verify_claim(claimed)

                arm._run(argv, runtime, timeout, logs[0], 'restore', claim=claim, retain_postings=True)
            _restored(logs[0], arm.store, fixtures._REFERENCE in arm.image)
            _verified(logs[0], selector)
            files = _inventory(arm)
            seeds.require((prepared not in manifest['files'] or prepared in arm.state)
                          and all(files.get(name, [None])[-1] == sha for name, sha in provenance.items()),
                          'retained seed provenance changed')
            seeds.require(os.path.samestat(owner, root.lstat()), 'retained root changed')
            if not creating:
                verify_claim(claimed)
            check()
            record = dict(settings=settings, image=arm.image, files=files, lastSealVerified=False,
                          invocation=uuid.uuid4().hex)
            if selector is not None:
                record['selector'] = selector
            seeds.emit(closed, record)
            pin = seeds.sha(closed)
            if not creating:
                verify_claim(claimed)
            check()  # Keep the prior claim or discard a new trial if publishing was interrupted.
            if not creating:
                os.unlink(claimed.name, dir_fd=fd)
            retire = False
            return pin
        finally:
            try:
                if retire:
                    seeds.require(os.path.samestat(owner, root.lstat()) and shutil.rmtree.avoids_symlink_attacks,
                                  'cannot safely discard changed root')
                    if arm:
                        seeds.require(arm.group is None, 'cannot confirm reader stopped')
                        seeds.require_stopped(arm.store)
                    shutil.rmtree(root)
            finally:
                os.close(fd)

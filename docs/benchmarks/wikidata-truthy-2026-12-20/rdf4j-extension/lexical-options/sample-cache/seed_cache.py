"""Validate pinned, closed format-10 seeds and clone them without opening the originals."""
from collections import Counter
from contextlib import ExitStack
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time

from truthy_samples import disjoint, unique

KEYS = ('store.properties', 'config.ttl', 'triples/data.mdb', 'values/data.mdb')
GIB = 1 << 30

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def identity(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and path.resolve(strict=True) == path,
            'special file, alias or link')
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns]

def sha(path):
    before = identity(path)
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 << 20), b''):
            digest.update(block)
    require(identity(path) == before, 'file changed while hashing')
    return digest.hexdigest()

def inventory(root):
    require(root.is_dir() and root.resolve(strict=True) == root, 'seed root')
    result = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink() and path.resolve(strict=True) == path
                and 'adjacency' not in path.name.lower() and '.incomplete' not in path.name
                and not path.name.endswith('.part'), 'unexpected side file')
        if not path.is_dir():
            result[str(path.relative_to(root))] = identity(path)
    require(all(name in result and result[name][2] > 0 for name in KEYS), 'missing native file')
    return result

def fingerprints(root):
    before = inventory(root)
    data = {key: {'bytes': value[2], 'sha256': sha(root / key)} for key, value in before.items()}
    require(inventory(root) == before, 'seed changed during inventory')
    return data

def _check_stopped(status, controls):
    # lsof escapes names even in machine mode. Compare the actual open descriptions
    # by descriptor, device and inode instead. Each field must belong to a single record.
    owners = Counter()
    rows, current, invalid = [], None, 0
    for field in status.stdout.splitlines():
        if field.startswith(b'p'):
            owners[field] += 1
            current = None
        elif field.startswith(b'f') and owners:
            current = [field]
            rows.append(current)
        elif current is not None:
            current.append(field)
        else:
            invalid += 1
    owner = Counter([f'p{os.getpid()}'.encode()])
    expected = Counter((f'D{dev:#x}'.encode(), f'f{fd}'.encode(), f'i{ino}'.encode()) for fd, dev, ino in controls)
    seen = Counter(tuple(sorted(row)) for row in rows)
    require(status.returncode == 0 and not status.stderr and not invalid and owner == owners and expected == seen,
            'fixture in use or cannot verify stopped state '
            f'(lsof status={status.returncode} stderrBytes={len(status.stderr)} '
            f'extraOwners={(owners - owner).total()} missingOwners={(owner - owners).total()} '
            f'extraHandles={(seen - expected).total()} missingHandles={(expected - seen).total()} '
            f'unexpectedFields={invalid})')


def _probe_paths(db):
    files = ('triples/data.mdb', 'values/data.mdb', 'triples/lock.mdb', 'values/lock.mdb')
    paths = [db / name for name in files if os.path.lexists(db / name)]
    paths.extend(p for p in db.iterdir() if p.name.startswith('adjacency.snapshot'))
    return sorted(paths)


def require_stopped(db):
    # Serialize the positive controls without creating a file in the immutable seed.
    import fcntl

    with ExitStack() as handles:
        def opened(path, flags, parent=None):
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | flags, dir_fd=parent)
            handles.callback(os.close, fd)
            return fd

        directory = opened(db, os.O_DIRECTORY)
        fcntl.flock(directory, fcntl.LOCK_EX)
        before = {p: identity(p) for p in _probe_paths(db)}
        require(before, 'cannot verify stopped state without any fixture files')
        controls = []
        for path, expected in before.items():
            parent = directory if path.parent == db else opened(path.parent.name, os.O_DIRECTORY, directory)
            fd = opened(path.name, os.O_NONBLOCK, parent)
            st = os.fstat(fd)
            require([st.st_dev, st.st_ino] == expected[:2], 'fixture changed while opening controls')
            controls.append((fd, st.st_dev, st.st_ino))
        try:
            status = subprocess.run(['/usr/sbin/lsof', '-n', '-P', '-FpfDi', *before], capture_output=True, timeout=30)
        except subprocess.TimeoutExpired:
            raise ValueError('cannot verify stopped state (lsof status=timeout)') from None
        except OSError as exc:
            raise ValueError(f'cannot verify stopped state (lsof status=launch errno={exc.errno})') from None
        _check_stopped(status, controls)
        require(os.path.samestat(os.fstat(directory), db.lstat())
                and before == {p: identity(p) for p in _probe_paths(db)}, 'fixture changed during stopped check')

def clone(source, target, floor):
    require(sys.platform == 'darwin' and source.stat().st_dev == target.parent.stat().st_dev,
            'APFS seed and work folder must share a volume')
    require(not os.path.lexists(target), 'clone target exists')
    free = shutil.disk_usage(target.parent).free
    require(free > floor, 'disk headroom')
    fn = ctypes.CDLL(None, use_errno=True).clonefile
    fn.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
    fn.restype = ctypes.c_int
    if fn(os.fsencode(source), os.fsencode(target), 0):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))
    after = shutil.disk_usage(target.parent).free
    require(after > floor and free - after < 2 * GIB, 'clone space')

def emit(path, data):
    with path.open('x') as f:
        json.dump(data, f, sort_keys=True, indent=2)
        f.write('\n')

def preflight(cache, dose, meta, pinned, pin):
    """Reject incompatible receipts before regeneration or probe compilation. Admission always rechecks."""
    require(dose in ('one', 'ten') and cache.resolve() == cache, 'dose or cache path')
    seed = cache / 'seeds' / dose
    source = seed / 'store'
    manifest = seed / 'manifest.json'
    try:
        receipt = identity(manifest)
        require(0 < receipt[2] < 1 << 20, 'bad manifest size')
        with manifest.open('rb') as stream:
            raw = stream.read(1 << 20)
        require(identity(manifest) == receipt and hashlib.sha256(raw).hexdigest() == pin, 'manifest checksum')
        m = json.loads(raw, object_pairs_hook=unique)
        require(m['format'] == 10 and m['dose'] == dose and m['beforeControlClone'] is True
                and m['indexes'] == 'spoc,posc' and m['loader'] == pinned
                and m['sampleSha256'] == meta['sample_sha256'] and m['parsedStatements'] == meta['selected']
                and 0 < m['storedStatements'] <= m['parsedStatements'] and m['persistedValues'] > 0
                and m['inlineValues'] >= 0, 'configuration mismatch')
        before = inventory(source)
        require({k: v[2] for k, v in before.items()} == {k: v['bytes'] for k, v in m['files'].items()},
                'file sizes or inventory changed')
        return m, before
    except (FileNotFoundError, NotADirectoryError, KeyError, TypeError) as exc:
        raise ValueError('missing or invalid seed receipt or inventory') from exc

def admit(cache, dose, target, out, meta, pinned, pin, *, floor=256 * GIB):
    require(dose in ('one', 'ten') and target.resolve(strict=True) == target and out.resolve(strict=True) == out,
            'dose or scratch path')
    require(cache.resolve() == cache and all(disjoint(cache, path) for path in (target, out)), 'cache and trial must be disjoint')
    source = cache / 'seeds' / dose / 'store'
    result = target / 'spoc-posc'
    evidence = out / (dose + '-load')
    require(not os.path.lexists(result) and not os.path.lexists(evidence), 'not a fresh destination')
    if pin is None or sys.platform != 'darwin':
        return False
    start = time.monotonic_ns()
    try:
        m, before = preflight(cache, dose, meta, pinned, pin)
    except ValueError as exc:
        print('seed miss', dose, exc, flush=True)
        return False
    with tempfile.TemporaryDirectory(prefix='validate-', dir=target) as temp:
        tmp = Path(temp)
        dest = tmp / 'store'
        require_stopped(source)
        clone(source, dest, floor)
        fresh = inventory(dest)
        require(before.keys() == fresh.keys() and all(fresh[k][:2] != v[:2] for k, v in before.items()),
                'clone does not have independent identities')
        # Hash the actual private copy once. A matching length and mtime alone cannot certify it.
        hashes = fingerprints(dest)
        require(inventory(source) == before and inventory(dest) == fresh, 'seed or clone changed')
        if hashes != m['files']:
            print('seed miss', dose, 'payload checksum', flush=True)
            return False
        result.mkdir(mode=0o700)
        dest.rename(result / 'store')
    require(inventory(result / 'store') == fresh, 'published clone changed')
    evidence.mkdir(mode=0o700)
    receipt = {k: m[k] for k in ('indexes', 'sampleSha256', 'parsedStatements', 'storedStatements',
                                  'persistedValues', 'inlineValues', 'loader')}
    receipt.update(layout='spoc-posc', mode='verified-apfs-clone', seedSha256=pin,
                   files={key: fresh[key] for key in KEYS})
    emit(evidence / 'seed.json', dict(sha256=pin, source=before, clone=fresh, hashes=hashes,
                                     dose=dose, validationAndCloneNs=time.monotonic_ns() - start))
    emit(evidence / 'load.json', receipt)
    print('verified-apfs-clone', dose, pin, m['storedStatements'], flush=True)
    return True

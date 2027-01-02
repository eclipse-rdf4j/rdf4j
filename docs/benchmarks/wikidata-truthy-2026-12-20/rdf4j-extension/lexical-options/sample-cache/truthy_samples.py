"""Prepare pinned whole-subject Truthy gzip samples, keeping cached inputs immutable."""
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

NAMES = {'ten': 'truthy-whole-subject-10pct.nt.gz', 'one': 'truthy-whole-subject-1pct.nt.gz'}
SOURCE = '84e9880cb2a50e43a6f5f59015d6e261601cab478303940a40f788ba712667d7'
TEN = 'f4c3ab256eea5b1469ddefedd6a79fb8390c5a5e991d9e7096f126fd4108fb86'
PINS = {
    'ten': dict(source_sha256=SOURCE, source_bytes=66239062587, parsed=7923563616, input_bytes=1018841951476,
                sample_sha256=TEN, sample_bytes=9507368676, selected=791860524, output_bytes=101829108681,
                skipped=0, cutoff=(1 << 64) // 10,
                cSha='e30a0986da8240dad2440092a3ffb5d0116f3388969c8cf953404280500fac98'),
    'one': dict(source_sha256=TEN, source_bytes=9507368676, parsed=791860524, input_bytes=101829108681,
                sample_sha256='0e293680613b0ca5b8f5a8eeb4a9c23b95ddf864c7930f11671fede6fc6e96d4',
                sample_bytes=985692154, selected=79091011, output_bytes=10169906518,
                skipped=0, cutoff=(1 << 64) // 100,
                cSha='f3eec224af06c5b0f170254f5e40741eb68ed27f8a440b74945378ad1881a593')
}

def require(valid, reason):
    if not valid:
        raise ValueError(reason)

def disjoint(cache, path):
    # APFS can resolve different spellings to the same directory without a symlink.
    if any(cache.samefile(parent) for parent in path.parents):
        return False
    return not path.exists() or not any(path.samefile(parent) for parent in (cache, *cache.parents))

def identity(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and path.resolve(strict=True) == path, 'not a direct file')
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns

def digest(path):
    previous = identity(path)
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 << 20), b''):
            h.update(block)
    require(identity(path) == previous, 'changed during hash')
    return h.hexdigest()

def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), 'duplicate receipt field')
    return data

def check(meta, expected):
    require(isinstance(meta, dict) and all(v is not None and type(meta.get(k)) is type(v) and meta[k] == v
                                           for k, v in expected.items()), 'unexpected sample lineage or counts')

def private_gzip(source, target):
    # Only gzip inputs may cross volumes. Repository seeds require a real APFS clone.
    if sys.platform == 'darwin':
        fn = ctypes.CDLL(None, use_errno=True).clonefile
        fn.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        fn.restype = ctypes.c_int
        if fn(os.fsencode(source), os.fsencode(target), 0) == 0:
            return
        code = ctypes.get_errno()
        if code not in (errno.EXDEV, errno.ENOTSUP):
            raise OSError(code, os.strerror(code))
    with source.open('rb') as f, target.open('xb') as out:
        shutil.copyfileobj(f, out, 4 << 20)

def cached(cache, dose, target, expected):
    require(cache.resolve() == cache and target.resolve(strict=True) == target
            and disjoint(cache, target),
            'use a separate private trial directory')
    require(not os.path.lexists(target / 'sample.nt.gz'), 'destination exists')
    src = cache / NAMES[dose]
    receipt = cache / (dose + '-sample.json')
    with tempfile.TemporaryDirectory(dir=target, prefix='checking-') as directory:
        path = Path(directory) / 'input.gz'
        try:
            before = identity(receipt)
            require(0 < before[2] <= 8192, 'receipt size')
            data = json.loads(receipt.read_bytes(), object_pairs_hook=unique)
            check(data, expected)
            old = identity(src)
            require(old[2] == expected['sample_bytes'], 'input size')
            private_gzip(src, path)
            require(digest(path) == expected['sample_sha256'], 'gzip checksum')
            require(old == identity(src) and before == identity(receipt), 'input changed')
        except (ValueError, FileNotFoundError, NotADirectoryError, RecursionError) as exc:
            print('sample miss', dose, exc, flush=True)
            return None
        os.link(path, target / 'sample.nt.gz')
    # A hit inherits verified facts. Past sampling times belong to the original run.
    return {k: v for k, v in expected.items() if k not in ('cSha', 'cutoff')}

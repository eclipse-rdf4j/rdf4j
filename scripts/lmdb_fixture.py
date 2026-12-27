"""Opt-in, single-owner LMDB seed and checkpoint reuse for synchronous, focused benchmark programs."""
from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

# Share the existing format-10 validator and clonefile implementation with the sample preparation CLI.
_HELPERS = (Path(__file__).resolve().parents[1] / 'docs/benchmarks/wikidata-truthy-2026-12-20'
            / 'rdf4j-extension/lexical-options/sample-cache')
sys.path.insert(0, str(_HELPERS))
try:
    import seed_cache as seeds
    import truthy_samples as samples
finally:
    sys.path.pop(0)
if any(Path(mod.__file__).resolve().parent != _HELPERS for mod in (seeds, samples)):
    raise ImportError('Conflicting benchmark sample helpers')

_PREFIX = '-Drdf4j.lmdb.directAdjacency.snapshot.'
_PAIR = ('triples/data.mdb', 'values/data.mdb')
_IMAGE = ('adjacency.snapshot', 'adjacency.snapshot.meta')
_REFERENCE = 'adjacency.snapshot.redo'
_COMPANION = ('adjacency.snapshot.postings', 'adjacency.snapshot.postings.meta', _REFERENCE)
_CLEAN_POSTINGS = bytes.fromhex('89524446344a520a89524446344a430a')
_DIGEST = re.compile('[a-f0-9]{64}')
_FLOOR = 256 * seeds.GIB


@dataclass(frozen=True)
class Seed:
    """Values from an independent, trusted capture receipt. Never derive these from the candidate cache."""
    dose: str
    manifest_sha256: str
    loader: dict
    sample_sha256: str
    parsed: int
    stored: int
    values: int


def _stopped(db):
    # Include this process as a positive control. Unknown status, extra open handles or failed lsof all deny use.
    paths = [db / name for name in (*_PAIR, 'triples/lock.mdb', 'values/lock.mdb', *_IMAGE, *_COMPANION)
             if os.path.lexists(db / name)]
    seeds.require(paths, 'cannot verify stopped state without any fixture files')
    # Concurrent validators of an idle seed would otherwise observe one another's control handles.
    # Serialize only the probe, without adding a file to the immutable seed or locking an LMDB file.
    import fcntl

    with ExitStack() as handles:
        directory = os.open(db, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        handles.callback(os.close, directory)
        fcntl.flock(directory, fcntl.LOCK_EX)
        for path in paths:
            seeds.identity(path)
            handles.enter_context(path.open('rb'))
        status = subprocess.run(['/usr/sbin/lsof', '-n', '-P', '-Fpn', *paths],
                                capture_output=True, timeout=30, text=True)
        lines = status.stdout.splitlines()
        seeds.require(status.returncode == 0 and not status.stderr
                      and [s for s in lines if s.startswith('p')] == ['p' + str(os.getpid())]
                      and sorted(s[1:] for s in lines if s.startswith('n')) == sorted(map(str, paths)),
                      'fixture in use or cannot verify stopped state')


def _state(db, mapped):
    _stopped(db)
    state = {'.': (db.stat().st_dev, db.stat().st_ino)}
    for path in db.rglob('*'):
        seeds.require(not path.is_symlink() and path.resolve(strict=True) == path, 'indirect fixture entry')
        name = str(path.relative_to(db))
        if path.is_dir():
            seeds.require(name in ('triples', 'values'), 'unknown fixture directory')
            continue
        seeds.require(not name.endswith(('.part', '.incomplete', '.csf'))
                      and ('adjacency' not in name.lower() or (mapped and name in _IMAGE + _COMPANION)),
                      'unexpected sidecar or unfinished writes')
        state[name] = (*seeds.identity(path), path.stat().st_ctime_ns)
    seeds.require(all(k in state and state[k][2] > 0 for k in (*seeds.KEYS, *(_IMAGE if mapped else ()))),
                  'missing required native file or image')
    if any(name in state for name in _COMPANION):
        seeds.require(all(name in state and state[name][2] > 0 for name in _COMPANION),
                      'incomplete posting companion')
        _check_reference(db, state)
    return state


def _check_reference(db, state):
    # LmdbSnapshotFiles uses the redo filename for a 48-byte clean reference, never a replay event.
    # Bind it to the descriptor trailer, leaving frame and parent validation to the required JVM restore.
    seeds.require(state[_REFERENCE][2] == 48, 'unexpected replay journal')
    descriptor = _COMPANION[1]
    size = state[descriptor][2]
    frame = 1 << 20
    count = (size + frame + 31) // (frame + 32)
    tail = count * 32
    seeds.require(tail <= 4 << 20 and size - tail > (count - 1) * frame, 'invalid posting descriptor size')
    with (db / descriptor).open('rb') as data:
        data.seek(size - tail)
        trailer = data.read(tail)
    with (db / _REFERENCE).open('rb') as data:
        seeds.require(len(trailer) == tail and data.read(49) == _CLEAN_POSTINGS + hashlib.sha256(trailer).digest(),
                      'unrelated posting reference')


def _image(db, state):
    names = _IMAGE + _COMPANION if _REFERENCE in state else _IMAGE
    return {name: seeds.sha(db / name) for name in names}


def _proof(log, store, restore, count, companion):
    opened, saved, built, postings = [], [], [], []
    with log.open(errors='replace') as output:
        for line in output:
            if 'Restored LMDB adjacency posting repair for ' in line:
                postings.append(line)
            seeds.require('Saved LMDB adjacency posting repair for ' not in line
                          and 'Adjacency posting repair progress:' not in line,
                          'unexpected posting rebuild')
            if 'Restored LMDB adjacency checkpoint for ' in line:
                opened.append(line)
            if 'Saved LMDB adjacency checkpoint for ' in line:
                saved.append(line)
            if 'Built in-memory adjacency structures:' in line:
                built.append(line)
    seeds.require(len(built) == 1 and f'repository={store},' in built[0], 'missing unique build evidence')
    visits = re.findall(r'\bpass3SourceVisits=(\d+)\b', built[0])
    seeds.require(len(visits) == 1 and (int(visits[0]) == 0) == restore, 'unexpected base scan')
    seeds.require(len(postings) == int(restore and companion)
                  and all(line.rstrip().endswith(f'for {store}') for line in postings), 'posting restore unproven')
    if restore:
        seeds.require(not saved and len(opened) == 1 and f'for {store} with 0 replay bytes' in opened[0],
                      'required restore unproven')
    else:
        seeds.require(not opened and len(saved) == 1 and f'for {store} at revision ' in saved[0]
                      and re.findall(r'\bstatements=(\d+)\b', saved[0]) == [str(count)], 'fresh image unproven')


def _runtime(files):
    seeds.require(isinstance(files, dict) and files, 'pin the runtime files')
    pins = tuple(sorted((Path(p), digest) for p, digest in files.items()))
    for path, digest in pins:
        seeds.require(path.is_absolute() and _DIGEST.fullmatch(digest) and seeds.sha(path) == digest,
                      f'runtime mismatch for {path}')
    return pins


def _alive(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False


def _stop(child):
    # A foreground mvnf coordinator forwards TERM to its own Maven process group. Let it
    # finish that cleanup before escalating, then wait for the entire direct group to drain.
    for sig, grace in ((signal.SIGTERM, 15), (signal.SIGKILL, 5)):
        try:
            os.killpg(child.pid, sig)
        except ProcessLookupError:
            break
        end = time.monotonic() + grace
        try:
            child.wait(timeout=grace)
        except subprocess.TimeoutExpired:
            continue
        while _alive(child.pid) and time.monotonic() < end:
            time.sleep(0.02)
        if not _alive(child.pid):
            return
    child.wait(timeout=5)


def _room(path):
    seeds.require(shutil.disk_usage(path).free > _FLOOR, 'fixture disk floor')


@contextmanager
def _interrupts():
    # Defer termination through process startup and teardown so a signal cannot strand an untracked child.
    pending = None

    def notify(number, frame):
        nonlocal pending
        pending = number

    def check():
        if pending is not None:
            raise SystemExit(128 + pending)

    with ExitStack() as handlers:
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            old = signal.getsignal(sig)
            if old in (signal.SIG_DFL, signal.default_int_handler):
                signal.signal(sig, notify)
                handlers.callback(signal.signal, sig, old)
        yield check
        check()


class _Arm:
    def __init__(self, root, cache, seed, check):
        self.root, self.cache, self.check = root, cache, check
        self.store = root / 'spoc-posc/store'
        self.seed = seed
        self.state = _state(self.store, False)
        self.key = None
        self.image = None
        self.group = None

    def run(self, command, log, *, mode, runtime, timeout):
        """Run one foreground command. Reopening is legal only after this arm successfully saved an image."""
        self.check()
        log = Path(log)
        seeds.require(log.parent.resolve(strict=True) == log.parent and not os.path.lexists(log)
                      and samples.disjoint(self.cache, log) and samples.disjoint(self.root, log),
                      'use a new absolute log path outside cache and trial')
        argv = tuple(map(str, command))
        key = (_runtime(runtime), argv)
        restore = mode == 'restore'
        seeds.require(mode in ('seed', 'build', 'restore') and timeout > 0
                      and argv.count('{snapshot}') == argv.count('{store}') == 1
                      and not any(s.startswith((_PREFIX + 'enabled', _PREFIX + 'requireRestore')) for s in argv),
                      'supply a pinned runtime, explicit mode and one placeholder of each kind')
        seeds.require(self.state and ((restore and key == self.key) or (not restore and self.key is None)),
                      'no matching closed arm')
        expected, self.state = self.state, None  # A failed attempt cannot be replayed.
        db = self.store
        _room(db)
        seeds.require(_state(db, restore) == expected, 'fixture changed between opens')
        if restore:
            seeds.require(_image(db, expected) == self.image, 'checkpoint digest changed')
        flags = [_PREFIX + 'enabled=' + str(mode != 'seed').lower(),
                 _PREFIX + 'requireRestore=' + str(restore).lower()]
        args = [x for token in argv for x in (flags if token == '{snapshot}'
                                             else [str(db) if token == '{store}' else token])]
        self.check()
        with log.open('xb') as dest:
            child = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=dest, stderr=subprocess.STDOUT,
                                     start_new_session=True)
            self.group = child.pid
            end = time.monotonic() + timeout
            try:
                while child.poll() is None:
                    self.check()
                    _room(db)
                    left = end - time.monotonic()
                    if left <= 0:
                        raise subprocess.TimeoutExpired(args, timeout)
                    try:
                        child.wait(timeout=min(1, left))
                    except subprocess.TimeoutExpired:
                        continue
                self.check()
                seeds.require(not _alive(self.group), 'descendant still running')
                if child.returncode:
                    raise subprocess.CalledProcessError(child.returncode, args)
            finally:
                if _alive(self.group):
                    _stop(child)
                if not _alive(self.group):
                    self.group = None
        _room(db)
        seeds.require(key[0] == _runtime(runtime), 'runtime changed')
        current = _state(db, mode != 'seed')
        seeds.require(all(current[k][:2] == expected[k][:2] for k in ('.', *_PAIR)), 'native identity changed')
        if mode == 'seed':
            return
        _proof(log, db, restore, self.seed.stored, _REFERENCE in current)
        image = _image(db, current)
        # Shutdown can atomically re-seal the identical clean reference. All four bodies stay immutable.
        seeds.require(not restore or (image == self.image
                                      and all(current[k] == expected[k] for k in image if k != _REFERENCE)),
                      'reopen rewrote checkpoint')
        seeds.require(current == _state(db, True), 'changed while hashing')
        self.state, self.key, self.image = current, key, image


@contextmanager
def fixture(cache, scratch, seed=None):
    """Yield a fresh verified APFS arm. No pins means no reuse and no filesystem access."""
    if seed is None:
        yield None
        return
    cache, scratch = Path(cache), Path(scratch)
    seeds.require(seed.dose in ('one', 'ten') and all(_DIGEST.fullmatch(h) for h in
                  (seed.manifest_sha256, seed.loader.get('jarSha256', ''), seed.sample_sha256))
                  and all(type(v) is int and v > 0 for v in (seed.parsed, seed.stored, seed.values))
                  and seed.stored <= seed.parsed, 'invalid seed pins')
    seeds.require(cache.resolve(strict=True) == cache and scratch.resolve(strict=True) == scratch
                  and samples.disjoint(cache, scratch) and cache != scratch and sys.platform == 'darwin',
                  'APFS and disjoint absolute directories required')
    source = cache / 'seeds' / seed.dose / 'store'
    manifest = source.parent / 'manifest.json'
    seeds.require(0 < seeds.identity(manifest)[2] < 1 << 20 and seeds.sha(manifest) == seed.manifest_sha256,
                  'manifest checksum')
    record = json.loads(manifest.read_bytes(), object_pairs_hook=samples.unique)
    samples.check(record, dict(storedStatements=seed.stored, persistedValues=seed.values,
                               parsedStatements=seed.parsed, sampleSha256=seed.sample_sha256))
    seeds.inventory(source)
    _stopped(source)
    with _interrupts() as check, _trial(cache, scratch, seed, check) as arm:
        yield arm


@contextmanager
def _trial(cache, scratch, seed, check):
    trial = Path(tempfile.mkdtemp(prefix='lmdb-arm-', dir=scratch))
    owner = trial.lstat()
    arm = None
    try:
        meta = dict(sample_sha256=seed.sample_sha256, selected=seed.parsed)
        seeds.require(seeds.admit(cache, seed.dose, trial, trial, meta, seed.loader, seed.manifest_sha256),
                      'invalid or unavailable seed')
        arm = _Arm(trial, cache, seed, check)
        check()
        yield arm
    finally:
        if arm:
            arm.state = None
            seeds.require(arm.group is None, f'cannot confirm child exit, preserving {trial}')
        seeds.require(trial.resolve(strict=True) == trial and os.path.samestat(owner, trial.lstat())
                      and shutil.rmtree.avoids_symlink_attacks, 'scratch ownership changed')
        if arm:
            # A supervisor can exit before an independently grouped reader. Check right at disposal.
            _stopped(arm.store)
        shutil.rmtree(trial)

"""Small disposable checks. No external Truthy input is opened by these tests."""
import dataclasses
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lmdb_fixture
from lmdb_fixture import Seed, fixture


def tiny_fixture(cache, scratch, seed):
    # All stores here are synthetic. Keep a positive reserve on small CI volumes.
    return lmdb_fixture._fixture(cache, scratch, seed, floor=64 << 20)


RUN = """
import sys, time
from pathlib import Path
db = Path(sys.argv[-1])
action = sys.argv[1]
if action == 'sleep':
    time.sleep(20)
if action == 'fail':
    sys.exit(4)
restore = '-Drdf4j.lmdb.directAdjacency.snapshot.requireRestore=true' in sys.argv
if restore:
    print(f'Restored LMDB adjacency checkpoint for {db} with 0 replay bytes')
else:
    (db / 'adjacency.snapshot').write_bytes(b'payload')
    (db / 'adjacency.snapshot.meta').write_bytes(b'meta')
    print(f'Saved LMDB adjacency checkpoint for {db} at revision 0 in 3 ms: statements=3')
visits = 0 if restore and action != 'scan' else 6
print(f'Built in-memory adjacency structures: repository={db}, pass3SourceVisits={visits},')
"""
ARGS = (sys.executable, '-I', '-B', '-c', RUN, 'ok', '{snapshot}', '{store}')

COMPANION = RUN + """
from hashlib import sha256
payload = db / 'adjacency.snapshot.postings'
descriptor = db / 'adjacency.snapshot.postings.meta'
ref = db / 'adjacency.snapshot.redo'
if not restore:
    payload.write_bytes(bytes.fromhex('89524446344a580a') + bytes(16376))
    frame = bytes.fromhex('89524446344a590a') + bytes(128)
    trailer = sha256(frame).digest()
    descriptor.write_bytes(frame + trailer)
    ref.write_bytes(bytes.fromhex('89524446344a520a89524446344a430a') + sha256(trailer).digest())
    if action == 'orphan':
        descriptor.unlink()
    if action == 'replay':
        ref.write_bytes(ref.read_bytes()[:8] + bytes(33))
    if action == 'wrong-reference':
        ref.write_bytes(ref.read_bytes()[:16] + bytes(32))
else:
    if action != 'decline':
        print(f'Restored LMDB adjacency posting repair for {db}')
    if action == 'rewrite':
        copy = db / 'new'
        copy.write_bytes(payload.read_bytes())
        copy.replace(payload)
    if action == 'repair':
        print(f'Saved LMDB adjacency posting repair for {db} at revision 0')
    # A clean shutdown atomically replaces the tiny reference on every open.
    fresh = db / 'clean'
    fresh.write_bytes(ref.read_bytes())
    fresh.replace(ref)
"""


def companion(action):
    return (*ARGS[:4], COMPANION, action, '{snapshot}', '{store}')


# The command is pinned across opens. A new clean reference identifies the extended companion.
EXTENSION = COMPANION.replace('with 0 replay bytes', 'with 0 replay bytes in 1 ms: lexical=restored, '
                              'lexicalPages=2/2, replayBytes=0, projectionRepair=skipped, momentRepair=skipped, '
                              'numericRepair=skipped') + """
changed = descriptor.stat().st_size > 168
add = restore and not changed and action != 'noop'
state = 'companion' if changed else 'unfunded' if add else 'installed' if action == 'noop' else 'not-offered'
if not restore and action == 'unapproved':
    state = 'not-retained'
installed = 'regular' if changed or action == 'noop' else 'none'
phase = 'restore' if restore else 'build'
partial = action in ('partial', 'refusal', 'skew')
def buckets(count, refused=0):
    return (f'missingBlocks=0 incompleteBuckets={count} saturatedBuckets={count} '
            f'refusedBuckets={refused} discardedBuckets=0')
if not restore:
    print(f'Adjacency lexical: trigramIndexes={int(partial or action == "noop")} '
          f'anchorCoverage={46707 if partial else 65536 if action == "noop" else 0}/65536 '
          f'refusals=0 searchHeapRefusals=0 searchBudgetRefusals=0 bothCauses=0 {buckets(11 if partial else 0)}')
if partial:
    for slot in (2, 3, 4):
        count = 1 if slot == 4 and action == 'skew' else 11
        print(f'Adjacency lexical coverage: phase={phase} revision=0 ordinal={slot} plane=1 predicateId={slot} '
              f'keys=262144 quads=262144 pages=1 known=1 ownerOrdinal=2 ownerPlane=1 eligible=regular '
              f'offered=unknown installed=regular indexedRoots=-1 reason=installed {buckets(count)}')

compact_origin = 'companion' if restore and action != 'wrong-origin' else 'installed'
literals = 1000 if action == 'mixed' else 262144
print(f'Adjacency lexical coverage: phase={phase} revision=0 ordinal=0 plane=1 predicateId=80 keys=2 quads=2 '
      f'pages=1 known=1 ownerOrdinal=0 ownerPlane=1 eligible=compact offered=compact installed=compact '
      f'indexedRoots=2 reason={compact_origin} {buckets(0)}')
print(f'Adjacency lexical coverage: phase={phase} revision=0 ordinal=1 plane=1 predicateId=81 keys=262144 quads=262144 '
      f'pages=1 known=1 ownerOrdinal=1 ownerPlane=1 eligible=regular offered=none installed={installed} '
      f'literalRoots={literals} indexedRoots={-1 if installed == "regular" else 0} reason={state} '
      f'{buckets(3 if partial and changed else 0, int(changed and action == "refusal"))}')
print(f'Adjacency lexical totals: phase={phase} revision=0 domains={5 if partial else 2} pages=2 known=2')
status = 'lexical=restored' if restore else 'lexical=ready'
if add:
    def swap(path, data):
        tmp = db / 'writing'
        tmp.write_bytes(data)
        tmp.replace(path)
    if action == 'primary':
        swap(db / 'adjacency.snapshot', b'payload')
    if action != 'one-file':
        swap(payload, payload.read_bytes())
    frame = bytes.fromhex('89524446344a590a') + bytes(200)
    trailer = sha256(frame).digest()
    swap(descriptor, frame + trailer)
    swap(ref, bytes.fromhex('89524446344a520a89524446344a430a') + sha256(trailer).digest())
    keys = 1 if action == 'wrong-work' else 262144
    width = 8192 if action == 'sampled' else 65536
    status = (f'lexical=ready, postingRepairKeys={keys}, postingRepairReads={keys}, '
              f'postingRepairAnchorCoverage={width}, postingRepairFoldedCoverage=65536')
    print(f'Saved LMDB adjacency posting repair for {db} at revision 0 in 1 ms, {status}, postingRepairSeeks=1')
if changed and action == 'twice':
    print('Adjacency posting repair progress: keys=7')
digest = '1' if changed and action == 'lost' else '0'
print(f'Verified posting snapshot compact={digest*64} pages=2, {status}, lexicalBytes=99')
"""


def extension(action):
    task = EXTENSION if action != 'projection' else EXTENSION.replace('projectionRepair=skipped',
                                                                     'projectionRepair=rebuilt')
    return (*ARGS[:4], task, action, '{snapshot}', '{store}')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def capture(path):
    files = {str(p.relative_to(path)): dict(sha256=sha(p), bytes=p.stat().st_size)
             for p in path.rglob('*') if p.is_file()}
    manifest = dict(format=10, dose='one', beforeControlClone=True, indexes='spoc,posc',
                    loader={'jarSha256': 'a' * 64}, sampleSha256='b' * 64, parsedStatements=3,
                    storedStatements=3, persistedValues=6, inlineValues=0, files=files)
    pin = path.parent / 'manifest.json'
    pin.write_text(json.dumps(manifest))
    return Seed('one', sha(pin), manifest['loader'], 'b' * 64, 3, 3, 6)


class MixedPostingProof(unittest.TestCase):
    def test_initial_supplement_progress_requires_completion_before_save(self):
        built = 'Built in-memory adjacency structures: repository=/db, pass3SourceVisits=42,'
        progress = 'Adjacency posting repair progress: repository=/db workers=12 keys=10'
        done = 'Adjacency lexical supplements: owners=2 keys=14 dictionaryReads=12 retainedBytes=180 elapsedMillis=5'
        saved = 'Saved LMDB adjacency checkpoint for /db at revision 0 in 4 ms: statements=21'
        with tempfile.TemporaryDirectory() as root:
            log = Path(root) / 'build.log'

            def proof(*lines):
                log.write_text('\n'.join((built, *lines)))
                return lmdb_fixture._proof(log, '/db', False, 21, False)

            self.assertIsNone(proof(progress, done, saved))
            for lines in [(progress, saved), (progress, saved, done), (done, progress, saved),
                          (progress.replace('/db', '/other'), done, saved),
                          (progress, done, 'postingRepairReads=10', saved)]:
                with self.subTest(lines=lines), self.assertRaisesRegex(ValueError, 'posting rebuild'):
                    proof(*lines)

    """Exercise the three observer records without allocating a large repository."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.build, self.prep, self.final = (Path(folder.name) / name for name in ('build', 'prep', 'final'))

    def write(self, path, *, primary=False, packed=1):
        opening = path == self.build
        preparing = path == self.prep and not primary
        phase = 'build' if opening else 'restore'
        present = primary or path == self.final
        reason = 'installed' if primary else 'not-offered' if opening else 'unfunded' if preparing else 'companion'
        common = (f'phase={phase} revision=0 plane=1 ownerPlane=1 missingBlocks=0 incompleteBuckets=0 '
                  'saturatedBuckets=0 refusedBuckets=0 discardedBuckets=0')
        compact = 'installed' if opening else 'companion'
        lines = []
        if not opening:
            lines.append('Restored LMDB adjacency checkpoint for trial lexical=restored, lexicalPages=740/740, '
                         'replayBytes=0, projectionRepair=skipped, momentRepair=skipped, numericRepair=skipped')
        else:
            lines.append(f'Adjacency lexical: trigramIndexes={int(primary)} anchorCoverage={65536 if primary else 0}'
                         '/65536 incompleteBuckets=0 saturatedBuckets=0 refusedBuckets=0 discardedBuckets=0 '
                         'missingBlocks=0 refusals=0 searchHeapRefusals=0 searchBudgetRefusals=0 bothCauses=0')
        lines.extend([
            f'Adjacency lexical coverage: {common} ordinal=0 ownerOrdinal=0 predicateId=80 pages=1 known=1 '
            f'eligible=compact offered=compact installed=compact indexedRoots=2 keys=2 quads=2 reason={compact}',
            f'Adjacency lexical coverage: {common} ordinal=37 ownerOrdinal=37 predicateId=4866 pages=739 known=739 '
            f'literalPages=738 resourcePages=0 keys=756269 quads=756303 literalRoots=756267 inlineRoots={packed} '
            f'referenceLiterals={756267-packed} exceptions={0 if opening and not primary else 2} inlineExceptions=0 '
            f'eligible=regular offered={"none" if opening else "unknown"} installed={"regular" if present else "none"} '
            f'indexedRoots={-1 if present else 0} reason={reason}',
            f'Adjacency lexical totals: phase={phase} revision=0 domains=2 pages=740 known=740',
        ])
        status = 'lexical=ready' if opening else 'lexical=restored'
        if preparing:
            if packed:
                lines.append('Adjacency packed mixed proof: revision=0 ordinal=37 plane=1 predicateId=4866 '
                             'keys=756269 quads=756303 pages=739 corrections=2 packed=1 references=756266 '
                             'packedWeight=1 referenceWeight=756300 resourceWeight=2 gapRoots=1024 unsupported=0')
            status = (f'lexical=ready, postingRepairKeys=756267, postingRepairReads={756267-packed}, '
                      'postingRepairAnchorCoverage=65536, postingRepairFoldedCoverage=65536')
            self.saved = 'Saved LMDB adjacency posting repair for trial at revision 0 in 1 ms, ' + status
            lines.append(self.saved)
        if primary or not opening:
            lines.append(f'Verified mixed posting ordinal=37 predicateId=4866 literalWeight=756301 exceptions=2 '
                         f'gapRoots={0 if primary else 1024} derived={str(not primary).lower()} '
                         f'companion={str(not primary and path == self.final).lower()} sha256={"a"*64}')
        lines.append(f'Verified posting snapshot compact={"f"*64} pages=740, {status}, lexicalBytes=99')
        path.write_text('\n'.join(lines) + '\n')

    def prepare(self, **options):
        self.saved = None
        for path in self.build, self.prep, self.final:
            self.write(path, **options)

    def proof(self):
        start = lmdb_fixture._coverage(self.build, 'build')
        return lmdb_fixture._extension(start, self.prep, self.final, self.saved)

    def fresh_mixed(self, *, compact=False):
        self.prepare(primary=True)
        for path in self.build, self.prep, self.final:
            text = path.read_text().replace('gapRoots=0 derived=false', 'gapRoots=1024 derived=true')
            if path == self.build:
                text = text.replace('trigramIndexes=1 anchorCoverage=65536', 'trigramIndexes=0 anchorCoverage=0')
                text = text.replace('Adjacency lexical coverage:', 'Adjacency lexical supplements: owners=1 '
                                    'keys=756267 dictionaryReads=756266 retainedBytes=180 elapsedMillis=5\n'
                                    'Adjacency lexical coverage:', 1)
            else:
                text = text.replace('reason=installed', 'reason=companion').replace('companion=false', 'companion=true')
            if not compact:
                text = ''.join(line for line in text.splitlines(True) if 'eligible=compact' not in line)
                text = text.replace('domains=2', 'domains=1').replace('740', '739')
                text = text.replace('f' * 64, hashlib.sha256(b'').hexdigest())
            path.write_text(text)

    def test_fresh_derived_companion_with_or_without_compact_owners(self):
        for compact in (False, True):
            with self.subTest(compact=compact):
                self.fresh_mixed(compact=compact)
                proof = self.proof()
                self.assertEqual([], proof['owners'])
                self.assertIsNone(proof['initialAnchorCoverage'])
                self.assertEqual('f' * 64 if compact else hashlib.sha256(b'').hexdigest(), proof['compactSha256'])

    def test_worker_owner_and_alias_are_separate_from_fresh_supplement(self):
        self.fresh_mixed()
        for path in self.build, self.prep, self.final:
            text = path.read_text().replace('domains=1', 'domains=3')
            text = text.replace('trigramIndexes=0 anchorCoverage=0', 'trigramIndexes=1 anchorCoverage=65536')
            prefix = next(line.split(' ordinal=')[0] for line in text.splitlines()
                          if line.startswith('Adjacency lexical coverage:'))
            for slot in (1, 2):
                offer = 'unknown' if path != self.build else 'regular' if slot == 1 else 'none'
                row = (f'{prefix} ordinal={slot} ownerOrdinal=1 predicateId={slot} pages=256 known=256 '
                       f'keys=262144 quads=262144 literalRoots=262144 referenceLiterals=262144 exceptions=0 '
                       f'eligible=regular offered={offer} installed=regular indexedRoots=-1 reason=installed')
                text = text.replace('Adjacency lexical totals:', row + '\nAdjacency lexical totals:')
            path.write_text(text)
        proof = self.proof()
        self.assertEqual('65536/65536', proof['initialAnchorCoverage'])
        self.assertEqual([], proof['owners'])
        self.build.write_text(self.build.read_text().replace('trigramIndexes=1', 'trigramIndexes=2'))
        with self.assertRaisesRegex(ValueError, 'inconsistent posting quality'):
            self.proof()

    def test_fresh_supplement_requires_exact_census_and_origins(self):
        for path, before, after in (
            (self.build, 'owners=1', 'owners=2'),
            (self.build, 'keys=756267', 'keys=756268'),
            (self.build, 'dictionaryReads=756266', 'dictionaryReads=756267'),
            (self.build, 'trigramIndexes=0', 'trigramIndexes=1'),
            (self.build, 'searchHeapRefusals=0', 'searchHeapRefusals=1'),
            (self.build, 'missingBlocks=0', 'missingBlocks=1'),
            (self.build, 'companion=false', 'companion=true'),
            (self.prep, 'reason=companion', 'reason=installed'),
            (self.final, 'derived=true', 'derived=false'),
            (self.final, 'a' * 64, 'b' * 64),
        ):
            with self.subTest(path=path.name, field=before):
                self.fresh_mixed()
                self.assertIn(before, path.read_text())
                path.write_text(path.read_text().replace(before, after))
                with self.assertRaises(ValueError):
                    self.proof()
        self.fresh_mixed()
        for path in self.build, self.prep, self.final:
            path.write_text(path.read_text().replace(hashlib.sha256(b'').hexdigest(), 'f' * 64))
        with self.assertRaises(ValueError):
            self.proof()

    def test_known_build_only_posting_decisions(self):
        below = 'below-priority-admission-threshold'
        for reason in ('outside-worker-admission', f'forecast={below} reason={below}'):
            with self.subTest(reason=reason):
                self.prepare()
                self.build.write_text(self.build.read_text().replace('reason=not-offered',
                                      reason if reason.startswith('forecast=') else 'reason=' + reason))
                self.assertEqual([37], self.proof()['owners'])
        for reason in ('reason=scratch-refused', 'forecast=unknown reason=' + below, 'reason=' + below):
            self.prepare()
            self.build.write_text(self.build.read_text().replace('reason=not-offered', reason))
            with self.assertRaises(ValueError):
                self.proof()

    def test_only_literal_keys_are_repaired_and_only_references_are_read(self):
        for packed in (1, 0):
            with self.subTest(packed=packed):
                self.prepare(packed=packed)
                proof = self.proof()
                self.assertEqual([37], proof['owners'])
                self.assertEqual(756267, proof['keys'])
                self.assertEqual(756267 - packed, proof['reads'])
                self.assertTrue(proof['qualified'])

    def test_mixed_primary_reuses_exact_exception_ids_without_repair(self):
        self.prepare(primary=True)
        self.assertEqual([], self.proof()['owners'])
        self.final.write_text(self.final.read_text().replace('a' * 64, 'b' * 64))
        with self.assertRaises(ValueError):
            self.proof()

    def test_mixed_extension_requires_exact_totals_and_complete_certificates(self):
        for key, replacement in (('postingRepairKeys=756267', 'postingRepairKeys=756269'),
                                 ('postingRepairReads=756266', 'postingRepairReads=756265'),
                                 ('postingRepairReads=756266', 'postingRepairReads=0')):
            with self.subTest(key=key, replacement=replacement):
                self.prepare()
                self.saved = self.saved.replace(key, replacement)
                self.prep.write_text(self.prep.read_text().replace(key, replacement))
                with self.assertRaises(ValueError):
                    self.proof()
        for field in ('gapRoots=1024', 'literalWeight=756301', 'exceptions=2', 'inlineRoots=1',
                      'packedWeight=1', 'referenceWeight=756300', 'referenceLiterals=756266'):
            with self.subTest(field=field):
                self.prepare()
                self.prep.write_text(self.prep.read_text().replace(' ' + field, ''))
                with self.assertRaises(ValueError):
                    self.proof()

    def test_mixed_extension_rejects_missing_changed_and_unrelated_proofs(self):
        for phase, before, after in (
            (self.prep, 'packed mixed proof:', 'unavailable:'),
            (self.prep, 'unsupported=0', 'unsupported=1'),
            (self.prep, 'resourceWeight=2', 'resourceWeight=3'),
            (self.prep, 'corrections=2', 'corrections=3'),
            (self.prep, 'references=756266', 'references=756267'),
            (self.prep, 'literalWeight=756301', 'literalWeight=756300'),
            (self.prep, 'gapRoots=1024', 'gapRoots=4097'),
            (self.prep, 'derived=true', 'derived=false'),
            (self.prep, 'companion=false', 'companion=true'),
            (self.prep, 'a' * 64, 'x' * 64),
            (self.prep, 'exceptions=2', 'exceptions=-1'),
            (self.final, 'Verified mixed posting', 'Absent mixed posting'),
            (self.final, 'a' * 64, 'b' * 64),
            (self.final, 'companion=true', 'companion=false'),
            (self.final, 'inlineExceptions=0', 'inlineExceptions=1'),
        ):
            with self.subTest(phase=phase.name, changed=before):
                self.prepare()
                original = phase.read_text()
                self.assertIn(before, original)
                phase.write_text(original.replace(before, after))
                with self.assertRaises(ValueError):
                    self.proof()
        for target in (self.build, self.prep, self.final):
            self.prepare()
            certificate = next(s for s in self.prep.read_text().splitlines() if 'packed mixed proof:' in s)
            target.write_text(target.read_text() + certificate + '\n')
            with self.assertRaises(ValueError):
                self.proof()


class Setup(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.cache, self.work = self.root / 'cache', self.root / 'work'
        self.work.mkdir()
        self.source = self.cache / 'seeds/one/store'
        for name in ('store.properties', 'config.ttl', 'triples/data.mdb', 'values/data.mdb',
                     'triples/lock.mdb', 'values/lock.mdb'):
            p = self.source / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(name)
        self.seed = capture(self.source)
        script = Path(__file__).resolve()
        self.runtime = {script: sha(script)}


class Reuse(Setup):
    def test_opt_out(self):
        with fixture(self.root / 'absent', self.work, None) as arm:
            self.assertIsNone(arm)
        self.assertEqual([], list(self.work.iterdir()))

    def test_invalid_identity(self):
        for fields in [dict(manifest_sha256='0' * 64), dict(loader={'jarSha256': 'f' * 64}),
                       dict(sample_sha256='d' * 64), dict(stored=1), dict(values=2), dict(dose='full')]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                with fixture(self.cache, self.work, dataclasses.replace(self.seed, **fields)):
                    self.fail('invalid pin admitted')
        self.assertEqual([], list(self.work.iterdir()))


@unittest.skipUnless(sys.platform == 'darwin', 'APFS clonefile required')
class Lease(Setup):
    def test_only_generated_arm_uses_noindex_and_cleans_up(self):
        caller = self.work / 'caller'
        caller.mkdir()
        owner = caller.stat()
        with tiny_fixture(self.cache, caller, self.seed) as arm:
            self.assertEqual(caller, arm.root.parent)
            self.assertRegex(arm.root.name, r'^lmdb-arm-[a-z0-9_]+\.noindex$')
            self.assertEqual(arm.root / 'spoc-posc/store', arm.store)
        self.assertTrue(os.path.samestat(owner, caller.stat()))
        self.assertEqual([], list(caller.iterdir()))

    def test_tiny_trials_preserve_disk_checks_before_cloning_and_opening(self):
        # An impossible reserve forces the same refusal on any volume without filling the disk.
        reserve = shutil.disk_usage(self.work).total + 1
        with self.assertRaisesRegex(ValueError, 'disk headroom'):
            with lmdb_fixture._fixture(self.cache, self.work, self.seed, floor=reserve):
                self.fail('insufficient headroom admitted')
        self.assertFalse(list(self.work.iterdir()))
        with self.assertRaisesRegex(ValueError, 'fixture disk floor'):
            lmdb_fixture._room(self.work, reserve)
        self.assertEqual(256 << 30, lmdb_fixture._FLOOR)

    def test_extension_must_stabilize_in_same_call(self):
        for action, owners in [('add', [1]), ('noop', [])]:
            with self.subTest(action=action), tiny_fixture(self.cache, self.work, self.seed) as arm:
                command = extension(action)
                config = dict(runtime=self.runtime, timeout=10)
                arm.run(command, self.root / (action + '-build'), mode='build', **config)
                result = arm.run(command, self.root / (action + '-final'), mode='restore',
                                 prepare_log=self.root / (action + '-prep'), **config)
                self.assertTrue(result['qualified'])
                self.assertFalse(result['partialPostingsAcknowledged'])
                self.assertEqual(owners, result['owners'])
                self.assertEqual(len(owners) * 262144, result['reads'])
                self.assertTrue((self.root / (action + '-final')).exists())
                self.assertEqual(['build', 'prepare', 'restore'], [entry['phase'] for entry in arm.validation])
                self.assertNotIn('imageBefore', arm.validation[0])
                before = 7 + 4 + 16384 + 168 + 48  # Primary files, companion files and clean reference.
                after = before + (72 if owners else 0)
                images = [entry[k] for entry in arm.validation for k in ('imageBefore', 'imageAfter') if k in entry]
                self.assertEqual([before, before, after, after, after], [v['logicalBytes'] for v in images])
                self.assertTrue(all(v['elapsedNs'] >= 0 for v in images))
                for entry in arm.validation:
                    self.assertGreaterEqual(entry['runtimeBeforeNs'], 0)
                    self.assertGreaterEqual(entry['runtimeAfterNs'], 0)
                with self.assertRaises(ValueError):
                    arm.run(command, self.root / (action + '-extra'), mode='restore',
                            prepare_log=self.root / (action + '-again'), **config)
        self.assertFalse(list(self.work.iterdir()))

    def test_saturated_owner_requires_explicit_partial_result(self):
        def qualify(name, action, **options):
            with tiny_fixture(self.cache, self.work, self.seed) as arm:
                config = dict(runtime=self.runtime, timeout=10)
                arm.run(extension(action), self.root / (name + '-build'), mode='build', **config)
                return arm.run(extension(action), self.root / (name + '-final'), mode='restore',
                               prepare_log=self.root / (name + '-prep'), **options, **config)

        with self.assertRaisesRegex(ValueError, 'partial'):
            qualify('default', 'partial')
        with self.assertRaisesRegex(ValueError, 'partial'):
            qualify('sampled', 'sampled')
        proof = qualify('allowed', 'partial', allow_partial_postings=True)
        self.assertFalse(proof['qualified'])
        self.assertTrue(proof['partialPostingsAcknowledged'])
        self.assertEqual({2: 11, 1: 3}, proof['saturatedBucketsByOwner'])
        self.assertEqual('46707/65536', proof['initialAnchorCoverage'])
        self.assertEqual(65536, proof['repairAnchorCoverage'])
        for action in ('refusal', 'skew'):
            with self.subTest(action=action), self.assertRaises(ValueError):
                qualify(action, action, allow_partial_postings=True)

    def test_posting_extension_fails_closed(self):
        for action in ('mixed', 'wrong-origin', 'projection', 'unapproved', 'primary', 'one-file', 'wrong-work',
                       'lost', 'twice', 'strict'):
            with self.subTest(action=action), tiny_fixture(self.cache, self.work, self.seed) as arm:
                command = extension(action)
                config = dict(runtime=self.runtime, timeout=10)
                arm.run(command, self.root / (action + '-build'), mode='build', **config)
                with self.assertRaises(ValueError):
                    arm.run(command, self.root / (action + '-final'), mode='restore',
                            prepare_log=None if action == 'strict' else self.root / (action + '-prep'), **config)
                with self.assertRaisesRegex(ValueError, 'no matching closed arm'):
                    arm.run(command, self.root / (action + '-retry'), mode='restore', **config)
        self.assertFalse(list(self.work.iterdir()))

    def test_concurrent_validators_own_disjoint_clones(self):
        # Let every worker reach the same admission boundary before opening any files.
        task = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from test_lmdb_fixture import Seed, tiny_fixture
cache, scratch = map(Path, sys.argv[2:4])
seed = Seed(**json.loads(sys.argv[4]))
print("ready", flush=True)
assert sys.stdin.readline().strip() == "start"
with tiny_fixture(cache, scratch, seed) as arm:
    print("clone", arm.store, flush=True)
"""
        args = [sys.executable, '-I', '-B', '-c', task, Path(__file__).resolve().parent,
                self.cache, self.work, json.dumps(dataclasses.asdict(self.seed))]
        workers = []
        try:
            for _ in range(3):
                workers.append(subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                                stderr=subprocess.STDOUT, text=True))
            for child in workers:
                self.assertEqual(child.stdout.readline().strip(), 'ready')
            for child in workers:
                child.stdin.write('start\n')
                child.stdin.flush()
            outputs = [child.communicate(timeout=40)[0] for child in workers]
            self.assertEqual([0] * len(workers), [child.returncode for child in workers], outputs)
            self.assertEqual(len(workers), len({line for output in outputs
                                                 for line in output.splitlines() if line.startswith('clone ')}))
        finally:
            for child in workers:
                if child.poll() is None:
                    child.terminate()
                    child.communicate(timeout=40)
        self.assertFalse(list(self.work.iterdir()))

    def test_timeout_allows_supervisor_to_close_before_disposal(self):
        # mvnf forwards SIGTERM to Maven's own process group. A direct SIGKILL skips that contract.
        supervisor = """
import signal, sys
from pathlib import Path
def close(sig, frame):
    Path(sys.argv[1]).write_text((Path(sys.argv[-1]) / 'values/data.mdb').read_text())
    raise SystemExit(128 + sig)
signal.signal(signal.SIGTERM, close)
print('ready', flush=True)
signal.pause()
"""
        receipt = self.root / 'close'
        command = (sys.executable, '-I', '-B', '-c', supervisor, receipt, '{snapshot}', '{store}')
        log = self.root / 'timeout'
        with tiny_fixture(self.cache, self.work, self.seed) as arm:
            with self.assertRaises(subprocess.TimeoutExpired):
                arm.run(command, log, mode='seed', runtime=self.runtime, timeout=1)
        self.assertIn('ready', log.read_text())
        self.assertTrue(receipt.exists(), 'supervisor killed before its cleanup handler')
        self.assertEqual('values/data.mdb', receipt.read_text())
        self.assertFalse(list(self.work.iterdir()))

    def test_timeout_reaches_separate_mvnf_child_group(self):
        # Use the real mvnf signal forwarder with a tiny command instead of Maven. If the
        # supervisor dies, EOF on its pipe also lets the synthetic reader exit unaided.
        runner = Path(__file__).resolve().parents[1] / '.codex/skills/mvnf/scripts'
        supervisor = """
from pathlib import Path
import subprocess, sys
sys.path.insert(0, sys.argv[1])
from maven_workspace import registered_run, tracked_maven_process
reader = '''
import signal, sys
from pathlib import Path
def close(sig, frame):
    Path(sys.argv[1]).write_bytes(Path(sys.argv[2]).read_bytes())
    raise SystemExit(128 + sig)
signal.signal(signal.SIGTERM, close)
print('reader ready', flush=True)
sys.stdin.buffer.read(1)
'''
root = Path(sys.argv[2])
command = [sys.executable, '-I', '-B', '-c', reader, root / 'closed', Path(sys.argv[-1]) / 'values/data.mdb']
with registered_run(root, 'tiny', ['probe']) as run:
    with tracked_maven_process(run, command, stdin=subprocess.PIPE) as child:
        child.wait()
"""
        command = (sys.executable, '-I', '-B', '-c', supervisor, runner, self.root, '{snapshot}', '{store}')
        log = self.root / 'mvntimeout'
        with tiny_fixture(self.cache, self.work, self.seed) as arm:
            with self.assertRaises(subprocess.TimeoutExpired):
                arm.run(command, log, mode='seed', runtime=self.runtime, timeout=2)
        self.assertIn('reader ready', log.read_text())
        self.assertTrue((self.root / 'closed').exists(), 'reader never received the forwarded signal')
        self.assertEqual('values/data.mdb', (self.root / 'closed').read_text())
        self.assertFalse(list((self.root / '.mvnf/runs').glob('*.json')))
        self.assertFalse(list(self.work.iterdir()))

    def test_rejects_posting_work_even_when_writer_never_saves(self):
        task = COMPANION + """
if restore:
    print('Adjacency posting repair progress: scanned=20')
"""
        command = (*ARGS[:4], task, 'progress', '{snapshot}', '{store}')
        with tiny_fixture(self.cache, self.work, self.seed) as arm:
            arm.run(command, self.root / 'fresh', mode='build', runtime=self.runtime, timeout=10)
            with self.assertRaisesRegex(ValueError, 'posting rebuild'):
                arm.run(command, self.root / 'again', mode='restore', runtime=self.runtime, timeout=10)
        self.assertFalse(list(self.work.iterdir()))

    def test_reuses_clean_posting_companion_across_two_reopens(self):
        with tiny_fixture(self.cache, self.work, self.seed) as arm:
            for index, mode in enumerate(('build', 'restore', 'restore')):
                arm.run(companion('ok'), self.root / f'run-{index}', mode=mode, runtime=self.runtime, timeout=10)
            self.assertEqual(['build', 'restore', 'restore'], [entry['phase'] for entry in arm.validation])
        self.assertEqual([], list(self.work.iterdir()))

    def test_refuses_partial_companion_and_journal(self):
        for action in ('orphan', 'replay', 'wrong-reference'):
            with self.subTest(action=action), tiny_fixture(self.cache, self.work, self.seed) as arm:
                with self.assertRaises(ValueError):
                    arm.run(companion(action), self.root / action, mode='build', runtime=self.runtime, timeout=10)
        self.assertEqual([], list(self.work.iterdir()))

    def test_rejects_declined_rebuilt_or_replaced_postings(self):
        for action in ('decline', 'repair', 'rewrite'):
            with self.subTest(action=action), tiny_fixture(self.cache, self.work, self.seed) as arm:
                cmd = companion(action)
                arm.run(cmd, self.root / action, mode='build', runtime=self.runtime, timeout=10)
                with self.assertRaises(ValueError):
                    arm.run(cmd, self.root / (action + '-restore'), mode='restore', runtime=self.runtime, timeout=10)
        self.assertEqual([], list(self.work.iterdir()))

    def test_reopens_same_native_pair_with_no_scan(self):
        before = sha(self.source / 'values/data.mdb')
        with tiny_fixture(self.cache, self.work, self.seed) as first:
            for mode in ('build', 'restore'):
                first.run(ARGS, self.root / mode, mode=mode, runtime=self.runtime, timeout=10)
            self.assertEqual('values/data.mdb', (first.store / 'values/data.mdb').read_text())
            with tiny_fixture(self.cache, self.work, self.seed) as other:
                self.assertFalse((other.store / 'adjacency.snapshot').exists())
                self.assertFalse(os.path.samefile(first.store / 'values/data.mdb', other.store / 'values/data.mdb'))
                with self.assertRaises(ValueError):
                    other.run(ARGS, self.root / 'bad', mode='restore', runtime=self.runtime, timeout=10)
        self.assertFalse(first.store.exists())
        self.assertEqual(before, sha(self.source / 'values/data.mdb'))
        self.assertEqual([], list(self.work.iterdir()))

    def test_immutable_seed_even_when_log_misplaced(self):
        with tiny_fixture(self.cache, self.work, self.seed) as arm:
            with self.assertRaises(ValueError):
                arm.run(ARGS, self.source / 'misplaced.log', mode='build', runtime=self.runtime, timeout=10)
        self.assertFalse((self.source / 'misplaced.log').exists())

    def test_stop_signal_cleans_clone(self):
        owner = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from test_lmdb_fixture import capture, sha, tiny_fixture
cache, work = map(Path, sys.argv[2:])
seed = capture(cache / 'seeds/one/store')
child = 'import os, signal; os.kill(os.getppid(), signal.SIGTERM)'
cmd = (sys.executable, '-c', child, '{snapshot}', '{store}')
with tiny_fixture(cache, work, seed) as arm:
    script = Path(sys.argv[1]) / 'test_lmdb_fixture.py'
    arm.run(cmd, work.parent / 'stopped', mode='build', runtime={script: sha(script)}, timeout=10)
"""
        case = subprocess.run([sys.executable, '-I', '-B', '-c', owner, Path(__file__).resolve().parent,
                               self.cache, self.work], timeout=30)
        self.assertNotEqual(0, case.returncode)
        self.assertTrue((self.root / 'stopped').exists())
        self.assertEqual([], list(self.work.iterdir()))

    def test_stopped_guard(self):
        with (self.source / 'triples/data.mdb').open('rb'):
            with self.assertRaisesRegex(ValueError, 'in use'):
                with tiny_fixture(self.cache, self.work, self.seed):
                    self.fail('live seed accepted')
        self.assertFalse(list(self.work.iterdir()))

    def test_reader_still_open_at_disposal_preserves_its_store(self):
        # The trial directory is separately owned by this test and cleaned once the reader exits.
        reader = """
import sys
with open(sys.argv[1], 'rb') as handle:
    print('holding pair', flush=True)
    sys.stdin.buffer.read(1)
"""
        child = None
        try:
            with self.assertRaisesRegex(ValueError, 'in use'):
                with tiny_fixture(self.cache, self.work, self.seed) as arm:
                    arm.run(ARGS, self.root / 'fresh', mode='build', runtime=self.runtime, timeout=10)
                    path = arm.store / 'values/data.mdb'
                    child = subprocess.Popen([sys.executable, '-I', '-B', '-c', reader, path],
                                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
                    self.assertEqual(b'holding pair', child.stdout.readline().strip())
            self.assertTrue(path.is_file())
            self.assertIsNone(child.poll())
        finally:
            if child:
                child.communicate(timeout=10)

    def test_changed_runtime_file(self):
        reader = self.root / 'reader.jar'
        reader.write_bytes(b'original')
        policy = {reader: sha(reader)}
        reader.write_bytes(b'edited')
        with tiny_fixture(self.cache, self.work, self.seed) as arm:
            with self.assertRaisesRegex(ValueError, 'runtime'):
                arm.run(ARGS, self.root / 'wrong', mode='build', runtime=policy, timeout=10)
        self.assertFalse((self.root / 'wrong').exists())

    def test_modified_seed(self):
        data = self.source / 'values/data.mdb'
        data.write_bytes(b'X' * data.stat().st_size)
        with self.assertRaises(ValueError):
            with tiny_fixture(self.cache, self.work, self.seed):
                self.fail('checksum mismatch accepted')
        self.assertEqual([], list(self.work.iterdir()))

    def test_changed_seal(self):
        for change in ('copy', 'rewrite', 'config', 'runtime', 'partial'):
            with self.subTest(change=change), tiny_fixture(self.cache, self.work, self.seed) as arm:
                arm.run(ARGS, self.root / change, mode='build', runtime=self.runtime, timeout=10)
                db = arm.store
                if change == 'copy':
                    shutil.copy2(db / 'values/data.mdb', db / 'new')
                    (db / 'new').replace(db / 'values/data.mdb')
                elif change == 'rewrite':
                    (db / 'adjacency.snapshot').write_bytes(b'changed')
                elif change == 'config':
                    (db / 'config.ttl').write_text('different')
                elif change == 'partial':
                    (db / '.adjacency.snapshot.meta.part').write_bytes(b'partial')
                runtime = dict.fromkeys(self.runtime, 'b' * 64) if change == 'runtime' else self.runtime
                with self.assertRaises(ValueError):
                    arm.run(ARGS, self.root / 'bad', mode='restore', runtime=runtime, timeout=10)
                self.assertFalse((self.root / 'bad').exists())
        self.assertEqual([], list(self.work.iterdir()))

    def test_refuse_rebuild_or_nonzero_exit(self):
        for action, error in [('fail', subprocess.CalledProcessError), ('sleep', subprocess.TimeoutExpired),
                              ('scan', ValueError)]:
            cmd = tuple(action if s == 'ok' else s for s in ARGS)
            with self.subTest(action=action), self.assertRaises(error):
                with tiny_fixture(self.cache, self.work, self.seed) as arm:
                    arm.run(cmd, self.root / action, mode='build', runtime=self.runtime,
                            timeout=0.3 if action == 'sleep' else 10)
                    arm.run(cmd, self.root / 'unexpected', mode='restore', runtime=self.runtime, timeout=10)
            self.assertEqual([], list(self.work.iterdir()))


if __name__ == '__main__':
    unittest.main()

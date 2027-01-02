"""Small synthetic fixtures only. Run with python3 -B -m unittest -v."""
import gzip
import hashlib
import os
from pathlib import Path
import sys
import tempfile
import unittest

import seed_cache as seeds
import truthy_samples as samples


class Reuse(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.cache, self.target, self.out = [base / n for n in ('cache', 'trial', 'out')]
        for directory in self.cache, self.target, self.out:
            directory.mkdir()
        self.source = self.cache / samples.NAMES['one']
        self.source.write_bytes(gzip.compress(b'<s> <p> <o> .\n', mtime=0))
        self.meta = dict(selected=1, sample_bytes=self.source.stat().st_size,
                         sample_sha256=samples.digest(self.source))
        seeds.emit(self.cache / 'one-sample.json', self.meta)

    def test_sample(self):
        self.assertEqual(self.meta, samples.cached(self.cache, 'one', self.target, self.meta))
        copy = self.target / 'sample.nt.gz'
        copy.write_bytes(b'changed')
        self.assertEqual(samples.digest(self.source), self.meta['sample_sha256'])
        with self.assertRaises((ValueError, FileExistsError)):
            samples.cached(self.cache, 'one', self.target, self.meta)
        self.assertEqual(copy.read_bytes(), b'changed')

    def test_sample_misses(self):
        self.assertIsNone(samples.cached(self.cache, 'one', self.target, dict(self.meta, selected=True)))
        self.source.write_bytes(b'x' * self.meta['sample_bytes'])
        self.assertIsNone(samples.cached(self.cache, 'one', self.target, self.meta))
        self.assertEqual(list(self.target.iterdir()), [])

    def test_protect_inputs(self):
        with self.assertRaises(ValueError):
            samples.cached(self.cache, 'one', self.cache, self.meta)
        with self.assertRaises(ValueError):
            seeds.admit(self.cache, 'one', self.target, self.cache, self.meta, {}, None)
        self.assertTrue(self.source.is_file())

    @unittest.skipUnless(sys.platform == 'darwin', 'requires APFS')
    def test_seed(self):
        store = self.cache / 'seeds/one/store'
        for key in seeds.KEYS:
            path = store / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'fixed')
        manifest = store.parent / 'manifest.json'
        loader = dict(sha256=hashlib.sha256(b'toy loader').hexdigest())
        seeds.emit(manifest, dict(format=10, dose='one', beforeControlClone=True, indexes='spoc,posc',
                   loader=loader, sampleSha256=self.meta['sample_sha256'], parsedStatements=1,
                   storedStatements=1, persistedValues=3, inlineValues=0, files=seeds.fingerprints(store)))
        pin = seeds.sha(manifest)

        def admit(expected=pin, config=loader):
            return seeds.admit(self.cache, 'one', self.target, self.out, self.meta, config, expected, floor=0)

        self.assertFalse(admit('0' * 64))
        self.assertFalse(admit(config={'other': True}))
        values = store / 'values/data.mdb'
        old = values.stat()
        values.write_bytes(b'wrong')
        os.utime(values, ns=(old.st_atime_ns, old.st_mtime_ns))
        self.assertFalse(admit())
        values.write_bytes(b'fixed')
        link = store / 'link'
        link.symlink_to(values)
        self.assertFalse(admit())
        link.unlink()
        self.assertTrue(admit())
        (self.target / 'spoc-posc/store/values/data.mdb').write_bytes(b'new')
        self.assertEqual(values.read_bytes(), b'fixed')
        with self.assertRaises(ValueError):
            admit()

    def test_nested_scanner(self):
        code = Path(__file__).with_name('sample.c').read_bytes()
        ten, one = samples.PINS['ten'], samples.PINS['one']
        self.assertEqual(hashlib.sha256(code).hexdigest(), ten['cSha'])
        token = ('UINT64_C(%d)' % ten['cutoff']).encode()
        self.assertEqual(code.count(token), 1)
        nested = code.replace(token, ('UINT64_C(%d)' % one['cutoff']).encode())
        self.assertEqual(hashlib.sha256(nested).hexdigest(), one['cSha'])
        self.assertEqual((ten['sample_sha256'], ten['selected'], ten['sample_bytes'], ten['output_bytes']),
                         (one['source_sha256'], one['parsed'], one['source_bytes'], one['input_bytes']))

    def test_case_alias_cannot_write_inside_cache(self):
        import prepare
        alias = self.cache.with_name(self.cache.name.upper())
        if not alias.exists() or not alias.samefile(self.cache):
            self.skipTest('case-sensitive filesystem')
        inside = alias / 'private'
        with self.assertRaises(ValueError), prepare._trial(self.cache, inside, 'one', {'one': self.meta}):
            self.fail('case alias admitted')
        self.assertFalse(inside.exists())
        inside.mkdir()
        with self.assertRaises(ValueError):
            samples.cached(self.cache, 'one', inside, self.meta)
        with self.assertRaises(ValueError):
            seeds.admit(self.cache, 'one', self.target, inside, self.meta, {}, None)
        self.assertFalse(list(inside.iterdir()))


class StoppedProbe(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin', 'requires macOS lsof')
    def test_escaped_checkpoint_paths_and_duplicate_local_handle(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp).resolve() / 'literal\\slash\nline\u2028break'
            for name in ('triples/data.mdb', 'values/data.mdb', 'triples/lock.mdb', 'values/lock.mdb',
                         'adjacency.snapshot', 'adjacency.snapshot.meta', 'adjacency.snapshot.postings',
                         'adjacency.snapshot.postings.meta', 'adjacency.snapshot.redo'):
                path = db / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'closed')
            seeds.require_stopped(db)
            with path.open('rb'), self.assertRaisesRegex(ValueError, 'extraOwners=0 .*extraHandles=1'):
                seeds.require_stopped(db)
            seeds.require_stopped(db)

    def test_complete_owner_and_descriptor_records_required(self):
        import subprocess

        pid = f'p{os.getpid()}\n'.encode()
        records = b'f7\nD0x101\ni31\nf9\nD0x101\ni4294967297\n'
        expected = [(7, 257, 31), (9, 257, 4294967297)]

        def check(data, status=0, error=b''):
            seeds._check_stopped(subprocess.CompletedProcess([], status, data, error), expected)

        check(pid + records)
        for data, status, stderr, reason in (
            (pid + records, 1, b'', 'status=1'),
            (pid + records, 0, b'private', 'stderrBytes=7'),
            (b'', 0, b'', 'missingOwners=1'),
            (pid + records + b'p99999999\nf2\nD0x101\ni31\n', 0, b'', 'extraOwners=1'),
            (pid + records + pid, 0, b'', 'extraOwners=1'),
            (pid + records.replace(b'i31\n', b''), 0, b'', 'missingHandles=1'),
            (pid + records.replace(b'D0x101', b'D0x111'), 0, b'', 'missingHandles=2'),
            (pid + records.replace(b'f9', b'f7'), 0, b'', 'missingHandles=1'),
            (pid + records.replace(b'i31', b'i4294967297'), 0, b'', 'missingHandles=1'),
            (pid + records + b'private\n', 0, b'', 'in use'),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason) as result:
                check(data, status, stderr)
            self.assertNotIn('private', str(result.exception))
            self.assertNotIn('99999999', str(result.exception))

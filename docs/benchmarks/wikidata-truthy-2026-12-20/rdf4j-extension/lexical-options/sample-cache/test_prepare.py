"""Toy inputs only. Exercise the real scanner and gzip stream."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import prepare
import seed_cache as seeds
import truthy_samples as samples


class Trial(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cache = self.root / 'cache'
        self.cache.mkdir()
        # 78 hashes below 1%. 4 falls in [1%, 10%). Include CRLF and a final unterminated line.
        a = b'<urn:78> <urn:p> "a" .\r\n'
        b = b'<urn:4> <urn:p> "b" .\n'
        c = b'<urn:78> <urn:p> "c" .'
        self.pins = {}
        self.compressed = {}
        for dose, raw in [('ten', a+b+c), ('one', a+c)]:
            payload = subprocess.check_output(['gzip', '-n', '-1', '-c'], input=raw)
            self.compressed[dose] = payload
            self.pins[dose] = dict(samples.PINS[dose], selected=3 if dose == 'ten' else 2,
                                   output_bytes=len(raw), sample_bytes=len(payload),
                                   sample_sha256=hashlib.sha256(payload).hexdigest())
        ten = self.pins['ten']
        self.pins['one'].update(source_sha256=ten['sample_sha256'], source_bytes=ten['sample_bytes'],
                                parsed=3, input_bytes=len(a+b+c))
        self.install('ten')

    def install(self, dose):
        (self.cache / samples.NAMES[dose]).write_bytes(self.compressed[dose])
        seeds.emit(self.cache / (dose + '-sample.json'), self.pins[dose])

    def trial(self, dose, **kwargs):
        return prepare._trial(self.cache, self.root / 'trial', dose, self.pins, **kwargs)

    def one_seed(self):
        store = self.cache / 'seeds/one/store'
        for name in seeds.KEYS:
            path = store / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'toy')
        manifest = store.parent / 'manifest.json'
        loader = {'jarSha256': 'd' * 64}
        seeds.emit(manifest, dict(format=10, dose='one', beforeControlClone=True, indexes='spoc,posc',
                   loader=loader, sampleSha256=self.pins['one']['sample_sha256'], parsedStatements=2,
                   storedStatements=2, persistedValues=4, inlineValues=0, files=seeds.fingerprints(store)))
        return loader, seeds.sha(manifest)

    def test_incompatible_seed_refused_before_sample_regeneration(self):
        loader, digest = self.one_seed()
        # No usable parent. Regeneration would hide the pinned loader mismatch.
        (self.cache / 'ten-sample.json').unlink()
        with self.assertRaisesRegex(ValueError, 'configuration mismatch'), self.trial(
                'one', loader=dict(loader, threads=4), seed_sha256=digest):
            self.fail('mismatched loader admitted')
        self.assertFalse((self.root / 'trial').exists())

    def test_incompatible_seed_refused_before_reader_preparation(self):
        loader, digest = self.one_seed()
        pin, profile = self.root / 'loader.json', self.root / 'reader.json'
        seeds.emit(pin, loader)
        seeds.emit(profile, dict(schema=1, storedStatements=1, persistedValues=4, heapMiB=1024, adjacencyMiB=512,
                   timeoutSeconds=60, jdk=str(self.root / 'jdk'), jdkReleaseSha256='1' * 64,
                   bootJar=str(self.root / 'reader.jar'), bootSha256='2' * 64))
        target = self.root / 'trial'
        with self.assertRaisesRegex(ValueError, 'unexpected sample lineage or counts'):
            prepare._main([str(self.cache), str(target), 'one', '--loader-pin', str(pin), '--seed-sha256', digest,
                           '--verify-adjacency', str(profile)], self.pins)
        self.assertFalse(target.exists())

    def test_absent_receipt_on_existing_seed_does_not_request_import(self):
        loader, digest = self.one_seed()
        (self.cache / 'seeds/one/manifest.json').unlink()
        self.install('one')
        with self.assertRaises(ValueError), self.trial('one', loader=loader, seed_sha256=digest, floor=0):
            self.fail('retained seed lost its receipt')
        self.assertFalse((self.root / 'trial').exists())

    @unittest.skipUnless(sys.platform == 'darwin', 'requires APFS')
    def test_valid_preflight_cannot_authorize_changed_seed_bytes(self):
        loader, digest = self.one_seed()
        self.install('one')
        (self.cache / 'seeds/one/store/triples/data.mdb').write_bytes(b'bad')
        seeds.preflight(self.cache, 'one', self.pins['one'], loader, digest)
        with self.assertRaises(ValueError), self.trial('one', loader=loader, seed_sha256=digest, floor=0):
            self.fail('wrong payload admitted')
        self.assertFalse((self.root / 'trial').exists())

    @unittest.skipUnless(sys.platform == 'darwin', 'requires APFS and lsof')
    def test_open_seed_refused_by_ordinary_trial(self):
        loader, digest = self.one_seed()
        self.install('one')
        db = self.cache / 'seeds/one/store'
        with (db / 'triples/data.mdb').open('rb'), self.assertRaisesRegex(ValueError, 'in use'):
            with self.trial('one', loader=loader, seed_sha256=digest, floor=0):
                self.fail('cloned an open seed')
        self.assertFalse((self.root / 'trial').exists())
        with self.trial('one', loader=loader, seed_sha256=digest, floor=0) as path:
            self.assertFalse((path / 'spoc-posc/store/triples/data.mdb').samefile(db / 'triples/data.mdb'))
        self.assertFalse(path.exists())

    @unittest.skipUnless(sys.platform == 'darwin', 'requires APFS and lsof')
    def test_open_ordinary_clone_preserved_on_disposal(self):
        loader, digest = self.one_seed()
        self.install('one')
        # This test owns the enclosing temporary root and removes it after closing its reader.
        with self.assertRaisesRegex(ValueError, 'in use'):
            with self.trial('one', loader=loader, seed_sha256=digest, floor=0) as path:
                data = path / 'spoc-posc/store/values/data.mdb'
                self.addCleanup(data.open('rb').close)
        self.assertEqual(b'toy', data.read_bytes())

    def test_nested_regeneration_and_hits(self):
        with self.trial('one') as path:
            self.assertEqual((path / 'sample.nt.gz').read_bytes(), self.compressed['one'])
            self.assertEqual(json.loads((path / 'handoff.json').read_text())['sample'], 'generated')
        self.assertFalse(path.exists())
        self.install('one')
        for dose in ('one', 'ten'):
            with self.trial(dose) as path:
                self.assertEqual((path / 'sample.nt.gz').read_bytes(), self.compressed[dose])
                info = json.loads((path / 'handoff.json').read_text())
                self.assertEqual((info['sample'], info['store']), ('hit', 'import-required'))

    def test_invalid_hash_never_hands_off(self):
        self.pins['one']['sample_sha256'] = 'a'*64
        with self.assertRaises(ValueError), self.trial('one'):
            self.fail()
        self.assertFalse((self.root / 'trial').exists())
        (self.cache / samples.NAMES['ten']).write_bytes(b'bad')
        with self.assertRaises(ValueError), self.trial('ten'):
            self.fail()

    def test_seed_miss_and_interrupted_consumer(self):
        with self.assertRaises(KeyboardInterrupt), self.trial(
                'ten', loader={'jarSha256':'a'*64}, seed_sha256='b'*64) as path:
            self.assertEqual(json.loads((path / 'handoff.json').read_text())['store'], 'import-required')
            raise KeyboardInterrupt
        self.assertFalse(path.exists())

    def test_cli_refuses_wrong_source_and_reused_output(self):
        trial = self.root / 'trial'
        cmd = [sys.executable, '-B', str(Path(prepare.__file__)), self.cache, trial, 'ten', '--fresh-import']
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertFalse(trial.exists())
        trial.mkdir()
        (trial / 'marker').touch()
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertTrue((trial / 'marker').exists())

    @unittest.skipUnless(sys.platform == 'darwin', 'requires APFS')
    def test_whole_trial_apfs_and_changed_pin(self):
        store = self.cache / 'seeds/ten/store'
        for name in seeds.KEYS:
            path = store / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b'toy')
        manifest = store.parent / 'manifest.json'
        loader = {'jarSha256': 'd'*64}
        seeds.emit(manifest, dict(format=10, dose='ten', beforeControlClone=True, indexes='spoc,posc',
                   loader=loader, sampleSha256=self.pins['ten']['sample_sha256'], parsedStatements=3,
                   storedStatements=3, persistedValues=4, inlineValues=0, files=seeds.fingerprints(store)))
        with self.assertRaises(ValueError), self.trial('ten', loader=loader, seed_sha256='b'*64, floor=0):
            self.fail()
        with self.trial('ten', loader=loader, seed_sha256=seeds.sha(manifest), floor=0) as path:
            self.assertEqual(json.loads((path / 'handoff.json').read_text())['store'], 'verified-apfs-clone')
            (path / 'spoc-posc/store/values/data.mdb').write_bytes(b'changed')
        self.assertFalse(path.exists())
        self.assertEqual((store / 'values/data.mdb').read_bytes(), b'toy')
        with self.trial('ten') as path:
            self.assertFalse((path / 'spoc-posc').exists())

    def test_adjacency_requires_pinned_seed_and_reader(self):
        target = self.root / 'trial'
        profile = self.root / 'reader.json'
        seeds.emit(profile, {'schema': 0})
        args = [str(self.cache), str(target), 'one', '--verify-adjacency', str(profile)]
        with self.assertRaises(SystemExit):
            prepare._main(args + ['--fresh-import'], self.pins)
        loader = self.root / 'loader.json'
        seeds.emit(loader, {'jarSha256': '1' * 64})
        with self.assertRaisesRegex(ValueError, 'unsupported qualification profile'):
            prepare._main(args + ['--loader-pin', str(loader), '--seed-sha256', '2' * 64], self.pins)
        self.assertFalse(target.exists())

    def test_validation_reports_seed_and_runtime_bytes_separately(self):
        from verify_adjacency import _validation
        receipt = self.root / 'seed.json'
        seeds.emit(receipt, dict(validationAndCloneNs=9876, hashes={'one': {'bytes': 11}, 'two': {'bytes': 18}}))
        runtime = {self.root / 'a': b'abc', self.root / 'b': b'de'}
        for p, data in runtime.items():
            p.write_bytes(data)
        info = _validation(receipt, {p: seeds.sha(p) for p in runtime}, 109)
        self.assertEqual(dict(logicalBytes=29, validationAndCloneNs=9876), info['seed'])
        self.assertEqual(5, info['runtimeBytesPerCheck'])
        self.assertEqual(109, info['compileNs'])

    def test_posting_preparation_requires_explicit_boolean(self):
        from verify_adjacency import _posting_options
        flag = '-Drdf4j.lmdb.adjacency.lexicalCoverage=true'
        self.assertEqual([flag], _posting_options({'preparePostingExtension': True}))
        self.assertEqual([], _posting_options({'preparePostingExtension': False}))
        for value in (1, 'true', None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                _posting_options({'preparePostingExtension': value})

    def test_partial_postings_requires_preparation_and_explicit_boolean(self):
        from verify_adjacency import _posting_options
        for profile in ({'allowPartialPostings': True},
                        {'allowPartialPostings': 'true', 'preparePostingExtension': True}):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                _posting_options(profile)
        self.assertEqual(_posting_options({'preparePostingExtension': True}),
                         _posting_options({'preparePostingExtension': True, 'allowPartialPostings': True}))

    def test_unicode_postings_option_preserves_unspecified_reader_policy(self):
        from verify_adjacency import _posting_options
        self.assertEqual([], _posting_options({}))
        for option in (True, False):
            self.assertEqual(['-Drdf4j.lmdb.adjacency.unicodePostings=' + str(option).lower()],
                             _posting_options({'unicodePostings': option}))
        for value in (None, 0, 1, 'false', [], {}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'unicodePostings'):
                _posting_options({'unicodePostings': value})

    def test_reject_unsupported_explicit_posting_option(self):
        from verify_adjacency import _extract
        binary = io.BytesIO()
        prefix = 'org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore'
        with zipfile.ZipFile(binary, 'w') as jar:
            jar.writestr(prefix + '.class', b'rdf4j.lmdb.directAdjacency.snapshot.requireRestore')
            jar.writestr(prefix + '$IndexOps.class', b'Required LMDB adjacency checkpoint unavailable')
        boot = self.root / 'server.jar'
        with zipfile.ZipFile(boot, 'w') as archive:
            archive.writestr('BOOT-INF/lib/rdf4j-sail-lmdb-1.jar', binary.getvalue())
        with self.assertRaisesRegex(ValueError, 'unicodePostings'):
            _extract(boot, self.root, require_unicode_option=True)
        other = self.root / 'native'
        other.mkdir()
        with self.assertRaisesRegex(ValueError, 'nativeLexicalPostings'):
            _extract(boot, other, require_native_option=True)

    def test_reject_old_reader_and_incomplete_restore(self):
        from verify_adjacency import _coverage, _extract
        binary = io.BytesIO()
        with zipfile.ZipFile(binary, 'w') as jar:
            jar.writestr('org/eclipse/rdf4j/sail/lmdb/LmdbDirectAdjacencyStore.class', b'legacy')
        boot = self.root / 'server.jar'
        with zipfile.ZipFile(boot, 'w') as archive:
            archive.writestr('BOOT-INF/lib/rdf4j-sail-lmdb-1.jar', binary.getvalue())
        with self.assertRaisesRegex(ValueError, 'mandatory restore'):
            _extract(boot, self.root)
        log = self.root / 'restore.log'
        for state in ('building, lexicalPages=2/2', 'restored, lexicalPages=1/2', 'restored, lexicalPages=0/0'):
            log.write_text('Published in-memory adjacency structures: lexical=' + state)
            with self.assertRaises(ValueError):
                _coverage(log)
        log.write_text('Published in-memory adjacency structures: lexical=restored, lexicalPages=2/2')
        self.assertEqual(_coverage(log), 2)

    def test_session_checks_counts_processors_and_identity(self):
        from verify_adjacency import _session
        db, log = self.root / 'db', self.root / 'log'
        for key in ('triples/data.mdb', 'values/data.mdb', 'adjacency.snapshot', 'adjacency.snapshot.meta'):
            p = db / key
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b'fixture')
        row = ('Verified closed sample statements=3 restored=false processors=3 visits=6 '
               'readyNs=1 queryNs=2 writerWaitNs=3 closeNs=4 elapsedNs=10')
        log.write_text(row)
        observed = _session(db, log, 3, 3, False)
        self.assertEqual(observed['elapsedNs'], 10)
        self.assertEqual(observed['image']['adjacency.snapshot'], seeds.identity(db / 'adjacency.snapshot'))
        self.assertEqual(observed['native'][1], seeds.identity(db / 'triples/data.mdb')[:2])
        log.write_text(row.replace('restored=false', 'restored=true'))
        with self.assertRaises(ValueError):
            _session(db, log, 3, 3, False)
        for token in ('processors=3', 'visits=6', 'elapsedNs=10'):
            log.write_text(row.replace(token, token + '0'))
            with self.assertRaises(ValueError):
                _session(db, log, 3, 3, False)

    def test_companion_session_includes_all_immutable_bodies(self):
        from verify_adjacency import _session
        db, log = self.root / 'db', self.root / 'log'
        image = ('adjacency.snapshot', 'adjacency.snapshot.meta',
                 'adjacency.snapshot.postings', 'adjacency.snapshot.postings.meta')
        for key in ('triples/data.mdb', 'values/data.mdb', *image, 'adjacency.snapshot.redo'):
            p = db / key
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b'fixture')
        log.write_text('Verified closed sample statements=3 restored=true processors=3 visits=0 '
                       'readyNs=1 queryNs=2 writerWaitNs=3 closeNs=4 elapsedNs=10')
        observed = _session(db, log, 3, 3, True)
        self.assertEqual({key: seeds.identity(db / key) for key in image}, observed['image'])
        self.assertEqual(seeds.identity(db / 'adjacency.snapshot.redo'), observed['reference'])

    def test_cli_publishes_verified_handoff_only(self):
        target = self.root / 'trial'
        prepare._main([str(self.cache), str(target), 'one', '--fresh-import'], self.pins)
        self.assertEqual(json.loads((target / 'sample.json').read_text()), self.pins['one'])
        self.assertEqual({p.name for p in target.iterdir()}, {'sample.json', 'sample.nt.gz', 'handoff.json'})

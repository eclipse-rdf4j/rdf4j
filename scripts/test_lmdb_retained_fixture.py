# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Disposable synthetic fixtures. No JVM, external seed or permanent store."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_lmdb_fixture import RUN, Setup, capture, companion, sha


# A different owner process performs each call. The seed pins are passed independently.
OWNER = """
import json, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import lmdb_retained_fixture as retained
from lmdb_fixture import Seed
options = json.loads(sys.stdin.read())
options['seed'] = Seed(**options['seed'])
print(retained._run(**options, floor=64 << 20))
"""


@unittest.skipUnless(sys.platform == 'darwin', 'requires APFS and lsof')
class Retained(Setup):
    def setUp(self):
        super().setUp()
        self.path = self.work / 'managed'
        self.store = self.path / 'spoc-posc/store'
        self.receipt = self.path / 'closed.json'
        self.exe = Path(sys.executable).resolve()
        self.command = [str(self.exe), *companion('ok')[1:]]
        self.command[4] = self.reader(self.command[4])
        self.runtime = {str(self.exe): sha(self.exe)}

    @staticmethod
    def reader(script, *, proof='True'):
        return script.replace('with 0 replay bytes', 'with 0 replay bytes in 2 ms: '
            'projection=restored, lexical=restored, lexicalPages=2/2, replayBytes=0, '
            'projectionRepair=skipped, momentRepair=skipped, numericRepair=skipped') + """
if restore:
    print(f'Published in-memory adjacency structures: repository={db}, format=paged-csf, '
          f'snapshotRevision=0, appliedRevision=0, lexical=restored, lexicalPages=2/2, lexicalBytes=100')
if '-Drdf4j.lmdb.directAdjacency.snapshot.requireExistingPostings=true' in sys.argv and %s:
    print(f'Verified existing LMDB adjacency postings for {db} without extension')
""" % proof

    def options(self, name, pin=None):
        return dict(cache=str(self.cache), root=str(self.path), seed=vars(self.seed), command=self.command,
                    log=str(self.root / name), runtime=self.runtime, timeout=10,
                    create_log=str(self.root / 'build') if pin is None else None, expected_sha256=pin)

    def invoke(self, name, pin=None):
        case = subprocess.run([self.exe, '-I', '-B', '-c', OWNER, Path(__file__).resolve().parent],
                              input=json.dumps(self.options(name, pin)), text=True, capture_output=True, timeout=40)
        self.assertEqual(0, case.returncode, case.stderr)
        token = case.stdout.splitlines()[-1]
        self.assertEqual(token, sha(self.receipt))
        self.assertFalse(json.loads(self.receipt.read_text())['lastSealVerified'])
        return token

    def test_subsequent_owner_runs_only_required_restore(self):
        first = self.invoke('first')
        files = ('triples/data.mdb', 'values/data.mdb', 'adjacency.snapshot', 'adjacency.snapshot.postings')
        identities = [(self.store / name).stat().st_ino for name in files]
        self.assertNotEqual(identities[0], (self.source / files[0]).stat().st_ino)
        second = self.invoke('second', first)
        self.assertNotEqual(first, second)
        self.assertEqual(identities, [(self.store / name).stat().st_ino for name in files])
        self.assertEqual(0o700, self.path.stat().st_mode & 0o777)
        self.assertIn('pass3SourceVisits=6', (self.root / 'build').read_text())
        marker = f'Verified existing LMDB adjacency postings for {self.store} without extension'
        self.assertNotIn(marker, (self.root / 'build').read_text())
        for name in ('first', 'second'):
            text = (self.root / name).read_text()
            self.assertEqual(1, text.count(marker))
            self.assertEqual(1, text.count('pass3SourceVisits=0'))
            self.assertNotIn('Saved LMDB', text)
        self.assertEqual('values/data.mdb', (self.source / files[1]).read_text())

    def focused_reader(self, *, result="print('Verified focused LMDB test', sys.argv[-2])"):
        launcher = self.root / 'launcher'
        launcher.write_text(f'#!{self.exe} -I\n' + self.reader(companion('ok')[4]) + '\n' + result + '\n')
        launcher.chmod(0o700)
        jars = (self.root / 'checks.jar', self.root / 'reader.jar')
        for jar in jars:
            with zipfile.ZipFile(jar, 'w') as archive:
                archive.writestr('META-INF/MANIFEST.MF', 'Manifest-Version: 1.0\r\n\r\n')
        self.runtime.update((str(path), sha(path)) for path in (launcher, *jars))
        self.command = [str(launcher), '{snapshot}', '-cp', os.pathsep.join(map(str, jars)),
                        'example.Reader', '{selector}', '{store}']
        return ['LabelTest#first', 'LabelTest#second', 'other.JoinTest#check']

    def test_public_focused_mode_refuses_a_pinned_script(self):
        import lmdb_retained_fixture as retained
        checks = self.focused_reader()
        with self.assertRaisesRegex(ValueError, 'JDK'):
            retained.run(self.cache, self.path, self.seed, self.command, self.root / 'first',
                         runtime=self.runtime, timeout=10, create_log=self.root / 'build',
                         selector=checks[0], allowed_selectors=checks)
        self.assertFalse(self.path.exists())
        self.assertFalse((self.root / 'build').exists())

    def test_jar_index_must_reference_only_itself(self):
        checks = self.focused_reader()
        jar = self.root / 'checks.jar'
        for name in ('other.jar', 'checks.jar'):
            with zipfile.ZipFile(jar, 'w') as archive:
                archive.writestr('META-INF/INDEX.LIST', f'JarIndex-Version: 1.0\n\n{name}\nexample\n')
            self.runtime[str(jar)] = sha(jar)
            if name != jar.name:
                with self.assertRaisesRegex(ValueError, 'implicit classpath'):
                    self.local('wrong', selector=checks[0], allowed_selectors=checks)
                self.assertFalse(self.path.exists())
        self.local('first', selector=checks[0], allowed_selectors=checks)

    def test_three_pinned_checks_reuse_one_pair(self):
        checks = self.focused_reader()
        pin = None
        for i, selector in enumerate(checks):
            name = f'check-{i}'
            pin = self.local(name, pin, selector=selector, allowed_selectors=checks)
            receipt = json.loads(self.receipt.read_text())
            self.assertEqual(selector, receipt['selector'])
            if not i:
                identity = receipt['settings'], (self.store / 'triples/data.mdb').stat().st_ino
            self.assertEqual(identity, (receipt['settings'], (self.store / 'triples/data.mdb').stat().st_ino))
            text = (self.root / name).read_text()
            self.assertEqual(1, text.count('pass3SourceVisits=0'))
            self.assertEqual(1, text.count('without extension'))
            self.assertEqual(1, text.count('Verified focused LMDB test ' + selector))
        build = (self.root / 'build').read_text()
        self.assertEqual(1, build.count('pass3SourceVisits=6'))
        self.assertIn('Verified focused LMDB test ' + checks[0], build)

    def test_unproven_check_cannot_publish_a_receipt(self):
        checks = self.focused_reader(result="print('Verified focused LMDB test LabelTest#first')")
        pin = self.local('first', selector=checks[0], allowed_selectors=checks)
        with self.assertRaisesRegex(ValueError, 'focused test'):
            self.local('wrong', pin, selector=checks[1], allowed_selectors=checks)
        self.assertFalse(self.receipt.exists())
        self.assertEqual(pin, sha(self.path / 'claimed.json'))

    def test_focused_contract_is_fixed_before_claim(self):
        checks = self.focused_reader()
        args = dict(selector=checks[0], allowed_selectors=checks)
        pin = self.local('first', **args)
        for edit in (dict(selector='OtherTest#check'), dict(allowed_selectors=checks[:2]),
                     dict(selector='Test#*', allowed_selectors=checks + ['Test#*']),
                     dict(command=self.command[:1] + ['-Dchanged=true'] + self.command[1:]),
                     dict(command=self.command[:-2] + ['{selector}', '{selector}', '{store}']),
                     dict(runtime={p: h for p, h in self.runtime.items() if not p.endswith('/checks.jar')})):
            with self.subTest(edit=edit), self.assertRaises(ValueError):
                self.local('wrong', pin, **{**args, **edit})
        (self.root / 'reader.jar').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'runtime mismatch'):
            self.local('wrong', pin, **args)
        self.assertFalse((self.root / 'wrong').exists())
        self.assertEqual(pin, sha(self.receipt))

    def test_implicit_classpath_is_refused_before_creating(self):
        checks = self.focused_reader()
        reader = self.root / 'reader.jar'
        with zipfile.ZipFile(reader, 'w') as archive:
            archive.writestr('META-INF/MANIFEST.MF', 'Manifest-Version: 1.0\r\nClass-Path: unsigned.jar\r\n\r\n')
        self.runtime[str(reader)] = sha(reader)
        with self.assertRaisesRegex(ValueError, 'implicit classpath'):
            self.local('first', selector=checks[0], allowed_selectors=checks)
        self.assertFalse(self.path.exists())
        self.assertFalse((self.root / 'build').exists())

    def test_ambiguous_or_absent_check_discards_only_the_new_pair(self):
        for i, reported in enumerate(('if restore:', 'if not restore:', 'for _ in range(2):')):
            with self.subTest(reported=reported):
                output = reported + "\n    print('Verified focused LMDB test', sys.argv[-2])"
                checks = self.focused_reader(result=output)
                with self.assertRaisesRegex(ValueError, 'focused test'):
                    self.local('check' + str(i), selector=checks[0], allowed_selectors=checks,
                               create_log=str(self.root / f'build-{i}'))
                self.assertFalse(self.path.exists())
                self.assertTrue(self.source.is_dir())

    def test_complete_pages_do_not_prove_posting_admission(self):
        # This reader restores every lexical page and the companion, but ignores
        # strict admission. It can decline one owner without doing any repair.
        self.command[4] = self.reader(companion('ok')[4], proof='False')
        with self.assertRaisesRegex(ValueError, 'posting admission'):
            self.local('refused')
        self.assertFalse(self.path.exists())

    def test_primary_only_restore_does_not_require_a_companion(self):
        self.command[4] = self.reader(RUN)
        pin = self.local('primary')
        self.assertNotEqual(pin, self.local('again', pin))
        self.assertFalse((self.store / 'adjacency.snapshot.postings').exists())
        self.assertNotIn('Verified existing LMDB', (self.root / 'again').read_text())

    def test_lost_posting_proof_withholds_the_next_pin(self):
        self.command[4] = self.reader(companion('ok')[4], proof="not (db.parents[1] / 'claimed.json').exists()")
        pin = self.local('first')
        with self.assertRaisesRegex(ValueError, 'posting admission'):
            self.local('no-proof', pin)
        self.assertTrue((self.path / 'claimed.json').exists())
        self.assertFalse(self.receipt.exists())

    def test_caller_cannot_override_companion_validation(self):
        self.command.insert(-1, '-Drdf4j.lmdb.directAdjacency.snapshot.requireExistingPostings=false')
        with self.assertRaisesRegex(ValueError, 'requireExistingPostings'):
            self.local('override')
        self.assertFalse(self.path.exists())
        self.assertFalse((self.root / 'build').exists())

    def local(self, name, pin=None, **updates):
        import lmdb_retained_fixture as retained
        options = self.options(name, pin)
        options.update(seed=self.seed, floor=64 << 20)
        options.update(updates)
        return retained._run(**options)

    def test_no_implicit_creation_or_replacement(self):
        import lmdb_retained_fixture as retained
        with self.assertRaises(ValueError):
            self.local('neither', create_log=None)
        with self.assertRaisesRegex(ValueError, 'disk floor'):
            self.local('space', floor=shutil.disk_usage(self.work).total)
        self.assertEqual(256 << 30, retained.fixtures._FLOOR)
        self.assertFalse(self.path.exists())
        self.path.mkdir()
        other = self.path / 'unrelated'
        other.touch()
        with self.assertRaises(FileExistsError):
            self.local('again')
        self.assertTrue(other.exists())

    def test_rejects_runtime_command_pin_or_lock_changes_before_launch(self):
        import fcntl
        pin = self.local('first')
        with self.assertRaisesRegex(ValueError, 'wrong retained receipt'):
            self.local('wrong', '9' * 64)
        with self.assertRaisesRegex(ValueError, 'incompatible'):
            self.local('wrong', pin, command=self.command + ['different'])
        with self.assertRaisesRegex(ValueError, 'runtime mismatch'):
            self.local('wrong', pin, runtime={str(self.exe): '0' * 64})
        with self.assertRaisesRegex(ValueError, 'foreground command'):
            self.local('wrong', pin, command=' '.join(self.command))
        fd = os.open(self.path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            with self.assertRaises(BlockingIOError):
                self.local('wrong', pin)
        finally:
            os.close(fd)
        with (self.store / 'values/data.mdb').open('rb'), self.assertRaisesRegex(ValueError, 'in use'):
            self.local('wrong', pin)
        self.assertFalse((self.root / 'wrong').exists())
        self.assertEqual(pin, sha(self.receipt))
        self.assertNotEqual(pin, self.local('accepted', pin))

    def test_unavailable_executable_keeps_verified_receipt(self):
        reader = self.root / 'reader'
        reader.write_text(f'#!{self.exe}\nimport os, sys\nos.execv(sys.executable, [sys.executable, *sys.argv[1:]])\n')
        reader.chmod(0o700)
        self.command[0] = str(reader)
        self.runtime[str(reader)] = sha(reader)
        pin = self.invoke('first')
        reader.chmod(0o600)
        with self.assertRaises((ValueError, PermissionError)):
            self.local('unavailable', pin)
        self.assertTrue(self.receipt.is_file())
        self.assertEqual(pin, sha(self.receipt))
        self.assertFalse((self.path / 'claimed.json').exists())
        self.assertFalse((self.root / 'unavailable').exists())
        reader.chmod(0o700)
        self.invoke('available', pin)

    def test_signal_during_inventory_does_not_claim_a_closed_pair(self):
        pin = self.invoke('first')
        self.assertEqual(0, self.interrupt_owner('interrupted', self.store / 'values/data.mdb', pin=pin))
        self.assertFalse((self.root / 'interrupted').exists())
        self.assertTrue(self.receipt.is_file())
        self.assertEqual(pin, sha(self.receipt))
        self.assertFalse((self.path / 'claimed.json').exists())
        self.invoke('verified', pin)

    def interrupt_owner(self, name, path, *, pin=None, after_receipt=False):
        # Interrupt the owner at a real I/O boundary. Record launch attempts
        # separately because a cancelled child may die before writing its log.
        barrier = """
import os, signal, sys
watch = {sys.argv[2]}
def interrupt(event, args):
    if event == 'subprocess.Popen' and args[1][-1] == sys.argv[4]:
        print('reader launch', file=sys.stderr)
    if event == 'open' and args[0] in watch and (not sys.argv[3] or os.path.exists(sys.argv[3])):
        watch.clear()
        os.kill(os.getpid(), signal.SIGTERM)
sys.addaudithook(interrupt)
"""
        result = subprocess.run([self.exe, '-I', '-B', '-c', barrier + OWNER, Path(__file__).resolve().parent,
                                 path, self.receipt if after_receipt else '', self.store],
                                input=json.dumps(self.options(name, pin)),
                                text=True, capture_output=True, timeout=40)
        self.assertEqual(143, result.returncode, result.stderr)
        return result.stderr.count('reader launch')

    def test_signal_opening_new_root_discards_only_the_owned_directory(self):
        self.assertEqual(0, self.interrupt_owner('initial', self.path))
        self.assertFalse(self.path.exists())
        self.assertTrue(self.source.is_dir())

    def test_signal_publishing_first_receipt_discards_new_trial(self):
        self.assertEqual(2, self.interrupt_owner('initial', self.receipt))
        self.assertFalse(self.path.exists())
        self.assertEqual('values/data.mdb', (self.source / 'values/data.mdb').read_text())

    def test_signal_verifying_claim_never_launches_reader(self):
        pin = self.invoke('initial')
        claim = self.path / 'claimed.json'
        self.assertEqual(0, self.interrupt_owner('cancelled', claim, pin=pin))
        self.assertTrue(claim.is_file())
        self.assertEqual(pin, sha(claim))
        self.assertFalse(self.receipt.exists())

    def test_signal_publishing_repeat_preserves_prior_claim(self):
        pin = self.invoke('initial')
        claim = self.path / 'claimed.json'
        self.assertEqual(1, self.interrupt_owner('cancelled', claim, pin=pin, after_receipt=True))
        self.assertTrue(claim.is_file())
        self.assertEqual(pin, sha(claim))
        with self.assertRaisesRegex(ValueError, 'incomplete retained'):
            self.local('again', pin)

    def test_replaced_claim_is_preserved_and_cannot_publish_a_pin(self):
        self.command[4] += """
claim = db.parents[1] / 'claimed.json'
if restore and claim.exists():
    claim.rename(claim.with_suffix('.original'))
    claim.write_text('foreign')
"""
        pin = self.local('first')
        with self.assertRaisesRegex(ValueError, 'claim'):
            self.local('changed', pin)
        self.assertFalse(self.receipt.exists())
        self.assertEqual('foreign', (self.path / 'claimed.json').read_text())
        self.assertEqual(pin, sha(self.path / 'claimed.original'))

    def test_seed_and_retained_provenance_are_checked(self):
        pin = self.local('first')
        source = self.source / 'values/data.mdb'
        old = source.read_bytes()
        source.write_bytes(b'x' * len(old))
        with self.assertRaisesRegex(ValueError, 'seed contents changed'):
            self.local('wrong', pin)
        source.write_bytes(old)
        (self.path / 'one-load/load.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'retained pair changed'):
            self.local('wrong', pin)
        self.assertFalse((self.root / 'wrong').exists())
        self.assertEqual(pin, sha(self.receipt))

    def test_copied_native_file_is_refused(self):
        pin = self.local('first')
        data = self.store / 'values/data.mdb'
        backup = self.root / 'original'
        data.rename(backup)
        data.write_bytes(backup.read_bytes())
        with self.assertRaisesRegex(ValueError, 'retained pair changed'):
            self.local('wrong', pin)
        self.assertEqual(pin, sha(self.receipt))
        self.assertFalse((self.root / 'wrong').exists())

    def test_backdated_image_is_refused_before_launch(self):
        pin = self.local('first')
        image = self.store / 'adjacency.snapshot'
        before = image.stat()
        image.write_bytes(b'x' * before.st_size)
        os.utime(image, ns=(before.st_atime_ns, before.st_mtime_ns))
        with self.assertRaisesRegex(ValueError, 'retained pair changed'):
            self.local('wrong', pin)
        self.assertFalse((self.root / 'wrong').exists())
        self.assertEqual(pin, sha(self.receipt))

    def test_hidden_work_or_failed_owner_cannot_certify_reuse(self):
        # The same tiny reader misbehaves only after its first verified restore.
        self.command[4] = self.command[4].replace("action = sys.argv[1]",
            "action = 'scan' if (db / 'previous').exists() else 'ok'") + """
if restore:
    (db / 'previous').touch()
"""
        pin = self.local('first')
        with self.assertRaisesRegex(ValueError, 'base scan'):
            self.local('scan', pin)
        self.assertIn('pass3SourceVisits=6', (self.root / 'scan').read_text())
        self.assertFalse(self.receipt.exists())
        self.assertTrue(self.store.is_dir())
        with self.assertRaisesRegex(ValueError, 'incomplete retained'):
            self.local('third', pin)
        self.assertFalse((self.root / 'third').exists())

    def test_bulk_marker_can_refresh_on_close_but_not_between_opens(self):
        marker = '.lmdb-bulk-prepared'
        (self.source / marker).write_bytes(b'original')
        self.seed = capture(self.source)
        # PreparedBulkStore.refreshAfterCleanClose atomically replaces the marker on close.
        self.command[4] += '''
prepared = db / '.lmdb-bulk-prepared'
temporary = db / 'refresh'
temporary.write_bytes(prepared.read_bytes() + b'+')
temporary.replace(prepared)
'''
        first = self.invoke('first')
        self.assertEqual(b'original++', (self.store / marker).read_bytes())
        second = self.invoke('second', first)
        self.assertEqual(b'original+++', (self.store / marker).read_bytes())
        self.assertEqual(b'original', (self.source / marker).read_bytes())
        (self.store / marker).write_bytes(b'original')
        with self.assertRaisesRegex(ValueError, 'retained pair changed'):
            self.local('unexpected', second)
        self.assertFalse((self.root / 'unexpected').exists())
        self.assertEqual(second, sha(self.receipt))

    def test_prepared_seed_marker_cannot_disappear_on_close(self):
        marker = '.lmdb-bulk-prepared'
        (self.source / marker).write_bytes(b'original')
        self.seed = capture(self.source)
        self.command[4] += '''
if restore:
    (db / '.lmdb-bulk-prepared').unlink()
'''
        with self.assertRaisesRegex(ValueError, 'provenance changed'):
            self.local('first')
        self.assertFalse(self.path.exists())
        self.assertEqual(b'original', (self.source / marker).read_bytes())

    def test_failed_creation_cleans_only_owned_files(self):
        self.command[5] = 'fail'
        with self.assertRaises(subprocess.CalledProcessError):
            self.local('fail')
        self.assertFalse(self.path.exists())
        self.assertTrue(self.source.is_dir())

    def test_creation_without_verified_private_ownership_is_not_retired(self):
        old = os.umask(0o200)
        try:
            with self.assertRaisesRegex(ValueError, 'private owned'):
                self.local('denied')
        finally:
            os.umask(old)
        self.assertTrue(self.path.is_dir())

    def test_initial_restore_cannot_hide_derived_work(self):
        original = self.command[4]
        for index, (old, new) in enumerate((('projectionRepair=skipped', 'projectionRepair=rebuilt'),
                                             ('numericRepair=skipped', 'numericRepair=refused'),
                                             ('lexical=restored', 'lexical=pending'),
                                             ('lexical=restored', 'lexical=restored-partial'),
                                             ('lexicalPages=2/2', 'lexicalPages=1/2'))):
            with self.subTest(extra=new):
                self.command[4] = original.replace(old, new)
                self.path = self.work / ('unavailable' + str(index))
                with self.assertRaisesRegex(ValueError, 'restore'):
                    self.local('check' + str(index), create_log=self.root / ('build' + str(index)))
                self.assertFalse(self.path.exists())

    def test_reader_cannot_reseal_mutated_provenance(self):
        self.command[4] += """
if restore:
    (db.parents[1] / 'one-load/seed.json').write_text('changed')
"""
        with self.assertRaisesRegex(ValueError, 'provenance'):
            self.local('mutated')
        self.assertFalse(self.path.exists())

    def test_config_drift_during_reopen_withholds_the_next_pin(self):
        self.command[4] += """
if restore:
    marker = db.parent / 'previous'
    if marker.exists():
        (db / 'config.ttl').write_text('different configuration')
    marker.touch()
"""
        pin = self.local('first')
        with self.assertRaisesRegex(ValueError, 'provenance'):
            self.local('changed', pin)
        self.assertFalse(self.receipt.exists())
        self.assertEqual(pin, sha(self.path / 'claimed.json'))


if __name__ == '__main__':
    unittest.main()

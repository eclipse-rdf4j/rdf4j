# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Disposable classpath checks. No workspace, Java process or sample is opened."""
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

import verify_adjacency as verify


PACKAGE = 'org/eclipse/rdf4j/sail/lmdb/'
STORE = PACKAGE + 'LmdbDirectAdjacencyStore'
MAIN = STORE + '.class'
OPS = STORE + '$IndexOps.class'
HEADER = bytes.fromhex('cafebabe00000045')
MANIFEST = 'META-INF/MANIFEST.MF'
PROPERTIES = 'maven-config.properties'
SERVICE = 'META-INF/services/org.eclipse.rdf4j.sail.config.SailFactory'
MODULE = 'rdf4j-sail-lmdb-1.jar'
SOURCE = 'core/sail/lmdb/src/main/java/' + STORE + '.java'


def jar(pairs):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as archive:
        for name, content in pairs:
            archive.writestr(name, content)
    return out.getvalue()


def sha(data):
    return hashlib.sha256(data).hexdigest()


class VerifiedReaderTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.build = self.root / 'build'
        self.output = self.build / 'classes'
        self.compiler = self.build / 'maven-status/maven-compiler-plugin/compile/default-compile'
        self.compiler.mkdir(parents=True)
        self.resources = {
            MANIFEST: b'Manifest-Version: 1.0\r\nBuild-Jdk-Spec: 27\r\nJava-Version: 25\r\n'
                      b'Implementation-Build-Date: yesterday\r\n\r\n',
            PROPERTIES: b'formatter.skip=false\n',
            SERVICE: b'reader\n',
        }
        self.original = {**self.resources, MAIN: HEADER + b'old', STORE + '$Deleted.class': HEADER}
        self.updated = {
            MAIN: HEADER + b'rdf4j.lmdb.directAdjacency.snapshot.requireRestore',
            OPS: HEADER + b'Required LMDB adjacency checkpoint unavailable',
        }
        self.current = {**self.resources, **self.updated, PROPERTIES: b'private=not-for-export\n',
                        MANIFEST: self.resources[MANIFEST].replace(b'yesterday', b'today')}
        for name, content in self.current.items():
            if name != MANIFEST:
                path = self.output / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
        self.write_jar()
        (self.compiler / 'inputFiles.lst').write_text(str(self.root / SOURCE) + '\n')
        (self.compiler / 'createdFiles.lst').write_text('\n'.join(self.updated) + '\n')
        self.digest = sha(''.join(f'{sha(v)}  {k}\n' for k, v in sorted(self.updated.items())).encode())
        self.pins = dict(workspace='local', run='20261227T041103.505899Z-73530-8dc2362f',
                         receiptSha256='3' * 64, classesSha256=self.digest, commit='1' * 40, bootCommit='2' * 40)
        self.profile = dict(schema=2, verifiedLmdb=self.pins, bootSha256='4' * 64)

    def write_jar(self):
        (self.build / MODULE).write_bytes(jar(self.current.items()))

    def extract(self, other=None):
        entries = [('a.jar', jar([('a.class', b'a')])),
                   (MODULE, jar(self.original.items())),
                   ('b.jar', jar(other or [('b.class', b'b')]))]
        boot = self.root / 'boot.jar'
        boot.write_bytes(jar([('BOOT-INF/lib/' + k, v) for k, v in entries]))
        folder = self.root / 'private'
        folder.mkdir()

        def checked(base):
            import verified_reader
            return verified_reader.checked_classes(self.root, self.build, {SOURCE: sha(b'x')}, base, self.digest)

        paths = verify._extract(boot, folder, replacement=checked)
        self.assertEqual([p.name for p in paths], [a for a, _ in entries])
        self.assertEqual(paths[0].read_bytes(), entries[0][1])
        self.assertEqual(paths[2].read_bytes(), entries[2][1])
        return paths

    def test_never_silently_runs_base_when_replacement_requested(self):
        with self.assertRaisesRegex(ValueError, 'verifiedLmdb'):
            verify._posting_options(dict(schema=1, verifiedLmdb={}))

    def test_replaces_exact_class_set_and_checks_effective_capabilities(self):
        paths = self.extract()
        with zipfile.ZipFile(paths[1]) as module:
            entries = {n: module.read(n) for n in module.namelist() if not n.endswith('/')}
        self.assertEqual({**self.resources, **self.updated}, entries)
        self.assertNotIn(b'not-for-export', b''.join(entries.values()))

    def test_classlist_pin_required(self):
        self.digest = '0' * 64
        with self.assertRaisesRegex(ValueError, 'class list'):
            self.extract()

    def test_rejects_stale_output(self):
        (self.output / MAIN).write_bytes(HEADER + b'old')
        with self.assertRaisesRegex(ValueError, 'compiled'):
            self.extract()

    def test_missing_source(self):
        (self.compiler / 'inputFiles.lst').write_text('lost\n')
        with self.assertRaisesRegex(ValueError, 'source'):
            self.extract()

    def test_rejects_competing_class(self):
        with self.assertRaisesRegex(ValueError, 'competing'):
            self.extract([(MAIN, HEADER)])

    def test_rejects_resource_change(self):
        self.current[SERVICE] = b'different'
        self.write_jar()
        with self.assertRaisesRegex(ValueError, 'resource'):
            self.extract()

    def test_rejects_duplicate(self):
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', message='Duplicate name:')
            (self.build / MODULE).write_bytes(jar([*self.current.items(), (MAIN, HEADER)]))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.extract()

    def test_profile_authority_and_preset(self):
        base = dict(jvmPreset='521n', processors=16, heapMiB=16384, adjacencyMiB=92160,
                    unicodePostings=True, preparePostingExtension=True, benchmarkMixedLexical=True)
        self.assertEqual(verify._jvm_options(base), verify._jvm_options(dict(base, **self.profile)))
        for key in self.pins:
            for bad in (None, True, '../'):
                with self.subTest(key=key, value=bad), self.assertRaisesRegex(ValueError, 'verifiedLmdb'):
                    verify._posting_options(dict(self.profile, verifiedLmdb=dict(self.pins, **{key: bad})))
        for bad in ({}, None, dict(self.pins, arbitraryJar='/other'), dict(self.pins, jvmArgs=[])):
            with self.subTest(value=bad), self.assertRaisesRegex(ValueError, 'verifiedLmdb'):
                verify._posting_options(dict(self.profile, verifiedLmdb=bad))
        with self.assertRaisesRegex(ValueError, 'verifiedLmdb'):
            verify._posting_options(dict(schema=2))

    def test_manifest_and_untrusted_entries(self):
        import verified_reader
        path = self.build / MODULE
        for line in [b'Sealed: true', b'Multi-Release: true', b'Class-Path: ../other.jar']:
            files = dict(self.current)
            files[MANIFEST] += line + b'\r\n'
            path.write_bytes(jar(files.items()))
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, 'manifest'):
                verified_reader._files(path)
        for name in ['../bad', 'META-INF/SIG.SF', 'META-INF/versions/25/A.class', '/other', 'dir\\file']:
            path.write_bytes(jar([*self.current.items(), (name, b'')]))
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'unsafe'):
                verified_reader._files(path)

    def test_rejects_wrong_release_and_property_usage(self):
        import verified_reader
        base = self.root / MODULE
        base.write_bytes(jar(self.original.items()))
        for changed in [HEADER[:-1] + b'F', HEADER + PROPERTIES.encode()]:
            self.current[MAIN] = changed
            self.write_jar()
            with self.subTest(data=changed), self.assertRaisesRegex(ValueError, 'unsupported production class'):
                verified_reader.checked_classes(self.root, self.build, {SOURCE: sha(b'x')}, base, self.digest)

    def test_unlisted_stale_output_refused(self):
        (self.output / (STORE + '$Deleted.class')).write_bytes(HEADER)
        with self.assertRaisesRegex(ValueError, 'stale'):
            self.extract()

    def test_provenance_tracks_order_and_final_effective_bytes(self):
        import verified_reader
        paths = self.extract()
        runtime = {p: sha(p.read_bytes()) for p in paths}
        reader, report = verified_reader.evidence(self.profile, paths, runtime, [], self.root)
        expected = sha(''.join(f'{runtime[p]}  {p.name}\n' for p in paths).encode())
        self.assertEqual(expected, reader)
        self.assertNotEqual(reader, self.profile['bootSha256'])
        self.assertEqual(report['moduleSha256'], runtime[paths[1]])
        self.assertNotIn('workspace', report)
        with self.assertRaisesRegex(ValueError, 'probe'):
            verified_reader.evidence(self.profile, paths, runtime, [self.root / MAIN], self.root)
        paths[0].write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'classpath'):
            verified_reader.evidence(self.profile, paths, runtime, [], self.root)

    def test_actual_dependency_and_configuration_boundaries(self):
        import verified_reader
        for path in [SOURCE, 'core/sail/lmdb/src/test/java/Probe.java', 'docs/guide.md']:
            self.assertTrue(verified_reader._reviewed(path), path)
        for path in ['core/sail/lmdb/pom.xml', 'core/model/src/main/java/A.java', 'pom.xml',
                     'core/sail/lmdb/src/main/resources/key', 'scripts/manage-sparql-ast.py', '.mvn/maven.config']:
            self.assertFalse(verified_reader._reviewed(path), path)

    def test_rejects_duplicate_probe_definition(self):
        import verified_reader
        name = PACKAGE + 'SampleMixed.class'
        paths = self.extract()
        with zipfile.ZipFile(paths[1], 'a') as archive:
            archive.writestr(name, HEADER)
        runtime = {p: sha(p.read_bytes()) for p in paths}
        with self.assertRaisesRegex(ValueError, 'probe'):
            verified_reader.evidence(self.profile, paths, runtime, [self.root / name], self.root)

    def test_pin_command_never_selects_a_run_implicitly(self):
        command = [sys.executable, '-B', str(Path(__file__).with_name('verified_reader.py')),
                   '--workspace', 'example', '--commit', '1' * 40, '--boot-commit', '2' * 40]
        result = subprocess.run(command, cwd=self.root, text=True, capture_output=True)
        self.assertEqual(2, result.returncode)
        self.assertIn('--run', result.stderr)
        self.assertEqual('', result.stdout)

    def test_pin_request_binds_explicit_revisions_and_raw_receipt(self):
        import verified_reader
        receipt = self.root / '.mvnf/workspaces/local/verified-install.json'
        receipt.parent.mkdir(parents=True)
        receipt.write_bytes(b'{"private":"do not publish"}\n')
        ids = {k: self.pins[k] for k in ('workspace', 'run', 'commit', 'bootCommit')}
        expected = dict(ids, receiptSha256=sha(receipt.read_bytes()), classesSha256=self.digest)
        request = verified_reader._pin_request(self.root, ids)
        self.assertNotIn('classesSha256', request)
        self.assertEqual(expected, dict(request, classesSha256=self.digest))
        for key in ids:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verified_reader._pin_request(self.root, dict(ids, **{key: '../other'}))

    def test_proposed_class_digest_matches_reader_and_refuses_stale_bytes(self):
        import verified_reader
        inputs = {SOURCE: sha(b'x')}
        build = self.root / 'rdf4j-sail-lmdb' / '1'
        build.parent.mkdir()
        self.build.rename(build)
        request = {k: v for k, v in self.pins.items() if k != 'classesSha256'}
        self.assertEqual(self.updated, verified_reader._inspect_jar(self.root, build, inputs, request))
        self.assertEqual(self.pins, request)
        self.assertEqual(request, verified_reader.profile(dict(schema=2, verifiedLmdb=request)))
        (build / 'classes' / MAIN).write_bytes(b'backdated')
        with self.assertRaisesRegex(ValueError, 'compiled'):
            verified_reader._inspect_jar(self.root, build, inputs, request)

    def test_changed_dependency_cannot_become_the_initial_runtime_pin(self):
        boot = self.root / 'boot.jar'
        service = 'META-INF/services/Example'
        boot.write_bytes(jar([('BOOT-INF/lib/a.jar', jar([(service, b'old')])),
                              ('BOOT-INF/lib/' + MODULE, jar(self.original.items()))]))
        scratch = self.root / 'private'
        scratch.mkdir()

        def validate(base):
            import verified_reader
            classes = verified_reader.checked_classes(self.root, self.build, {SOURCE: sha(b'x')}, base, self.digest)
            (scratch / 'a.jar').write_bytes(jar([(service, b'new')]))
            return classes

        with self.assertRaisesRegex(ValueError, 'classpath changed'):
            verify._extract(boot, scratch, replacement=validate)

    def test_extract_binds_overlay_and_dependency_before_returning_the_classpath(self):
        import verified_reader
        boot = self.root / 'boot.jar'
        dependency = jar([('service', b'approved')])
        boot.write_bytes(jar([('BOOT-INF/lib/a.jar', dependency),
                              ('BOOT-INF/lib/' + MODULE, jar(self.original.items()))]))
        runtime = {boot: sha(boot.read_bytes())}
        paths = verify._extract(boot, self.root, replacement=lambda base: self.updated, runtime=runtime)
        self.assertEqual(sha(dependency), runtime[paths[0]])
        self.assertEqual(sha(paths[1].read_bytes()), runtime[paths[1]])
        self.assertNotEqual(sha(jar(self.original.items())), runtime[paths[1]])
        paths[1].write_bytes(jar(self.original.items()))
        with self.assertRaisesRegex(ValueError, 'classpath'):
            verified_reader.evidence(self.profile, paths, runtime, [], self.root)

    def test_boot_drift_during_replacement_is_refused_before_probe_compilation(self):
        boot = self.root / 'boot.jar'
        boot.write_bytes(jar([('BOOT-INF/lib/' + MODULE, jar(self.original.items()))]))
        runtime = {boot: sha(boot.read_bytes())}

        def validate(base):
            boot.write_bytes(b'changed')
            return self.updated

        with self.assertRaisesRegex(ValueError, 'reader changed'):
            verify._extract(boot, self.root, replacement=validate, runtime=runtime)
        self.assertEqual({boot}, set(runtime))

    def test_original_reader_records_only_archive_bytes(self):
        boot = self.root / 'boot.jar'
        original = jar({**self.resources, **self.updated}.items())
        boot.write_bytes(jar([('BOOT-INF/lib/' + MODULE, original)]))
        runtime = {boot: sha(boot.read_bytes())}
        paths = verify._extract(boot, self.root, runtime=runtime)
        self.assertEqual([self.root / MODULE], paths)
        self.assertEqual(original, paths[0].read_bytes())
        self.assertEqual(sha(original), runtime[paths[0]])

    def test_matching_jar_and_classes_from_another_compile_still_need_new_pins(self):
        data = self.current[MAIN].replace(b'requireRestore', b'anotherCompile')
        self.current[MAIN] = data
        (self.output / MAIN).write_bytes(data)
        self.write_jar()
        with self.assertRaisesRegex(ValueError, 'class list'):
            self.extract()

    def test_java_test_changes_do_not_change_reader_inputs(self):
        import verified_reader
        test = 'core/sail/lmdb/src/test/java/Old.java'
        fixed = {'core/sail/lmdb/pom.xml', SOURCE, 'core/sail/lmdb/src/test/resources/mode'}
        tree = fixed | {test}
        for tests in ({test}, set(), {test.replace('Old', 'New')}):
            with self.subTest(tests=tests):
                self.assertEqual(sorted(fixed), verified_reader._source_names(tree, fixed | tests))

    def test_missing_production_test_resource_or_dependency_is_not_a_test_edit(self):
        import verified_reader
        tree = {'core/sail/lmdb/pom.xml', SOURCE, 'core/sail/lmdb/src/test/resources/Probe.java',
                'core/sail/lmdb/src/test/java/fixture.txt', 'core/sail/lmdb/src/main/resources/mode',
                'core/model/pom.xml', 'core/model/src/test/java/DependencyTest.java'}
        for path in tree:
            if '/src/' in path:
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'production sources|tracked source'):
                    verified_reader._source_names(tree, tree - {path})
        with self.assertRaisesRegex(ValueError, 'untracked build input'):
            verified_reader._source_names(tree, tree | {'core/model/src/test/java/NewTest.java'})

    def test_compiled_output_deletion_is_still_refused(self):
        (self.output / OPS).unlink()
        with self.assertRaisesRegex(ValueError, 'stale compiled classes'):
            self.extract()

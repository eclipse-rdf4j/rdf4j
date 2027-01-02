# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Synthetic probes only. No JDK or sample required."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

import verify_adjacency as verify


class SampleJvmTest(unittest.TestCase):
    def test_native_postings_are_independent_of_legacy_preset(self):
        plan = dict(heapMiB=32768, processors=16, preparePostingExtension=True, unicodePostings=True)
        flag = '-Drdf4j.lmdb.adjacency.nativeLexicalPostings='
        original = verify._jvm_options(plan)
        self.assertFalse(any(arg.startswith(flag) for arg in original))
        for value in (True, False):
            actual = verify._jvm_options(dict(plan, nativeLexicalPostings=value))
            self.assertEqual(actual.count(flag + str(value).lower()), 1)
            self.assertEqual([arg for arg in actual if not arg.startswith(flag)], original)
        for value in (1, None, 'true', ['false']):
            with self.assertRaisesRegex(ValueError, 'nativeLexicalPostings'):
                verify._jvm_options(dict(plan, nativeLexicalPostings=value))
        with self.assertRaisesRegex(ValueError, '521n'):
            verify._jvm_options(dict(self.plan, nativeLexicalPostings=False))

    def setUp(self):
        self.plan = dict(jvmPreset='521n', processors=16, heapMiB=16384, adjacencyMiB=92160,
                         unicodePostings=True, preparePostingExtension=True, benchmarkMixedLexical=True)

    def test_selector_rejects_unknown_policy(self):
        for value in ('521m', '521n ', '', 521, False, None, ['521n'], {'name': '521n'}):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'jvmPreset'):
                verify._posting_options(dict(self.plan, jvmPreset=value))

    def test_conflicting_options_do_not_fall_back(self):
        for name, bad in dict(processors=8, heapMiB=8192, adjacencyMiB=4096, unicodePostings=False,
                              preparePostingExtension=False, benchmarkMixedLexical=False).items():
            for replacement in (bad, None):
                plan = self.plan.copy()
                if replacement is None:
                    del plan[name]
                else:
                    plan[name] = replacement
                with self.subTest(name=name, value=replacement), self.assertRaises(ValueError):
                    verify._jvm_options(plan)
        for name in ('jvmArgs', 'javaOpts', 'extraFlags'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify._jvm_options(dict(self.plan, **{name: ['-Dsomething=unknown']}))

    def test_reproduces_both_archived_521n_commands(self):
        # SHA-256 of the two archived argument lists between java and -cp, one per line,
        # replacing only the private reader directory with {reader} and keeping {snapshot}.
        expected = '13177bce0513e3f8e075b659af031d8b15e326615ba9e26c844bd6d1ca8aae4a'
        for partial in (False, True):
            args = verify._jvm_options(dict(self.plan, allowPartialPostings=partial))
            self.assertEqual(1, args.count('{snapshot}'))
            self.assertFalse(any('.snapshot.requireRestore' in x or '.snapshot.enabled=' in x for x in args))
            self.assertEqual(expected, hashlib.sha256(('\n'.join(args) + '\n').encode()).hexdigest())
            self.assertEqual(args, verify._jvm_options(dict(self.plan, allowPartialPostings=partial, diskFloorGiB=100)))

    def test_unspecified_preset_keeps_exact_old_arguments(self):
        prefix = ['-Xmx4096m', '-XX:ActiveProcessorCount=2', '--enable-native-access=ALL-UNNAMED']
        suffix = ['-Djava.io.tmpdir={reader}', '{snapshot}']
        self.assertEqual(prefix + suffix, verify._jvm_options(dict(heapMiB=4096)))
        optional = ['-Drdf4j.lmdb.adjacency.lexicalCoverage=true', '-Drdf4j.lmdb.adjacency.unicodePostings=false']
        plan = dict(heapMiB=4096, preparePostingExtension=True, benchmarkMixedLexical=True, unicodePostings=False)
        self.assertEqual(prefix + optional + suffix, verify._jvm_options(plan))

    def test_named_runtime_requires_java_27_and_vector_module(self):
        release = 'JAVA_VERSION="27.0.1.1.1"\nMODULES="java.base jdk.incubator.vector"\n'
        verify._check_521n_release(release)
        for data in (release.replace('27.', '26.'), release.replace('27.', '270.'),
                     release.replace('.vector', '.vectorExtra'), release.replace(' jdk.incubator.vector', '')):
            with self.subTest(release=data), self.assertRaises(ValueError):
                verify._check_521n_release(data)


class ProbeCompilationTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.seed = self.root / 'inputs'
        self.seed.mkdir()
        self.jdk = self.root / 'jdk'
        for name in ('release', 'bin/java', 'lib/modules', 'lib/ct.sym',
                     'lib/server/libjvm.dylib', 'lib/server/libjvm.so'):
            path = self.jdk / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(name.encode())
        self.compiler = self.jdk / 'bin/javac'
        self.runs = self.jdk / 'calls'
        self.compiler.write_text(f'#!{sys.executable}\n' + """
from pathlib import Path
import sys
jdk = Path(__file__).parent.parent
with (jdk / 'calls').open('ab') as tally:
    tally.write(b'x')
args = sys.argv
root = Path(args[args.index('-d')+1]) / 'org/eclipse/rdf4j/sail/lmdb'
for name in args[args.index('-d')+2:]:
    src = Path(name)
    dest = root / 'evaluation' if src.stem == 'MixedRoutes' else root
    dest.mkdir(exist_ok=True, parents=True)
    content = bytes.fromhex('cafebabe00000045') + src.read_bytes()
    (dest / (src.stem + '.class')).write_bytes(content)
    if src.stem == 'SampleMixed':
        (dest / 'SampleMixed$Case.class').write_bytes(content + b'Case')
if (jdk / 'mutate').exists():
    src.write_bytes(b'changed')
if (jdk / 'fail').exists():
    sys.exit(1)
""")
        self.compiler.chmod(0o700)
        self.probes = [self.root / (name + '.java') for name in
                       ('SampleAdjacency', 'SamplePostingExtension', 'MixedRoutes', 'SampleMixed')]
        for source in self.probes:
            source.write_bytes(source.name.encode())

    def trial(self, dose, jars=('one.jar', 'two.jar'), *, source_count=4, dependency=b'lib', manifest=None,
              shadow=False):
        folder = self.root / dose / 'reader'
        folder.mkdir(parents=True)
        if shadow:
            (folder / 'shadow.class').write_bytes(b'stale')
        libs = [folder / name for name in jars]
        for path in libs:
            with zipfile.ZipFile(path, 'w') as jar:
                jar.writestr(zipfile.ZipInfo('A.class'), dependency)
                if manifest:
                    jar.writestr(zipfile.ZipInfo('META-INF/MANIFEST.MF'), manifest)
        probes = self.probes[:source_count]
        runtime = {p: verify.seeds.sha(p) for p in [*libs, *probes]}
        classes, stats = verify._compile_probes(folder, self.jdk, libs, probes, runtime, self.seed)
        self.assertEqual({p: runtime[p] for p in classes}, {p: verify.seeds.sha(p) for p in classes})
        return classes, stats

    def test_fresh_reader_reuses_only_matching_helper_bytes(self):
        one, cold = self.trial('one')
        self.assertGreater(cold['compileNs'], 0)
        self.assertEqual(5, len(one))
        original = {p.name: p.read_bytes() for p in one}
        one[0].write_bytes(b'changed after trial')
        ten, hot = self.trial('ten')
        self.assertEqual(b'x', self.runs.read_bytes())
        self.assertEqual(0, hot['compileNs'])
        self.assertEqual('hit', hot['probeCache'])
        self.assertEqual(cold['probeKey'], hot['probeKey'])
        self.assertGreaterEqual(cold['probePreparationNs'], cold['compileNs'])
        self.assertEqual(original, {p.name: p.read_bytes() for p in ten})
        self.assertTrue(all(p.stat().st_nlink == 1 for p in ten))
        self.assertFalse(list(self.seed.iterdir()))

    def test_changed_inputs_and_failed_compile_cannot_lend(self):
        self.trial('first', source_count=1)
        self.trial('different-probes')
        self.trial('order', ('two.jar', 'one.jar'))
        self.trial('content', dependency=b'new')
        for index, path in enumerate([self.probes[0], self.compiler, self.jdk / 'lib/modules',
                                     self.jdk / 'release', self.jdk / 'lib/ct.sym']):
            path.write_bytes(path.read_bytes() + b'\n')
            self.trial(str(index))
        self.assertEqual(9, len(self.runs.read_bytes()))
        (self.jdk / 'fail').touch()
        with self.assertRaises(subprocess.CalledProcessError):
            self.trial('bad', source_count=2)
        (self.jdk / 'fail').unlink()
        self.trial('good', source_count=2)
        self.assertEqual(11, len(self.runs.read_bytes()))

    def test_corrupt_or_linked_payload_is_never_used(self):
        self.trial('first')
        entry, = (self.root / '.sample-probes').iterdir()
        entry.chmod(0o600)
        entry.write_bytes(b'corrupt')
        entry.chmod(0o400)
        with self.assertRaisesRegex(ValueError, 'probe cache'):
            self.trial('second')
        entry.unlink()
        entry.symlink_to(self.compiler)
        with self.assertRaisesRegex(ValueError, 'probe cache'):
            self.trial('third')
        self.assertEqual(b'x', self.runs.read_bytes())

    def test_parallel_first_users_share_one_compiler(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(self.trial, ('one', 'ten')))
        self.assertEqual(b'x', self.runs.read_bytes())
        self.assertEqual(['hit', 'miss'], sorted(stats['probeCache'] for _, stats in results))

    def test_external_manifest_classpath_disables_reuse(self):
        for dose in ('one', 'ten'):
            _, stats = self.trial(dose, manifest=b'Manifest-Version: 1.0\r\nClass-Path: ../other.jar\r\n')
            self.assertEqual('bypass', stats['probeCache'])
        self.assertEqual(b'xx', self.runs.read_bytes())

    def test_untracked_class_in_trial_cannot_shadow_a_hit(self):
        self.trial('first')
        with self.assertRaisesRegex(ValueError, 'probe classpath'):
            self.trial('second', shadow=True)

    def test_changed_source_during_compilation_cannot_publish(self):
        (self.jdk / 'mutate').touch()
        with self.assertRaisesRegex(ValueError, 'inputs changed'):
            self.trial('first')
        self.assertFalse(list((self.root / '.sample-probes').iterdir()))

    def test_compiler_settings_are_not_injected_on_a_hit(self):
        self.trial('first')
        command = [sys.executable, '-B', '-c',
                   'from pathlib import Path; '
                   'from verify_adjacency import _compile_probes; '
                   '_compile_probes(Path("reader"), Path("jdk"), [], [], {}, Path("inputs"))']
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parent), JDK_JAVAC_OPTIONS='@injected')
        result = subprocess.run(command, cwd=self.root, capture_output=True, env=env)
        self.assertIn(b'unexpected compiler option override', result.stderr)

    def test_input_directory_is_never_used_as_a_cache(self):
        self.seed = self.root / '.sample-probes'
        self.seed.mkdir()
        for dose in ('one', 'ten'):
            _, stats = self.trial(dose)
            self.assertEqual('bypass', stats['probeCache'])
        self.assertEqual(b'xx', self.runs.read_bytes())
        self.assertFalse(list(self.seed.iterdir()))

    def test_compiler_must_still_be_executable(self):
        self.trial('first')
        self.compiler.chmod(0o600)
        with self.assertRaisesRegex(ValueError, 'compiler'):
            self.trial('second')

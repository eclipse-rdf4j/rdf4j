# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Command-only tests. No runtime or fixture access."""
import hashlib
import unittest

import verify_adjacency as verify


class SampleJvmTest(unittest.TestCase):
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

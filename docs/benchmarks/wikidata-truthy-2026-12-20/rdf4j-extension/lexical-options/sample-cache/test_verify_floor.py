# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Exercise the supervisor with synthetic free-space readings, no seed or JVM."""
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import prepare
import seed_cache as seeds
import verify_adjacency as verify
import lmdb_fixture as supervisor


class VerificationFloor(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.out = self.root / 'report'
        cache = self.root / 'cache'
        cache.mkdir()
        pin, self.profile = self.root / 'loader.json', self.root / 'profile.json'
        seeds.emit(pin, {'jarSha256': 'a' * 64})
        self.args = [str(cache), str(self.out), 'one', '--loader-pin', str(pin), '--seed-sha256', 'b' * 64,
                     '--verify-adjacency', str(self.profile)]
        boot, release = self.root / 'reader.jar', self.root / 'release'
        for path in (boot, release):
            path.write_bytes(b'toy')
        self.plan = dict(schema=1, storedStatements=1, persistedValues=1, heapMiB=512, adjacencyMiB=128,
                         timeoutSeconds=10, jdk=str(self.root), jdkReleaseSha256=seeds.sha(release),
                         bootJar=str(boot), bootSha256=seeds.sha(boot))
        self.usage = stack.enter_context(patch.object(verify.shutil, 'disk_usage'))
        stack.enter_context(patch.object(verify, '_extract', return_value=[]))
        stack.enter_context(patch.object(verify, '_compile_probes', return_value=([], dict(compileNs=0))))
        stack.enter_context(patch.object(verify, '_validation', return_value={}))
        stack.enter_context(patch.object(supervisor, 'sys', SimpleNamespace(platform='darwin')))
        stack.enter_context(patch.object(seeds, 'preflight', return_value=(
            dict(storedStatements=1, persistedValues=1, parsedStatements=1, sampleSha256='c' * 64), {})))
        self.admit = stack.enter_context(patch.object(seeds, 'admit', return_value=True))
        stack.enter_context(patch.object(seeds, 'require_stopped'))
        stack.enter_context(patch.object(supervisor, '_state', return_value={'.': (1, 2)}))
        self.spawn = stack.enter_context(patch.object(supervisor.subprocess, 'Popen'))
        self.spawn.return_value.poll.return_value = None
        self.alive = stack.enter_context(patch.object(supervisor, '_alive', side_effect=[True, False]))
        self.stop = stack.enter_context(patch.object(supervisor, '_stop'))

    def run_trial(self, *readings, **options):
        seeds.emit(self.profile, dict(self.plan, **options))
        self.usage.side_effect = [SimpleNamespace(free=value) for value in readings]
        prepare._main(self.args, {'one': dict(sample_sha256='c' * 64, selected=1)})

    def test_explicit_floor_reaches_clone_and_stops_active_child_at_boundary(self):
        floor = 100 * seeds.GIB
        with self.assertRaisesRegex(ValueError, 'fixture disk floor'):
            self.run_trial(floor + 1, floor + 1, floor, diskFloorGiB=100)
        self.assertEqual(floor, self.admit.call_args.kwargs['floor'])
        self.stop.assert_called_once_with(self.spawn.return_value)
        self.assertEqual(['build.log'], sorted(p.name for p in self.out.iterdir()))

    def test_default_still_refuses_256_gib(self):
        with self.assertRaisesRegex(ValueError, 'disk headroom'):
            self.run_trial(256 * seeds.GIB)
        self.assertFalse(self.out.exists())
        self.admit.assert_not_called()

    def test_explicit_floor_refuses_exactly_100_gib(self):
        with self.assertRaisesRegex(ValueError, 'disk headroom'):
            self.run_trial(100 * seeds.GIB, diskFloorGiB=100)
        self.assertFalse(self.out.exists())
        self.admit.assert_not_called()

    def test_unapproved_floors_fail_closed(self):
        for value in (None, False, 0, 99, 100.0, '100', 128):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'diskFloorGiB'):
                verify._disk_floor(dict(self.plan, diskFloorGiB=value))

    def test_clone_refusal_cleans_trial_without_starting_jvm(self):
        self.admit.return_value = False
        with self.assertRaisesRegex(ValueError, 'invalid or unavailable seed'):
            self.run_trial(256 * seeds.GIB + 1)
        self.assertEqual(256 * seeds.GIB, self.admit.call_args.kwargs['floor'])
        self.spawn.assert_not_called()
        self.assertEqual([], list(self.out.iterdir()))

    def test_child_failure_preserves_log_without_restoring(self):
        child = self.spawn.return_value
        child.poll.side_effect = [None, 9]
        child.returncode = 9
        self.alive.side_effect = [False, False, False]
        with self.assertRaises(subprocess.CalledProcessError) as failed:
            self.run_trial(*([100 * seeds.GIB + 1] * 3), diskFloorGiB=100)
        self.assertEqual(9, failed.exception.returncode)
        self.spawn.assert_called_once()
        self.assertEqual(['build.log'], [p.name for p in self.out.iterdir()])

    def test_success_records_effective_floor_and_removes_trial(self):
        def opened(arm, *args, **kwargs):
            arm.image = {}

        with patch.object(supervisor._Arm, 'run', autospec=True, side_effect=opened) as run, \
                patch.object(verify, '_session', return_value=dict(native={}, image={})), \
                patch.object(verify, '_coverage', return_value=1):
            self.run_trial(100 * seeds.GIB + 1, diskFloorGiB=100)
        self.assertEqual(['build', 'restore'], [entry.kwargs['mode'] for entry in run.call_args_list])
        self.assertEqual(['checkpoint.json'], [p.name for p in self.out.iterdir()])
        data = json.loads((self.out / 'checkpoint.json').read_text())
        self.assertEqual(100, data['validation']['diskFloorGiB'])

# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""No live seed or Java process required."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

import truthy_samples as samples
import verify_adjacency as verify


class MixedPanelTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name).resolve()

    def test_benchmark_requires_explicit_boolean(self):
        for value in ('true', 'false', 1, 0, None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'benchmarkMixedLexical'):
                verify._posting_options({'benchmarkMixedLexical': value})
        for plan in ({}, {'benchmarkMixedLexical': False}, {'benchmarkMixedLexical': True}):
            self.assertEqual([], verify._posting_options(plan))

    def test_profile_scope_and_pins(self):
        import mixed_panel as panel
        for dose, (stored, values) in {'one': (79047355, 22454024), 'ten': (791424263, 193058730)}.items():
            sample = samples.PINS[dose]
            seed = verify.Seed(dose, '0' * 64, {}, sample['sample_sha256'], sample['selected'], stored, values)
            cases = panel.cases(seed)
            self.assertEqual(11, len(cases))
            self.assertEqual(('P2093', 'Hernández'), cases[0][1:3])
            self.assertEqual(('P1476', '"The'), cases[8][1:3])
            self.assertEqual(('P1476', 'Ж'), cases[10][1:3])
            for key, bad in dict(dose='full', stored=123, values=999, parsed=234, sample_sha256='7' * 64).items():
                with self.subTest(dose=dose, key=key), self.assertRaises(ValueError):
                    panel.cases(replace(seed, **{key: bad}))
            path = self.out / dose
            path.write_bytes(panel.ORACLE.read_bytes().replace(b'Hern', b'Xern'))
            with self.assertRaisesRegex(ValueError, 'oracle'):
                panel.cases(seed, path)

    def test_probe_work_observations(self):
        import mixed_panel as panel
        work = dict(CandidateIds=8, CandidateScans=1, ProbeRoots=7, ProbeUnlocatedRoots=1,
                    ProbePageRuns=4, ProbePageTransitions=2, ProbeValuesVerified=6)
        panel.check_work('nestedLoop(lexical)', work)
        for key, bad in [('ProbeRoots', None), ('ProbeRoots', 10), ('ProbePageRuns', 0),
                         ('ProbePageTransitions', 4), ('ProbeUnlocatedRoots', 9),
                         ('ProbeValuesVerified', 8), ('ProbePageRuns', 5)]:
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                panel.check_work('nestedLoop(lexical)', dict(work, **{key: bad}))
        zero = dict.fromkeys(work, 0)
        panel.check_work('nestedLoop(lexical)', dict(zero, CandidateIds=None, CandidateScans=1))
        with self.assertRaises(ValueError):
            panel.check_work('nestedLoop(lexical)', dict.fromkeys(work))
        # Selection listener silence is possible even when work metrics were emitted.
        panel.check_work(None, dict(work, **dict.fromkeys(panel.PROBES)))
        panel.check_work('irKernel', dict(dict.fromkeys(work), nativeIrPagesVisited=13))

    def test_closed_timing_excludes_benchmark(self):
        db = self.out / 'db'
        for key in ['adjacency.snapshot', 'adjacency.snapshot.meta', 'triples/data.mdb', 'values/data.mdb']:
            path = db / key
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b'x')
        log = self.out / 'restore.log'
        row = ('Verified closed sample statements=3 restored=true processors=2 visits=0 '
               'readyNs=1 queryNs=2 writerWaitNs=3 benchmarkNs=40 closeNs=4 elapsedNs=50')
        log.write_text(row)
        session = verify._session(db, log, 3, 2, True, benchmark=True)
        self.assertEqual(40, session['benchmarkNs'])
        self.assertEqual(3, session['writerWaitNs'])
        with self.assertRaises(ValueError):
            verify._session(db, log, 3, 2, True)
        for text in (row.replace('50', '10'), row.replace('benchmarkNs=40', 'benchmarkNs=40 benchmarkNs=40')):
            log.write_text(text)
            with self.assertRaises(ValueError):
                verify._session(db, log, 3, 2, True, benchmark=True)
        log.write_text('MIXED BEGIN\n' + row.replace('benchmarkNs=40 ', '').replace('50', '10'))
        with self.assertRaises(ValueError):
            verify._session(db, log, 3, 2, True)

    def test_results_require_exact_queries_bags_and_work(self):
        import base64
        import mixed_panel as panel
        sample = samples.PINS['one']
        seed = verify.Seed('one', '0' * 64, {}, sample['sample_sha256'], sample['selected'], 79047355, 22454024)
        log = self.out / 'restore.log'
        frame = ' phase=restore count=79047355 cases=11'
        data = ['MIXED BEGIN' + frame]
        route = base64.b64encode(b'nestedLoop(lexical)').decode('ascii')
        for name, p, needle, n, t, sha in panel.cases(seed):
            encoded = base64.b64encode(needle.encode('utf-8')).decode('ascii')
            metrics = dict.fromkeys((*panel.LEXICAL, *panel.PROBES, *panel.PAGES), 'null')
            metrics.update(CandidateIds=t, CandidateScans=1, ProbeRoots=t, ProbePageRuns=int(t > 0),
                           ProbeUnlocatedRoots=0, ProbePageTransitions=0, ProbeValuesVerified=t)
            data.append(f'MIXED CASE id={name} p={p} needle={encoded} rows={n} terms={t} sha={sha} '
                        f'route=- telemetryRoute={route} firstNs=1 drainNs=2 '
                        + ' '.join(f'{k}={v}' for k, v in metrics.items()))
        data.append('MIXED END' + frame)
        text = '\n'.join(data) + '\n'
        log.write_text(text)
        results = panel.report(log, seed, 22)
        self.assertEqual(11, len(results['cases']))
        self.assertEqual(0, results['cases']['t_miss']['probeWork']['ProbeRoots'])
        self.assertIsNone(results['cases']['a_rare']['pageWork']['nativeIrPagesVisited'])
        with self.assertRaises(ValueError):
            panel.report(log, seed, 21)
        for src, dst in [('sha=', 'sha=f'), ('rows=674', 'rows=673'), ('P2093', 'P1476'),
                         ('a_common', 'a_rare'), ('phase=restore', 'phase=build'),
                         ('ProbePageTransitions=0', 'ProbePageTransitions=null'),
                         ('firstNs=1', 'firstNs=3'), ('terms=618', 'terms=618 terms=618'),
                         ('route=-', 'route=!'), (data[-1], ''), (data[1], data[1] + '\n' + data[1])]:
            with self.subTest(src=src), self.assertRaises(ValueError):
                log.write_text(text.replace(src, dst, 1))
                panel.report(log, seed, 22)

    def test_reader_requires_every_metric(self):
        import io
        import mixed_panel as panel
        import zipfile
        keys = [('lexical' + k + 'Actual').encode() for k in panel.PROBES]
        for skipped in [None, *keys]:
            with zipfile.ZipFile(io.BytesIO(), 'w') as module:
                module.writestr('org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeLexicalCandidates.class',
                                b'|'.join(key for key in keys if key != skipped))
                if skipped:
                    with self.assertRaises(ValueError):
                        panel.check_reader(module)
                else:
                    panel.check_reader(module)

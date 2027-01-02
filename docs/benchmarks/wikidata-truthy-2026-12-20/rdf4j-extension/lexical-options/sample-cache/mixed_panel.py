# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Fixed P2093 and P1476 result bags derived independently from the two whole-subject gzip samples."""
import base64
from pathlib import Path
import re

import seed_cache as seeds
import truthy_samples as samples
from truthy_samples import require

ORACLE = Path(__file__).resolve().with_name('mixed-panel.tsv')
SHA = '2cd67422176ba08b79d088749889eae123d09d67d1987103a93d530ae108cc9c'
COUNTS = {'one': (79047355, 22454024), 'ten': (791424263, 193058730)}
PROBES = ('ProbeRoots', 'ProbeUnlocatedRoots', 'ProbePageRuns', 'ProbePageTransitions', 'ProbeValuesVerified')
LEXICAL = ('CandidateIds', 'CandidateScans', 'BatchAttempts', 'BatchUnavailable', 'SegmentPostingCursors',
           'IncompleteWindows', 'RefusedWindows', 'SaturatedWindows', 'IncompleteWithStream', 'IncompleteWithoutStream')
PAGES = ('nativeIrPagesVisited', 'nativeIrPagesSkipped', 'nativeIrRootsVisited', 'nativeIrValueFilterEvaluations',
         'nativeIrParallelPagesVisited', 'nativeIrParallelPagesSkipped', 'nativeIrParallelRootsVisited',
         'nativeIrParallelValueFilterEvaluations', 'nativeAdjacencyPagesVisited', 'nativeAdjacencyRootsVisited',
         'lexicalScanPages', 'lexicalPagesConsidered', 'lexicalPagesRejected', 'lexicalPagesWithoutBounds',
         'lexicalPagesAmbiguous', 'lexicalMembershipPages')


def cases(seed, path=ORACLE):
    require(COUNTS.get(seed.dose) == (seed.stored, seed.values), 'unknown mixed sample')
    pin = samples.PINS[seed.dose]
    require(seed.parsed == pin['selected'] and seed.sample_sha256 == pin['sample_sha256'], 'wrong mixed sample')
    require(seeds.sha(path) == SHA, 'wrong mixed oracle')
    rows = []
    for line in path.read_text(encoding='utf-8').splitlines():
        count, name, predicate, needle, n, t, digest = line.split('\t')
        if int(count) == seed.stored:
            rows.append((name, predicate, needle, int(n), int(t), digest))
    require(len(rows) == len({r[0] for r in rows}) == 11, 'wrong mixed panel')
    return rows


def check_reader(module):
    owner = 'org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeLexicalCandidates.class'
    data = module.read(owner) if owner in module.namelist() else b''
    require(all(('lexical' + key + 'Actual').encode() in data for key in PROBES),
            'reader lacks nested lexical probe telemetry')


def check_work(route, work):
    # A selected nested driver must account for its visits, even when no root matched.
    if route == 'nestedLoop(lexical)' or any(work[k] is not None for k in PROBES):
        require(all(work[k] is not None for k in PROBES), 'missing nested probe work')
        roots, unknown, runs, changes, verified = (work[k] for k in PROBES)
        known = roots - unknown
        require(max(unknown, verified) <= roots <= (work['CandidateIds'] or 0)
                and changes <= runs <= known and (runs > 0) == (known > 0)
                and (not runs or 1 <= runs - changes <= 1 + unknown), 'inconsistent nested probe work')
    require(any(work.get(k) is not None for k in (*PROBES, 'CandidateIds', 'CandidateScans', *PAGES)),
            'unobserved query work')


def _route(value):
    if value == '-':
        return None
    text = base64.b64decode(value, validate=True)
    require(text and base64.b64encode(text).decode() == value, 'invalid dispatch')
    return text.decode('utf-8')


def _number(value):
    require(re.fullmatch(r'0|[1-9][0-9]{0,18}', value) and int(value) < (1 << 63), 'bad mixed count')
    return int(value)


def report(log, seed, elapsed_ns):
    expected = cases(seed)
    with log.open(encoding='utf-8', errors='replace') as stream:
        lines = [line.rstrip('\r\n') for line in stream if line.startswith('MIXED ')]
    scope = f' phase=restore count={seed.stored} cases=11'
    require(len(lines) == 13 and lines[0] == 'MIXED BEGIN' + scope and lines[-1] == 'MIXED END' + scope,
            'missing or duplicate mixed panel')
    results = {}
    for line, (name, predicate, needle, rows, terms, digest) in zip(lines[1:-1], expected):
        require(line.startswith('MIXED CASE ') and len(line) <= 40000, 'mixed record shape')
        pairs = [x.split('=', 1) for x in line.split(' ')[2:]]
        require(all(len(x) == 2 for x in pairs) and len(dict(pairs)) == len(pairs), 'bad mixed field')
        fields = dict(pairs)
        metrics = (*LEXICAL, *PROBES, *PAGES)
        identity = set('id p needle rows terms sha route telemetryRoute firstNs drainNs'.split())
        require(set(fields) == set(metrics) | identity, 'missing or unexpected mixed field')
        require((fields['id'], fields['p'], _route(fields['needle'])) == (name, predicate, needle), 'wrong mixed case')
        require((_number(fields['rows']), _number(fields['terms']), fields['sha']) == (rows, terms, digest),
                'wrong mixed bag ' + name)
        first, drain = _number(fields['firstNs']), _number(fields['drainNs'])
        require(0 < first <= drain, 'invalid mixed query timing')
        route, telemetry = _route(fields['route']), _route(fields['telemetryRoute'])
        work = {k: None if fields[k] == 'null' else _number(fields[k]) for k in metrics}
        check_work(telemetry, work)
        if telemetry == 'nestedLoop(lexical)':
            require(terms <= work['ProbeRoots'], 'fewer nested probes than matching terms')
        results[name] = dict(predicate=predicate, needle=needle, rows=rows, distinctTerms=terms, sha256=digest,
                             firstNs=first, drainNs=drain, answerDispatch=route, telemetryDispatch=telemetry,
                             lexicalWork={k: work[k] for k in LEXICAL}, probeWork={k: work[k] for k in PROBES},
                             pageWork={k: work[k] for k in PAGES})
    require(sum(r['drainNs'] for r in results.values()) <= elapsed_ns, 'panel exceeds closed-session timing')
    return dict(phase='restore', oracleSha256=SHA, sampleSha256=seed.sample_sha256,
                elapsedNs=elapsed_ns, cases=results)

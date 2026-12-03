#!/usr/bin/env python3
"""Compares the post-merge batch results (res_<label>_pb_*) with the pre-merge whole-module table (column Q1)."""
import collections
import glob
import json
import os
import sys
import xml.etree.ElementTree as ET

P = os.path.dirname(os.path.abspath(__file__))
BASE = P + '/../triage-families/a3-computed-bind-proto2/cases_compare.tsv'


def load(pattern):
    d = {}
    classes = set()
    for f in sorted(glob.glob('%s/%s/TEST-*.xml' % (P, pattern))):
        try:
            r = ET.parse(f).getroot()
        except Exception:
            continue
        classes.add(r.get('name').split('.')[-1])
        for tc in r.iter('testcase'):
            k = (tc.get('classname').split('.')[-1], tc.get('name'))
            if tc.find('skipped') is not None:
                d[k] = 'SKIP'
                continue
            e = tc.find('failure') if tc.find('failure') is not None else tc.find('error')
            d[k] = None if e is None else ((e.get('message') or e.text or '').strip().splitlines() or [''])[0][:240]
    return d, classes


def state(v):
    return 'SKIP' if v == 'SKIP' else 'GREEN' if v is None else 'RED'


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else 'M'
    post, classes = load('res_%s_pb_*' % label)
    extra, extra_classes = load('res_%s_rest_*' % label)
    post.update(extra)
    classes |= extra_classes
    listed = set(open(P + '/classes_by_name.txt').read().split())
    base = {}
    for line in open(BASE).read().splitlines()[1:]:
        c, case, _, q1 = line.split('\t')
        base[(c, case)] = q1
    base_classes = {k[0] for k in base}
    common = set(post) & set(base)
    g2r = sorted(k for k in common if base[k] == 'GREEN' and state(post[k]) == 'RED')
    r2g = sorted(k for k in common if base[k] == 'RED' and state(post[k]) == 'GREEN')
    new_cases = sorted(set(post) - set(base))
    gone = sorted(k for k in set(base) - set(post) if base[k] != 'absent')
    new_red = [k for k in new_cases if state(post[k]) == 'RED']
    print('classes listed', len(listed), 'with xml', len(classes & listed), 'missing', sorted(listed - classes)[:40])
    print('cases post', len(post), collections.Counter(state(v) for v in post.values()))
    print('cases base', len(base), collections.Counter(base.values()))
    print('common', len(common), 'only post', len(new_cases), 'only base', len(gone))
    print('g2r', len(g2r), collections.Counter(k[0] for k in g2r).most_common())
    print('r2g', len(r2g), collections.Counter(k[0] for k in r2g).most_common())
    print('new cases red', len(new_red), collections.Counter(k[0] for k in new_red).most_common())
    print('new cases by class (in baseline classes?)',
          collections.Counter((k[0], k[0] in base_classes) for k in new_cases).most_common(40))
    print('gone by class', collections.Counter(k[0] for k in gone).most_common(40))
    json.dump({'g2r': [[list(k), post[k]] for k in g2r], 'r2g': [list(k) for k in r2g],
               'new_red': [[list(k), post[k]] for k in new_red], 'gone': [list(k) for k in gone]},
              open('%s/flips_%s.json' % (P, label), 'w'), indent=1)
    with open('%s/flip_classes_%s.txt' % (P, label), 'w') as o:
        o.write('\n'.join(sorted({k[0] for k in g2r} | {k[0] for k in new_red})) + '\n')
    with open('%s/cases_%s.tsv' % (P, label), 'w') as o:
        o.write('class\tcase\tpre_merge\tpost_merge\n')
        for k in sorted(set(post) | set(base)):
            o.write('%s\t%s\t%s\t%s\n' % (k[0], k[1], base.get(k, 'absent'), state(post[k]) if k in post else 'absent'))


if __name__ == '__main__':
    main()

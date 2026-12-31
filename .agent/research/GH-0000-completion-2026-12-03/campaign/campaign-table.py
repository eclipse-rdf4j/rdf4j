#!/usr/bin/env python3
"""One markdown table of all campaign arms against the reference arm.

usage: campaign-table.py <reference-arm> <table.tsv> [more.tsv ...]
A later file replaces the rows of an earlier one for the same arm, engine, scale and query.
"""
import collections
import math
import sys


def quantile(values, q):
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))] if ordered else float('nan')


reference = sys.argv[1]
rows = {}
for path in sys.argv[2:]:
    for line in open(path, encoding='utf-8'):
        f = line.rstrip('\n').split('\t')
        if len(f) >= 16:
            rows[(f[0], f[1], int(f[2]), f[3])] = dict(status=f[5], plan=int(f[9]), first=int(f[10]),
                                                       total=int(f[11]), rplan=int(f[12]), rtotal=int(f[14]),
                                                       rows=int(f[7]), text=f[15])
cells = collections.defaultdict(dict)
for (arm, engine, scale, qid), row in rows.items():
    cells[(engine, scale, arm)][qid] = row
print('| engine | statements | arm | finished | timed out | planning p50 / p95 / max, ms | whole query, first execution: '
      'geometric mean against ' + reference + ' | slower / faster by 25% | repeats: planning p50, ms | repeats: '
      'geometric mean against ' + reference + ' | slower / faster |')
print('|---|---|---|---|---|---|---|---|---|---|---|')
order = {'ordinary': 0, 'native': 1, 'adjacency': 2}
for (engine, scale, arm) in sorted(cells, key=lambda k: (order.get(k[0], 9), k[1], k[2] != reference, k[2])):
    table = {q: r for q, r in cells[(engine, scale, arm)].items() if not q.startswith('fixed:')}
    base = {q: r for q, r in cells.get((engine, scale, reference), {}).items() if not q.startswith('fixed:')}
    ok = [r for r in table.values() if r['status'] == 'ok']
    timeouts = sum(r['status'] == 'timeout' for r in table.values())
    cut = sum(r['status'].startswith('error') for r in table.values())
    both = [(base[q], table[q]) for q in table if q in base and base[q]['status'] == 'ok'
            and table[q]['status'] == 'ok']

    def ratios(key):
        values = [max(y[key], 1) / max(x[key], 1) for x, y in both]
        if not values or arm == reference:
            return '', ''
        geomean = math.exp(sum(math.log(v) for v in values) / len(values))
        return f'{geomean:.2f}', f'{sum(v > 1.25 for v in values)} / {sum(v < 0.8 for v in values)}'

    first, first_counts = ratios('total')
    repeat, repeat_counts = ratios('rtotal')
    statements = {1: '4 thousand', 25: '106 thousand'}.get(scale, str(scale))
    plan = [r['plan'] / 1e6 for r in ok]
    print(f'| {engine} | {statements} | {arm} | {len(ok)}{" (run cut short: " + str(cut) + " not run)" if cut else ""} | {timeouts} | '
          f'{quantile(plan, .5):.1f} / {quantile(plan, .95):.1f} / {max(plan, default=0):.0f} | {first} | '
          f'{first_counts} | {quantile([r["rplan"] / 1e6 for r in ok], .5):.1f} | {repeat} | {repeat_counts} |')

#!/usr/bin/env python3
"""Compare the arms of LmdbStockComparisonCampaignTest.

usage: campaign-compare.py <reference-arm> <table.tsv> [more.tsv ...]

Each table row is one query of one arm: arm, engine, scale, query id, patterns, status of the first execution,
status of the repeats, rows, digest, and nanoseconds until evaluate() returned / first row / last row for the
first execution and for the median of three repeats, then the query text.

Per engine and scale it prints: whether every arm returned the same bag for every query; how many queries each arm
finished; the distribution of each time; and each arm against the reference arm, query by query. A query an arm did
not finish stays in the counts and is charged its time limit in the totals.
"""
import collections
import math
import sys

LIMIT_NS = 10_000_000_000


def quantile(values, q):
    if not values:
        return float('nan')
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def ms(nanos):
    return nanos / 1e6


def main():
    reference = sys.argv[1]
    tables = collections.defaultdict(lambda: collections.defaultdict(dict))  # (engine, scale) -> arm -> qid -> row
    for path in sys.argv[2:]:
        for line in open(path, encoding='utf-8'):
            f = line.rstrip('\n').split('\t')
            if len(f) < 16:
                continue
            row = dict(arm=f[0], engine=f[1], scale=int(f[2]), qid=f[3], patterns=int(f[4]), status=f[5],
                       repeat=f[6], rows=int(f[7]), digest=f[8], plan=int(f[9]), first=int(f[10]), total=int(f[11]),
                       rplan=int(f[12]), rfirst=int(f[13]), rtotal=int(f[14]), text=f[15])
            tables[(row['engine'], row['scale'])][row['arm']][row['qid']] = row
    for (engine, scale), arms in sorted(tables.items()):
        names = sorted(arms, key=lambda a: (a != reference, a))
        queries = sorted(set().union(*[set(arms[a]) for a in names]))
        print(f'\n=== engine {engine}, scale {scale}: {len(queries)} queries, arms {", ".join(names)}')

        mismatches = []
        for qid in queries:
            seen = {a: (arms[a][qid]['rows'], arms[a][qid]['digest']) for a in names
                    if qid in arms[a] and arms[a][qid]['status'] == 'ok'}
            if len(set(seen.values())) > 1:
                mismatches.append((qid, seen))
        print(f'result bags: {"all arms agree on every finished query" if not mismatches else str(len(mismatches)) + " QUERIES DIFFER"}')
        for qid, seen in mismatches[:10]:
            print(f'   {qid}: ' + ', '.join(f'{a}={rows} rows/{digest}' for a, (rows, digest) in seen.items()))
            print(f'      {arms[next(iter(seen))][qid]["text"][:200]}')

        print(f'{"arm":<16}{"ok":>4}{"t/o":>4}{"err":>4}{"unst":>5} | first execution, ms: plan p50/p95/max'
              f' | first row p50/p95 | total p50/p95/max | sum s || repeat: plan p50 | total p50/p95 | sum s')
        for a in names:
            rows = list(arms[a].values())
            ok = [r for r in rows if r['status'] == 'ok']
            timeouts = sum(r['status'] == 'timeout' for r in rows)
            errors = sum(r['status'].startswith('error') for r in rows)
            unstable = sum(r['repeat'] == 'unstable' for r in rows)
            total_sum = sum(r['total'] if r['status'] == 'ok' else LIMIT_NS for r in rows) / 1e9
            repeat_sum = sum(r['rtotal'] if r['status'] == 'ok' else LIMIT_NS for r in rows) / 1e9
            print(f'{a:<16}{len(ok):>4}{timeouts:>4}{errors:>4}{unstable:>5} | '
                  f'{ms(quantile([r["plan"] for r in ok], .5)):8.2f}/{ms(quantile([r["plan"] for r in ok], .95)):8.2f}'
                  f'/{ms(max([r["plan"] for r in ok], default=0)):8.2f} | '
                  f'{ms(quantile([r["first"] for r in ok], .5)):8.2f}/{ms(quantile([r["first"] for r in ok], .95)):8.2f} | '
                  f'{ms(quantile([r["total"] for r in ok], .5)):8.2f}/{ms(quantile([r["total"] for r in ok], .95)):9.2f}'
                  f'/{ms(max([r["total"] for r in ok], default=0)):9.2f} | {total_sum:7.2f} || '
                  f'{ms(quantile([r["rplan"] for r in ok], .5)):7.2f} | '
                  f'{ms(quantile([r["rtotal"] for r in ok], .5)):8.2f}/{ms(quantile([r["rtotal"] for r in ok], .95)):9.2f}'
                  f' | {repeat_sum:7.2f}')

        if reference not in arms:
            continue
        base = arms[reference]
        for a in names:
            if a == reference:
                continue
            both = [(base[q], arms[a][q]) for q in queries
                    if q in base and q in arms[a] and base[q]['status'] == 'ok' and arms[a][q]['status'] == 'ok']
            only_ref = [q for q in queries if q in base and q in arms[a] and base[q]['status'] == 'ok'
                        and arms[a][q]['status'] != 'ok']
            only_arm = [q for q in queries if q in base and q in arms[a] and base[q]['status'] != 'ok'
                        and arms[a][q]['status'] == 'ok']
            print(f'--- {a} against {reference}: {len(both)} queries finished by both; '
                  f'{len(only_ref)} only by {reference} {only_ref[:6]}; {len(only_arm)} only by {a} {only_arm[:6]}')
            for label, key in (('first execution, total', 'total'), ('first execution, first row', 'first'),
                               ('repeat, total', 'rtotal')):
                ratios = sorted(max(y[key], 1) / max(x[key], 1) for x, y in both)
                if not ratios:
                    continue
                geomean = math.exp(sum(math.log(r) for r in ratios) / len(ratios))
                slower = sum(r > 1.25 for r in ratios)
                faster = sum(r < 0.8 for r in ratios)
                print(f'   {label:<28} ratio geomean {geomean:6.2f}  p50 {quantile(ratios, .5):6.2f}'
                      f'  p95 {quantile(ratios, .95):7.2f}  max {ratios[-1]:8.2f} | slower by >25%: {slower:3d},'
                      f' faster by >25%: {faster:3d}')
            worst = sorted(both, key=lambda p: p[1]['total'] - p[0]['total'], reverse=True)[:5]
            for x, y in worst:
                if y['total'] <= x['total']:
                    break
                print(f'   slowest against it: {x["qid"]:<7} {x["patterns"]} patterns, {x["rows"]:>8} rows:'
                      f' {ms(x["total"]):9.2f} ms -> {ms(y["total"]):9.2f} ms (plan {ms(x["plan"]):7.2f} -> {ms(y["plan"]):7.2f})')
            best = sorted(both, key=lambda p: p[0]['total'] - p[1]['total'], reverse=True)[:5]
            for x, y in best:
                if x['total'] <= y['total']:
                    break
                print(f'   fastest against it: {x["qid"]:<7} {x["patterns"]} patterns, {x["rows"]:>8} rows:'
                      f' {ms(x["total"]):9.2f} ms -> {ms(y["total"]):9.2f} ms (plan {ms(x["plan"]):7.2f} -> {ms(y["plan"]):7.2f})')


if __name__ == '__main__':
    main()

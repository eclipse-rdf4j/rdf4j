# SPDX-License-Identifier: BSD-3-Clause
"""Validate every cohort and report only unprofiled, lock-off pairwise medians."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
import csv
import sys


def check(condition, context):
    if not condition:
        raise ValueError(context)


def read(path):
    sizes = {}
    warmups, rows = Counter(), defaultdict(list)
    pending = {}
    config = None
    cohorts = None
    fingerprints = {}
    for f in csv.reader(path.open()):
        if not f:
            continue
        if f[0] == "MATRIX":
            check(not config, path)
            config = f[1:]
            check(config[5] == ("true" if "tracking" in path.stem else "false"), f)
        elif f[0] == "COHORTS":
            check(cohorts is None, f)
            cohorts = list(map(int, f[1:]))
            check(cohorts == sorted(set(cohorts)) and cohorts[0] > 0, f)
        elif f[0] == "CLASS":
            check(len(f) == 3 and f[1] not in fingerprints and len(f[2]) == 64, f)
            int(f[2], 16)
            fingerprints[f[1]] = f[2]
        elif f[0] == "SIZE":
            k, n = map(int, f[1:])
            check(k == len(sizes) and not pending, f)
            sizes[k] = n
        elif f[0] == "TX":
            k, leg, stage, prepare, end, whole = map(int, f[1:])
            check(k == len(sizes)-1 and leg == len(pending), f)
            check(stage + prepare + end == whole and whole > 0, f)
            pending[leg] = [stage, prepare, end, whole]
        elif f[0] in ("WARM", "RESULT"):
            k, cycle = map(int, f[1:3])
            check(k == len(sizes)-1 and f[3] == "REOPEN_ORACLE_OK", f)
            check(len(pending) == 3 and cycle == sum(x[3] for x in pending.values()), f)
            if f[0] == "WARM":
                warmups[sizes[k]] += 1
            else:
                rows[sizes[k]].append(sum(pending.values(), []) + [cycle])
            pending.clear()
    check(config and rows and not pending and len(fingerprints) == 7, path)
    if cohorts is not None:
        check(sorted(rows) == cohorts, (path, "missing or extra scored size"))
    warm, runs, medium, small = map(int, config[6:])
    for n in set(sizes.values()):
        check(warmups[n] == warm and len(rows[n]) == (small if n <= 1024 else medium if n <= 16384 else runs), (path, n))
    return config, sizes, rows, fingerprints


def compare(folder, suffixes):
    result = [defaultdict(list), defaultdict(list)]
    reference = None
    fingerprints_by_arm = [None, None]
    for suffix in suffixes:
        for i, arm in enumerate(("release", "candidate")):
            path = folder / (arm+"-"+suffix+".log")
            config, sizes, rows, fingerprints = read(path)
            check(fingerprints_by_arm[i] in (None, fingerprints), (path, "inconsistent class fingerprints"))
            fingerprints_by_arm[i] = fingerprints
            check(not reference or reference == (config, sizes), path)
            reference = config, sizes
            for n, values in rows.items():
                result[i][n].extend(values)
    print("n,cycles_per_arm,first_release_us,first_candidate_us,first_delta_pct,"
          "commit_release_us,commit_candidate_us,commit_delta_pct,"
          "last_release_us,last_candidate_us,last_delta_pct,"
          "cycle_release_us,cycle_candidate_us,cycle_delta_pct,all_legs_below_15pct,all_legs_faster")
    for n in sorted(result[0]):
        a, b = [[median(col) / 1e3 for col in zip(*arm[n])] for arm in result]
        fields = [n, len(result[0][n])]
        for i in (3, 7, 11, 12):
            fields.extend([round(a[i], 3), round(b[i], 3), round(100 * (b[i]/a[i]-1), 2)])
        print(*fields, all(b[i] < 1.15*a[i] for i in (3, 7, 11)),
              all(b[i] < a[i] for i in (3, 7, 11)), sep=",")


if __name__ == "__main__":
    compare(Path(sys.argv[1]), sys.argv[2:] or ["a", "b"])

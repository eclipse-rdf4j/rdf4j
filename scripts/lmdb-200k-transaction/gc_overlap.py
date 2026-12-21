# SPDX-License-Identifier: BSD-3-Clause
"""Attribute GC pauses to scored stages using optional -DgcMarkers=true anchors.

The Java uptime and unified log timestamps have millisecond resolution.
A definite overlap remains even after accounting for the clock and log rounding bounds.
This is diagnostic only; it does not adjust the benchmark medians.
"""
import argparse
import csv
import re
from pathlib import Path

PAUSE = re.compile(
    r"^\[(\d+(?:\.\d+)?)s\]\[info\]\[gc\]\s+GC\((\d+)\) "
    r"Pause .+? (\d+(?:\.\d+)?)ms$"
)


def overlaps(start, end, uncertainty, pause_start, pause_end):
    if start == end or start - uncertainty >= pause_end or end + uncertainty <= pause_start:
        return "none"
    if start + uncertainty < pause_end and end - uncertainty > pause_start:
        return "definite"
    return "possible"


def read_markers(path):
    rows = {}
    sizes = {}
    scored = set()
    for row in csv.reader(path.read_text().splitlines()):
        if not row:
            continue
        if row[0] == "SIZE":
            sizes[int(row[1])] = int(row[2])
        elif row[0] == "RESULT":
            assert row[3] == "REOPEN_ORACLE_OK", row
            scored.add(int(row[1]))
        elif row[0] == "CLOCK":
            round_id, leg, uptime, uncertainty, *v = map(int, row[1:])
            assert (round_id, leg) not in rows, row
            assert leg in (0, 1, 2) and 0 <= v[0] <= v[1] <= v[2] <= v[3], row
            points = [uptime + x / 1e6 for x in v[:4]]
            rows[round_id, leg] = points, uncertainty / 1e6, v[4], v[5]
    assert scored and all((r, leg) in rows for r in scored for leg in range(3)), "missing clock markers"
    return rows, sizes, scored


def read_pauses(path):
    for l in path.read_text().splitlines():
        if m := PAUSE.fullmatch(l):
            uptime, gid, length = m.groups()
            end = 1000 * float(uptime)
            yield end - float(length), end, gid


def report(log, gc):
    rows, sizes, scored = read_markers(log)
    pauses = list(read_pauses(gc))
    yield ("statements", "cycle", "leg", "phase", "phase_ms", "uptime_start_ms", "uptime_end_ms",
           "clock_uncertainty_ms", "definite_pause_ids", "possible_pause_ids", "leg_gc_count_delta",
           "leg_gc_ms_delta")
    for (r, leg), (points, u, count, millis) in sorted(rows.items()):
        if r not in scored:
            continue
        for i, phase in enumerate(("stage", "prepare", "commit" if leg == 1 else "rollback")):
            start, end = points[i:i + 2]
            if start == end:
                continue
            yes, maybe = [], []
            for ps, pe, gid in pauses:
                # Add 1 ms of rounding uncertainty for the unified log's end/duration.
                match = overlaps(start, end, u + 1.0, ps, pe)
                if match == "definite":
                    yes.append(gid)
                elif match == "possible":
                    maybe.append(gid)
            yield (sizes.get(r, ""), r, leg, phase, round(end-start, 4), round(start, 4), round(end, 4),
                   round(u + 1.0, 4), ";".join(yes), ";".join(maybe), count, millis)


if __name__ == "__main__":
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transaction_log", type=Path)
    parser.add_argument("gc_log", type=Path)
    a = parser.parse_args()
    csv.writer(sys.stdout).writerows(report(a.transaction_log, a.gc_log))

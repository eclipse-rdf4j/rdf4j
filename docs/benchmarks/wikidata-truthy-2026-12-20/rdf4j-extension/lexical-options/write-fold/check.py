"""Check the public write/fold tables and reproduce the per-JVM summaries."""

import csv
from decimal import Decimal
from pathlib import Path
from statistics import median

if not __debug__:
    raise RuntimeError("Run without -O so validation is enabled")

TAGS = [f"{mode}400{x}" for x in "abc" for mode in ("gap", "map")]
CELLS = [(tag, arm) for tag in TAGS for arm in ("1A", "2B", "3B", "4A")]
METRICS = ("commit", "after_commit_apply_wait", "fold", "first", "drain", "return_to_drain", "short_release")
QUANTILES = ("p50", "p95", "p99", "p100")


def read(name):
    with Path(__file__).with_name(name + ".tsv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def clear(row):
    return (row["probeMatch"] == "True" and row["rows"] == row["folds"] == "400"
            and not row["skippedFolds"] and not row["stoppedFolds"]
            and row["publisherSkips"] == row["missing"] == row["changedSearchAfterFirst"] == "0")


def check_work():
    cells = read("work")
    manifests = read("manifests")
    assert [(c["tag"], c["arm"]) for c in cells] == CELLS
    assert [m["tag"] for m in manifests] == TAGS
    assert len({m["manifest"] for m in manifests}) == len(TAGS)
    accepted = {}
    for m in manifests:
        assert len(m["manifest"]) == 64 and len(bytes.fromhex(m["manifest"])) == 32
        assert m["accepted"] in ("True", "False")
        accepted[m["tag"]] = m["accepted"]
    for cell in cells:
        assert accepted[cell["tag"]] == cell["accepted"]
        flags = []
        if cell["probeMatch"] == "False":
            flags.append("route")
        if cell["stoppedFolds"] or cell["skippedFolds"]:
            flags.append("admission")
        if int(cell["missing"]):
            flags.append("coverage")
        if int(cell["changedSearchAfterFirst"]):
            flags.append("search")
        if int(cell["publisherSkips"]):
            flags.append("publisher")
        assert cell["gate"] == (",".join(flags) or "clear")
        assert clear(cell) == (cell["gate"] == "clear")
        if clear(cell):
            for field, value in (("changedSearchAfterFirst", "1"), ("missing", "1"), ("publisherSkips", "1"),
                                 ("folds", "399"), ("skippedFolds", "3"), ("stoppedFolds", "6"),
                                 ("probeMatch", "False")):
                assert not clear(dict(cell, **{field: value}))
    print("All cells", len(cells), "edits", sum(int(c["rows"]) for c in cells))
    print("Flagged cells", [(c["tag"], c["arm"]) for c in cells if not clear(c)])
    print("Folds with missing summaries", sum(int(c["missing"]) for c in cells))


def check_memory():
    rows = read("lifecycle")
    assert [(r["tag"], r["arm"]) for r in rows] == CELLS
    for row in rows:
        data = {k: int(v) for k, v in row.items() if k not in ("tag", "arm")}
        assert min(data.values()) >= 0 and data["closed"] == 0
        assert data["peak"] >= data["held"] >= data["afterFirstRelease"] >= data["released"]
        assert data["held"] >= data["searchHeld"] >= data["searchReleased"]
        assert data["released"] >= data["searchReleased"]
        assert data["image"] >= data["logicalCsfPayload"]
        for field in ("image", "descriptor", "redo", "logicalCsfPayload"):
            assert (data[field] > 0) == row["tag"].startswith("map")
    print("revision median_held median_peak image descriptor redo (bytes)")
    for arm in "AB":
        group = [r for r in rows if r["arm"].endswith(arm) and r["tag"].startswith("map")]
        sizes = {(int(r["image"]), int(r["descriptor"]), int(r["redo"])) for r in group}
        assert len(sizes) == 1
        print(arm, *(median(int(r[k]) for r in group) for k in ("held", "peak")), *sizes.pop())


def summarize(name, n):
    times = read(name)
    expected = [(tag, arm, metric) for tag, arm in CELLS for metric in METRICS]
    assert [(r["tag"], r["arm"], r["metric"]) for r in times] == expected
    for row in times:
        assert int(row["n"]) == n
        values = [Decimal(row[k]) for k in QUANTILES]
        assert all(v.is_finite() for v in values) and sorted(values) == values and values[0] >= 0
    print(name, "measured", sum(int(r["n"]) for r in times if r["metric"] == "commit"))
    print("condition arm metric median_p50 median_p95 median_p99 min_p99 max_p99 (ms)")
    for mode in ("gap", "map"):
        for arm in "AB":
            for metric in METRICS:
                subset = [r for r in times if r["tag"].startswith(mode)
                          and r["arm"].endswith(arm) and r["metric"] == metric]
                assert len(subset) == 6
                columns = [[Decimal(r[k]) for r in subset] for k in QUANTILES[:3]]
                values = [*map(median, columns), min(columns[-1]), max(columns[-1])]
                print(mode, arm, metric, *(f"{x:.6f}" for x in values))


if __name__ == "__main__":
    check_work()
    check_memory()
    summarize("latencies", 368)
    summarize("all400", 400)

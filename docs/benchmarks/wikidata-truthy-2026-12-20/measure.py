# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Replay the pinned read-only workload on a ready local RDF4J endpoint."""

import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import tempfile


def check_repository(endpoint):
    size = subprocess.check_output(["curl", "-fsS", "--max-time", "60", endpoint + "/size"])
    ask = subprocess.check_output([
        "curl", "-fsSG", "--max-time", "60", endpoint, "--data-urlencode", "query=ASK {}",
        "-H", "Accept: application/sparql-results+json",
    ])
    if int(size) != 7_919_157_949 or json.loads(ask)["boolean"] is not True:
        raise RuntimeError("Unexpected statement count or ASK result")


def workload(directory):
    queries = {}
    for line in Path(__file__).with_name("inputs.sha256").read_text().splitlines():
        digest, name = line.split()
        path = directory / name
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Unexpected query content in {path}")
        queries[path.stem] = " ".join(
            line for line in data.decode().splitlines() if not line.startswith("#")
        ) + " "
    if len(queries) != 105:
        raise ValueError("Expected 105 query files")
    # The manifest records the measured filename order. Sorting stems would move
    # regex-3 ahead of regex-3-contains and regex-3-fixed, changing cache reuse.
    return list(queries.items())


def request(endpoint, query, file):
    return subprocess.run([
        "curl", "-sS", "--max-time", "300", "--http1.1", "-o", file,
        "-w", "%{http_code} %{time_total} %{size_download}",
        "-H", "Content-Type: application/sparql-query",
        "-H", "Accept: text/tab-separated-values", "--data", query, endpoint + "?timeout=300",
    ], capture_output=True, text=True)


def measure(endpoint, queries, output):
    check_repository(endpoint)
    medians = []
    with output.open("x", newline="", encoding="utf-8") as log:
        writer = csv.writer(log, delimiter="\t", lineterminator="\n")
        writer.writerow("name run http curl ms bytes rows sha256 start end error".split())
        for name, query in queries:
            times = []
            total = 0
            for run in range(4):
                if times and total + round(times[-1]) > 300_000:
                    break
                with tempfile.NamedTemporaryFile(dir=output.parent) as body:
                    start = datetime.now().isoformat(timespec="seconds")
                    response = request(endpoint, query, body.name)
                    end = datetime.now().isoformat(timespec="seconds")
                    code, seconds, size = response.stdout.split()
                    ms = round(float(seconds) * 1000, 3)
                    digest = hashlib.sha256()
                    rows = -1
                    header = body.read(250)
                    body.seek(0)
                    while block := body.read(1024 * 1024):
                        digest.update(block)
                        rows += block.count(b"\n")
                    ok = (response.returncode == 0 and code == "200" and body.tell() == int(size)
                          and header.startswith(b"?") and rows >= 0)
                    if name.startswith("result-size-"):
                        ok = ok and rows == int(query.split()[-1])
                    error = "" if ok else (response.stderr + repr(header))[:350]
                    writer.writerow([name, run, code, response.returncode, ms, size, rows,
                                     digest.hexdigest(), start, end, error])
                    log.flush()
                if not ok:
                    times.clear()
                    break
                if run:
                    times.append(ms)
                    total += round(ms)
            median = statistics.median_high(times) if times else None
            print(name, median, flush=True)
            medians.append(median)
    check_repository(endpoint)
    good = [value for value in medians if value is not None]
    print("completed", len(good), "of", len(medians))
    if good:
        print("sum, mean, geometric mean, median (ms)", sum(good), statistics.mean(good),
              statistics.geometric_mean(good), statistics.median(good))
    for penalty in (2, 10):
        print(f"P{penalty}", statistics.geometric_mean(
            value if value is not None else penalty * 300_000 for value in medians))
    if len(good) != len(medians):
        raise SystemExit("Incomplete run, see the TSV for failures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path, help="Directory containing queries/")
    parser.add_argument("output", type=Path, help="New output TSV")
    parser.add_argument("--port", type=int, default=18897)
    args = parser.parse_args()
    measure(f"http://127.0.0.1:{args.port}/rdf4j-server/repositories/truthy",
            workload(args.dataset), args.output)

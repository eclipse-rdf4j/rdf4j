# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Run only the RDF4J extension on a ready local Truthy repository."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
from measure import check_repository


def workload(root=ROOT, *, identifiers=False):
    directory, manifest, start, size = (
        ("identifiers", "identifiers.sha256", 19, 6) if identifiers else ("queries", "inputs.sha256", 1, 18))
    entries = (root / manifest).read_text().splitlines()
    paths = sorted((root / directory).glob("*.rq"))
    if len(entries) != size or len(paths) != size:
        raise ValueError(f"Expected {size} RDF4J extension queries in {directory}")
    queries = []
    for index, (path, line) in enumerate(zip(paths, entries), start):
        query = path.read_bytes()
        if (line.split() != [hashlib.sha256(query).hexdigest(), directory + "/" + path.name]
                or not path.name.startswith(f"{index:02}-")):
            raise ValueError(f"Query manifest mismatch at {path}")
        queries.append((path.stem, query))
    return queries


def request(endpoint, query, ask, body):
    media = "application/sparql-results+json" if ask else "text/tab-separated-values"
    response = subprocess.check_output([
        "curl", "-q", "-fsS", "--max-time", "300", "--http1.1", "-o", str(body),
        "-w", "%{http_code} %{time_total} %{size_download} %{content_type}",
        "-H", "Content-Type: application/sparql-query", "-H", "Accept: " + media,
        "--data-binary", "@-", endpoint + "?timeout=300",
    ], input=query)
    status, seconds, size, content = response.decode().split(maxsplit=3)
    if status != "200" or content.split(";")[0].strip().lower() != media:
        raise ValueError(f"Unexpected response: {response!r}")
    return float(seconds) * 1000, int(size)


def answer(number, data):
    if number == "06":
        result = json.loads(data).get("boolean")
        if type(result) is not bool:
            raise ValueError("Missing ASK boolean")
        return json.dumps(result)
    if "08" <= number <= "14" or number in {"16", "18", "20", "22", "24"}:
        header = "?count"
    elif number in {"19", "21", "23"}:
        header = "?item\t?identifier"
    else:
        header = {"05": "?item\t?label\t?country", "07": "?item", "15": "?language\t?count"}.get(
            number, "?item\t?label")
    lines = data.decode().removesuffix("\n").split("\n")
    if (not data.endswith(b"\n") or lines[0] != header
            or any(line.count("\t") != header.count("\t") or not line for line in lines[1:])):
        raise ValueError("Unexpected TSV shape")
    if header == "?count":
        if len(lines) != 2 or not lines[1].isascii() or not lines[1].isdigit():
            raise ValueError("Expected one nonnegative count")
        return lines[1]
    if len(lines) - 1 > {"04": 25, "17": 100}.get(number, len(lines)):
        raise ValueError("LIMIT exceeded")
    return str(len(lines) - 1)


def signature(number, data, value):
    if number in {"01", "02", "03", "05", "07", "19", "21", "23"}:
        return Counter(data.split(b"\n")[1:-1])
    if number == "15":
        return data
    return value


def measure(endpoint, queries, output, repeats):
    if repeats < 1:
        raise ValueError("At least one measured repeat is required")
    check_repository(endpoint)
    medians = []
    with output.open("x", newline="", encoding="utf-8") as log, tempfile.TemporaryDirectory(
            dir=output.parent) as scratch:
        writer = csv.writer(log, delimiter="\t", lineterminator="\n")
        writer.writerow("query run ms bytes sha256 answer".split())
        body = Path(scratch) / "reply"
        for name, query in queries:
            times = []
            for run in range(repeats + 1):
                ms, size = request(endpoint, query, name.startswith("06-"), body)
                data = body.read_bytes()
                if size != len(data):
                    raise ValueError(f"Incomplete response for {name}")
                value = answer(name[:2], data)
                writer.writerow([name, run, round(ms, 3), size, hashlib.sha256(data).hexdigest(), value])
                log.flush()
                if run == 0:
                    first, first_ms = signature(name[:2], data, value), ms
                else:
                    if first != signature(name[:2], data, value):
                        raise ValueError(f"Changed answer or row count for {name}")
                    times.append(ms)
            medians.append(statistics.median_high(times))
            print(name, "first_ms", round(first_ms, 3), "median_ms", round(medians[-1], 3), flush=True)
    check_repository(endpoint)
    print("RDF4J extension", len(medians), "queries, measured repeats", repeats)
    print("sum, mean, geometric mean, median (ms)", sum(medians), statistics.mean(medians),
          statistics.geometric_mean(medians), statistics.median(medians))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New extension output TSV")
    parser.add_argument("--port", type=int, default=18897)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--identifiers", action="store_true", help="Run only identifier searches 19–24")
    args = parser.parse_args()
    measure(f"http://127.0.0.1:{args.port}/rdf4j-server/repositories/truthy",
            workload(identifiers=args.identifiers), args.output, args.repeats)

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


def workload(root=ROOT, *, identifiers=False, misses=False, outside=False):
    if sum((identifiers, misses, outside)) > 1:
        raise ValueError("Select only one RDF4J extension workload")
    if identifiers:
        directory, start, size = "identifiers", 19, 6
    elif misses:
        directory, start, size = "misses", 25, 4
    elif outside:
        directory, start, size = "outside", 29, 8
    else:
        directory, start, size = "queries", 1, 18
    manifest = "inputs.sha256" if directory == "queries" else directory + ".sha256"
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
    if "08" <= number <= "14" or number in {"16", "18", "20", "22", "24", "26", "28", "30", "32"}:
        header = "?count"
    elif number in {"19", "21", "23", "25", "27", "29", "31", "33", "34", "35", "36"}:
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
        value = lines[1]
    else:
        value = str(len(lines) - 1)
    if number in {"25", "26", "27", "28"} and int(value) != 0:
        raise ValueError(f"Expected zero matches for query {number}")
    expected = {"29": 1712, "30": 9894, "31": 0, "32": 0,
                "33": 663, "34": 346, "35": 0, "36": 0}.get(number)
    if expected is not None and int(value) != expected:
        raise ValueError(f"Expected {expected} matches for query {number}, got {value}")
    if len(lines) - 1 > {"04": 25, "17": 100}.get(number, len(lines)):
        raise ValueError("LIMIT exceeded")
    return value


def signature(number, data, value):
    if number in {"01", "02", "03", "05", "07", "19", "21", "23", "25", "27", "29", "31", "33", "34", "35", "36"}:
        return Counter(data.split(b"\n")[1:-1])
    if number == "15":
        return data
    return value


# Direct POSC scan of the pinned Truthy snapshot. Each digest covers sorted TSV
# bindings, with duplicates, excluding the header and final line terminator.
IDENTIFIER_ROWS = {
    "19": "a2fc25266590ed673051aaf8dba4919614f21aeccc98ee6d1efab492cd02c417",
    "21": "b645e5a7a8cd7824a9b9cbc1146267567f3ec5a502cdcc15edd57dfd26c0a145",
    "23": "58910beba979df252203cf7ef1187b15c6e06de329ef5f965b709868e95e8835",
    "29": "665b9172c36beac13b094352fae2c00fa037a5f900bf61afc76e18d1fc195829",
    "33": "147219f57e58e966c09df0f58eae3b076853210be30ad9855db9d945ff69f931",
    "34": "51ce8c67752f7958eee8004137fcb1d0bcff9366ed5747d51145b3a89a8aa6be",
}


def check_identifiers(name, data, value):
    number = name[:2]
    expected = {"19": 3, "20": 92, "21": 2646, "22": 39835, "23": 26, "24": 199}.get(number)
    if expected is not None and int(value) != expected:
        raise ValueError(f"{name} expected {expected} matches, got {value}")
    if number in IDENTIFIER_ROWS:
        rows = data.removesuffix(b"\n").split(b"\n")[1:]
        digest = hashlib.sha256(b"\n".join(sorted(rows))).hexdigest()
        if digest != IDENTIFIER_ROWS[number]:
            raise ValueError(f"{name} returned different identifier bindings")


def process_sampler(pid):
    """Read process-wide counters from macOS sys/resource.h rusage_info_v2."""
    if sys.platform != "darwin" or not 0 < pid < 2**31:
        raise ValueError("Server I/O sampling requires macOS and a positive server PID")
    import ctypes as c

    read = c.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_pid_rusage
    read.argtypes = [c.c_int, c.c_int, c.c_void_p]
    # The 16-byte UUID precedes 18 uint64 fields in version 2.
    info = (c.c_uint64 * 20)()

    def sample():
        if read(pid, 2, info) != 0:
            raise OSError(c.get_errno(), f"Cannot sample server PID {pid}")
        return info[10], info[6], info[18], info[19]

    return sample


def measure(endpoint, queries, output, repeats, *, sample=None):
    if repeats < 1:
        raise ValueError("At least one measured repeat is required")
    check_repository(endpoint)
    medians = []
    with output.open("x", newline="", encoding="utf-8") as log, tempfile.TemporaryDirectory(
            dir=output.parent) as scratch:
        writer = csv.writer(log, delimiter="\t", lineterminator="\n")
        fields = "query run ms bytes sha256 answer".split()
        if sample is not None:
            fields.extend(["pageins", "read_bytes", "written_bytes"])
        writer.writerow(fields)
        process_start = None
        body = Path(scratch) / "reply"
        for name, query in queries:
            times = []
            for run in range(repeats + 1):
                if sample is not None:
                    start, *before = sample()
                    if process_start is None:
                        process_start = start
                    if start != process_start:
                        raise ValueError("Server process changed between requests")
                ms, size = request(endpoint, query, name.startswith("06-"), body)
                changes = []
                if sample is not None:
                    end, *after = sample()
                    changes = [b - a for a, b in zip(before, after)]
                    if end != start or min(changes) < 0:
                        raise ValueError(f"Server changed or counters decreased during {name}")
                data = body.read_bytes()
                if size != len(data):
                    raise ValueError(f"Incomplete response for {name}")
                value = answer(name[:2], data)
                if name[:2] >= "19":
                    check_identifiers(name, data, value)
                writer.writerow([name, run, round(ms, 3), size, hashlib.sha256(data).hexdigest(), value, *changes])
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
    parser.add_argument("--server-pid", type=int, help="Include macOS server page-ins and disk bytes per request")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--misses", action="store_true", help="Run only verified misses 25–28")
    group.add_argument("--outside", action="store_true", help="Run only outside-alphabet searches 29–36")
    group.add_argument("--identifiers", action="store_true", help="Run only identifier searches 19–24")
    args = parser.parse_args()
    measure(f"http://127.0.0.1:{args.port}/rdf4j-server/repositories/truthy",
            workload(identifiers=args.identifiers, misses=args.misses, outside=args.outside),
            args.output, args.repeats,
            sample=process_sampler(args.server_pid) if args.server_pid is not None else None)

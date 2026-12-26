# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Independent Wikidata workload audit and loopback-only HTTP runner."""
import argparse
from collections import Counter
import hashlib
import http.client
import json
import math
from pathlib import Path
import re
import statistics
import time
import urllib.request

ROOT = Path(__file__).resolve().parent
SOURCES = json.loads((ROOT / "sources.json").read_text())
MDB = "https://raw.githubusercontent.com/MillenniumDB/benchmark/39fd57a1aa7c8d7ca9dd5943ea7d0fab9b375be5"
WDQS = "https://ad-research.cs.uni-freiburg.de/benchmarks/wdqs-queries/wikidata-queries.tsv"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rows(name, text):
    for line in text.splitlines():
        if name == "wdqs":
            key, query = line.split("\t", 1)
        else:
            key, pattern = line.split(",", 1)
            projection = "?x" if name == "property_paths" else "*"
            query = f"SELECT DISTINCT {projection} WHERE {{ {pattern.strip()} }} LIMIT 100000"
        yield key, query


def verify(name, data):
    spec = SOURCES[name]
    if sha(data) != spec["raw"]:
        raise ValueError(f"{name} source checksum mismatch")
    queries = list(rows(name, data.decode()))
    digest = sha(json.dumps(queries, separators=(",", ":")).encode())
    if (digest != spec["wrapped"] or len(queries) != spec["rows"]
            or len(set(q for _, q in queries)) != spec["unique"]):
        raise ValueError(f"{name} wrapper or count mismatch")
    return queries


def fetch(folder):
    folder.mkdir()
    for name in SOURCES:
        url = WDQS if name == "wdqs" else f"{MDB}/queries/sparql_{name}.txt"
        with urllib.request.urlopen(url, timeout=60) as response:
            data = response.read()
        verify(name, data)
        (folder / name).write_bytes(data)


def dependencies(query):
    # Conservative screen for these frozen inputs only. Exclude declarations and literals.
    text = re.sub(r"(?i)\bPREFIX\s+[\w-]*:\s*<[^>]+>", "", query)
    text = re.sub(r"""\"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""", "", text)
    features = {
        "statement": r"\b(?:p|ps|psv|psn|wdno):|wikidata.org/prop/(?:P\d|statement/|novalue/)",
        "qualifier": r"\bpq[vn]?:|wikidata.org/prop/qualifier/",
        "reference": r"\b(?:pr[vn]?|prov):|wikidata.org/prop/reference/|w3.org/ns/prov#",
        "service": r"\bSERVICE\b",
    }
    return sorted(key for key, expr in features.items() if re.search(expr, text, re.I))


def inventory(folder, suite):
    queries = verify(suite, (folder / suite).read_bytes())
    for number, (key, query) in enumerate(queries, 1):
        yield {"suite": suite, "ordinal": number, "id": key, "query_sha256": sha(query.encode()),
               "dependencies": dependencies(query)}, query


def answer(query, data):
    doc = json.loads(data)
    variables = doc["head"]["vars"]
    if not isinstance(variables, list) or len(set(variables)) != len(variables):
        raise ValueError("Invalid result head")
    bindings = doc["results"]["bindings"]
    if not isinstance(bindings, list):
        raise ValueError("Expected tuple results")
    review = []
    if re.search(r"(?i)\b(SAMPLE|GROUP_CONCAT|RAND|UUID|NOW)\s*\(", query):
        review.append("expression")
    limits = re.findall(r"(?i)\bLIMIT\s+(\d+)", query)
    if limits and (len(re.findall(r"(?i)\bSELECT\b", query)) > 1 or len(bindings) >= int(limits[-1])):
        review.append("cut")
    encoded = []
    for row in bindings:
        if not isinstance(row, dict) or not set(row).issubset(variables):
            raise ValueError("Unexpected binding")
        for term in row.values():
            if term["type"] not in {"literal", "uri", "bnode", "typed-literal"} or not isinstance(term["value"], str):
                raise ValueError("Invalid RDF term")
            if term["type"] == "bnode" and "blank" not in review:
                review.append("blank")
        encoded.append(json.dumps(row, sort_keys=True, separators=(",", ":")))
    core = re.sub(r"(?i)PREFIX\s+\S+:\s*<[^>]*>", "", query).strip()
    if re.match(r"(?i)SELECT DISTINCT ", core) and len(encoded) != len(set(encoded)):
        raise ValueError("Duplicate DISTINCT solution")
    if query.startswith("SELECT DISTINCT ") and query.endswith("} LIMIT 100000"):
        expected = {"x"} if query.startswith("SELECT DISTINCT ?x ") else set(re.findall(r"\?(\w+)", query))
        if set(variables) != expected:
            raise ValueError("Unexpected MillenniumDB projection")
    if query.endswith("LIMIT 100000") and len(encoded) > 100000:
        raise ValueError("LIMIT exceeded")
    ordered = bool(re.search(r"(?i)\bORDER\s+BY\b", query))
    prefix = json.dumps(sorted(variables)) + "\n"
    digest = sha((prefix + "\n".join(encoded)).encode())
    bag = sha((prefix + "\n".join(sorted(encoded))).encode())
    return {"rows": len(encoded), "review": review, "ordered": ordered, "bag": bag,
            "digest": digest if ordered else bag}


def summary(records):
    values = sorted(r["ms"] for r in records if r["status"] == "ok")
    count = len(values)
    out = {"total": len(records), "completed": count, "statuses": dict(Counter(r["status"] for r in records))}
    if count:
        out.update(bins=[sum(t <= 1000 for t in values), sum(1000 < t <= 5000 for t in values),
                         sum(t > 5000 for t in values)], sum_ms=sum(values), mean=statistics.mean(values),
                   geometric=statistics.geometric_mean(values), median=statistics.median(values),
                   p95=values[math.ceil(count * .95) - 1], p99=values[math.ceil(count * .99) - 1])
    return out


def smoke(folder, report):
    import subprocess
    import tempfile
    import xml.etree.ElementTree as xml

    props = {p.get("name"): p.get("value") for p in xml.parse(report).findall(".//property")}
    lines = [f'{suite}\t{info["ordinal"]}\t{info["id"]}\t{q}\n'
             for suite in SOURCES for info, q in inventory(folder, suite)]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(Path(props["java.home"]) / "bin/java"), "-XX:ActiveProcessorCount=2",
                        f"-Djava.io.tmpdir={tmp}", "-cp", props["java.class.path"], str(ROOT / "Smoke.java")],
                       input="".join(lines).encode(), check=True)


def execute(args, query, record):
    """Measure arrival of the chunk completing the first solution and the last byte."""
    media = "application/sparql-results+json"
    connection = http.client.HTTPConnection("127.0.0.1", args.port, timeout=args.timeout)
    data = bytearray()
    start = time.monotonic()
    record.update(start_ns=time.time_ns(), first_ms=None, first_body_ms=None, last_body_ms=None, status="failed")
    decoder = json.JSONDecoder()
    try:
        path = f"/rdf4j-server/repositories/{args.repository}?timeout={args.timeout}"
        connection.request("POST", path, query.encode(), {"Accept": media, "Content-Type": "application/sparql-query"})
        with connection.getresponse() as response:
            record["http"] = response.status
            while chunk := response.read1(65536):
                end = time.monotonic()
                record["last_body_ms"] = (end - start) * 1000
                if not data:
                    record["first_body_ms"] = record["last_body_ms"]
                data.extend(chunk)
                if end - start > args.timeout:
                    raise TimeoutError("Client deadline")
                if record["first_ms"] is None:
                    match = re.search(rb'"bindings"\s*:\s*\[\s*\{', data)
                    if match:
                        try:
                            decoder.raw_decode(data[match.end() - 1:].decode(errors="ignore"))
                            record["first_ms"] = (end - start) * 1000
                        except json.JSONDecodeError:
                            pass
            record["ms"] = (time.monotonic() - start) * 1000
            record["end_ns"] = time.time_ns()
            if response.status != 200 or response.headers.get_content_type() != media or response.length:
                raise ValueError("HTTP error, wrong media type or partial body")
        record.update(answer(query, data))
        record["status"] = "ok"
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError) as error:
        record.update(error=str(error), elapsed_ms=(time.monotonic() - start) * 1000)
    finally:
        record.setdefault("end_ns", time.time_ns())
        record.update(bytes=len(data), body_sha256=sha(data))
        connection.close()
    # Optional correctness evidence, written after timing. Keep raw bytes tied to this request.
    if record["status"] == "ok" and getattr(args, "cuts", None) and re.search(r"(?i)\bLIMIT\b", query):
        with (args.cuts / f'{record["ordinal"]}.json').open("xb") as capture:
            capture.write(data)


def run(args):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.repository) or args.timeout < 1:
        raise ValueError("Invalid repository or timeout")
    records = list(inventory(args.folder, args.suite))
    meta = json.loads(args.metadata.read_text())
    for field in ["build", "dataset", "dataset_sha256", "statements", "cache", "resources", "telemetry"]:
        if not meta.get(field):
            raise ValueError("Missing metadata " + field)
    if meta["dataset"] not in {"truthy", "millennium-filtered", "full-wikidata"}:
        raise ValueError("Specify truthy, millennium-filtered or full-wikidata")
    if args.suite == "wdqs" and meta["dataset"] == "millennium-filtered":
        raise ValueError("Freiburg requires Truthy or full Wikidata")
    if not re.fullmatch("[a-f0-9]{64}", meta["dataset_sha256"]):
        raise ValueError("Expected dataset SHA-256")
    with args.output.open("x") as out:
        if getattr(args, "cuts", None):
            args.cuts.mkdir()
        print(json.dumps(dict(meta=meta, suite=args.suite, timeout=args.timeout,
                              source=SOURCES[args.suite])), file=out, flush=True)
        for info, query in records:
            if args.suite == "wdqs" and info["ordinal"] == 133:
                info.update(status="unsupported", error="Duplicate pr: prefix")
            elif "service" in info["dependencies"]:
                info.update(status="unsupported", error="SERVICE excluded")
            elif meta["dataset"] == "truthy" and info["dependencies"]:
                info.update(status="coverage")
            else:
                execute(args, query, info)
            print(json.dumps(info), file=out, flush=True)


def read_run(folder, path):
    with path.open() as file:
        header = json.loads(next(file))
        records = list(map(json.loads, file))
    suite = header["suite"]
    expected = list(inventory(folder, suite))
    if header["source"] != SOURCES[suite] or len(records) != len(expected):
        raise ValueError(f"Incomplete or mismatched run {path}")
    for record, (info, _) in zip(records, expected):
        if any(record.get(key) != value for key, value in info.items()):
            raise ValueError(f"Wrong query order or identity {path}")
    return header, records


def report(folder, files):
    previous = None
    for path in files:
        header, rows_done = read_run(folder, path)
        unique = {}
        for row in rows_done:
            unique.setdefault(row["query_sha256"], row)
        print(json.dumps({"file": str(path), "header": header, "all": summary(rows_done),
                          "first_occurrences": summary(list(unique.values()))}))
        if previous:
            old, baseline = previous
            if (old["suite"] != header["suite"] or old["timeout"] != header["timeout"]
                    or any(old["meta"][k] != header["meta"][k] for k in
                           ("dataset", "dataset_sha256", "statements", "resources", "cache"))):
                raise ValueError("Incompatible runs")
            for left, right in zip(baseline, rows_done):
                if left["status"] != "ok" or right["status"] != "ok":
                    decision = "incomplete"
                elif left["review"] or right["review"]:
                    decision = "independent-validation-required"
                elif left["digest"] != right["digest"]:
                    decision = "order-review" if left["bag"] == right["bag"] else "mismatch"
                else:
                    decision = "match"
                print(json.dumps({"ordinal": left["ordinal"], "decision": decision}))
        previous = header, rows_done


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("fetch", "audit", "smoke", "report", "run"):
        cmd = commands.add_parser(name)
        cmd.add_argument("folder", type=Path)
        if name == "smoke":
            cmd.add_argument("surefire_xml", type=Path)
        elif name == "report":
            cmd.add_argument("files", type=Path, nargs="+")
        elif name == "run":
            cmd.add_argument("suite", choices=SOURCES)
            cmd.add_argument("metadata", type=Path)
            cmd.add_argument("output", type=Path)
            cmd.add_argument("--cuts", type=Path, help="New evidence directory for LIMIT response bodies")
            cmd.add_argument("--repository", default="truthy")
            cmd.add_argument("--port", type=int, default=18897)
            cmd.add_argument("--timeout", type=int, default=300)
    args = parser.parse_args()
    if args.action == "fetch":
        fetch(args.folder)
    elif args.action == "audit":
        for suite in SOURCES:
            for info, _ in inventory(args.folder, suite):
                print(json.dumps(info))
    elif args.action == "smoke":
        smoke(args.folder, args.surefire_xml)
    elif args.action == "report":
        report(args.folder, args.files)
    else:
        run(args)


if __name__ == "__main__":
    main()

# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Validate one query at a time against an independent offline reference."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

import external


def exact(candidate, reference):
    review = set(candidate["review"] + reference["review"])
    for item in ("expression", "blank", "cut"):
        if item in review:
            return "unknown-capped" if item == "cut" else "unknown-" + item
    if candidate["bag"] != reference["bag"] or candidate["rows"] != reference["rows"]:
        return "mismatch"
    return "match" if candidate["digest"] == reference["digest"] else "order-review"


def key(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"))


def unlimited(query):
    if len(re.findall(r"(?i)\bSELECT\b", query)) != 1 or re.search(r"(?i)\bOFFSET\b", query):
        return None
    return re.fullmatch(r"(?is)(.*\})\s+LIMIT\s+(\d+)\s*", query)


def cut(query, candidate, meta, stream):
    """Check a bounded candidate against sorted, uncapped, complete solution rows."""
    proof = external.answer(query, candidate)
    if proof["ordered"]:
        return "unknown-ordered-cut"
    limit = unlimited(query)
    if not limit:
        return "unknown-scope"
    for item in ("blank", "expression"):
        if item in proof["review"]:
            return "unknown-" + item
    doc = json.loads(candidate)
    variables = meta["variables"]
    if sorted(variables) != sorted(doc["head"]["vars"]):
        return "mismatch"
    wanted = Counter(map(key, doc["results"]["bindings"]))
    distinct = bool(re.search(r"(?i)\bSELECT\s+DISTINCT\b", query))
    digest = hashlib.sha256()
    previous = None
    count = 0
    for line in stream:
        digest.update(line)
        row = json.loads(line)
        if not isinstance(row, dict) or not set(row).issubset(variables):
            return "unknown-invalid-reference"
        for term in row.values():
            if term["type"] == "bnode":
                return "unknown-blank"
            if term["type"] not in {"uri", "literal", "typed-literal"} or not isinstance(term["value"], str):
                return "unknown-invalid-reference"
        current = key(row)
        if previous is not None and current < previous:
            return "unknown-unsorted"
        if distinct and current == previous:
            return "unknown-duplicate-reference"
        previous = current
        if wanted[current]:
            wanted[current] -= 1
        count += 1
    if count != meta["rows"] or digest.hexdigest() != meta["sha256"]:
        return "unknown-incomplete"
    if any(wanted.values()) or proof["rows"] != min(count, int(limit[2])):
        return "mismatch"
    return "valid-cut"


def check(query, row, ref, directory, cuts):
    if row["status"] != "ok" or not ref or ref.get("status") != "ok" or ref.get("complete") is not True:
        return "unknown-incomplete"
    if ref["query_sha256"] != row["query_sha256"]:
        return "unknown-query"
    number = str(row["ordinal"])
    if ref["mode"] == "original":
        raw = (directory / (number + ".json")).read_bytes()
        if external.sha(raw) != ref["sha256"]:
            return "unknown-incomplete"
        expected = external.answer(query, raw)
        if expected["rows"] != ref["rows"]:
            return "unknown-incomplete"
        return exact(row, expected)
    if ref["mode"] == "uncapped":
        match = unlimited(query)
        if not match or external.sha(match[1].encode()) != ref["executed_sha256"]:
            return "unknown-scope"
        if cuts is None:
            return "unknown-missing-body"
        raw = (cuts / (number + ".json")).read_bytes()
        if external.sha(raw) != row["body_sha256"]:
            return "unknown-missing-body"
        with (directory / (number + ".jsonl")).open("rb") as stream:
            return cut(query, raw, ref, stream)
    return "unknown-scope"


def compare(folder, run, directory, cuts):
    header, rows = external.read_run(folder, run)
    manifest = json.loads((directory / "manifest.json").read_bytes())
    if (not manifest["engine"] or manifest["suite"] != header["suite"]
            or any(manifest[k] != header["meta"][k] for k in ("dataset", "dataset_sha256", "statements"))):
        raise ValueError("Unmatched reference provenance")
    decisions = Counter()
    for row, (_, query) in zip(rows, external.inventory(folder, header["suite"])):
        ordinal = row["ordinal"]
        ref = manifest["references"].get(str(ordinal))
        try:
            verdict = check(query, row, ref, directory, cuts)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            verdict = "unknown-invalid-evidence"
            print(json.dumps({"ordinal": ordinal, "error": str(error)}))
        decisions[verdict] += 1
        print(json.dumps({"ordinal": ordinal, "decision": verdict}))
    print(json.dumps({"suite": header["suite"], "engine": manifest["engine"], "decisions": decisions}))
    return set(decisions) <= {"match", "valid-cut"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("run", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--cuts", type=Path)
    args = parser.parse_args()
    if not compare(args.inputs, args.run, args.reference, args.cuts):
        raise SystemExit(1)

# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Print a single UTF-8 SPARQL request or list the available search cases."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parent
MODES = ("unrestricted", "bound", "languages", "held-out")


def condition(form, needle):
    literal = json.dumps(needle, ensure_ascii=False)
    if form == "raw":
        operand = "STR(?label)"
    elif form == "fold":
        operand = "LCASE(STR(?label))"
    elif form == "direct" or re.fullmatch("[a-z]+(-[a-z0-9]+)*", form):
        operand = "?label"
        if form != "direct":
            literal += "@" + form
    else:
        raise ValueError(f"Unknown operand form {form!r}")
    return f"  FILTER(CONTAINS({operand}, {literal}))\n"


def cases(mode):
    filename = "cases" if mode in ("unrestricted", "bound") else mode
    with (ROOT / (filename + ".tsv")).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if mode == "languages":
                yield row["tag"], row["tag"], row["needle"], row["request_sha256"]
            elif mode == "held-out":
                yield row["name"], "raw", row["needle"], row["request_sha256"]
            else:
                yield row["name"], row["form"], row["needle"], row[mode + "_sha256"]


def queries(mode):
    if mode not in MODES:
        raise ValueError(f"Unknown search mode {mode!r}")
    if mode in ("bound", "languages"):
        reference = (ROOT / "subjects.rq").read_text(encoding="utf-8")
        prefix = reference.removesuffix("}\n")
        if mode == "languages":
            prefix = prefix.replace("SELECT ?item ?label", "SELECT (COUNT(*) AS ?count)", 1)
        suffix = "}\n"
    else:
        prefix = ("SELECT ?item ?label WHERE {\n"
                  "  ?item <http://www.w3.org/2000/01/rdf-schema#label> ?label .\n")
        suffix = "} LIMIT 25\n"
    result = {}
    for name, form, needle, digest in cases(mode):
        body = (prefix + condition(form, needle) + suffix).encode("utf-8")
        if name in result or hashlib.sha256(body).hexdigest() != digest:
            raise ValueError(f"Duplicate or changed query {name!r} in {mode}")
        result[name] = body
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("name", nargs="?")
    args = parser.parse_args()
    requests = queries(args.mode)
    if args.name is None:
        print("\n".join(requests))
    elif args.name in requests:
        sys.stdout.buffer.write(requests[args.name])
    else:
        parser.error(f"Unknown case {args.name!r}")

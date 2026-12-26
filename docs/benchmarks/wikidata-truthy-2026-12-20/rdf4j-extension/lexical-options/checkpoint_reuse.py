# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Check closed benchmark receipts for observed zero-replay reuse. Never open a repository."""

import argparse
import json
import re
from pathlib import Path


NAMES = ("adjacency.snapshot", "adjacency.snapshot.meta")
RESTORE = "Restored LMDB adjacency checkpoint for "
SAVE = "Saved LMDB adjacency checkpoint for "


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def image(files):
    require(set(files) == set(NAMES), "expected one payload and descriptor")
    # st_blocks can change after the APFS writer has closed.
    return {k: [dev, ino, size, mtime] for k, (dev, ino, size, _, mtime) in files.items()}


def check_log(path, build, visits, pages):
    markers = [SAVE, RESTORE, "Built in-memory adjacency structures:", "Graceful shutdown complete",
               "Native LMDB statistics on shutdown", "Published in-memory adjacency structures:"]
    records = {key: [] for key in markers}
    with path.open(encoding="utf-8", errors="replace") as stream:
        for i, line in enumerate(stream):
            for key in markers:
                if key in line:
                    records[key].append((i, line))
            require(not any(x in line for x in ("Discarding LMDB adjacency checkpoint",
                    "Cannot seal optional LMDB adjacency checkpoint", "Cannot certify clean native state",
                    "Could not persist clean ValueStore ref-count marker", "No room for optional adjacency",
                    "Cannot save optional LMDB adjacency checkpoint")), "checkpoint warning")
            if not build:
                require("Adjacency plane:" not in line and "Adjacency lexical: workers=" not in line, "rebuild")
    require(records[markers[3]] and records[markers[4]], "shutdown not observed")
    require(not records[RESTORE if build else SAVE], "wrong event")
    (work, line), = records[markers[2]]
    require(re.findall(r"\bpass3SourceVisits=(\d+)\b", line) == [str(visits)], "wrong visits")
    (event, line), = records[SAVE if build else RESTORE]
    if build:
        require(work < event and " at revision 0 in " in line, "missing initial save")
        ready = event
    else:
        (publish, publication), = records[markers[5]]
        require(event < work < publish and " with 0 replay bytes in " in line
                and re.search(r"\blexical=restored\b", publication)
                and re.search(rf"\blexicalPages={pages}/{pages}\b", publication), "incomplete restore")
        ready = publish
    require(all(i > ready for key in markers[3:5] for i, _ in records[key]), "shutdown order")


def receipt(path, build, jar):
    s, c, post = (json.loads((path / name).read_bytes())
                  for name in ("session.json", "complete.json", "post-close.json"))
    require(s["phase"] == "closed" and s["sha256"] == jar and
            s["mode"] in (("build",) if build else ("benchmark", "verify", "serve")), "owner or mode")
    require(s["start_ns"] < s["ready_ns"] <= s["stop_ns"] < s["end_ns"] == post["closed_ns"]
            and c["duration_ns"] == s["end_ns"] - s["start_ns"]
            and s["code"] == post["code"] in (0, 143)
            and all(s[k] == c[k] for k in ("token", "mode", "native", "end_ns", "code", "image")),
            "close mismatch")
    report = s["report"]
    n, pages = report["population"], c["pages"]
    visits = 2 * n if build else 0
    require(n > 0 and pages > 0 and c["lexicalBytes"] > 0 and c["changed"] is build
            and c["restored"] is (not build) and c["pass3"] == visits and c["saves"] == int(build)
            and all(report[k] == c[k] for k in ("pages", "lexicalBytes", "pass3", "saves", "restored")),
            "unexpected replay or coverage")
    check_log(path / "server.log", build, visits, pages)
    identities = image(c["image"])
    require(post["prior"] == s["before"] and (not s["before"] if build else image(s["before"]) == identities),
            "changed live image")
    require(set(post["files"]) == set(c["hashes"]) == set(NAMES), "unexpected side file")
    keys = list(map(tuple, s["native"]))
    require(len(keys) == 3 and all(len(k) == 2 for k in keys), "native identity")
    for name, record in post["files"].items():
        stable = [record[k] for k in ("dev", "ino", "bytes", "mtime_ns", "ctime_ns")]
        require("error" not in record and record["bytes"] > 0 and identities[name] == stable[:4]
                and stable == record["descriptor_after_hash"] == record["path_after_hash"]
                and record["sha256"] == c["hashes"][name] and re.fullmatch("[a-f0-9]{64}", record["sha256"]),
                "unstable hash for " + name)
        keys.append(tuple(stable[:2]))
    require(len(set(keys)) == 5 and len({k[0] for k in keys}) == 1, "file alias or mixed volumes")
    return (n, pages, keys, identities, c["hashes"]), s


def check(paths, writer, reader=None):
    reader = writer if reader is None else reader
    require(all(re.fullmatch("[a-f0-9]{64}", h) for h in (writer, reader)), "expected JAR SHA-256")
    require(len(paths) >= (2 if reader == writer else 3), "changed reader must also reopen its own close")
    seen = set()
    last = 0
    for i, path in enumerate(paths):
        facts, session = receipt(path, i == 0, reader if i else writer)
        if not i:
            initial = facts
        require(facts == initial and session["token"] not in seen and session["start_ns"] > last,
                "different store, checkpoint, population, repeated session or invalid order")
        seen.add(session["token"])
        last = session["end_ns"]
    return dict(writer=writer, reader=reader, observed_restores=len(paths) - 1,
                statements=initial[0], pages=initial[1], hashes=initial[4], last_seal_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--writer", required=True, help="expected writer JAR SHA-256")
    parser.add_argument("--reader", help="independently reviewed reader JAR SHA-256, defaults to writer")
    parser.add_argument("sessions", type=Path, nargs="+", help="build then closed reopens in order")
    args = parser.parse_args()
    print(json.dumps(check(args.sessions, args.writer, args.reader), sort_keys=True))

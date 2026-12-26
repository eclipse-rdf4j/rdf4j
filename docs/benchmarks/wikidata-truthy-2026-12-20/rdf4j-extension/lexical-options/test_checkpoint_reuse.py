# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Synthetic receipts. No repository, server, or JAR needed."""

import json
from pathlib import Path
import tempfile
import unittest

import checkpoint_reuse as reuse


A, B = "a" * 64, "b" * 64


def fixture(root, index, jar):
    path = root / str(index)
    path.mkdir()
    build = index == 0
    image = {name: [4, i, 500, index * 512, 30] for i, name in enumerate(reuse.NAMES, 8)}
    hashes = {name: "d" * 64 for name in image}
    files = {}
    for name, (dev, ino, size, _, mtime) in image.items():
        key = [dev, ino, size, mtime, 50]
        files[name] = dict(dev=dev, ino=ino, bytes=size, mtime_ns=mtime, ctime_ns=50,
                           path_after_hash=key, descriptor_after_hash=key, sha256=hashes[name])
    before = {} if build else image
    common = dict(token=f"{index:032x}", native=[[4, 1], [4, 2], [4, 3]], code=143,
                  image=image, end_ns=10 * index + 8, mode="build" if build else "verify")
    ready = dict(restored=not build, pass3=200 if build else 0, saves=int(build),
                 pages=32, lexicalBytes=200, population=100)
    session = dict(common, phase="closed", sha256=jar, before=before, report=ready,
                   start_ns=index * 10 + 1, ready_ns=index * 10 + 4, stop_ns=index * 10 + 6)
    complete = dict(common, hashes=hashes, changed=build, duration_ns=7, **ready)
    post = dict(code=143, closed_ns=common["end_ns"], files=files, prior=before)
    for key, data in (("session", session), ("complete", complete), ("post-close", post)):
        (path / (key + ".json")).write_text(json.dumps(data))
    lines = ["Built in-memory adjacency structures: pass3SourceVisits=" + str(ready["pass3"])]
    if build:
        lines.append("Saved LMDB adjacency checkpoint for fixture at revision 0 in 1 ms")
    else:
        lines.insert(0, "Restored LMDB adjacency checkpoint for fixture with 0 replay bytes in 1 ms")
        lines.append("Published in-memory adjacency structures: lexical=restored, lexicalPages=32/32")
    lines.extend(["Graceful shutdown complete", "Native LMDB statistics on shutdown"])
    (path / "server.log").write_text("\n".join(lines))
    return path


class Evidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.paths = [fixture(Path(temp.name), i, jar) for i, jar in enumerate((A, B, B))]

    def test_changed_reader_needs_pins_and_reopen(self):
        with self.assertRaises(ValueError):
            reuse.check(self.paths, A)
        with self.assertRaises(ValueError):
            reuse.check(self.paths[:2], A, B)
        result = reuse.check(self.paths, A, B)
        self.assertEqual(result["observed_restores"], 2)
        self.assertFalse(result["last_seal_verified"])

    def test_same_jar_and_different_block_allocation(self):
        path = self.paths[1] / "session.json"
        path.write_text(path.read_text().replace(B, A))
        self.assertEqual(reuse.check(self.paths[:2], A)["observed_restores"], 1)

    def test_fail_closed(self):
        for name, old, new in [
                ("session.json", '"phase": "closed"', '"phase": "failed"'),
                ("session.json", '"start_ns": 11', '"start_ns": 7'),
                ("complete.json", '"saves": 0', '"saves": 1'),
                ("complete.json", '"changed": false', '"changed": true'),
                ("post-close.json", '"ctime_ns": 50', '"ctime_ns": 51'),
                ("server.log", "0 replay", "100 replay"),
                ("server.log", "pass3SourceVisits=0", "pass3SourceVisits=200"),
                ("server.log", "lexicalPages=32/32", "lexicalPages=31/32"),
                ("server.log", "Graceful shutdown complete", "Shutdown timed out")]:
            path = self.paths[1] / name
            data = path.read_text()
            self.assertIn(old, data)
            with self.subTest(name=name, old=old), self.assertRaises(ValueError):
                path.write_text(data.replace(old, new))
                reuse.check(self.paths, A, B)
            path.write_text(data)

    def test_coherent_replacement_cannot_borrow_earlier_proof(self):
        for old, new in [("[4, 3]", "[4, 7]"), ("d" * 64, "e" * 64)]:
            for path in self.paths[1].glob("*.json"):
                path.write_text(path.read_text().replace(old, new))
            with self.subTest(old=old), self.assertRaises(ValueError):
                reuse.check(self.paths, A, B)
            for path in self.paths[1].glob("*.json"):
                path.write_text(path.read_text().replace(new, old))

    def test_shutdown_cannot_precede_save_or_publication(self):
        for path in self.paths[:2]:
            log = path / "server.log"
            original = log.read_text()
            lines = original.splitlines()
            with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, "shutdown order"):
                log.write_text("\n".join(lines[-2:] + lines[:-2]))
                reuse.check(self.paths, A, B)
            log.write_text(original)


if __name__ == "__main__":
    unittest.main()

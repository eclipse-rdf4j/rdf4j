# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
import io
import json
import unittest

import external
import reference
from test_external import body


SELECT = "SELECT ?x WHERE { ?x ?p ?o }"
LIMIT = SELECT + " LIMIT 2"


class ReferenceTest(unittest.TestCase):
    def test_bags_and_order(self):
        def compare(query, left, right):
            return reference.exact(external.answer(query, body(left)), external.answer(query, body(right)))
        self.assertEqual("match", compare(SELECT, "aba", "aab"))
        self.assertEqual("mismatch", compare(SELECT, "aba", "abb"))
        self.assertEqual("order-review", compare(SELECT + " ORDER BY ?x", "ab", "ba"))
        self.assertEqual("unknown-capped", compare(LIMIT, "ab", "ac"))
        self.assertEqual("unknown-capped", compare(LIMIT, "ab", "ab"))
        self.assertEqual("unknown-expression", compare("SELECT (SAMPLE(?x) AS ?x) {}", "a", "b"))
        blank = external.answer(SELECT, body("a").replace(b'"uri"', b'"bnode"'))
        self.assertEqual("unknown-blank", reference.exact(blank, blank))

    def test_reference_stream(self):
        def compare(query, candidate, full, missing=0):
            data = json.loads(body(full))
            rows = data["results"]["bindings"]
            raw = b"".join(json.dumps(row).encode() + b"\n" for row in rows)
            meta = dict(sha256=external.sha(raw), variables=["x"], rows=len(rows) + missing)
            return reference.cut(query, body(candidate), meta, io.BytesIO(raw))
        self.assertEqual("valid-cut", compare(LIMIT, "ab", "abc"))
        self.assertEqual("valid-cut", compare(LIMIT, "cb", "abc"))
        self.assertEqual("valid-cut", compare(LIMIT, "aa", "aabc"))
        self.assertEqual("mismatch", compare(LIMIT, "aa", "abc"))
        self.assertEqual("mismatch", compare(LIMIT, "ax", "abc"))
        self.assertEqual("mismatch", compare(LIMIT, "a", "abc"))
        self.assertEqual("unknown-incomplete", compare(LIMIT, "ab", "abc", 1))
        self.assertEqual("unknown-ordered-cut", compare(SELECT + " ORDER BY ?x LIMIT 2", "ab", "abc"))
        distinct = LIMIT.replace("SELECT", "SELECT DISTINCT")
        self.assertEqual("unknown-duplicate-reference", compare(distinct, "ab", "aabc"))
        with self.assertRaises(ValueError):
            compare(distinct, "aa", "abc")

    def test_reference_receipts(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch

        query_hash = external.sha(LIMIT.encode())
        raw = body("ac")
        row = dict(status="ok", ordinal=1, body_sha256=external.sha(raw), query_sha256=query_hash,
                   **external.answer(LIMIT, raw))
        full = b"".join(json.dumps(r).encode() + b"\n" for r in json.loads(body("abc"))["results"]["bindings"])
        receipt = dict(mode="uncapped", query_sha256=query_hash, executed_sha256=external.sha(SELECT.encode()),
                       sha256=external.sha(full), rows=3, variables=["x"], status="ok", complete=True)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "1.json").write_bytes(raw)
            (directory / "1.jsonl").write_bytes(full)
            def check(receipt):
                return reference.check(LIMIT, row, receipt, directory, directory)
            self.assertEqual("valid-cut", check(receipt))
            self.assertEqual("unknown-incomplete", check(dict(receipt, complete=False)))
            self.assertEqual("unknown-incomplete", check(dict(receipt, status="failed")))
            self.assertEqual("unknown-incomplete", check(None))
            self.assertEqual("unknown-incomplete", check(dict(receipt, sha256="bad")))
            self.assertEqual("unknown-query", check(dict(receipt, query_sha256="bad")))
            self.assertEqual("unknown-scope", check(dict(receipt, executed_sha256="bad")))
            self.assertEqual("unknown-capped", check(dict(receipt, mode="original", rows=2, sha256=external.sha(raw))))
            meta = dict(dataset="truthy", statements=1, dataset_sha256="1" * 64)
            manifest = dict(meta, engine="independent", suite="wdqs", references={"1": receipt})
            (directory / "manifest.json").write_text(json.dumps(manifest))
            with patch("external.read_run", return_value=({"meta": meta, "suite": "wdqs"}, [row])), \
                    patch("external.inventory", return_value=[({}, LIMIT)]):
                self.assertTrue(reference.compare(None, None, directory, directory))
                meta["statements"] = 2
                with self.assertRaises(ValueError):
                    reference.compare(None, None, directory, directory)
            (directory / "1.json").write_bytes(body("ab"))
            self.assertEqual("unknown-missing-body", check(receipt))

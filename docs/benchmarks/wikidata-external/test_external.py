# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
import json
import unittest

import external as ext


def body(values):
    return json.dumps({"head": {"vars": ["x"]}, "results": {"bindings": [
        {"x": {"type": "uri", "value": "urn:" + value}} for value in values
    ]}}).encode()


class OfflineTest(unittest.TestCase):
    def test_sources(self):
        pattern = "?x <urn:p> ?y . ?y <urn:q> ?z ."
        rows = list(ext.rows("multiple_pattern", f"7,{pattern}\n9,{pattern}\n"))
        self.assertEqual(["7", "9"], [item[0] for item in rows])
        self.assertEqual(rows[0][1], rows[1][1])
        self.assertEqual(f"SELECT DISTINCT * WHERE {{ {pattern} }} LIMIT 100000", rows[0][1])
        self.assertEqual([("2", "SELECT DISTINCT ?x WHERE { ?x <urn:p>+ ?x } LIMIT 100000")],
                         list(ext.rows("property_paths", "2,?x <urn:p>+ ?x")))
        self.assertEqual([("name", "SELECT * {} ")], list(ext.rows("wdqs", "name\tSELECT * {} \n")))
        with self.assertRaises(ValueError):
            ext.verify("wdqs", b"modified")

    def test_declarations_and_use(self):
        q = "PREFIX ps: <http://www.wikidata.org/prop/statement/> SELECT * WHERE { "
        self.assertEqual([], ext.dependencies(q + '?x ?p "ps:P1" }'))
        self.assertEqual(["statement"], ext.dependencies(q + "?x ps:P1 ?y }"))
        self.assertEqual(["qualifier", "reference"], ext.dependencies(
            "SELECT * { ?x <http://www.wikidata.org/prop/qualifier/P1> ?y . ?z prov:wasDerivedFrom ?x }"))
        self.assertIn("service", ext.dependencies("SELECT * { SERVICE SILENT <urn:x> {} }"))

    def test_answers(self):
        query = "SELECT ?x WHERE { ?x ?p ?o }"
        def key(text, values):
            return ext.answer(text, body(values))["digest"]
        self.assertEqual(key(query, "aab"), key(query, "baa"))
        self.assertNotEqual(key(query, "aab"), key(query, "abb"))
        self.assertNotEqual(key(query + " ORDER BY ?x", "ab"), key(query + " ORDER BY ?x", "ba"))
        with self.assertRaises(ValueError):
            key(query.replace("SELECT", "SELECT DISTINCT"), "aa")
        with self.assertRaises(ValueError):
            ext.answer(query, body("a")[:-1])
        self.assertTrue(ext.answer(query + " LIMIT 2", body("ab"))["review"])
        self.assertFalse(ext.answer(query + " LIMIT 2", body("a"))["review"])

    def test_summary(self):
        raw = [{"status": "ok", "ms": x} for x in (500, 1000, 5000, 5001)]
        report = ext.summary(raw + [{"status": "unsupported"}])
        self.assertEqual([2, 1, 1], report["bins"])
        self.assertEqual(5, report["total"])
        self.assertEqual(4, report["completed"])
        self.assertEqual(3000, report["median"])

    def test_http(self):
        from email.message import Message
        from types import SimpleNamespace
        from unittest.mock import patch
        args = SimpleNamespace(port=18897, timeout=300, repository="truthy")
        with patch("external.http.client.HTTPConnection") as connect:
            response = connect.return_value.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.headers = Message()
            response.headers["Content-Type"] = "application/sparql-results+json"
            for data, status in [(body("a"), "ok"), (body("a")[:-1], "failed"), (body(""), "ok")]:
                response.read1.side_effect = [data[:40], data[40:], b""]
                response.length = 0
                row = {}
                ext.execute(args, "SELECT ?x WHERE {}", row)
                self.assertEqual(status, row["status"])
                self.assertLessEqual(row["first_body_ms"], row["last_body_ms"])
                self.assertLessEqual(row["last_body_ms"], row["ms"])
                if data == body("a"):
                    self.assertLessEqual(row["first_ms"], row["ms"])
                if data == body(""):
                    self.assertIsNone(row["first_ms"])
                connect.assert_called_with("127.0.0.1", 18897, timeout=300)
                self.assertEqual(len(data), row["bytes"])

    def test_skip_and_report(self):
        from contextlib import redirect_stdout
        import io
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import patch
        metadata = dict(build="test", dataset="truthy", dataset_sha256="a" * 64, statements=1,
                        cache="warm", resources="fixture", telemetry="fixture")
        def fake_inventory(folder, suite):
            for i in (1, 2, 133):
                yield {"suite": suite, "ordinal": i, "query_sha256": str(i),
                       "dependencies": ["statement"] if i == 1 else []}, "SELECT ?x {}"
        def success(args, query, info):
            info.update(status="ok", ms=10, **ext.answer(query, body("a")))
        with TemporaryDirectory() as tmp, patch("external.inventory", fake_inventory), patch("external.execute", success):
            root = Path(tmp)
            args = SimpleNamespace(folder=root, metadata=root / "meta", output=root / "out", suite="wdqs",
                                   repository="truthy", timeout=300)
            args.metadata.write_text(json.dumps(metadata))
            ext.run(args)
            output = io.StringIO()
            with redirect_stdout(output):
                ext.report(root, [args.output, args.output])
            first, _, *pairs = map(json.loads, output.getvalue().splitlines())
            self.assertEqual({"coverage": 1, "ok": 1, "unsupported": 1}, first["all"]["statuses"])
            self.assertEqual(["incomplete", "match", "incomplete"], [r["decision"] for r in pairs])
            with self.assertRaises(FileExistsError):
                ext.run(args)

    def test_capture_after_complete_download_only(self):
        from email.message import Message
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from unittest.mock import patch
        with TemporaryDirectory() as tmp, patch("external.http.client.HTTPConnection") as connect:
            args = SimpleNamespace(port=18897, timeout=300, repository="truthy", cuts=Path(tmp))
            response = connect.return_value.getresponse.return_value.__enter__.return_value
            response.status = 200
            response.headers = Message()
            response.headers["Content-Type"] = "application/sparql-results+json"
            response.length = 0
            query = "SELECT ?x WHERE {} LIMIT 1"
            data = body("a")
            response.read1.side_effect = [data[:10], TimeoutError("interrupted")]
            row = {"ordinal": 1}
            ext.execute(args, query, row)
            self.assertEqual("failed", row["status"])
            self.assertEqual(10, row["bytes"])
            self.assertGreaterEqual(row["end_ns"], row["start_ns"])
            self.assertEqual([], list(args.cuts.iterdir()))
            response.read1.side_effect = [data, b""]
            row = {"ordinal": 2}
            ext.execute(args, query, row)
            self.assertEqual(data, (args.cuts / "2.json").read_bytes())
            self.assertEqual(ext.sha(data), row["body_sha256"])

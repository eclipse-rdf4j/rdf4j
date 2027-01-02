# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import extension as ext


class ExtensionTest(unittest.TestCase):
    @patch("extension.check_repository")
    @patch("extension.request")
    def test_process_samples(self, request, check):
        def fake(endpoint, path, ask, body):
            body.write_bytes(b'{"boolean":true}')
            return 10.0, 16

        request.side_effect = fake
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "report.tsv"
            samples = iter([(1, 4, 20, 3), (1, 9, 50, 8), (1, 40, 110, 30), (1, 40, 110, 31)])
            ext.measure("url", [ext.workload()[5]], out, 1, sample=lambda: next(samples))
            with out.open() as report:
                rows = list(csv.DictReader(report, delimiter="\t"))
            self.assertEqual([("5", "30", "5"), ("0", "0", "1")],
                             [(r["pageins"], r["read_bytes"], r["written_bytes"]) for r in rows])
            for i, last in enumerate([(2, 9, 50, 8), (1, 3, 50, 8), (1, 9, 19, 8), (1, 9, 50, 2)]):
                samples = iter([(1, 4, 20, 3), last])
                with self.assertRaises(ValueError):
                    ext.measure("url", [ext.workload()[5]], out.with_suffix(f".{i}"), 1, sample=lambda: next(samples))

            samples = iter([(1, 4, 20, 3), (1, 9, 50, 8), (2, 40, 110, 30)])
            with self.assertRaisesRegex(ValueError, "between requests"):
                ext.measure("url", [ext.workload()[5]], out.with_suffix(".restart"), 1, sample=lambda: next(samples))

    def test_manifest(self):
        self.assertEqual(18, len(ext.workload()))
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            (root / "inputs.sha256").write_bytes((ext.ROOT / "inputs.sha256").read_bytes())
            (root / "queries").mkdir()
            for path in (ext.ROOT / "queries").glob("*.rq"):
                (root / "queries" / path.name).write_bytes(path.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                ext.workload(root)

    def test_ask(self):
        self.assertEqual("false", ext.answer("06", b'{"boolean":false}'))
        self.assertEqual("true", ext.answer("06", b'{"boolean":true}'))
        for body in [b'{"boolean":"false"}', b'{"boolean":0}', b'{}']:
            with self.assertRaises(ValueError):
                ext.answer("06", body)

    def test_bag_and_limit(self):
        a = b"?item\t?label\na\tx\nb\ty\na\tx\n"
        b = b"?item\t?label\na\tx\na\tx\nb\ty\n"
        c = b"?item\t?label\nb\ty\na\tx\nb\ty\n"
        self.assertEqual(ext.signature("01", a, "3"), ext.signature("01", b, "3"))
        self.assertNotEqual(ext.signature("01", a, "3"), ext.signature("01", c, "3"))
        self.assertEqual(ext.signature("04", a, "3"), ext.signature("04", c, "3"))

    @patch("extension.subprocess.check_output")
    def test_http(self, curl):
        for ask, media in [(True, "application/sparql-results+json"), (False, "text/tab-separated-values")]:
            curl.return_value = f"200 0.021 17 {media};charset=UTF-8".encode()
            self.assertEqual((21.0, 17), ext.request("url", b"query", ask, "body"))
            self.assertIn("Accept: " + media, curl.call_args.args[0])
            self.assertEqual(b"query", curl.call_args.kwargs["input"])
        with self.assertRaises(ValueError):
            ext.request("url", b"query", True, "body")

    def test_rows(self):
        self.assertEqual("2", ext.answer("01", b'?item\t?label\na\tb\na\tb\n'))
        self.assertEqual("0", ext.answer("08", b'?count\n0\n'))
        for body in [b'?count\n', b'?count\n1\n1\n', b'?count\n-5\n', b'?count\n1']:
            with self.assertRaises(ValueError):
                ext.answer("08", body)

    @patch("extension.check_repository")
    @patch("extension.request")
    def test_repeat(self, request, check):
        def fake(endpoint, path, ask, body):
            body.write_bytes(b'{"boolean":true}')
            return 10.0, 16
        request.side_effect = fake
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "run.tsv"
            ext.measure("url", [ext.workload()[5]], out, 2)
            with out.open() as report:
                rows = list(csv.DictReader(report, delimiter="\t"))
            self.assertEqual("query run ms bytes sha256 answer".split(), list(rows[0]))
            self.assertEqual(["0", "1", "2"], [row["run"] for row in rows])
            self.assertTrue(all(call.args[2] for call in request.call_args_list))
            self.assertEqual([out], list(out.parent.iterdir()))
            self.assertEqual(2, check.call_count)

    @patch("extension.check_repository")
    @patch("extension.request")
    def test_changed_count(self, request, check):
        def fake(endpoint, path, ask, body):
            body.write_bytes(f"?count\n{request.call_count}\n".encode())
            return 10.0, 9
        request.side_effect = fake
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "run.tsv"
            with self.assertRaises(ValueError):
                ext.measure("url", [ext.workload()[7]], out, 2)
            self.assertEqual([out], list(out.parent.iterdir()))

    def test_identifier_searches(self):
        queries = ext.workload(identifiers=True)
        self.assertEqual(["19", "20", "21", "22", "23", "24"], [key[:2] for key, _ in queries])
        for (key, query), prop in zip(queries, ["217", "217", "528", "212", "236", "496"]):
            self.assertIn(f"wdt:P{prop} ?identifier".encode(), query)
            self.assertIn(b"CONTAINS(", query)
            number = key[:2]
            if number in {"20", "22", "24"}:
                self.assertEqual("7", ext.answer(number, b"?count\n7\n"))
            else:
                a = b"?item\t?identifier\na\tx\nb\ty\na\tx\n"
                b = b"?item\t?identifier\nb\ty\na\tx\nb\ty\n"
                self.assertEqual("3", ext.answer(number, a))
                self.assertNotEqual(ext.signature(number, a, "3"), ext.signature(number, b, "3"))
                with self.assertRaises(ValueError):
                    ext.answer(number, b"?item\t?label\na\tx\n")
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            (root / "identifiers.sha256").write_bytes((ext.ROOT / "identifiers.sha256").read_bytes())
            (root / "identifiers").mkdir()
            for key, query in queries:
                (root / "identifiers" / (key + ".rq")).write_bytes(query + b" ")
            with self.assertRaises(ValueError):
                ext.workload(root, identifiers=True)

    @patch("extension.check_repository")
    @patch("extension.request")
    def test_verified_misses(self, request, check):
        queries = ext.workload(misses=True)
        self.assertEqual(["25", "26", "27", "28"], [name[:2] for name, _ in queries])
        with self.assertRaises(ValueError):
            ext.workload(identifiers=True, misses=True)

        def fake(endpoint, query, ask, body):
            data = b"?count\n0\n" if b"COUNT(" in query else b"?item\t?identifier\n"
            body.write_bytes(data)
            return 1.0, len(data)

        request.side_effect = fake
        with tempfile.TemporaryDirectory() as root:
            output = Path(root) / "misses.tsv"
            ext.measure("url", queries, output, 1)
            with output.open() as report:
                rows = list(csv.DictReader(report, delimiter="\t"))
            self.assertEqual(["0"] * 8, [row["answer"] for row in rows])
        for name, query in queries:
            body = b"?count\n1\n" if b"COUNT(" in query else b"?item\t?identifier\na\tx\n"
            with self.assertRaisesRegex(ValueError, "Expected zero"):
                ext.answer(name[:2], body)

    def test_outside_alphabet(self):
        queries = ext.workload(outside=True)
        self.assertEqual([str(i) for i in range(29, 37)], [name[:2] for name, _ in queries])
        for name, query in queries:
            needle = query.decode().split('"')[1]
            self.assertGreaterEqual(len(needle), 3)
            self.assertFalse(set(needle.lower()) & set("abcdefghijklmnopqrstuvwxyz0123456789.,-æøåǥ"))
            self.assertFalse(any(0x3400 <= ord(c) <= 0x9fff for c in needle))
            empty = b"?count\n0\n" if b"COUNT(" in query else b"?item\t?identifier\n"
            hit = b"?count\n1\n" if b"COUNT(" in query else b"?item\t?identifier\na\tx\n"
            expected = {"29": 1712, "30": 9894, "31": 0, "32": 0,
                        "33": 663, "34": 346, "35": 0, "36": 0}[name[:2]]
            if name[:2] >= "33":
                self.assertLessEqual(set(needle), set(" /–"))
                self.assertIn(b"SELECT ?item ?identifier", query)
                self.assertNotEqual(ext.signature(name[:2], hit, "1"),
                                    ext.signature(name[:2], hit.replace(b"a\t", b"b\t"), "1"))
            if expected:
                data = (f"?count\n{expected}\n".encode() if b"COUNT(" in query
                        else empty + b"a\tx\n" * expected)
                self.assertEqual(str(expected), ext.answer(name[:2], data))
                with self.assertRaises(ValueError):
                    ext.answer(name[:2], empty)
            else:
                self.assertEqual("0", ext.answer(name[:2], empty))
            with self.assertRaises(ValueError):
                ext.answer(name[:2], hit)

    @patch("extension.check_repository")
    @patch("extension.request")
    def test_identifier_first_response(self, request, check):
        queries = ext.workload(identifiers=True)
        header = b"?item\t?identifier\n"
        rows = [f'<http://www.wikidata.org/entity/Q{item}>\t"{prefix}.GRO0824.III"\n'.encode()
                for item, prefix in [(22231887, "0000"), (122922936, "0022"), (124384366, "2014")]]

        def fake(endpoint, query, ask, body):
            data = next(replies)
            body.write_bytes(data)
            return 1.0, len(data)

        request.side_effect = fake
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            for n, (name, query) in enumerate(queries):
                # A repeatable wrong answer must fail before the second request.
                bad = b"?count\n7\n" if b"COUNT(" in query else header + b"".join(rows[:2] + rows[:1])
                replies = iter([bad, bad])
                with self.assertRaisesRegex(ValueError, name):
                    ext.measure("url", [(name, query)], root / f"bad{n}.tsv", 1)
                self.assertEqual(next(replies), bad)
            replies = iter([header + b"".join(rows), header + b"".join(reversed(rows))])
            ext.measure("url", queries[:1], root / "permuted.tsv", 1)

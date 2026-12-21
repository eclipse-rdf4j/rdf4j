# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import extension as ext


class ExtensionTest(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(17, len(ext.workload()))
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

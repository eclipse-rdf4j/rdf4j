# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
import csv
import hashlib
from pathlib import Path
import unittest

import contains_queries as suite


ROOT = Path(__file__).resolve().parent


class ContainsWorkloadTest(unittest.TestCase):
    def test_request_bytes_match_both_panels(self):
        with (ROOT / "cases.tsv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream, delimiter="\t"))
        self.assertEqual(235, len(rows))
        self.assertEqual(235, len({(r["form"], r["needle"]) for r in rows}))
        for mode in ("unrestricted", "bound"):
            workload = suite.queries(mode)
            self.assertEqual(235, len(workload))
            for row in rows:
                body = workload[row["name"]]
                with self.subTest(name=row["name"], mode=mode):
                    self.assertEqual(row[mode + "_sha256"], hashlib.sha256(body).hexdigest())
                    self.assertEqual(mode == "bound", b"VALUES ?item" in body)
                    self.assertEqual(mode == "unrestricted", b"LIMIT 25" in body)

    def test_preserves_lexical_and_operand_differences(self):
        statements = suite.queries("unrestricted")
        self.assertIn('"caf\u00e9"'.encode(), statements["accent-composed"])
        self.assertIn('"cafe\u0301"'.encode(), statements["accent-decomposed"])
        self.assertIn('"👩\u200d💻"'.encode(), statements["emoji-joiner"])
        self.assertIn('CONTAINS(?label, "東京"@ja)'.encode(), statements["tagged-ja"])
        self.assertIn(b'CONTAINS(?label, "Madrid")', statements["direct-es"])
        self.assertIn('CONTAINS(LCASE(STR(?label)), "tromsø")'.encode(), statements["norwegian"])

    def test_unknown_mode_cannot_change_the_population(self):
        with self.assertRaises(ValueError):
            suite.queries("unspecified")

    def test_every_language_has_a_known_positive(self):
        tagged = suite.queries("languages")
        self.assertEqual(434, len(tagged))
        with (ROOT / "languages.tsv").open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream, delimiter="\t"):
                tag = row["tag"]
                self.assertGreater(int(row["expected"]), 0)
                self.assertEqual(row["expected"], row["actual"])
                body = tagged[tag]
                self.assertIn(b"COUNT(*)", body)
                self.assertIn(("@" + tag + "))").encode(), body)
                self.assertEqual(row["request_sha256"], hashlib.sha256(body).hexdigest())

    def test_held_out_labels_search_the_whole_store(self):
        held = suite.queries("held-out")
        self.assertEqual(56, len(held))
        for body in held.values():
            self.assertNotIn(b"VALUES", body)
            self.assertIn(b"CONTAINS(STR(?label),", body)
            self.assertIn(b"LIMIT 25", body)


if __name__ == "__main__":
    unittest.main()

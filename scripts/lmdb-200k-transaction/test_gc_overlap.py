import tempfile
import unittest
from pathlib import Path

from gc_overlap import report


class OverlapTest(unittest.TestCase):
    def test_matching_pauses_and_exact_scored_cycles(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            log = d / "seq.log"
            gc = d / "seq.gc"
            log.write_text(
                "SIZE,0,16\nCLOCK,0,0,1000,1000000,0,10000000,14000000,18000000,0,0\n"
                "WARM,0,18000000,REOPEN_ORACLE_OK\n"
                "SIZE,1,16\n"
                "CLOCK,1,0,2000,1000000,0,10000000,22000000,33000000,2,4\n"
                "CLOCK,1,1,2035,1000000,0,10000000,10000000,33000000,0,0\n"
                "CLOCK,1,2,2070,1000000,0,10000000,20000000,30000000,0,0\n"
                "RESULT,1,96000000,REOPEN_ORACLE_OK\n"
            )
            gc.write_text(
                "[1.005s][info][gc] GC(0) Pause Young (Normal) 2M->1M(128M) 2.000ms\n"
                "[2.006s][info][gc] GC(1) Pause Young (Normal) 5M->3M(128M) 2.000ms\n"
                "[2.011s][info][gc] GC(2) Pause Full (Diagnostic) 5M->3M(128M) 0.500ms\n"
                "[2.019s][info][gc] GC(3) Concurrent Mark Cycle 5.500ms\n"
            )
            rows = list(report(log, gc))
            cols = rows.pop(0)
            r = [dict(zip(cols, row)) for row in rows]
            assert len(r) == 8 and all(x["cycle"] == 1 for x in r)
            assert r[0]["definite_pause_ids"] == "1"
            assert r[0]["possible_pause_ids"] == "2"
            assert "0" not in [x["definite_pause_ids"] for x in r]
            assert r[1]["phase"] == "prepare" and r[1]["possible_pause_ids"] == "2"
            assert [x["phase"] for x in r if x["leg"] == 1] == ["stage", "commit"]

    def test_reject_missing_scored_marker(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            log = d / "seq.log"
            gc = d / "seq.gc"
            log.write_text("SIZE,0,16\nRESULT,0,18000000,REOPEN_ORACLE_OK\n")
            gc.write_text("")
            with self.assertRaisesRegex(AssertionError, "missing clock"):
                list(report(log, gc))

"""Check published Truthy recovery observations, without access to any repository data."""

import csv
from itertools import product
from pathlib import Path
import re

if not __debug__:
    raise RuntimeError("Run without -O so validation is enabled")


def rows(name):
    with Path(__file__).with_name(name + ".tsv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="\t"))


def digest(value):
    assert re.fullmatch("[0-9a-f]{64}", value)
    return value


def recovery(data):
    expected = {"one": (79_047_373, 164_459, 161_011, 0, 176, "11145"),
                "ten": (791_424_281, 794_014, 765_700, 2, 1363, "declined")}
    assert [(c["dose"], c["arm"]) for c in data] == list(product(expected, "AB"))
    assert len({digest(c[k]) for c in data for k in ("acceptedSHA256", "wrapperSHA256")}) == 8
    for c in data:
        population, pages, eligible, saturated, tokyo, cog = expected[c["dose"]]
        assert int(c["statements"]) == population
        assert int(c["pages"]) == int(c["installed"]) == int(c["shared"]) + int(c["copied"]) == pages
        assert int(c["eligible"]) == int(c["installedEligible"]) == eligible
        assert int(c["incompleteBuckets"]) == int(c["saturatedBuckets"]) == saturated
        assert c["searchHeapRefusals"] == c["searchBudgetRefusals"] == c["refusedBuckets"] == "0"
        assert c["workers"] == "12" and c["redoBytes"] == "536"
        assert int(c["tokyo"]) == tokyo and c["com"] == "declined" and c["cog"] == cog
        assert int(c["bothPins"]) > int(c["olderPin"]) > int(c["pinsReleased"])
        assert 0 < int(c["maxCloseNs"]) < 10_000_000_000
        assert 0 < float(c["busySeconds"]) <= float(c["seconds"])
        for step in ("prime", "edit", "verify", "repeat"):
            assert int(c[step + "Visits"]) == (2 * population if step == "prime" else 0)
            assert 0 < int(c[step + "ServingNs"]) <= int(c[step + "PublishedNs"])
            assert 0 < int(c[step + "Charged"]) <= int(c[step + "Peak"]) <= 90 << 30


def streams(data):
    phases = {"prime": 0, "old": 0, "second": 1, "fold": 6, "verify": 6, "repeat": 6}
    counts = {"com": 128_617, "ion": 543_348, "ing": 380_925, "cog": 11_145, "東京": 176}
    seen, truth, candidates = set(), {}, {}
    accepted = 0
    for c in data:
        arm, key, phase = c["arm"], c["needle"], c["phase"]
        assert (arm, key, phase) not in seen
        seen.add((arm, key, phase))
        ids, quads = int(c["exactIds"]), int(c["exactRows"])
        assert 0 < ids <= quads <= int(c["scanned"]) - 18 == 7_399_378
        exact = ids, quads, digest(c["bagSHA256"])
        assert truth.setdefault(key, exact) == exact
        if arm == "A" and key in ("com", "ion", "ing"):
            assert c["status"] == "declined"
            assert not any(c[k] for k in ("candidates", "batches", "fixtureRows", "fixtureIdMask",
                                          "allCandidateSHA256", "originalCandidateSHA256"))
            continue
        accepted += 1
        n = int(c["candidates"])
        assert c["status"] == "accepted" and n == counts[key]
        assert (n + 4095) // 4096 == int(c["batches"])
        mask = {"com": 1, "東京": 1, "cog": 2}.get(key, 0)
        assert int(c["fixtureIdMask"]) == mask and ids <= n - mask.bit_count()
        assert int(c["fixtureRows"]) == (0, phases[phase] + 1, 17 - phases[phase])[mask]
        sig = digest(c["allCandidateSHA256"]), digest(c["originalCandidateSHA256"])
        assert candidates.setdefault(key, sig) == sig
        assert (sig[0] == sig[1]) == (mask == 0)
    assert accepted == 42 and seen == set(product("AB", counts, phases))


if __name__ == "__main__":
    recovery(rows("sample-recovery"))
    streams(rows("worker-merge"))
    print("4 repositories, 12 mapped opens, 42 streams, 18 declines, 5 reference bags")

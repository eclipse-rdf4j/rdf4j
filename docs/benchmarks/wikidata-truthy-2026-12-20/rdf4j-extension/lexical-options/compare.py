"""Replay a cost sensitivity study. No timing, external packages or database required."""
import csv
from pathlib import Path

LENGTHS = (3, 4, 5, 6, 9, 12)
ARMS = ("aligned", "mix")
PANELS = ("discover", "hold")
WORK = {}
with Path(__file__).with_name("work.tsv").open(encoding="utf-8") as source:
    for row in csv.DictReader(source, delimiter="\t"):
        key = row["set"], row["arm"], int(row["requests"].removeprefix("held"))
        assert key not in WORK and int(row["cohort_size"]) == 120 and float(row["bpi"]) == 6.5
        WORK[key] = tuple(int(row[k]) for k in ("materializations", "pages", "encoded", "matched"))

assert len(WORK) == 24
for panel in PANELS:
    for length in LENGTHS:
        assert WORK[panel, "aligned", length][-1] == WORK[panel, "mix", length][-1]


def measure(panel, arm, weights):
    return tuple(sum(w * WORK[panel, arm, n][i] for w, n in zip(weights, LENGTHS)) for i in range(3))


def cost(work, price, byte_price):
    ids, pages, encoded = work
    return ids + pages * price + encoded * byte_price


print("mix / aligned work, with one lookup as the unit of cost")
print("profile panel relativeIDs relativePages relativeBytes crossover(0,1/64,1/4)")
for profile, weights in (("balanced", (1,) * 6), ("short", (15, 1, 1, 1, 1, 1)),
                         ("long", (1, 1, 1, 5, 6, 6)), ("no3", (0, 1, 1, 1, 1, 1))):
    for panel in PANELS:
        a, b = [measure(panel, arm, weights) for arm in ARMS]
        saved = a[1] - b[1]
        cross = []
        for per_byte in (0, 1/64, 1/4):
            extra = cost(b, 0, per_byte) - cost(a, 0, per_byte)
            assert saved > 0
            cross.append(round(max(0, extra / saved), 2))
        print(profile, panel, *(round(y/x, 3) for x, y in zip(a, b)), cross)

print("6.5 B/ID, price per encoded byte = 1/64, balanced lengths")
print("page price, discovery choice, hold choice, cost penalty of discovery choice on hold")
for price in (0, 1, 4, 16, 64, 128, 256, 1024):
    costs = [[cost(measure(p, a, (1,) * 6), price, 1/64) for a in ARMS] for p in PANELS]
    chosen, best = [c.index(min(c)) for c in costs]
    print(price, ARMS[chosen], ARMS[best], f"{costs[1][chosen]/costs[1][best] - 1:+.2%}")

print("Historical full label cardinalities. Payload only, in bytes.")
universe = 695_154_989
for names, counts in (("hel elm lme met", (6297654, 1411717, 807187, 10293238)),
                      ("helme elmet", (27242, 11785))):
    # Lower bits plus unary highs including a final delimiter. No select support or padding.
    bits = [(universe // n).bit_length() - 1 for n in counts]
    ef = sum((n * (k + 1) + (universe >> k) + 1 + 7) // 8 for n, k in zip(counts, bits))
    print(names, "dense", len(counts) * ((universe + 7) // 8),
          "local16", 2 * sum(counts), "Elias-Fano", ef)


def mix(value):
    mask = (1 << 64) - 1
    value = ((value ^ (value >> 30)) * 0xbf58476d1ce4e5b9) & mask
    value = ((value ^ (value >> 27)) * 0x94d049bb133111eb) & mask
    return value ^ (value >> 31)


print("Five-letter sampling, before refusal, collision or query routing")
for word in ("helmet", "university", "bergen", "london", "horse", "company", "apple", "motorcycle"):
    scores = []
    for i in range(len(word) - 4):
        window = int.from_bytes(word[i:i+5].encode("ascii"), "little")
        score = mix(window & 0xffffff) >> 48
        scores.append(score)
    if word == "helmet":
        assert scores == [1203, 7080]
    print(word, scores, "sampled at 1652", sum(s < 1652 for s in scores))

# The all-or-nothing rule versus isolated uncovered regions, injected refusal.
# Regions are balanced by rank, NOT by frequency or bytes. No SPARQL timings.
print("One hypothetical rejected helme region, uniform random region selection")
for width in (4096, 16384, 65536, 262144, 1048576):
    regions, last = divmod(universe, width)
    expectation = (regions * width * width + last * last) / universe
    # Pick the rejected region through a uniformly sampled ID, weighting the tail correctly.
    print(width, "regions", regions + bool(last), "one-bit directory bytes", (regions + bool(last) + 7)//8,
          "upper bound IDs", min(universe, 27242+width), "expected rescanned IDs", round(expectation, 2))

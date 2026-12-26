# Which precision buys more page savings?

**The choice reverses with placement.** Starting from 18-bit fingerprints and 64 ranks
per posting bin, wider fingerprints saved 0.87 adjacent page visits per extra KiB
versus 0.17 for finer bins. With the same ranks scattered, finer bins saved 165.95
visits per KiB versus 12.47 for wider fingerprints. The finer bins also required
1,956 extra posting bytes to be read across the panel.

## Change one dimension at a time

These four contrasts reuse the [Unicode study](unicode-precision.md#separating-rank-precision-from-hash-precision).
The first 4 MiB of decoded sample input yielded 7,885 label and language pairs in
encounter order. The 130 lowercase substring requests had 1,893 hits in total.
Every row averages two paired differences, with hash seeds 93 and 4701.
A setting gives fingerprint bits followed by ranks per bin. Added bytes count the
encoded directory and postings. Read bytes count only the change in posting traversal.
The last two columns divide mean visits saved by mean extra KiB.
Both placements model 64 ranks per page and count distinct visits per request.

| From | To | Added B | Read B change | IDs saved | Adjacent saved | Scattered saved | Adjacent/KiB | Scattered/KiB |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 18/64 | 24/64 | 6444 | -66 | 352 | 5.5 | 78.5 | 0.87 | 12.47 |
| 18/64 | 18/16 | 12292 | 1956 | 6088 | 2 | 1992 | 0.17 | 165.95 |
| 18/16 | 24/16 | 6428 | -76 | 104 | 5.5 | 31.5 | 0.88 | 5.02 |
| 24/64 | 24/16 | 12276 | 1946 | 5840 | 2 | 1945 | 0.17 | 162.24 |

At 16 ranks per bin, widening removes only 104 more IDs. Adding the two starting
gains would double count 248 IDs. Reprice the second refinement after the first.

## Project candidate sets onto observed payload starts

A separate format-10 LMDB calibration used four predicates with 8,192 custom
datatype literals each, grouped by predicate. Each ASCII stem had a hyphen and
six digits appended. After reopen, a pinned reader recorded the 16 KiB region
containing each raw payload start for the first 128 ordinary literal IDs in sorted
order per predicate. The four lists touched 2, 2, 7 and 17 distinct regions.
Each region appeared in one consecutive run per list.

The checker places four hypothetical hits 32 positions apart and tries all 32
starting offsets. For each bin width, keep every bin containing a hit. Sum distinct
observed regions touched by those positions separately across the 32 requests.
Only the original full lists were read. The smaller sets are offline projections.

| Stem length | 64 ranks (128 IDs) | 16 ranks (64 IDs) | 4 ranks (16 IDs) | 1 rank (4 IDs) |
|---|---:|---:|---:|---:|
| 12 | 64 | 48 | 36 | 35 |
| 80 | 64 | 64 | 64 | 64 |
| 480 | 224 | 208 | 148 | 128 |
| 1500 | 544 | 384 | 192 | 128 |

At length 80 the observed split was 93 and 35 positions. Every phase needs
both pages even with exact IDs. Ordinal gaps alone also miss this distinction.
In two separate measured 128-ID lists with length 12, changing stride from 16
to 17 changed the number of gaps over 16 from zero to 127. Both touched 13
start pages and used 128 seeks and 64 cursor advances.

**Keep the defaults.** Use collision counts and measured page dispersion to
choose which refinement to test. Require paired traces of actual candidates and
posting traversal under the same charged peak, including builders, mappings and
pinned views. Preserve uncovered IDs and exact residual checks. Neither panel
measured the refined paths on the same live dictionary. Payload starts exclude
other cursor pages, overflow tails, cache state, faults, disk reads and latency.

## Check the arithmetic

Run `python3 -I -S -B precision_locality.py` here. It checks both tables from
eight aggregate rows and four page runs without terms, addresses or store access.
It cannot regenerate the private input or verify the original oracle independently.

The prefix SHA-256 was `f7f46ad1f504c7d91d7154f78e38e580a7d3019f2630149419b33a455479a09c`.
The source grid SHA-256 was `3b20b24f0e5af31feb36930e88a76cec88abac4ea7d7dd5d2ae43ffa1dd599ab`.
The synthetic run used Zulu 27.0.1+9, 16 processors and a 512 MiB heap on
26 December 2026. Checkout `fc7f91516516bf2f513708f1c92bfa204a64693b` gives context.
The run used a separate precompiled copy with no verified commit equivalence.
Its 3,611-class manifest SHA-256 was `7b081e191dd8fb91d99537e363d6d582d9c50470b10860671caeb8c71ce01e35`.
The calibration log SHA-256 was `d2c541c0719affc56aead7c5f4646deec1afc7b609c62eb8644e2cecf0f5527f`.

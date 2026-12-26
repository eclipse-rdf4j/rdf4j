# Structural build worker admission under a constrained workspace

On 26 December 2026, the candidate built the structural index in **16.53% less time on flat input and 22.44% less on skewed input**. It used four general workers and eight POSC workers where the baseline admitted five general workers. The candidate won all eight SPOC/POSC pairs. The PSOC/POSC control kept twelve workers and identical range boundaries. Its mean rose 1.86% with two wins and two losses.

This comparison used synthetic data. The revisions also differ in lexical storage and query execution. The fixture omits lexical work, node projection and query evaluation. Four pairs per case give limited evidence about variation. The results describe these builds and cannot predict a full Truthy restart.

## Elapsed time

| Fixture | A mean ms | B mean ms | Change of means | Mean paired change | Geometric paired change | B faster |
| --- | --- | --- | --- | --- | --- | --- |
| SPOC flat | 404.495 | 337.651 | -16.53% | -16.51% | -16.55% | 4/4 |
| SPOC skew | 312.340 | 242.261 | -22.44% | -22.17% | -22.74% | 4/4 |
| PSOC skew | 244.448 | 249.006 | +1.86% | +2.31% | +2.04% | 2/4 |

| Fixture | ABBA ms | BAAB ms | Adjacent B/A changes |
| --- | --- | --- | --- |
| SPOC flat | 405.991 / 322.361 / 334.495 / 392.483 | 336.296 / 396.773 / 422.734 / 357.454 | -20.60% / -14.77% / -15.24% / -15.44% |
| SPOC skew | 295.219 / 278.568 / 218.202 / 311.993 | 225.846 / 317.172 / 324.978 / 246.428 | -5.64% / -30.06% / -28.79% / -24.17% |
| PSOC skew | 211.432 / 242.962 / 218.666 / 229.933 | 272.865 / 268.441 / 267.986 / 261.533 | +14.91% / -4.90% / +1.65% / -2.41% |

The [24 measured builds](workspace-346.tsv) give four fresh JVM samples per arm and case. Change of means divides the B mean by the A mean and subtracts one. Paired columns take the arithmetic and geometric means of the four adjacent B/A ratios before subtracting one. All calculations use raw nanoseconds.

## Work and charging

The first allowance is 9,648,174,396 bytes after the output and 96-range root reserves. On the baseline, a fifth general worker leaves about 8.17 MB free on SPOC. Each extra worker restricted to predicate-first ranges needs 9,827,920 bytes. Coalescing frees space but the first pass already limited the width to five. B gives up one general worker to admit eight POSC workers. Both predicate-first directions keep the cheaper reservation in the PSOC control.

| Fixture | First claims out / in | Peak active | Out / in ranges | CSF pages | Admission flushes | Cursor rows | Seeks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SPOC flat A | 5 / 0 | 5 | 6 / 6 | 24,258 | 0 | 13,504,156 | 14 |
| SPOC flat B | 4 / 8 | 12 | 4 / 12 | 24,262 | 0 | 13,504,156 | 18 |
| SPOC skew A | 5 / 0 | 5 | 6 / 6 | 34,811 | 3–4 | 13,504,156 | 14 |
| SPOC skew B | 4 / 8 | 12 | 4 / 12 | 34,686 | 0 | 13,504,156 | 18 |
| PSOC skew A | 12 / 0 | 12 | 12 / 12 | 34,628 | 0 | 13,504,156 | 26 |
| PSOC skew B | 12 / 0 | 12 | 12 / 12 | 34,628 | 0 | 13,504,156 | 26 |

The measured first claims matched the separate proof builds. The extra 12,124 cursor rows above the two statement passes equal the predicate count. On skewed SPOC, A had just 659 bytes between the reported scratch peak and the final soft allowance. B avoided admission flushes and produced 125 fewer pages. On flat input B produced four more pages. Range geometry, staging headroom and parallelism all changed together.

| Fixture | Initial bytes | Extra MiB | Scratch MiB | Account peak MiB | Live MiB | Sampled RSS MiB | Polls/JVM |
| --- | --- | --- | --- | --- | --- | --- | --- |
| SPOC flat A | 9,640,004,984 | 19.4 | 9,212.8 | 9,252.8–9,255.2 | 39.1 | 1,290.3–1,548.0 | 8–9 |
| SPOC flat B | 7,790,691,496 | 28.8–33.4 | 7,458.6–7,463.2 | 7,500.0–7,504.7 | 39.1 | 1,304.6–1,351.0 | 8 |
| SPOC skew A | 9,640,004,892 | 20.3 | 9,213.7 | 9,282.7–9,283.4 | 72.3–72.4 | 1,265.1–1,280.2 | 10 |
| SPOC skew B | 7,790,691,404 | 48.8–48.9 | 7,478.6–7,478.7 | 7,525.8–7,530.7 | 72.2 | 1,211.5–1,306.9 | 9–10 |
| PSOC skew A | 118,255,972 | 32.8 | 145.6 | 219.5–222.1 | 72.0 | 959.6–989.5 | 8 |
| PSOC skew B | 118,255,972 | 32.8–34.9 | 145.6–147.7 | 219.5–220.1 | 72.0 | 984.3–999.9 | 8 |

Rows give min–max over the four sample builds per arm. Initial is the observed BUILD_COUNTERS reservation in bytes. Scratch is the reported build scratch high water. The adjacency account includes modeled reservations. Live is the charge after build and before index close. RSS is the range of per-process maxima of sampled macOS ps RSS, including fixture creation, warmup, validation and shutdown. Polls can miss peaks. The samples cannot isolate the timed interval or physical memory savings.

Extra is scratch peak minus initial. B reserved 1,849,313,488 fewer bytes initially for each SPOC shape despite using more workers. The observed RSS ranges overlap between arms in every case.

## Method and provenance

Apple M3 Max (12 performance and 4 efficiency cores), 128 GiB RAM, arm64 macOS 26.7.2 (25G332). Zulu 27.30+107-CA (27.0.1+9), 16 visible processors, 4 GiB Java heap, 90 GiB adjacency account and 12 requested workers. Assertions, native access and edge fanout enabled. The same probe and control dependencies serve both arms. Only the LMDB module changes.

* A uses `c0184f534e90cfb44c06a25cdc2309f86081d2f1` with LMDB JAR SHA256 `618f85622eeb3e8486eb29d1650a8bb54513351dfbe4b6b69cffee033ec94929`.
* B uses `c3af864ba832c6657e6a3b0694eb6a36ba6efb20` with LMDB JAR SHA256 `0765ce00640524f295897e183586df3ac5248a67a3cbf3de0c336100b977f7b9`.

Each fresh JVM creates a synthetic two-index store. Both shapes have 6,746,016 explicit statements across 12,124 predicates. Flat spreads single-context edges across contiguous subject bands. Skew interleaves 64 heavy predicates by subject, gives 11,036 predicates 128 edges each and assigns each of the remaining 1,024 predicates one root with three contexts. The PSOC control uses the same skewed rows. Incoming scans use POSC throughout. The primary planner receives 48 aligned ranges of 140,542 rows per direction with exact estimates. Pinned workers scan the real indexes.

Each panel starts with one untimed proof per arm and fixture. A bounded first-claim barrier verifies the worker split. Each subsequent JVM builds once to warm up and once for measurement without the barrier. The timer surrounds LmdbPagedCsfBaseBuilder.build only. Validation checks both directions, all neighbors and contexts, degree squares and 13,492,032 source visits. All 60 builds passed without refusal and refunded all charges. The supervisor recorded successful exits and removal of every temporary store. The two panels exclude import cost, projection, lexical processing and server readiness. This warm synthetic screen cannot predict full Truthy timing, physical I/O or isolated scheduler effects.

The two local evidence directories are run-Recheck346 (ABBA) and run-Reverse346 (BAAB) under logs/helmet-frequencies/frontier346. For each screen log take the final CELL sample field in nanoseconds, pair adjacent samples within each case and retain B/A orientation in both orders. Compare MODEL reservations and RAW fences against the sorted SCAN ranges and use events.jsonl to match live JVM process IDs between spawn and reaped. The offline reader in logs/helmet-frequencies/workspace-report346/read.py replays geometry.py and checks the archived summaries, inventories, reaping and cleanup receipts.

To reconstruct the input, number predicates from zero and emit each predicate’s rows in increasing subject order. Split the flat row count by quotient and remainder, assigning the extra rows to the first predicates. Use consecutive global ranks starting at zero. For skew, interleave the first 5,330,336 ranks across the first 64 predicates by rank modulo 64, then append the medium and rare bands. Use URI ordinals 1 + predicate, 50,000 + rank for subjects and 10,050,000 + rank for objects. Flat uses an IRI context for predicate zero and a blank node context for predicate one. All remaining rows use the default graph except that each rare skew root occurs in all three contexts. Context ordinals are 30,000 and 30,001 respectively. Use a 2 GiB triple map and a 1 MiB base arena region. The legacy workspace argument was 64 KiB and is ignored.

* Recheck346 recorded 207 guard samples and request seal `3169c03589f70e23694c131fe1ed93df195004382b25c224b2b15b4f628a85d4`.
* Reverse346 recorded 206 guard samples and request seal `e6c3f8138832bd34e6e8cf434c96a014aba71d63ce90f07181c135f263a57d21`.

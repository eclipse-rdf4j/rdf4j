# LMDB transaction-size sweep against RDF4J 6.1.0

## What is being measured

Each fresh store gets three SERIALIZABLE transactions: add N and prepare/rollback; add a different N and commit; then add another distinct N and prepare/rollback. The same Java code executes on both versions. The oracle checks that the committed quads, and only those quads, survive reopening. Repository startup, term creation, and verification are not timed. Each leg includes the additions; the published result does not substitute commit-only or a sum for the three legs.

Java 25, G1, 768 MiB heap, four visible processors, spoc/posc, both LMDB maps initially 10 MiB, forceSync=false, and lexical checkpoints off. Primary timing has lock tracking off. Separate lock-on and CPU-only JFR runs are diagnostics; they are not timing samples. CPU sampling requests 1 ms and may run at a coarser effective period. This is one short-IRI workload, not a durability, multiwriter, long-literal, or steady-state import throughput claim.

## Baseline Docker sweep

[Run 49658522463](https://github.com/HASMAC-AS/rdf4j/actions/runs/49658522463) is the pre-fix experiment engine at 82080b9a6 plus a benchmark-only change. Two interleaved forks per arm gave **2,080 exact reopened scored cycles** across 16 sizes. Positive deltas are slower than 6.1.0. Cycle medians are computed independently, not calculated by summing leg medians.

| Statements | Cycles per arm | First rollback leg | Commit leg | Final rollback leg | Whole cycle |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 122 | +1409.2% | +246.7% | +873.5% | +430.3% |
| 32 | 122 | +1347.3% | +194.7% | +863.6% | +346.7% |
| 64 | 122 | +1266.3% | +103.4% | +745.6% | +231.2% |
| 128 | 122 | +1176.4% | +46.6% | +612.3% | +135.8% |
| 256 | 122 | +997.6% | +65.5% | +456.0% | +128.0% |
| 512 | 122 | +807.0% | +78.1% | +352.8% | +123.4% |
| 1,024 | 122 | +790.0% | +25.5% | +303.5% | +74.3% |
| 2,048 | 34 | +566.9% | +5.8% | +280.0% | +39.9% |
| 4,096 | 34 | +522.5% | +2.6% | +225.8% | +33.0% |
| 8,192 | 34 | +95.8% | -17.1% | +61.6% | -7.3% |
| 16,384 | 34 | +43.5% | -27.1% | +37.1% | -21.0% |
| 32,768 | 10 | +26.3% | -46.9% | +21.1% | -42.4% |
| 65,536 | 10 | +27.5% | -24.7% | +18.7% | -14.5% |
| 131,072 | 10 | +13.0% | -38.5% | +18.8% | -34.7% |
| 200,000 | 10 | -5.5% | -32.1% | -11.7% | -30.2% |
| 262,144 | 10 | +3.1% | -35.2% | +0.4% | -32.0% |

Only 200,000 was faster on all three legs in this Docker baseline. 200,000 and 262,144 were both within the earlier 15% ceiling for all three. At 16 statements the full cycle was 1.414 ms versus 0.267 ms in 6.1.0. The native comparison also found a large tiny-transaction gap. The native lock-on control did not remove it. A separate reused-repository diagnostic likewise found a gap after JIT warmup, so fresh store creation was not the only explanation.

## Follow-up changes

* [Small frozen additions](https://github.com/HASMAC-AS/rdf4j/commit/5588c8513ce661c0636424be8087e1c5beca06d0): below the prepared-batch minimum, skip unused fresh-import projection and estimate all retained values without a distinct sketch when no extra growth is predicted. Fall back for large payloads and larger estimates. Preserve the complete triple count.
* [Ordinary SERIALIZABLE batches](https://github.com/HASMAC-AS/rdf4j/commit/495f8f142ec11ab9d2c042aa377add1c9eeec758): sample advisory value demand from the batch threshold and budget a first native batch on an empty map. In the fresh short-IRI diagnostic, 8,192 went from one actual replay to zero; the 4,096-row value map grew to about 65 MiB rather than 258 MiB. Reservation and replay guarantees are unchanged.
* [Replay regression test](https://github.com/HASMAC-AS/rdf4j/commit/abae77afdbe43041bccb5fcfc8fa705a719de248): exercise a late oversized suffix at the new sampling boundary, verify the pinned snapshot and exact data after reopening.
* [Advisory warnings](https://github.com/HASMAC-AS/rdf4j/commit/96db535e72706abbb4c3c9a3ceff25867ddf7866): a live warning already represents the buffered writer. Skip rescanning branch counters and querying maps repeatedly while that warning is active, preserving expiration and final preflight. At 65,536 statements and the default small maps, the number of advisory capacity checks measured during adds fell from 256 to 9. A staging-only diagnostic improved at 65,536 and was mixed at 32,768. This is not a three-leg speedup claim.

The [second matched Docker sweep](https://github.com/HASMAC-AS/rdf4j/actions/runs/49660043351) includes the first two write-path changes. Its exact engine head does **not** include the later warning change. Use the individual legs and both verdicts in the artifact, and keep results for different commits distinct. The stricter target across sizes remains open.

## Docker sweep after the two preflight changes

[f2e50ca1, run 49660043351](https://github.com/HASMAC-AS/rdf4j/actions/runs/49660043351), 2,080 scored exact reopen cycles. The release is remeasured on the same assigned runner as the candidate; absolute millisecond differences across hosted runs alone are not evidence of a code effect.

| Statements | Cycles per arm | First rollback leg | Commit leg | Final rollback leg | Whole cycle |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 122 | +705.7% | +238.2% | +1137.2% | +350.5% |
| 32 | 122 | +670.4% | +215.4% | +1008.1% | +320.8% |
| 64 | 122 | +603.6% | +113.9% | +688.5% | +207.5% |
| 128 | 122 | +533.1% | +57.7% | +479.8% | +127.0% |
| 256 | 122 | +441.6% | +72.7% | +307.2% | +112.4% |
| 512 | 122 | +318.9% | +92.4% | +205.7% | +112.8% |
| 1,024 | 122 | +307.1% | +15.9% | +133.0% | +40.2% |
| 2,048 | 34 | +228.8% | +3.5% | +128.9% | +23.8% |
| 4,096 | 34 | +134.5% | -7.7% | +98.4% | +7.2% |
| 8,192 | 34 | +90.5% | -16.1% | +64.8% | -8.0% |
| 16,384 | 34 | +53.0% | -22.1% | +48.4% | -13.8% |
| 32,768 | 10 | +37.9% | -31.1% | +11.5% | -26.8% |
| 65,536 | 10 | +262.0% | -19.3% | +18.4% | -4.6% |
| 131,072 | 10 | +13.3% | -33.1% | +7.8% | -28.8% |
| 200,000 | 10 | -1.3% | -21.1% | -4.7% | -21.7% |
| 262,144 | 10 | -3.7% | -29.3% | +7.8% | -26.1% |

* Only **200,000** was faster on every leg. **131,072, 200,000, and 262,144** all met the earlier per-leg 15% ceiling in this run. Whole cycles were faster from 8,192 upward, but that hides slower rollback legs.
* At 16 statements the cycle was **0.869 ms versus 0.193 ms**. The low-size gap remains after the estimates get cheaper. At 4,096, native phase timings separately showed the first prepare fall from about 1.81 ms to 0.45 ms across successive local sweeps.
* At 65,536, first rollback was 35.87 ms versus 9.91 ms in this run. An isolated native diagnostic also found excess stage CPU without a GC pause; GC overlap can amplify the observed wall-time tail but is not the entire explanation.
* The paired CPU-only recordings contain 21,157 release and 14,889 candidate CPU samples, no sampled or per-TLAB allocation events. Exact logs and profiles are in the [artifact](https://github.com/HASMAC-AS/rdf4j/actions/runs/49660043351/artifacts).
* The later [run at 46a9e24e](https://github.com/HASMAC-AS/rdf4j/actions/runs/49661079338) separately evaluates reduced preflight/frozen bookkeeping and active warning checks. It adds a 524,288 and 1,048,576 feasibility arm; do not apply these measurements to that different head.

## Third Docker sweep: bookkeeping changes and the upper-size heap limit

[Run 49661079338 at 46a9e24e](https://github.com/HASMAC-AS/rdf4j/actions/runs/49661079338) completed its entire primary 768 MiB matrix before the separate upper run failed. The [artifact](https://github.com/HASMAC-AS/rdf4j/actions/runs/49661079338/artifacts/16938340088) was checksum-verified and reprocessed: **2,080/2,080 scored outcomes were exact after reopening** in that primary matrix. The original 6.1.0 and candidate CPU forks contained 33,328 and 21,438 samples, respectively, with zero allocation events; those forks were not pooled into timing.

| Statements | Cycles per arm | First rollback leg | Commit leg | Final rollback leg | Whole cycle |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 122 | +1103.6% | +238.8% | +785.7% | +365.7% |
| 32 | 122 | +974.8% | +171.6% | +682.1% | +287.2% |
| 64 | 122 | +830.5% | +79.6% | +562.4% | +165.0% |
| 128 | 122 | +716.4% | +28.1% | +431.5% | +83.5% |
| 256 | 122 | +555.4% | +42.4% | +325.0% | +78.0% |
| 512 | 122 | +398.5% | +62.1% | +243.2% | +88.7% |
| 1,024 | 122 | +363.4% | +4.1% | +146.6% | +26.2% |
| 2,048 | 34 | +218.9% | -0.0% | +121.8% | +12.5% |
| 4,096 | 34 | +157.5% | -7.6% | +88.9% | +4.0% |
| 8,192 | 34 | +95.7% | -15.2% | +60.6% | -6.0% |
| 16,384 | 34 | +52.1% | -27.0% | +47.2% | -19.3% |
| 32,768 | 10 | +30.0% | -38.4% | +38.5% | -33.5% |
| 65,536 | 10 | +40.1% | -23.8% | +26.1% | -12.9% |
| 131,072 | 10 | +12.9% | -28.3% | +27.8% | -23.9% |
| 200,000 | 10 | +3.9% | -30.0% | +0.6% | -27.1% |
| 262,144 | 10 | +17.2% | -34.6% | -3.9% | -31.1% |

No primary size was faster in all three legs. Only 200,000 met the less-than-15%-slower ceiling in every leg. At 200,000, the total improved 956.11 → 697.04 ms but the two rollback legs were +3.92% and +0.64%. At 16, the total was 1.149 ms versus 0.247 ms on the matched 6.1.0 arm. These are separate hosted runs from f2e50ca1; differences in absolute wall time between their assigned runners are not causal.

The upper-size benchmark did **not** finish an ABBA pair. On the 6.1.0 arm, a warm-up at 1,048,576 and a scored 524,288 cycle completed. The first scored 1,048,576 cycle hit **Java heap space** during the add stage of the commit leg at 768 MiB, while upgrading its spill buffer to a LinkedHashModel. The candidate upper arm was not reached. This is a heap/sizing failure in the legacy control under this workload, not a result mismatch or a measured 1M speedup. Keep the main matrix at 768 MiB and run any upper-size matched comparison as a separately labelled heap cohort.

## Split Docker rerun: 768 MiB primary and matched 2 GiB upper

[Run 49666379047 at 10cc0c90](https://github.com/HASMAC-AS/rdf4j/actions/runs/49666379047) finished both jobs. Reprocessing the checksum-verified artifacts reproduced the published medians, with 2,080 scored primary cycles and 16 scored upper cycles, all exact after reopen. Primary and upper are independent runners and heap cohorts. The engine revision is unchanged from 46a9e24e.

**2 GiB upper, four scored cycles per arm and size:**

| Statements | Cycles/arm | First rollback leg | Commit leg | Final rollback leg | Whole cycle |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 524,288 | 4 | -10.05% | -33.81% | -12.10% | -28.00% |
| 1,048,576 | 4 | -20.63% | -37.59% | -28.05% | -34.99% |

At 1,048,576 statements, the cycle was 4.892 → 3.180 s (−34.99%). This is an improvement at a matched 2 GiB heap and not a solution to the 6.1.0 768 MiB OOM, nor a claim about tail latency from four scored cycles.

**768 MiB primary:**

| Statements | Cycles/arm | First rollback leg | Commit leg | Final rollback leg | Whole cycle |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 122 | +754.42% | +224.14% | +1059.71% | +363.08% |
| 32 | 122 | +671.38% | +178.20% | +820.08% | +284.11% |
| 64 | 122 | +593.99% | +103.63% | +651.56% | +183.73% |
| 128 | 122 | +512.89% | +46.85% | +449.97% | +108.22% |
| 256 | 122 | +448.01% | +61.50% | +292.37% | +105.75% |
| 512 | 122 | +334.48% | +77.72% | +215.01% | +100.77% |
| 1,024 | 122 | +294.99% | +11.34% | +127.45% | +35.44% |
| 2,048 | 34 | +192.78% | -3.72% | +115.01% | +12.87% |
| 4,096 | 34 | +131.59% | -10.80% | +88.22% | +0.45% |
| 8,192 | 34 | +98.62% | -17.77% | +68.94% | -8.81% |
| 16,384 | 34 | +57.39% | -26.05% | +52.54% | -16.64% |
| 32,768 | 10 | +44.88% | -40.14% | +38.91% | -31.64% |
| 65,536 | 10 | +32.40% | -21.62% | +29.79% | -7.84% |
| 131,072 | 10 | +18.33% | -40.32% | +16.87% | -34.90% |
| 200,000 | 10 | +2.28% | -30.04% | +5.16% | -26.52% |
| 262,144 | 10 | +10.79% | -33.14% | +13.47% | -28.11% |

No primary size was faster on all three legs; 200,000 and 262,144 were below the older per-leg +15% ceiling. The 16-statement cycle remained 1.174 versus 0.253 ms. The separate CPU-only profiles contained 29,148 release and 19,318 candidate samples with zero allocation events. The range-wide target remains open.

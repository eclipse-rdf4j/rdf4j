# DBLP SPARQLoscope query execution experiment

The [later scalar comparisons](scalar-pairs.md) measure changes to joins, grouping
and IRI decoding with the Vector API disabled throughout.

The candidate reduced the median suite time by 13.4% against an earlier scalar run.
Switching the explicit Vector API on within the candidate gave no consistent suite improvement.
The measured changes in the three pairs were −0.61%, +2.30% and +0.31%.

| Sum of 105 query medians (ms) | A | B | C | Median |
|---|---:|---:|---:|---:|
| Earlier scalar (788) | 4305.773 | 4283.337 | 4389.007 | 4305.773 |
| Candidate scalar (803) | 3747.386 | 3663.735 | 3727.169 | 3727.169 |
| Candidate vector (803) | 3724.673 | 3748.167 | 3738.805 | 3738.805 |

## What changed

The candidate included structural join improvements and inverse traversal for Q8, Q30,
Q39 and Q40. Across the 34 queries reporting copied rows, the total fell from
852,342,326 to 76,549,100. Q27 alone avoided 129,298,871 copies. Q43 regressed
from 18.417 to 39.528 ms in the vector candidate. A separate JVM trace showed
recompilation of the weighted count loop during Q43. Its contribution to latency is uncertain.

In a separate diagnostic JVM, Q25, Q26, Q35 and Q36 accounted for all 2,976
observed vector span calls. Their combined median time was 37.475 ms scalar and
26.613 ms vector, but the vector path was slower in pair B. The instrumentation
covers explicit kernels only. A zero UTF-8 rejection counter cannot establish how
often the engine attempted that operation.

## Method and scope

* Each fresh JVM used a disposable clone of the same 613,629,327-statement
  POSC/PSOC repository, Java 27 targeting Java 25, 16 visible processors and a
  32 GiB heap. Startup and adjacency construction are excluded. Filesystem cache
  state was uncontrolled.
* Each query had one warmup and three measured HTTP/1.1 requests. Pairs A and C
  ran scalar first. B ran vector first. The earlier reference ran separately.
  Only the two 803 configurations isolate the explicit vector switch.
* [Per-query results](queries.tsv) give the median of each query's three JVM
  medians. The table above aggregates each JVM before taking the median.
  Span calls cover four diagnostic requests. Copied rows and routes come from
  separate executed explanations. A dash or blank indicates missing telemetry.
  Query hashes identify the exact request files.
* All 420 response hashes per JVM agreed across the nine runs. Q79–83 use
  unordered limits. Their 20 responses differed from an older strict reference
  and matched independently checked alternate outputs. All 105 explanation root
  counts agreed. Q48, Q49 and Q60 lacked execution status, and Q79–83 reported
  partial or active execution.
* The experimental 803 server JAR had SHA-256
  `818800a7c708cf75ff8e716569d35edeed82b3f7ace0e562544644cbadb0549f`.
  These measurements predate subsequent UNION arithmetic and inverse pricing
  corrections. They describe an experimental build and cannot establish
  performance or correctness of the integrated branch.

## Warmup sensitivity on the later 809 build

Ten warmups made both configurations faster. The explicit Vector API saved 29.502 ms
over all 105 queries in one pair. Q83 alone saved 38.199 ms and did not reach an
instrumented vector kernel in a separate diagnostic run. The four queries that did
reach the vector span kernel took 0.368 ms longer in total. This experiment gives
no reliable evidence of a suite-wide SIMD benefit.

| Sum of query medians (ms) | Scalar 1 warmup | Vector 1 warmup | Scalar 10 warmups | Vector 10 warmups |
|---|---:|---:|---:|---:|
| All 105 | 3547.012 | 3575.140 | 3234.666 | 3205.164 |
| Excluding Q82 and Q83 | 1572.306 | 1575.032 | 1221.715 | 1232.854 |
| Q25, Q26, Q35 and Q36 | 36.027 | 31.364 | 11.398 | 11.766 |
| Q51 | 257.328 | 322.634 | 254.498 | 299.033 |
| Q83 | 1769.636 | 1769.669 | 1802.656 | 1764.457 |

[Per-query warmup curves and measurements](warmup.tsv) include every request in
the ten-warmup pair. The one-warmup control repeats the three-pair protocol above.
Its full-suite vector changes were +5.21%, −1.25% and +0.79%. The ten-warmup
experiment ran vector first, scalar second, one fresh JVM per mode. Each query
ran ten times immediately before its three measured requests. No competing JVM
CPU was observed in the periodic samples. As in the earlier runs,
all 1,365 responses in each arm matched the validated baseline, including
65 exports differing from the older strict reference.

Within each ten-warmup JVM, the four span queries fell from 26.243 to 11.766 ms
with vectors and from 31.406 to 11.398 ms without them, comparing the medians
of requests 2–4 and 11–13 per query. All four consistently used parallel structural
counting. A separate one-warmup compilation trace placed C1 installation of
`CsfSpanVectorKernel.count` during Q25 warmup and C2 installation during the
first Q26 measurement. Compilation, cache effects and other JVM warmup costs
were not isolated. The warmed pair alone cannot establish causation.

Both configurations resolved the module on Java 27 and toggled
`-Drdf4j.lmdb.vector.enabled` on the same experimental 809 artifact, SHA-256
`fe738cc618b5acd76fd572fa6fe483953fed9bba5309e32ce6e62ef634093b22`.
The 809 build also changed the execution strategy for Q19, Q20 and Q29 from
interpreted parallel aggregation to parallel structural counting. Compare
vector and scalar within a build to avoid confounding strategy changes.

# DBLP SPARQLoscope query execution experiment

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

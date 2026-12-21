# RDF4J extension on a label sample

These are in-process diagnostic runs on 21 December 2026. The original
SPARQLoscope score excludes all 18 queries. A full-store HTTP run has
different data, cache pressure, output costs and search selectivity.

I compared the LMDB code at `f0084d8a9a` and `c7aa86dd43` in four fresh JVMs,
in baseline, candidate, candidate, baseline order. Each loaded the fixture,
rebuilt adjacency synchronously and ran all queries in manifest order,
twice consecutively per query. Each time includes preparation, evaluation
and consuming the bindings. Sorting and hashing ran outside the timer.
No cache flush was performed. First use is relative to each query, so
later queries can benefit from earlier work. These are directional results.

| Run | First total ms | First mean ms | First geometric mean ms | Repeat total ms | Repeat mean ms | Repeat geometric mean ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline 1 | 3414.21 | 189.68 | 82.17 | 2919.18 | 162.18 | 48.69 |
| Candidate 1 | 1051.49 | 58.42 | 10.38 | 882.99 | 49.06 | 6.78 |
| Candidate 2 | 1109.57 | 61.64 | 10.8 | 849.06 | 47.17 | 6.43 |
| Baseline 2 | 3415.62 | 189.76 | 80.69 | 2906.08 | 161.45 | 49.91 |

## Mean elapsed time per query in milliseconds

| Query | Baseline first | Candidate first | Baseline repeat | Candidate repeat |
| --- | ---: | ---: | ---: | ---: |
| 01-helmet-select | 487.83 | 48.14 | 392.92 | 11.66 |
| 02-helmet-company | 28.93 | 20.21 | 13.49 | 12.98 |
| 03-helmet-english | 304.82 | 10.73 | 224.48 | 5.94 |
| 04-helmet-limit | 468.94 | 3.46 | 407.4 | 2.48 |
| 05-helmet-optional | 346.96 | 449.73 | 376.59 | 382.63 |
| 06-helmet-ask | 442.27 | 3.0 | 436.63 | 1.79 |
| 07-helmet-exists | 5.94 | 7.3 | 4.14 | 4.27 |
| 08-helmet-count | 216.72 | 3.9 | 143.58 | 2.45 |
| 09-helmet-case-sensitive | 106.71 | 4.51 | 2.55 | 2.47 |
| 10-com-count | 1.65 | 1.65 | 1.53 | 1.54 |
| 11-com-company | 7.96 | 15.03 | 5.69 | 6.29 |
| 12-common-long | 163.02 | 3.41 | 132.34 | 2.88 |
| 13-rare-long | 123.37 | 1.83 | 124.52 | 1.59 |
| 14-unicode | 64.32 | 111.23 | 7.39 | 27.77 |
| 15-helmet-languages | 378.77 | 382.19 | 391.72 | 387.81 |
| 16-folded-com | 127.66 | 8.14 | 118.74 | 6.57 |
| 17-helmet-company-limit | 5.49 | 3.94 | 4.19 | 3.19 |
| 18-unsupported-middle | 133.55 | 2.12 | 124.76 | 1.73 |

The 144 evaluations matched the baseline by SHA-256 of sorted binding rows
including duplicates, with row counts alone for the two unordered LIMITs.
A separate telemetry pass showed 164 candidate IDs for the helmet SELECT,
company join, English filter and LIMIT. For `loǥhg`, the default configuration
left 240 candidates. Including `0123456789.,-æøåÆØÅǥ` as extra characters
left two. Both returned a count of two. The synthetic labels include false
positives. Unrestricted OPTIONAL and grouped results remain expensive.
The two-character Unicode query regressed in this sample.

Retained adjacency charges rose from 19,335,491 to 76,924,733 bytes.
The full sample rebuild took 586–591 ms on the baseline and 864–933 ms
on the candidate. All 1,288 eligible lexical pages completed on every run.
The 4,096-ID cap applies per list. A useful list here can saturate on a
larger population, so these times cannot predict full Truthy performance.

## Fixture and settings

Mac15,9, Apple M3 Max, 128 GiB unified memory, macOS 26.7.2 build 25G332.
Temurin 25.0.1+8 with five active processors, 4 GiB heap, SPOC and POSC,
native evaluation and direct adjacency in PREFER mode, 256 MiB adjacency
limit, two lexical workers. All timed runs used the default alphabet.

Take the first 1,048,576 N-Triples lines containing the bytes
` <http://www.w3.org/2000/01/rdf-schema#label> "` in source order from
the [parent dataset](../README.md). The unmodified sample SHA-256 was
`31961913cfd41b6bea8a628b28be324f54b6db1bd0ad5d900fe7ee3ec14bcda8`.
Append the following triples, using zero-based decimal i without padding.

* Label each `urn:word{i}` with the corresponding English string in
  `loǥhg, LoǤHG, lo🐾hg, loXhg, lohag, lozzhg, loǥhz, zoǥhg`.
* For i from 0 through 149, give `urn:{i}` the English label `Helmet COM {i}`
  and the company type used by query 02. Add `wdt:P17 <urn:country>` for odd i.

Load all 1,048,959 statements in one transaction. Synthetic company data
ensures positive results and exercises the LIMITs even if none of the
source labels match.

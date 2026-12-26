# Reopening a clean LMDB adjacency checkpoint on Wikidata Truthy samples

Restoring a clean checkpoint reached adjacency serving readiness sooner in 6 of 6 pairs and returned the first measured count sooner in 6 of 6 pairs. Restores recorded zero pass 3 source visits. Each rebuild visited every stored statement twice. Reading and validating the checkpoint still required work.

**A** rebuilt with checkpointing disabled. **B** restored the primer’s checkpoint. The table shows arithmetic mean elapsed seconds from requesting a connection, excluding the primer and oracle. The first count was submitted only after lexical readiness. The measurements cover repository startup and two query checks. They do not measure HTTP startup, earliest possible query availability or throughput on the full corpus.

| Panel | Sample | Pairs | Serving A s | Serving B s | First count A s | First count B s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| observed368 | 1% | 1 | 7.668 | 2.757 | 19.112 | 2.882 |
| observed368 | 10% | 2 | 27.595 | 8.134 | 54.850 | 8.246 |
| reuse372 | 1% | 1 | 4.407 | 2.639 | 12.064 | 2.749 |
| reuse372 | 10% | 2 | 36.856 | 8.211 | 65.238 | 8.336 |

Other processes were active during the comparison. For example, in the first panel’s 10% sample the first rebuild took 34.438 seconds to serve and the last took 20.751 seconds. The two restores took 9.676 and 6.591 seconds. This variation makes the individual observations and their order important when interpreting the means.

## Method

The sampler kept whole subjects across the input, including nonadjacent statements. The nominal 1% sample used a tighter threshold on the 10% sample. The samples overlap. Each used format 10 with SPOC and POSC. Duplicate statements account for the difference between input and stored counts. Sampling and database preparation are outside the clocks.

For each sample, the harness made a separate filesystem clone before opening the disposable repository. A primer built adjacency and wrote a checkpoint on the original disposable files with the snapshot option left at its default. A used the separate clone. B reopened the primer’s original files with their native file identities intact. The supervisor checked that the checkpoint files retained their identities, sizes and modification times. It checked the database file identities on both sides. No image was transplanted. A separate oracle JVM subsequently scanned the clone with native evaluation and adjacency disabled.

Each observation used a fresh Azul Zulu 27.0.1+9 JVM with 16 visible processors, 16 GiB heap and 94 GiB direct-memory limit. The [host description](psoc-823b8a9f.md) for this Mac lists an Apple M3 Max, 128 GiB RAM and macOS 26.7.2. The probes checked Java 27, the processor count and heap. They did not independently inventory the physical hardware. Native arms used full adjacency coverage, startup construction, PREFER mode, a shared 90 GiB adjacency limit, 12 requested build threads and 12 requested lexical workers. Janino was enabled, the interpreter and value overlay disabled, and the Vector API module resolved. The configured free-space floor was 256 GiB.

The timing origin follows JVM launch, class-origin checks and repository configuration. **Serving** ends when the direct adjacency readiness wait returns. **Lexical** ends after the applier becomes idle, the probe acquires the current base and polling observes no active lexical worker. The probe also requires one completed build or restore, the current revision without overlays, node projection and full summary page coverage. Polling can delay these observations.

**First** ends on obtaining the count binding. **Drained** includes checking and closing the one-row result. **Query to first** starts at query preparation. **Shutdown** times repository shutdown alone. Each native process then waited for deferred cleanup and checked zero remaining adjacency charges. The primer checked for both files and released build-counter charges after the count and coverage checks. Its file observation includes earlier work and cannot isolate the cost of writing the image.

Each 1% comparison ran A then B. The 10% order was A, B, B, A. The tables pair adjacent JVMs and divide B time by A time in each pair. Values below one favor restore. Arithmetic and geometric ratio means use individual pairs within each panel and sample. The two arms’ mean times are reported separately. A dash marks an unavailable measurement.

The charge at lexical readiness, lexical bytes reported by the index and the high-water mark sampled after the checks are overlapping accounting measures. They cannot be added or equated to physical memory. The file sizes are logical bytes. Each primer and its restores share one image. Filesystem clones can share disk blocks, and the listed database files omit auxiliary files. The process TSV repeats image sizes for each reopen to show which files it used.

## Query checks

The first query counts the bag union of Wikidata direct birth and death predicates P569 and P570. The harness forced and observed `structuralCount(serial)`, checked direct metadata hits without additional fallbacks, compared both predicate counts with raw LMDB and compared selected edge digests. The count binding is a single integer.

A later untimed query selects subjects and labels matching case-sensitive `CONTAINS(STR(?o), "helmet")` on `rdfs:label`. Both queries disabled result caching. The raw oracle filters explicit label statements in Java. Both sides sort rows containing the subject IRI, literal text, language and datatype, retaining duplicates, then compare SHA-256 digests. A lexical observer record containing only `query=helmet` is the probe’s marker. It identifies no selected implementation. Full page coverage does not imply that every optional posting is present.

## Panel 1 · observed368

The saved database seeds were cloned after loader shutdown, before either primer opened
its database. The independent checksum work on the 10% seed overlapped the beginning
of the first rebuild. The second panel uses the verified seeds from this first panel.

### 1% sample, fresh import

79,091,011 input statements yielded 79,047,355 stored statements and 22,454,024 persisted values. Before opening, the triples and values data files measured 3,855,155,200 and 3,144,499,200 bytes. The primer added 859,652,096 bytes of payload and 1,535,465,370 bytes of metadata, 2,395,117,466 logical bytes in total.

| Process | Serving ms | Lexical ms | First ms | Drained ms | Query to first ms | Shutdown ms | Pass 3 visits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| one0prime | 4,632.470 | 13,307.697 | 13,451.261 | 13,454.628 | 138.350 | 110.301 | 158,094,710 |
| one1A | 7,668.467 | 18,988.570 | 19,112.066 | 19,112.473 | 122.694 | 135.039 | 158,094,710 |
| one2B | 2,756.910 | 2,757.516 | 2,882.026 | 2,882.469 | 123.924 | 63.939 | 0 |

| Metric | Mean A ms | Mean B ms | AB ratio | BA ratio | Arithmetic B/A | Geometric B/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Serving | 7,668.467 | 2,756.910 | 0.3595 | — | 0.3595 | 0.3595 |
| Lexical | 18,988.570 | 2,757.516 | 0.1452 | — | 0.1452 | 0.1452 |
| First count | 19,112.066 | 2,882.026 | 0.1508 | — | 0.1508 | 0.1508 |
| Drained | 19,112.473 | 2,882.469 | 0.1508 | — | 0.1508 | 0.1508 |
| Shutdown | 135.039 | 63.939 | 0.4735 | — | 0.4735 | 0.4735 |

| Process | Ready charge B | Lexical B | High water B | Known pages | Eligible installed/total | Refusals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| one0prime | 2,651,053,489 | 1,729,326,377 | 8,217,684,600 | 164,460 | 161012/161012 | 0 |
| one1A | 2,650,982,478 | 1,729,255,366 | 8,225,817,960 | 164,460 | 161012/161012 | 0 |
| one2B | 2,505,004,577 | 1,600,558,273 | 2,511,369,785 | 164,460 | — | — |

The primer observed both checkpoint files at 21,697.816 ms. All counts agreed with raw P569 and P570 totals of 65,867 + 33,625 = 99,492. The edge digests covered 21 and 21 sampled edges respectively. The independent label scan and each label query returned 46 rows with bag SHA-256 `902c2fd4d68f4b7fdf82b5f0b28064ff204b9836b699c1c68172c3ab2be2bfa8`.

Every lexical observer recorded `[query=helmet, nestedLoop(lexical)]`.

### 10% sample, fresh import

791,860,524 input statements yielded 791,424,263 stored statements and 193,058,730 persisted values. Before opening, the triples and values data files measured 39,353,270,272 and 27,798,061,056 bytes. The primer added 8,444,723,200 bytes of payload and 2,745,910,904 bytes of metadata, 11,190,634,104 logical bytes in total.

| Process | Serving ms | Lexical ms | First ms | Drained ms | Query to first ms | Shutdown ms | Pass 3 visits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ten0prime | 38,396.580 | 72,380.064 | 72,579.848 | 72,580.345 | 198.897 | 494.461 | 1,582,848,526 |
| ten1A | 34,437.871 | 65,378.913 | 65,496.274 | 65,496.640 | 116.764 | 479.559 | 1,582,848,526 |
| ten2B | 9,675.962 | 9,676.471 | 9,790.216 | 9,790.637 | 113.235 | 106.347 | 0 |
| ten3B | 6,591.420 | 6,591.925 | 6,702.760 | 6,703.162 | 110.300 | 115.807 | 0 |
| ten4A | 20,751.430 | 44,091.242 | 44,204.321 | 44,204.750 | 112.327 | 472.709 | 1,582,848,526 |

| Metric | Mean A ms | Mean B ms | AB ratio | BA ratio | Arithmetic B/A | Geometric B/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Serving | 27,594.651 | 8,133.691 | 0.2810 | 0.3176 | 0.2993 | 0.2987 |
| Lexical | 54,735.077 | 8,134.198 | 0.1480 | 0.1495 | 0.1488 | 0.1488 |
| First count | 54,850.298 | 8,246.488 | 0.1495 | 0.1516 | 0.1506 | 0.1506 |
| Drained | 54,850.695 | 8,246.899 | 0.1495 | 0.1516 | 0.1506 | 0.1506 |
| Shutdown | 476.134 | 111.077 | 0.2218 | 0.2450 | 0.2334 | 0.2331 |

| Process | Ready charge B | Lexical B | High water B | Known pages | Eligible installed/total | Refusals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ten0prime | 11,359,491,496 | 2,811,236,632 | 15,572,720,150 | 794,015 | 765701/765701 | 0 |
| ten1A | 11,523,690,466 | 2,975,435,602 | 15,572,891,398 | 794,015 | 765701/765701 | 0 |
| ten2B | 11,233,345,016 | 2,725,834,928 | 11,239,725,872 | 794,015 | — | — |
| ten3B | 11,233,345,016 | 2,725,834,928 | 11,239,725,872 | 794,015 | — | — |
| ten4A | 11,515,055,312 | 2,966,800,448 | 15,548,019,022 | 794,015 | 765701/765701 | 0 |

The primer observed both checkpoint files at 81,195.831 ms. All counts agreed with raw P569 and P570 totals of 660,873 + 340,991 = 1,001,864. The edge digests covered 24 and 22 sampled edges respectively. The independent label scan and each label query returned 489 rows with bag SHA-256 `a83400a01fc1ad5c94d7108488dbfc5f85cdd5f0e4d788b6d0d184e71451c036`.

Every lexical observer recorded `[query=helmet]`.

### Other activity during this panel

Across all 2,980 polls, 2,980 included selected peers, 2,980 matched a runtime or build process name, 0 reported running containers and 0 had unknown container status. The table covers the timed JVM groups from launch through shutdown.

| Process | Polls | Peer | Runtime/build | Container | Unknown | Owned CPU % | Peer CPU % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| one1A | 22 | 22 | 22 | 0 | 0 | 1,010.3 | 940.2 |
| one2B | 4 | 4 | 4 | 0 | 0 | 327.4 | 850.0 |
| ten1A | 75 | 75 | 75 | 0 | 0 | 1,159.6 | 927.3 |
| ten2B | 12 | 12 | 12 | 0 | 0 | 262.8 | 177.8 |
| ten3B | 9 | 9 | 9 | 0 | 0 | 255.2 | 152.4 |
| ten4A | 51 | 51 | 51 | 0 | 0 | 1,225.4 | 318.1 |

All 14 supervised groups exited successfully. The supervisor confirmed process-group termination and removed both disposable repositories, their clones and the private work directory. Panel `observed368/nested04` has the following SHA-256 receipts.

- Observer seal `fa5b0c330207649818d428c71ed36b0351c7f2ae5b593f0519e338e9b3ca4ecc`
- Receipt manifest `5f85c75af7c12b13a1dc249704d9e4f3543cb47595a6db961c578739ef9cb5fc`
- Terminal events `7af05e4c6b9bb5f3f3783647b1617ba651048d2564b393235697af3564a7b772`

## Panel 2 · reuse372

### 1% sample, verified APFS seed clone from cached sample

79,091,011 input statements yielded 79,047,355 stored statements and 22,454,024 persisted values. Before opening, the triples and values data files measured 3,855,155,200 and 3,144,499,200 bytes. The primer added 859,652,096 bytes of payload and 1,535,515,033 bytes of metadata, 2,395,167,129 logical bytes in total.

| Process | Serving ms | Lexical ms | First ms | Drained ms | Query to first ms | Shutdown ms | Pass 3 visits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| one0prime | 3,831.616 | 11,178.434 | 11,291.867 | 11,292.295 | 112.783 | 84.479 | 158,094,710 |
| one1A | 4,406.562 | 11,956.581 | 12,063.617 | 12,064.007 | 106.240 | 97.070 | 158,094,710 |
| one2B | 2,638.822 | 2,639.400 | 2,748.730 | 2,749.146 | 108.528 | 45.600 | 0 |

| Metric | Mean A ms | Mean B ms | AB ratio | BA ratio | Arithmetic B/A | Geometric B/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Serving | 4,406.562 | 2,638.822 | 0.5988 | — | 0.5988 | 0.5988 |
| Lexical | 11,956.581 | 2,639.400 | 0.2207 | — | 0.2207 | 0.2207 |
| First count | 12,063.617 | 2,748.730 | 0.2279 | — | 0.2279 | 0.2279 |
| Drained | 12,064.007 | 2,749.146 | 0.2279 | — | 0.2279 | 0.2279 |
| Shutdown | 97.070 | 45.600 | 0.4698 | — | 0.4698 | 0.4698 |

| Process | Ready charge B | Lexical B | High water B | Known pages | Eligible installed/total | Refusals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| one0prime | 2,651,016,500 | 1,729,289,388 | 8,225,817,960 | 164,460 | 161012/161012 | 0 |
| one1A | 2,651,569,397 | 1,729,842,285 | 8,225,817,960 | 164,460 | 161012/161012 | 0 |
| one2B | 2,505,067,424 | 1,600,621,120 | 2,511,432,632 | 164,460 | — | — |

The primer observed both checkpoint files at 13,115.507 ms. All counts agreed with raw P569 and P570 totals of 65,867 + 33,625 = 99,492. The edge digests covered 21 and 21 sampled edges respectively. The independent label scan and each label query returned 46 rows with bag SHA-256 `902c2fd4d68f4b7fdf82b5f0b28064ff204b9836b699c1c68172c3ab2be2bfa8`.

Every lexical observer recorded `[query=helmet, nestedLoop(lexical)]`.

Pre-open seed manifest SHA-256 `079a9620b4f080917d33cda5a6b84a5f7352da4432a2f55c8b7774f3073d3221`.

### 10% sample, verified APFS seed clone from cached sample

791,860,524 input statements yielded 791,424,263 stored statements and 193,058,730 persisted values. Before opening, the triples and values data files measured 39,353,270,272 and 27,798,061,056 bytes. The primer added 8,444,723,200 bytes of payload and 2,840,646,165 bytes of metadata, 11,285,369,365 logical bytes in total.

| Process | Serving ms | Lexical ms | First ms | Drained ms | Query to first ms | Shutdown ms | Pass 3 visits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| ten0prime | 25,624.968 | 53,084.644 | 53,203.226 | 53,203.674 | 117.961 | 330.761 | 1,582,848,526 |
| ten1A | 41,007.707 | 71,704.037 | 71,823.238 | 71,823.765 | 118.481 | 500.892 | 1,582,848,526 |
| ten2B | 9,587.411 | 9,587.834 | 9,723.955 | 9,724.438 | 135.628 | 108.049 | 0 |
| ten3B | 6,834.824 | 6,835.457 | 6,948.206 | 6,948.657 | 112.110 | 113.725 | 0 |
| ten4A | 32,704.432 | 58,535.148 | 58,653.365 | 58,653.882 | 117.321 | 462.666 | 1,582,848,526 |

| Metric | Mean A ms | Mean B ms | AB ratio | BA ratio | Arithmetic B/A | Geometric B/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Serving | 36,856.070 | 8,211.117 | 0.2338 | 0.2090 | 0.2214 | 0.2210 |
| Lexical | 65,119.592 | 8,211.645 | 0.1337 | 0.1168 | 0.1252 | 0.1250 |
| First count | 65,238.301 | 8,336.080 | 0.1354 | 0.1185 | 0.1269 | 0.1266 |
| Drained | 65,238.824 | 8,336.548 | 0.1354 | 0.1185 | 0.1269 | 0.1266 |
| Shutdown | 481.779 | 110.887 | 0.2157 | 0.2458 | 0.2308 | 0.2303 |

| Process | Ready charge B | Lexical B | High water B | Known pages | Eligible installed/total | Refusals |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ten0prime | 11,458,725,429 | 2,910,470,565 | 15,573,769,582 | 794,015 | 765701/765701 | 0 |
| ten1A | 11,510,318,446 | 2,962,063,582 | 15,572,891,398 | 794,015 | 765701/765701 | 0 |
| ten2B | 11,330,948,429 | 2,823,438,341 | 11,337,329,285 | 794,015 | — | — |
| ten3B | 11,330,948,429 | 2,823,438,341 | 11,337,329,285 | 794,015 | — | — |
| ten4A | 11,512,239,128 | 2,963,984,264 | 15,572,720,150 | 794,015 | 765701/765701 | 0 |

The primer observed both checkpoint files at 62,034.434 ms. All counts agreed with raw P569 and P570 totals of 660,873 + 340,991 = 1,001,864. The edge digests covered 24 and 22 sampled edges respectively. The independent label scan and each label query returned 489 rows with bag SHA-256 `a83400a01fc1ad5c94d7108488dbfc5f85cdd5f0e4d788b6d0d184e71451c036`.

Every lexical observer recorded `[query=helmet]`.

Pre-open seed manifest SHA-256 `49a6397b3d2de5eb806aba060062acea9f8bbd5548dc20713190aec33d6621b2`.

### Other activity during this panel

Across all 551 polls, 551 included selected peers, 551 matched a runtime or build process name, 0 reported running containers and 0 had unknown container status. The table covers the timed JVM groups from launch through shutdown.

| Process | Polls | Peer | Runtime/build | Container | Unknown | Owned CPU % | Peer CPU % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| one1A | 14 | 14 | 14 | 0 | 0 | 1,148.2 | 271.7 |
| one2B | 4 | 4 | 4 | 0 | 0 | 252.6 | 300.4 |
| ten1A | 82 | 82 | 82 | 0 | 0 | 1,191.0 | 783.9 |
| ten2B | 12 | 12 | 12 | 0 | 0 | 250.9 | 409.6 |
| ten3B | 9 | 9 | 9 | 0 | 0 | 289.0 | 314.9 |
| ten4A | 67 | 67 | 67 | 0 | 0 | 1,211.2 | 376.6 |

All 14 supervised groups exited successfully. The supervisor confirmed process-group termination and removed both disposable repositories, their clones and the private work directory. Panel `reuse372/reuse02` has the following SHA-256 receipts.

- Observer seal `09afa9c527bb4129db8bd7dfd8d6d9566ab2d6f24044a2952a4762af61e476b8`
- Receipt manifest `20b154b0f099c13b558f7e633575b0beafe4aec56becaf6b9bd2fe910c9d4182`
- Terminal events `4cb135a423af21ea25152ecfc8ff6c8963ca70a965e9f76ac091168be438cd9f`

## Limits and reproducibility

The harness retained all observations. The overlap observer sampled macOS process counters for its own group and selected peers by runtime, build or container name or at least 1% CPU. Poll counts overlap and do not measure elapsed time or distinct jobs. CPU percentages are maxima of per-poll sums and can exceed 100%. RSS can count shared pages twice. Container checks depended on seeing a backend. Sampling can miss short activity. The records cannot establish isolation or attribute a difference to a particular peer.

Filesystem caches remained warm to an unknown degree after preparation, cloning, priming and earlier opens. The small number of pairs cannot establish a stable speedup, cold-storage cost or tail latency. These observations cover clean, unchanged repositories. They do not qualify edits, interrupted shutdown, concurrent writers or crash recovery.

[Per-process timings and checks](checkpoint-processes.tsv) · [Pair ratios](checkpoint-pairs.tsv) · [All overlap phases](checkpoint-overlap.tsv)

The offline verifier checked the original launch receipt against the canonical JSON bytes of the frozen archive and required the saved, indented copy to encode the same fields exactly. The two serializations differ byte-for-byte. It also checked the archive, class-list digest, source seals, result manifest, terminal events and cleanup receipts. The renderer reconstructed each observation from its process log and checked the saved pair calculations.

- RDF4J revision `b946e73c086b7922f6a517aa39b1f476fc7a8dec`
- Boot archive SHA-256 `eebe7dde87c75525deba587aa386d75a6b9419ed495c51db514169d327da84dc`
- Canonical boot receipt SHA-256 `d481bf5652925375f87fa368f707dde372b43e6bc1e0aa5b2ee46f09670a30b8`
- Bulk loader archive SHA-256 `5804f70d128a45eec5d4b054f9e4aeaa9daf77e3e79603eb7455711d04fa2c66`
- Original compressed input SHA-256 `84e9880cb2a50e43a6f5f59015d6e261601cab478303940a40f788ba712667d7`
- Compressed 10% sample SHA-256 `f4c3ab256eea5b1469ddefedd6a79fb8390c5a5e991d9e7096f126fd4108fb86`
- Compressed 1% sample SHA-256 `0e293680613b0ca5b8f5a8eeb4a9c23b95ddf864c7930f11671fede6fc6e96d4`

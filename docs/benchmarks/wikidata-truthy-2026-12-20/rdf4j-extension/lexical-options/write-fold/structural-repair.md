# Recovering lexical summaries from structural Truthy checkpoints

Four fresh JVMs restored the structural index and node projection without visiting the statement store for a pass-three rebuild. Each then populated all eligible lexical pages from the mapped adjacency and the value dictionary. The checkpoint intentionally contained no lexical data. The second open repeated the repair, which makes this a test of recovery from a structural image. The [posting repair exercise](posting-repair.md) checks a later revision that saves and reuses the repaired postings.

## What was measured

Times are seconds. Restore comes from the checkpoint reader. Structural service and lexical readiness are elapsed from the first connection request, so the three columns overlap. The last observation includes waiting for query warmup and the applier to go idle.

| Whole subjects | Open | Restore | Structural service | Lexical ready | Dictionary read attempts | Charged at readiness (B) | Peak charged (B) | Close (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | First | 1.427 | 2.909 | 67.152 | 40,560,347 | 3,425,084,727 | 5,789,466,604 | 125 |
| 1% | Second | 1.583 | 2.883 | 55.596 | 40,560,361 | 3,423,078,383 | 5,794,613,079 | 137 |
| 10% | First | 10.840 | 12.037 | 119.672 | 373,332,973 | 11,428,342,061 | 12,740,117,447 | 306 |
| 10% | Second | 5.792 | 6.545 | 144.816 | 373,332,805 | 11,437,115,582 | 12,699,556,013 | 242 |

The account measures adjacency charges. Process memory, the filesystem cache and physical I/O require separate measurements. Both samples reached 12 active lexical workers. No allocations were refused and no charges remained after shutdown. Other builds and tests ran concurrently. The 1% process sampler missed Java processes reported by basename. The 10% run also used an external JVM sampler. Filesystem cache state was uncontrolled and an independent scan ran between opens. These observations establish functional coverage, with insufficient evidence for a speed comparison.

## Accuracy and coverage

Counts below include 18 fixture statements. The language counts are statement-weighted exact tag counts. Both opens matched an independent POSC scan.

| Sample | All statements | Label statements | Eligible and installed pages | Incomplete buckets | en | fr | ja |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | 79,047,373 | 7,399,396 | 161,011 | 0 | 896,721 | 183,220 | 34,934 |
| 10% | 791,424,281 | 74,059,373 | 765,700 | 2 | 8,978,580 | 1,838,296 | 352,483 |

Each available posting stream yielded unique physical object IDs. The verifier resolved each candidate, checked the original case-sensitive substring and compared the matching IDs, row counts and ordered row digest with the scan. Candidate counts include fixture IDs. Exact counts exclude both fixture objects. A declined stream supplies no negative evidence. The application must use another route, and the corresponding 10% ASCII figures below come only from the scan.

| Needle | 1% candidates | 1% exact IDs / rows | 10% candidates | 10% exact IDs / rows |
| --- | ---: | ---: | ---: | ---: |
| com | 128,617 | 90,096 / 90,220 | declined | 902,629 / 905,388 |
| ion | 543,348 | 533,763 / 534,732 | declined | 5,338,714 / 5,361,327 |
| ing | 380,925 | 372,565 / 373,114 | declined | 3,698,949 / 3,725,651 |
| cog | 11,145 | 8,912 / 8,915 | declined | 90,369 / 90,500 |
| 東京 | 176 | 111 / 111 | 1,363 | 1,168 / 1,168 |

## Reproduction protocol

Use RDF4J revision `adca6969b43f93d9962eca73036c7fe5e04a8cd7`. The focused in-repository fixture is `LmdbRestoredLexicalBuildTest`. For the scaled exercise use the [verified whole-subject inputs](../sample-cache/README.md) and the [machine, JVM, configuration and sentinel preparation](sample-recovery.md#reproduce-the-exercise) through insertion of the 18 statements. The host was an Apple M3 Max with 128 GiB on macOS 26.7.2, Zulu 27.0.1+9, 16 visible CPUs, a 16 GiB Java heap and a shared 90 GiB adjacency allowance. Keep native and feature-first postings enabled. Leave the original closed native pairs untouched.

1. In a private clone, build with `LmdbPagedCsfBaseBuilder.build`, full coverage, all projection planes, 12 workers and no lexical input. Verify the base has no summary table or pending lexical work. Publish through `LmdbAdjacencyCheckpoint`, drain the writer, prepare the native seal from the finished checkpoint and shut down cleanly. Omit the eight update transactions in the other exercise.
2. Reopen that same native pair in place. Require the log to report restored projection, zero lexical bytes and zero replay bytes. The descriptor and payload sizes were 24,163,254 and 859,684,864 bytes at 1%, and 145,640,190 and 8,444,837,888 bytes at 10%. Check one build, zero pass-three source visits, two incidences per statement, zero missing summary pages and correct lexical counts.
3. Close cleanly. Use an independent clone without any checkpoint, with adjacency disabled, to scan all labels in POSC order. Exclude the two fixture ID groups from the substring digests. Feed each original matching object, subject and graph ID to SHA-256 in that order as big-endian 64-bit values. Check the fixture's graph weights separately. Repeat step 2 on the original test pair in another JVM. Verify the saved image identities and final refunds.

The SHA-256 identifiers of the two local acceptance receipts were `96e22c5b43d7be121167a05e45166afabbcac76531aa66fb303dd7cf93aa04b5` (1%) and `ad5992699d97d76965e2cebd3aab237f1deecd5982ebb54d4359c2f0d2faa7c4` (10%). These identify the observations on this machine. Native file identities and timings vary across reproductions.

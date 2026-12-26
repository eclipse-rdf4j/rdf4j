# Reusing repaired postings on a second open

Both whole-subject Truthy samples restored the primary adjacency and node-to-predicate projection with **zero statement visits for rebuilding the base**. An intentionally incompatible posting version made the first open regenerate the postings using the dictionary. The next JVM restored those postings directly. All ten sample and needle combinations returned the same candidate IDs, batches, cost bound and exact statement bag on both opens. The [counts and digests](posting-repair.tsv) include the results of independent scans.

## Work avoided

The 1% sample exposed a sharing issue. Two directions had the same ordered object population but divided it into 7,192 and 7,191 pages. The reader now keeps the shared posting owner across that difference. Counting each owner once avoids visiting the same ordered population twice. Distinct roots here are counted **per owner**. An object used by two different owners can still be visited twice.

| Subjects | Statements | CSF pages | Indexed directions | Owners | Roots over all directions | Roots visited for repair | Dictionary read attempts |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | 79,047,373 | 164,459 | 7 | 6 | 25,610,171 | 18,247,420 | 18,237,616 |
| 10% | 791,424,281 | 794,014 | 4 | 3 | 235,858,410 | 163,122,294 | 163,122,294 |

## First open and reuse

All times except close are seconds. The reader time covers verified checkpoint restoration. The next two times start at the first connection request and include that work. Structural readiness is the return from `awaitDirectAdjacencyReady`. The later observation includes query warmup, waiting for the applier and checking the installed metadata. During repair it also waits for the two new posting files and release of the builder counters. The probes run after this point. These clocks overlap and do not measure first-query latency.

| Subjects | Open | Reader | Structural ready | Postings ready | Charged (B) | Peak charged (B) | Close (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | Repair | 3.232 | 3.964 | 68.255 | 3,063,726,137 | 3,138,728,706 | 168.1 |
| 1% | Reuse | 6.467 | 6.938 | 6.946 | 2,938,833,637 | 2,945,489,525 | 149.9 |
| 10% | Repair | 13.198 | 14.287 | 666.935 | 20,598,623,567 | 20,692,103,367 | 354.3 |
| 10% | Reuse | 72.963 | 73.815 | 73.831 | 20,424,439,106 | 20,431,157,594 | 397.2 |

The primary payload and descriptor retained their file identities, lengths, modification times and SHA-256 across both opens. The same checks held for both repaired files on reuse. Retaining the original authenticated files means that both the superseded bytes and the new posting files occupy disk space. The last two columns give the additional file lengths, before any filesystem sharing. The build timings below describe the preparation fixture, including inspection and version marking in the last stage.

| Subjects | Structure (s) | Lexical (s) | Save and mark (s) | Primary (B) | Descriptor (B) | Repaired postings (B) | Posting descriptor (B) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | 8.973 | 41.727 | 13.315 | 1,328,791,552 | 1,794,806,225 | 417,644,544 | 1,016,598,221 |
| 10% | 62.456 | 143.808 | 23.543 | 10,120,298,496 | 1,037,980,431 | 3,737,927,680 | 7,441,411,458 |

## Correctness checks

The independent POSC scan read all `rdfs:label` statements. Language totals include the 18 fixture statements. Seeks and advances count dictionary cursor operations during repair. A cursor operation may access a resident page.

| Subjects | Label statements | en | fr | ja | Seeks | Advances |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | 7,399,396 | 896,721 | 183,220 | 34,934 | 1,894,546 | 23,902,600 |
| 10% | 74,059,373 | 8,978,580 | 1,838,296 | 352,483 | 14,268,077 | 204,459,771 |

Candidates include the fixture objects. For every accepted stream we checked each surviving label using case-sensitive substring matching, counted all subjects and contexts, and verified the fixture graphs separately. The exact columns show matching original object IDs and original statements, excluding the fixture.

| Needle | 1% candidates | 1% IDs / statements | 10% candidates | 10% IDs / statements |
| --- | ---: | ---: | ---: | ---: |
| com | 128,617 | 90,096 / 90,220 | 1,292,522 | 902,629 / 905,388 |
| ion | 543,348 | 533,763 / 534,732 | 5,437,967 | 5,338,714 / 5,361,327 |
| ing | 380,925 | 372,565 / 373,114 | 3,786,471 | 3,698,949 / 3,725,651 |
| cog | 11,145 | 8,912 / 8,915 | 109,956 | 90,369 / 90,500 |
| 東京 | 176 | 111 / 111 | 2,415 | 1,168 / 1,168 |

## How to interpret the timings

Each sample ran once alongside other development jobs. The filesystem cache state was uncontrolled. The times show the work of these particular runs, including concurrent CPU and memory demand. They do not establish a cold-start speedup.

The 10% initial lexical build used 12 workers. Its forecast gave priority to 163,122,294 keys with 8,392,952,060 bytes available. This admitted 26,343 out of 65,536 possible long-anchor hash positions, about 40.2%. The repair at this revision used a single worker and requested all 65,536 positions. The different feature coverage, allocation demand, and the time to save the replacement all affect the comparison. The charged and peak columns describe the shared adjacency account. Filesystem cache, JVM heap use, and process footprint require separate measurements.

## Reproduce the exercise

Use revision `ed3fe5be2a897bc0f38a2b6711556e1b68064209` and the [whole-subject samples](../sample-cache/README.md). The focused integration tests are `LmdbSharedPostingRepairTest` and `LmdbPostingSectionTest`.

1. Follow the [sample setup](sample-recovery.md#reproduce-the-exercise) through the 18 sentinel statements, starting from a separate APFS clone at each size. Use Zulu 27.0.1+9, 16 visible processors, a 16 GiB heap, a 90 GiB shared adjacency allowance, 12 configured structural and lexical workers, native lexical and feature-first postings, and the full node projection. Keep the native files in place for both opens. Omit the later edit transactions.
2. In an isolated fixture build the primary index and projection via `LmdbPagedCsfBaseBuilder.build`, then populate lexical data with `LmdbLexicalBuildCoordinator.rebuild`. Exercise an unsupported posting version in the unpublished format-4 fixture. The harness changed posting version 1 to `Integer.MAX_VALUE` and recomputed the framed entry and directory digests before preparing the clean native seal. This simulates a version change while leaving valid lexical facts. Never edit a live or sealed repository to reproduce this test.
3. Open the fixture in a fresh JVM. Check that structural data and projection restore with no replay and no primary scan. Count the keys of each distinct posting owner once, including shared owners whose page cuts differ. Wait for the replacement payload and descriptor and the release of build counters. Run the five needles in table order. Close cleanly and check that all charges return to zero.
4. Run an independent POSC scan on a separate native-only clone with adjacency disabled. Compute the ordered SHA-256 over original matching object, subject and graph IDs as big-endian 64-bit integers. Verify the fixture weights separately. Reopen the repaired pair in a fresh JVM and require the same candidates, counts and hashes, no new repair, no rewrites of either image, and full refunds.

The SHA-256 identifiers of the local acceptance receipts are `a39918693bb66ce3b5626a00b8b8b296b56789a2fcfdd30148c87d3519f1838d` for 1% and `c341aa05629322d7417f3858299a9a0e22615bbfa41b3165ee36ddf4048c6742` for 10%. File identities and timings vary between runs.

# Mapped Truthy checkpoints after eight updates

All twelve mapped opens across the four repositories recovered the correct graph weights and recorded zero pass-three statement visits. Each repository had one clean restore, an edit session on that restore and two fresh processes replaying the same sealed suffix. All eight folds per repository carried forward every lexical page. **The broader posting streams were unavailable for this comparison.** The probe for `com` declined on both versions at both sample sizes. So did `cog` at 10%. Neither an empty query result nor an estimate of lookup speed follows from a declined candidate stream.

## Observed recovery times

Seconds since the first connection request in each JVM. Initial service means structural readiness. The next column includes query warmup, lexical completion and the checkpoint writer. The save interval is part of this total. Restore columns end at structural readiness, including any required replay. Filesystem cache state was uncontrolled.

| Whole subjects | Arm | Initial service | Ready and saved | Save alone | Restore before edits | Replay 1 | Replay 2 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | A | 10.635 | 56.928 | 7.068 | 6.551 | 7.560 | 6.825 |
| 1% | B | 6.768 | 61.077 | 9.241 | 9.252 | 10.514 | 8.670 |
| 10% | A | 63.404 | 190.008 | 17.753 | 9.213 | 12.558 | 8.182 |
| 10% | B | 45.579 | 172.881 | 19.500 | 10.279 | 14.515 | 12.863 |

Each size ran once, A then B. Other work ran concurrently. At every sampled interval at least one other observed process met the 20% CPU threshold. The timings describe this exercise only. Use repeated runs with reversed order and equivalent posting coverage to assess speed or tail latency.

## Physical work

| Sample | Stored with fixtures | Installed slots | Eligible and installed | Shared / copied per fold | Literal rows processed | Tokyo candidates | cog candidates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1% | 79,047,373 | 164,459 | 161,011 | 164,436 / 23 | 29,818,875 | 176 | 11,145 |
| 10% | 791,424,281 | 794,014 | 765,700 | 793,955 / 59 | 285,692,222 | 1,363 | declined |

Both arms gave the same counts at each size. The initial coverage audit compared all installed slots with the eligible subset and flagged all four runs. The independent check compared installed slots with all slots and installed eligible pages with eligible pages. Both comparisons matched exactly. The 10% builds reported two saturated buckets each and no posting allocation refusals. Their anchor coverage parameter was 27,679/65,536, compared with 65,536/65,536 at 1%. There is no evidence assigning a particular decline to either saturated bucket.

Two 10% A opens logged dictionary contention when requesting the optional build guard, before choosing the restore route. Both restored the saved table. The two replays with and without that message returned the same counts, page coverage and ready charge. We retain these observations in the [per-repository data](sample-recovery.tsv).

At 1% both priming processes had 2.91 GiB charged on completion and peaked at 7.66 GiB. At 10% both had 10.60 GiB charged on completion. Peaks were 14.51 GiB for A and 14.48 GiB for B. These are the shared adjacency account's charges. They exclude unrelated JVM and filesystem memory. Every active process returned its entire allowance after close. All 24 closes took less than 0.633 seconds.

## Reproduce the exercise

Use the two revisions in [the synthetic study](README.md), A `5509a49427f4b7ef93e45afaf65805e04e8b2577` and B `9a552b1b9df2b281d32b8847996aac18515452c9`. Only the LMDB classes varied against a fixed 131-entry dependency set. The exercise predates later worker-merge and weight-only reuse changes.

1. Start from the [format-10 whole-subject samples](../sample-cache/README.md) on APFS. Verify each closed SPOC/POSC seed before independently cloning it for each arm. Keep the same native files in place throughout the open, save, edit and replay sequence. Both directions together visited exactly twice the stored statement count in the initial scan.
2. Use an Apple M3 Max, 128 GiB, macOS 26.7.2 build 25G332, arm64, Zulu 27.0.1+9, assertions, G1, `-Xmx16g -XX:ActiveProcessorCount=16 -XX:MaxDirectMemorySize=94g --enable-native-access=ALL-UNNAMED --add-modules=jdk.incubator.vector`. Enable full direct adjacency in PREFER mode, build on start, 90 GiB shared allowance, forceSync and synchronous maintenance. Disable value overlay. Use native evaluation, Janino, 12 structural and 12 lexical workers, native feature-first postings and a 256 GiB disk floor for snapshots. Keep the seed’s inline and ordered-ID settings.
3. With adjacency disabled add 18 statements on `urn:updates392:s` and `rdfs:label`. The two objects are `"東京 com updates392 a54e6710"@ja` and `"cog updates392 b54e6710"@fr`. Give both one default-graph edge and give the second object all 16 named graphs `urn:updates392:g0` through `urn:updates392:g15`. Close cleanly. Open with adjacency enabled, allow the full image to finish, verify candidate streams, then close cleanly.
4. On the first mapped reopen disable eager folding in the test harness. For eight separate commits switch one graph between the two objects, keeping both objects present. Start with graph 0. For the next seven use `1 + Long.remainderUnsigned(random.nextLong(), 15)` with Java `SplittableRandom(3610347)`. Retain views from before edits one and two. Also acquire a short view before each edit. Force and await the fold for each revision. Verify both old views and the folded current view, then release the longer pins in reverse order. Check row weights and physical candidate streams for `東京`, `com` and `cog` in 4,096-ID batches.
5. Check all graph assignments with direct triple counts. The named-graph mask for the first object ends at 5,893, with six matching graphs. Disable the result cache and require this result as a single integer. Check again on each mapped replay and on an independent adjacency-disabled copy of the edited native pair. Confirm one build per active JVM, no missing summaries, clean close within ten seconds and zero outstanding charges.

```sparql
SELECT (COUNT(*) AS ?n) WHERE {
  GRAPH ?g {
    <urn:updates392:s> <http://www.w3.org/2000/01/rdf-schema#label> ?v .
    FILTER(CONTAINS(STR(?v), "東京"))
  }
}
```

The stream probe checks that the relevant fixture ID occurs exactly once whenever a stream is available. It records candidate cardinality at initial publication, both historical pins, the folded head and both replays. A complete independent label scan is a separate qualification. The TSV uses nanoseconds except for the explicitly named millisecond and second fields. Storage and account measurements use bytes. Its two digests per row identify the private validated run receipt and the separate supervision receipt.

## Follow-up on merging parallel posting lists

The [structural checkpoint exercise](structural-repair.md) uses the same two sample sizes and sentinel labels to check lexical reconstruction when the saved image contains only the structural index and projection.

A second pair used the same 1% protocol with an independent full scan of all 7,399,396 label statements, including the 18 fixture edges. Here A is `b3f1730eb1aeb0d8721148e34cb8555a48f1a4c1` and B is `f793498d004b7969e592742c22c6d8a7a8c2ec38`. That change merges worker-local postings in unsigned object ID order. It restored streaming for all three preselected common trigrams that the control declined. The two control needles retained identical candidate IDs. No allocations were refused. Both arms used 12 lexical workers.

| Needle | A candidates | B candidates | B batches | Exact original IDs | Exact original rows |
| --- | ---: | ---: | ---: | ---: | ---: |
| com | declined | 128,617 | 32 | 90,096 | 90,220 |
| ion | declined | 543,348 | 133 | 533,763 | 534,732 |
| ing | declined | 380,925 | 93 | 372,565 | 373,114 |
| cog | 11,145 | 11,145 | 3 | 8,912 | 8,915 |
| 東京 | 176 | 176 | 1 | 111 | 111 |

Candidate counts include the fixture. The original counts exclude it. Even for three-character searches the candidate list can include false positives. For `com` it included one matching fixture ID and 38,520 other IDs rejected by the final comparison. Each candidate was resolved against the value store and checked with case-sensitive substring matching on the original label.

The [60 observations](worker-merge.tsv) cover both arms, five needles and the six phases described above. On an adjacency-disabled clone, scan the POSC label range once, testing each needle against each new object. For each accepted stream, check for duplicate IDs, compare exact original object and row totals, and compare SHA-256 over the corresponding original object, subject and graph IDs in POSC order. Encode IDs as unsigned 64-bit big-endian words. The two candidate digests cover sorted IDs before verification, with and without the fixture. The fixture mask uses bits 0 and 1 for the first and second added objects. Check graph membership separately at each reader revision. The control supplied 12 streams and declined 18. B supplied all 30. Every available stream passed.

The first mapped reopen charged 2,933,214,971 bytes in A and 3,252,355,152 bytes in B, an increase of 304.36 MiB. The same difference remained on both replays. These charges cover the entire index, so the difference cannot be assigned just to the three trigrams. Both priming processes peaked at 8,225,818,648 bytes. Both processes overlapped other work. This exercise measures the physical access method directly. It does not establish the automatic SPARQL route, query latency or availability of the same streams on larger samples.

Run `python3 -ISB check_recovery.py` from this directory to verify consistency of the published tables. It needs no private data. Reproducing the original result hashes separately requires the identical physical sample IDs and the checks described above.

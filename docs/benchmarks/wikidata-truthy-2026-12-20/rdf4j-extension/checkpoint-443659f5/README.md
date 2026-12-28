# Full Truthy posting refresh and HTTP results

Run 847 used LMDB revision `443659f5b5e5df048ff6f56595c8ef6bc6a6ae85` on 7,919,157,949 statements. The benchmark harness pinned the original format-8 writer settings and forced a posting refresh in the first JVM. A second JVM required the saved checkpoint and existing postings. Both used Java 27 with release-25 classes, a 32 GiB heap, 16 visible processors and a shared 90 GiB adjacency budget. Both reported zero structural source visits and exited cleanly. The structural payload and descriptor retained their file identities, sizes and timestamps.

The refresh used 12 workers and processed 1,259,899,548 keys. It saved the companion 2,402.93 seconds after launch with peak accounting of 77,374,001,053 bytes. The second launch verified existing postings in 318.88 seconds. These are elapsed observations from one run with uncontrolled filesystem cache state.

## Coverage

The [119 previously refused predicates](predicates.tsv) retained their IDs and 127,504,489 keys. All had zero missing blocks and incomplete buckets on reopen. These are incumbent owners in this refresh. Coverage refers to admitted features. The longer-anchor sampling threshold changed from 6,844 to 6,145 out of 65,536. No damaged-slice retry was observed, so this run alone cannot attribute recovery to the retry code.

P402 (ordinal 11261) went from 58 missing blocks and 524,288 discarded buckets to zero of each. The [five P402 checks](p402.jsonl) include two independent expressions counting 3,032 statements containing 123.

## Query results

| HTTP suite | Verified requests | First pass sum | Sum of warm medians |
|---|---:|---:|---:|
| [SPARQLoscope](upstream.tsv) | 420 | 171.459 s | 18.417 s |
| [RDF4J extension](extension.tsv) | 72 | 48.287 s | 1.969 s |

Each scored query ran once and then three more times. Timings include response transfer. The client checked upstream response lengths, row counts and SHA-256 digests against archived references and applied semantic checks to the extension. Six ordered helmet requests preceded the scored suites. Those and 33 additional [diagnostics](diagnostic.tsv) also verified. The five P402 checks ran last. All 536 requests passed. First execution does not establish a cold cache.

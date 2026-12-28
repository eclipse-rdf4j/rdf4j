# Full Truthy on the retained format-8 checkpoint

Run 832 completed all 492 scored requests over 7,919,157,949 statements. The 105 upstream queries
took **49.073 s on the first pass** and **12.800 s by warm median sum**. Relative to
[run 776](../checkpoint-format8/README.md), the warm sum fell 15.0%, with 87 of 105 faster.
For the separate RDF4J extension, 17 of 18 were faster warm.

[Upstream timings](upstream105.tsv) · [Extension timings](extension18.tsv) ·
[Distributions](totals.tsv) · [Paired differences](comparisons.tsv) · [Response checks](proofs.tsv)

| Suite | Phase | 776 total (s) | 832 total (s) | Faster | Mean (ms) | Geometric mean (ms) | Median (ms) | p95 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Upstream 105 | First | 52.039 | 49.073 | 70 | 467.36 | 32.86 | 34.29 | 510.84 |
| Upstream 105 | Warm | 15.061 | 12.800 | 87 | 121.90 | 12.59 | 5.46 | 285.88 |
| RDF4J 18 | First | 20.315 | 19.404 | 13 | 1077.98 | 112.23 | 133.05 | 8328.98 |
| RDF4J 18 | Warm | 1.972 | 1.802 | 17 | 100.13 | 37.77 | 113.09 | 315.98 |

Each suite ran once followed by three repeat passes. Warm uses the median of those three HTTP
durations for each query before summing. The upstream repeat passes took 13.832, 12.738 and
12.761 seconds. The extension followed the upstream suite. All 420 upstream responses matched
archived bytes. The extension checked 14 full bags, one ordered language result, one ASK and two
LIMIT policies per pass. The unordered 25-row check permits a valid subset.

## Where time went

The large multicolumn join fell from 3,858 to 3,105 ms warm and the extra-large result
from 4,836 to 4,285 ms. Together they still accounted for 58% of the warm upstream sum.
The three-arm star queries merit separate investigation. `exists-join-3-star-2` fell from
266 to 73 ms and `minus-join-3-star-2` from 176 to 57 ms, while `optional-join-3-star-1`
rose from 132 to 210 ms. The small multicolumn join rose from 40 to 59 ms.

The separate ordered helmet check returned 8,740 rows. First use rose from 550 to 3,924 ms.
The five repeats took 171, 145, 141, 138 and 137 ms. Samples bracketing that first request
recorded 31,545 process-wide page-ins versus 83 previously. The windows covered about 5.05 and
1.05 seconds respectively. They include other work and cannot attribute reads to individual files.
The subsequent extension helmet SELECT took 154 ms warm, down from 174 ms.

## Execution conditions

The same format-10 SPOC/POSC store and mapped checkpoint served both runs. Run 832 used a fresh
JVM on an M3 Max with 16 processors, Java 27 targeting 25, a 32 GiB heap, a 90 GiB shared
adjacency budget and a 15% charge for eligible mapped pages. Janino was enabled and the optional
Vector API path was disabled. Run 776 used a 24 GiB heap and 25% mapped charge. The filesystem
cache was uncontrolled and the image had been checked before opening. Ordered helmet preceded
the scored runs. These are first requests in this sequence, with no claim of cold disk performance.
Code, memory settings, cache history and background activity differ. This single comparison
cannot establish the effect of any individual change.

The stock reader at `c1627a5618` refused this image because format 8 includes the writer's
heap and reserve in the configuration digest. For this measurement an isolated reader patch
bound the original 24 GiB heap and 6 GiB reserve to the verified CLEAN descriptor digest for
that check. Live admission still used the 32 GiB JVM. The reader change is local to the
experiment. Repeating it on the stock revision with a different heap requires a compatible
checkpoint or a separate fix for this dependency.

- Reader delta SHA-256 `6866bceb132d8721482b68e634dec1f00e5e584095fcf8f725d1011f27bd9dfe`
- Measured executable SHA-256 `68d7485b911c60a6904cedf60f8d08048b28617717f5125a5cbd16399f165ec4`

Restore took 106.728 seconds versus 80.490 previously, with zero primary scan visits, replay
or posting repairs. The shared account charged 27.17 GiB versus 35.06 GiB previously.
This is a budget charge. Actual process residency includes file-backed mappings.
The restored inventory included 38 missing blocks despite zero incomplete buckets.

## Additional diagnostics

[Per-request diagnostics](diagnostics.tsv) cover 48 targeted checks and 1,258 extended requests,
including 26 executed explanations. Of these 1,306 requests, 1,305 passed their individual checks.
The runner returned status 2 for the one server timeout. Blank reference columns mark 31 requests
beyond the previous run's stopping point. An unreported strategy means the log supplied no strategy
name. Diagnostic checks vary by query and include valid limited results. They do not all establish
full result equality. These timings are excluded from both scored suites.

| Search | Time | Observation |
|---|---:|---|
| Label containing `1A2B3C` | 273 ms | Zero rows |
| Title containing `"The` | 120.52 s | First request, down from 177.2 s |
| Folded label containing `universit of` | 180.10 s | HTTP 503 on both runs |
| Folded label containing `university  of` (two spaces) | 126.88 s | Seven rows |
| Label containing `Nassau på Bahamas` | 49.54 s | Held-out search |
| Title containing `Drosophila` | 47.15 s | First byte at 1.01 s, 59,402 rows |

Both spacing cases selected the batch route. Over the timeout interval, surrounding process
samples recorded roughly 34.3 GiB of reads and 2.23 million page-ins. Investigate candidate
selection and downstream reads on sparse matches before attributing this to one storage layer.
Peak sampled RSS across the run was 106.27 GiB. The server closed successfully and all five
checkpoint files passed post-close verification. The original checkpoint builder's exit status
remains unknown. This measurement establishes successful reuse of the retained image.

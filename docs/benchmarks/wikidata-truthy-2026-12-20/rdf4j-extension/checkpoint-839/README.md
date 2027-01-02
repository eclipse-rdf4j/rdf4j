# Full Truthy after refreshing lexical postings

Run 839 used 7,919,157,949 statements. Both fresh JVMs passed every scored request.
The quiet repeat reduced the upstream warm sum by 1.7% against [run 832](../checkpoint-832/README.md).
Its first pass took 28.3% longer. The first JVM was considerably slower than either, so these
measurements do not establish a repeatable overall speedup.

[105 upstream queries](upstream105.tsv) · [18 RDF4J queries](extension18.tsv)

| Suite | Trial | First sum (s) | Warm sum (s) | Warm mean (ms) | Geometric mean (ms) | Median (ms) | Faster warm vs 832 |
|---|---|---:|---:|---:|---:|---:|---:|
| Upstream | 832 | 49.073 | 12.800 | 121.90 | 12.59 | 5.46 | — |
| Upstream | Measured | 107.434 | 16.237 | 154.64 | 15.57 | 5.80 | 7/105 |
| Upstream | Quiet | 62.959 | 12.583 | 119.84 | 11.90 | 5.66 | 68/105 |
| RDF4J | 832 | 19.404 | 1.802 | 100.13 | 37.77 | 113.10 | — |
| RDF4J | Measured | 19.721 | 1.815 | 100.85 | 38.36 | 115.48 | 8/18 |
| RDF4J | Quiet | 17.780 | 1.692 | 93.99 | 33.52 | 108.93 | 15/18 |

Each trial executed ordered helmet first, then the original 105 followed by the extension.
Each suite had a first pass and three repeats. Warm statistics use each query's median repeat
HTTP duration. The upstream checks compared row counts, byte lengths and SHA-256 for all
420 responses per trial. The extension used the same bag, order, ASK and LIMIT policies as 832.
The client checked request identities and settings against the previous roster. The first JVM
overlapped other activity. The second ran in a reserved window. Filesystem cache state was
uncontrolled and the second JVM benefited from earlier accesses. Neither trial measures
a guaranteed cold filesystem. The trials use the same candidate binary.

## Where execution changed

* Ordered helmet returned 8,740 bindings. First execution took 3.924 s in 832, 11.935 s
  in the first trial and 3.316 s in the quiet trial. The five quiet repeats took 167.728,
  154.433, 142.581, 146.708 and 143.069 ms. The median rose from 140.68 to 146.71 ms.
  Separate executed telemetry showed 8,457 root probes versus 28,235 previously,
  7,182 logical root page runs versus 17,765 and 8,457 verifications versus 28,171.
  The unordered extension SELECT improved from 154.15 to 131.09 ms warm.
* The large multicolumn join improved from 3,104.98 to 3,001.42 ms warm in the quiet trial.
  A separate executed explanation recorded 15 generated workers across 60 ranges.
  The paired proof accounted for 37,034,018 of 741,215,281 matches (5.0%).
  Investigate resuming the proof after an exceptional row. The current counter does
  not identify the first reason for leaving the shortcut.
* The largest result export and that join consumed 7.252 seconds together, 57.6% of
  the quiet upstream warm sum. The first large two-arm EXISTS diagnostic needs separate
  I/O attribution. Process page-ins cannot identify the responsible files.

## Image and execution settings

The reader used LMDB from b6f93e3b6c2126932cb27cfba60d0c4a5465a203 with the isolated
832 benchmark writer-settings adapter in the existing Boot shell. The strict server JAR
SHA-256 was ef463fe7ae2980adbd48481d47e460cf2063eb37f7fb1c54d1485f89484cc20f.
This adapter verifies the recorded 24 GiB writer settings with 6 GiB reserve while allowing
a 32 GiB reader heap. It was applied only to the benchmark reader. Java 27 ran release-25
classes with 16 processors, a 90 GiB adjacency budget and 15% mapped charge. Native
and Unicode postings and Janino were enabled. Feature-first layout, dedicated digit postings,
the kernel interpreter and explicit vector execution were disabled.

The prior files were backed up before a posting-only repair on the original format-10
benchmark pair. The seed stayed untouched. All three opens restored the format-8 structure
and projection, with 6,938,192 lexical pages and zero replay. The repair used 12 workers
across four split owners, visiting 947,081,658 keys with 946,104,253 dictionary reads.
Saving the repair took 321.228 s. Neither scored JVM repeated the repair or structural scan.

The primary payload and descriptor total 99,391,155,482 bytes. The posting companions
grew from 1,661,382,871 to 52,294,110,043 bytes. The original image also holds earlier
posting data, so this difference cannot be attributed purely to the new phrase features.
The restored charge grew from 27.17 to 50.92 GiB. Restore time rose from 100.803 s in 832
to 276.473 and 219.861 s. The accounting charge measures budget use, not physical residency.

## Additional diagnostics and failures

[All 1,306 diagnostic requests](diagnostics.tsv) include repeated cases and executed explanations.
The combined 1,805-entry roster also includes seven ordered helmet requests and 492 scored
requests. The first client validated entries 0–548 and stopped on a malformed response at 549.
The quiet client repeated 0–498, collected three additional unscored explanations, then
resumed at 549. The table uses the quiet retry for 549. Both attempts at 549 timed out.
Across the combined roster 1,803 entries met their checks. Some checks validate only
the returned terms against a filter and LIMIT. They cannot establish completeness.

| Search | 832 | 839 | Check |
|---|---:|---:|---|
| `universit of` | 180 s timeout | 65.7 ms | Exact 2 rows |
| `university  of` (two spaces) | 126.88 s | 82.3 ms | Exact 7 rows |
| `university-of` | 4.38 s | 22.55 s | 4 rows |
| `bergén` | 44 ms | 45.60 s | 25 qualifying rows |
| Author `Tromsø` | 18.96 s | 45 s timeout | Invalid response |
| Title `Tromsø` | 38.36 s | 45 s timeout | Invalid response |
| Author `Hernández` | 26.62 s | 81.79 s | Passed |
| Title `Drosophila` | 47.15 s | 84.20 s | Passed |

The two exact phrase checks used independently archived sorted row digests including
duplicates. These single observations warrant repeated matched runs. The initial quoted
title diagnostic also remained expensive at 128.78 s.

Both Tromsø requests used ordered top-K with batch execution, as in 832. A heartbeat
committed HTTP 200 before first-row prefetch timed out. The server interrupted each query
and invalidated the body. Neither is a successful empty result. During interior samples of
about 44 seconds per request the process read 24.64 and 14.76 GiB respectively, up from
4.08 and 5.43 GiB over shorter intervals in 832. Compare posting selection, candidate order,
dictionary access and page faults under matched pressure before attributing these failures
to a particular component. The label owner reported zero missing blocks and incomplete
buckets. This alone cannot establish coverage of any specific needle or other predicate.

The server exited normally after each trial. The primary and posting payloads and descriptors
retained the same file identities, sizes and timestamps across both reopens after repair.
Sampled peak process RSS was 105.30 GiB during repair, 86.54 GiB in the first JVM and
93.65 GiB in the quiet JVM. Sampling can miss short peaks.

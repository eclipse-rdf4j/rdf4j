# Title and author searches after a mapped reopen

All 44 results matched the [independent sample oracle](mixed-panel.tsv), including row
multiplicity, distinct terms and the binding bag digest. Each of the four trials built
adjacency once on a private clone, then reopened that same native pair twice. Both
reopens recorded **zero source statement visits**. The first reopen could extend the
posting companion. The second restored the result and ran the searches.

## Eleven first-use searches per trial

Times are milliseconds to drain the results. Each cell summarizes the eleven different
queries in one JVM. These are single observations on a shared machine with uncontrolled
filesystem cache state. Reader packages, posting admission and host load differ. The
numbers describe these trials and cannot isolate the effect of a code change.

| Reader | Sample | Total | Arithmetic mean | Geometric mean | Median | Slowest |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `56d82188df` | 1% | 618.050 | 56.186 | 19.450 | 17.054 | 309.764 |
| `d72192ce84` | 1% | 435.403 | 39.582 | 17.592 | 16.239 | 152.931 |
| `56d82188df` | 10% | 4,417.736 | 401.612 | 55.259 | 37.474 | 2,285.759 |
| `d72192ce84` | 10% | 2,872.484 | 261.135 | 43.705 | 33.261 | 2,217.763 |

On 10%, searching P1476 for `Ж` returned 676 rows. The two drains took 1,605.161
and 167.682 ms. The later reader's separate telemetry execution rejected 4,506
of 4,909 lexical pages and used learned membership on 402. On 1%, it rejected
421 of 496 and used learned membership on 74. These counters belong to a repeat
after all timing ended. The query has no ordering or slice. It does not predict
the cost of adding a computed sort key to the full dataset query.

The literal quote followed by `The` still accounted for 2,217.763 ms of the
later 10% total and returned 1,335 rows. Both readers used the interpreted IR
kernel for that case. See the [per-query TSV](mixed-checkpoint-d72192ce.tsv)
for the full dispatch, first response, drain and recorded work. Durations there
are in nanoseconds. `NA` means a counter was unavailable.

## Coverage and lifecycle

| Sample | Statements | Persisted values | Restored lexical pages | Initial build visits | Source visits per reopen |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1% | 79,047,355 | 22,454,024 | 164,460 | 158,094,710 | 0 |
| 10% | 791,424,263 | 193,058,730 | 794,042 | 1,582,848,526 | 0 |

Both 1% trials qualified for full posting coverage. Both 10% trials explicitly
allowed **partial coverage**. Each reported 17 saturated buckets. Their physical
owners differed. The later 10% reader admitted 44,680 of 65,536 initial anchor
positions. The first reopen extended 13 owners, visiting 15,625,055 keys and
performing 15,430,062 dictionary reads. Successful query results do not establish
complete posting coverage. The last close was not followed by another reopen,
so the receipt records `lastSealVerified=false`.

## Reproduce the panel

Use the [private seed procedure](README.md#verify-adjacency-on-a-private-seed-clone)
and [mixed search settings](README.md#measure-substring-searches-on-the-final-restore)
for both whole-subject doses. Set `preparePostingExtension` and
`benchmarkMixedLexical` to true. Enable `allowPartialPostings` for 10% only.
Use a per-open timeout of 1,500 seconds and the counts in the table.
The [manifest](mixed-checkpoint-d72192ce.json) contains the full revisions,
SHA-256 pins, sample counts, JVM options, phase timings and posting records.
The checkout's preparation helper can reuse verified probe classes on later runs.
Match the manifest's source hashes to reproduce the historical helper exactly.

The machine was an Apple M3 Max with 16 cores and 128 GiB of memory, macOS
26.7.2 build 25G332 and APFS. The trials ran Zulu 27.0.1.1.1 with the Vector
module and targeted Java 25. Preset `521n` used 16 available processors,
12 lexical workers, a 16 GiB heap, 94 GiB direct limit, 90 GiB shared adjacency
budget and 25% charge for mapped pages. Native Unicode postings were enabled.
Feature-first and digit-only postings were disabled.

* The earlier reader used the schema 1 boot JAR at `56d82188df`.
  Its 10% trial used a local variant of the Python disk checks with per-phase
  space estimates and the same 200 GiB reserve. Use the ordinary helper with
  sufficient disk space when repeating the workload. All trials used the
  same Java query and telemetry sources.
* The later schema 2 reader substituted the verified LMDB classes at `d72192ce84`
  into the classpath of boot revision `4e7b24ceaad211aec6c2bd0b3ccd56ace4c28d6f`
  with JAR SHA-256 `854de7d4eba40961be453023e69a2cc859fe7eff676ea8f4a43354aa82bccebb`.
  The LMDB class digest was `9152694c368ea099a6ba6568e2043393da84008424e8fe8855adc16671e2d41c`.
  Its effective reader digest was `9345534a3502a5d9bca74ef9ed5b0a2f0b09b92e3e6fc976dc96c8ee24e8c43f`.

The reader prepares each SELECT before timing. The drain includes materializing
the bindings and closing the results. Bag validation and telemetry occur separately.
The first build's readiness interval ends at structural availability. The later
writer wait also includes observer work. Neither interval on its own measures
lexical construction. These diagnostic queries are separate from both the 105
SPARQLoscope queries and the 18 RDF4J extension queries.

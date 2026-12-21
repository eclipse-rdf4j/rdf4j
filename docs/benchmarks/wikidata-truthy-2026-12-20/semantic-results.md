# Truthy semantic summaries on 21 December 2026

See the [later Truthy rerun with held-out filters](semantic-rerun.md).

RDF4J 6.2.0-SNAPSHOT at `f3d3797f93210b9b6c06e2e02bc5270e160f8e39` completed
**105 of 105 queries**. The sum of representative HTTP times fell 46.5% from
[the previous deployment](range-results.md). All 418 responses matched the previous
deployment's row counts and full TSV SHA-256 digests for the corresponding queries.

| Statistic | RDF4J 3a1e34f7d5 | RDF4J f3d3797f93 | Fluree 5.0.1 |
| --- | ---: | ---: | ---: |
| Sum of representative times | 709.009 s | 379.123 s | 444.024 s |
| Arithmetic mean | 6,752.469 ms | 3,610.698 ms | 4,228.800 ms |
| Geometric mean, P2 and P10 | 121.434 ms | 43.961 ms | 148.128 ms |
| Median | 105.171 ms | 35.332 ms | 373.857 ms |
| P90 | 5,278.810 ms | 1,180.108 ms | 18,084.830 ms |
| P95 | 93,806.821 ms | 6,717.273 ms | 23,975.667 ms |
| P99 | 97,762.180 ms | 106,792.587 ms | 29,833.510 ms |
| Maximum | 145,639.018 ms | 112,386.520 ms | 32,101.167 ms |

This deployment had lower times on 79 queries than the previous RDF4J run and 69
than [Fluree's published run](https://github.com/fluree/benchmark-db/blob/19fba6b57086ff7d1e33a320b0b29cd5eae78605/benchmarks/sparqloscope/reports/wikidata-truthy/REPORT.md).
Fluree's host had 64 AMD cores and 512 GB RAM and its dataset contained 8,180,602,084
triples. RDF4J used eight active processors on an M3 Max with 128 GiB unified memory
and 7,919,157,949 statements. The 14.6% lower observed total than Fluree does not
establish a controlled engine comparison or identical answer sets. Each deployment
ran once, with different cache histories. Many commits separate the RDF4J builds.

## Where the time went

* STRBEFORE, STRAFTER and STRENDS used `adjacencyLexicalCharacter`. Their combined
  representative time fell from 340.677 s to 7.396 ms. Even the first requests
  took only 2.069, 4.813 and 21.121 ms respectively.
* The three numeric range counts used `adjacencyIntegerSummary` and took 5.621 to
  9.140 ms, down from 2.478 to 2.706 s. None of their nine timed requests incurred
  a process page-in or disk read. The 95/5 threshold exceeds this dataset's maximum.
  The English language count took 3.267 ms, down from 7,140.854 ms.
* CONTAINS with `com`, fixed REGEX with `com` and REGEX with `c.m` consumed
  310.174 s, or 81.8% of the new total. Timed requests selected `irAggregateParallel`
  and still read about 112 GiB each. Their first requests took 97.953, 102.672 and
  93.966 s. The two slowest queries had only two measured samples each. This
  concentration explains why the 99th percentile remains high.
* Numeric ABS rose from 21.570 s to 27.046 s. Its measured requests had zero
  page-ins. The numeric greater-than expression took 12.800 s. Both merit
  separate CPU investigation.

## Evidence and reproduction

Use the [original environment, input digest, loader, configuration and pinned queries](README.md).
Use the [separate server build instructions](range-results.md) with
`f3d3797f93210b9b6c06e2e02bc5270e160f8e39` in place of the earlier server revision.
The tested Boot archive SHA-256 was
`d3cfc7299eb31564574f403748b03b727ddf07b4639f013045bd3e8af5ce00fa`.
All 3,466 embedded LMDB classes matched the verified workspace. The server ran
Temurin 25.0.1+8 on macOS 26.7.2 with 16 GiB heap, 84 GiB direct limit, eight active
processors, Janino enabled, kernel interpreter property false, SPOC and POSC,
FULL coverage, PREFER mode and an 80 GiB adjacency cap. The machine had just
completed an instrumented scan on a different APFS clone. No cache flush occurred.

Use a fresh clone of the closed store and a free loopback port (63726 here).
Check size and issue `SELECT * WHERE { ?a a ?type } LIMIT 10` and its telemetry
explanation at startup, publication and lexical completion. From the first creation
log at 13:02:50.538 CET, structural publication took 11m50.491s at revision zero.
The ten-row probe used adjacency at publication. The adjacency account held
82,071,446,168 bytes then. Two lexical workers completed by 24m39.787s with
6,706,960 of 6,706,960 eligible pages installed and zero refusals. Wait for both
milestones before using the [replay client](measure.py). Stop the private server
and remove its disposable clone after recording results.

* [Per-request timings and I/O](semantic-runs.tsv) cover 13:27:31 to 13:49:11 CET.
  Run zero is the warmup. The elapsed 21m40s includes repeats and client work.
  The process counters use the same units and sampling as the previous deployment.
* [Per-query comparison](semantic-comparison.tsv) uses the upper middle timed
  request, with three measured requests except two each for `regex-3-contains`
  and `regex-3` under the existing 300 s budget. Percentiles use nearest rank.
  Arithmetic and geometric means weight each query once. The previous and deployed
  columns refer to 3a1e34f7d5 and f3d3797f93 respectively. Ratios above one favor
  f3d3797f93. I/O columns use ordinary medians over timed requests.
* [Dispatch records](semantic-dispatch.tsv) link the normalized SPARQL Java string
  hash to each sequential POST through tuple completion. All 105 request hashes were
  distinct. Decisions and roles appear in log order including compiler fallbacks.
  The final column lists served, exact-empty and declined counts per explicit
  dataset close. A dash means no explicit usage record. Dispatch decisions alone
  do not prove that a specific inner instruction ran.

A separate instrumented construction on the same data found 12,124 predicates and
34,166 incoming shard entries. Of these, 9,445 predicates and 28,113 shards had
a single known core datatype tag. Label rows occupied 678,932 pages. At least one
matching value occurred on 481,540 pages for `com` and 528,680 for `c.m`.
Even perfect page absence tests could therefore skip at most 29.1% and 22.1% of
those pages respectively. These are CSF pages. The number of dictionary pages
saved depends on the physical placement of surviving IDs.

## Dictionary page dispersion

A separate offline probe at `a592c771e0fd8ab75516ac420f111b2ba6e7bb64`
measured how many 16 KiB mapped value-store payload pages contain at least
one matching object. It also simulated a two-bit trigram test against one
64-bit signature per object. For the literal substring `com` the signature
retained **97.36% of sampled label pages** for verification.

| Predicate | Sampled IDs | Matching IDs | Mapped pages | Pages with matches | Pages with candidates |
| --- | ---: | ---: | ---: | ---: | ---: |
| rdfs:label (386) | 1,048,576 | 16,151 | 13,211 | 6,104 | 97.36% |
| schema:description (130) | 471,543 | 9,198 | 32,765 | 3,087 | 66.88% |
| skos:altLabel (898) | 524,288 | 496 | 36,806 | 455 | 34.33% |

Even `xyz`, with one matching label, retained 96.94% of sampled label pages.
A filter can reject many objects and still leave work on almost every page.
Exact matching positions could avoid that verification for covered expressions.
Queries returning labels would still need to materialize their results.

[Per-range observations](dictionary-sample.tsv) include two additional needles.
Use one needle at a time to sum the denominators. On a private clone, plan 64
explicit POSC scan partitions per predicate with only the predicate bound.
Take every fourth partition for labels and every eighth for the others, starting
at zero. Skip the first object in nonzero partitions and record up to 65,536
objects per partition once the next key confirms each complete run. Count
all quads in the run. Record each payload's page span inside the LMDB read
transaction. Count distinct pages per sampled range, allowing repeats between
ranges. Page runs count changes of starting page including the first. Of
13,195 changes between successive label runs, 12,978 advanced by one page.

For each consecutive triple of Unicode code points pack the first into bits
42–62, the second into 21–41 and the last into 0–20. Apply the SplitMix64
finalizer without the increment. Set the bits indexed by the low six and
next six hash bits. Combine all trigrams by OR and require both needle bits
for candidacy. Exact matches use case-sensitive substring search.

These partition prefixes are skewed. The fraction of label pages containing
`com` ranged from 0 to 85.41%. Mapped page counts describe address locality.
They cannot establish cache misses, physical I/O or end-to-end speedups.

## Reusing complete page matches in structural counts

An isolated test compared `1b643ee2c7` with the implementation of
`LmdbLexicalMembership` on this branch. Forcing `structuralCount(serial)`
exposes the per-row filter cost. An automatic COUNT can already use a complete
weighted count instead. This experiment measures **repeated scans** rather
than first-use HTTP latency.

| Label statements | Run order | Sum of three warm medians, A → B | Reduction | Extra charged bytes |
| ---: | --- | --- | ---: | ---: |
| 131,072 | AB | 16.701 → 8.376 ms | 49.85% | 28,298 |
| 131,072 | BA | 15.962 → 8.484 ms | 46.85% | 28,298 |
| 1,048,576 | BA | 158.778 → 14.692 ms | 90.75% | 232,724 |
| 1,048,576 | AB | 166.560 → 16.218 ms | 90.26% | 232,724 |

For the larger input each control query scanned 497 lexical pages and submitted
about 537,100 roots to dictionary batches. The candidate reused about 1,000
pages with neither scan nor batch work reported. Both still copied about a
million structural rows. The **first** CONTAINS took 174.9 → 176.3 ms and
163.6 → 171.1 ms. That request includes query preparation and JVM warmup.
There were only two pairs per size and no measurement of physical reads.

To repeat on the machine described above, use Temurin 25.0.1+8 with
`-ea -XX:ActiveProcessorCount=5 -Xms1g -Xmx3g --enable-native-access=ALL-UNNAMED`.
Use a fresh JVM and temporary LMDB SailRepository per letter, A for control
and B for candidate. Take the first N lines with the literal predicate and
object marker ` <http://www.w3.org/2000/01/rdf-schema#label> "` from the
decompressed Truthy dump in file order. The selected N-Triples SHA-256 digests
including line endings were

* 131,072 — `72ce7bfd28de69bdd7d6a1803eec3c7a18fc64ac449888ed6814aeefd0466888`
* 1,048,576 — `31961913cfd41b6bea8a628b28be324f54b6db1bd0ad5d900fe7ee3ec14bcda8`

Load in one transaction with native evaluation, SPOC/POSC, direct adjacency
PREFER, two lexical workers and respective adjacency limits of 1 GiB and
256 MiB. Rebuild synchronously before measuring. Run the suite queries
`regex-3-contains`, `regex-3-fixed` and `regex-3` in that order, rotating the
first query by one each iteration. Time preparation through complete result
consumption and close. Keep iterations 7–24 of 24. Check all answers including
warmups against the literal and unflagged dot patterns on decoded labels.
All 576 answers matched (56/56/548 and 1,470/1,470/5,840). The first two
expressions can share membership. Collect telemetry separately after timing.
All eight stores refunded the entire adjacency charge at shutdown.

## Reusing COUNT matches in SELECT, 21 December 2026

The control `a8894507ce` already learned exact positions during structural
counts. At `0b66d257c4` both IR row engines could consume those positions.
The 131,072-label sample still chose subjects first and made 131,072 scalar
filter evaluations for CONTAINS. Candidate `99b1d5009c` also prices the
incoming direction using at most eight page samples. Execution checks every
page independently. Missing coverage retains ordinary evaluation.

| Label statements | Order | Sum of three warm SELECT medians, control → candidate | Reduction |
| ---: | --- | --- | ---: |
| 131,072 | AB | 86.328 → 6.231 ms | 92.78% |
| 131,072 | BA | 82.444 → 6.198 ms | 92.48% |
| 1,048,576 | BA | 714.210 → 7.404 ms | 98.96% |
| 1,048,576 | AB | 714.424 → 7.925 ms | 98.89% |

Use the preceding sample hashes, loading procedure, machine, JVM settings
and rotation. The control used the 16 changed production sources from
`a8894507ce` compiled ahead of the candidate on the same classpath. Set
`rdf4j.lmdb.janinoCodegen.synchronous=true` and
`rdf4j.lmdb.janinoCodegen.thresholdRows=0` on both sides. After rebuilding,
run the three original queries once each with `structuralCount(serial)`.
Replace `(COUNT(*) AS ?count)` with `?s` for all three queries. Force
`irKernel`, time preparation through full drain and close, check each
binding has a subject and verify the row counts. Discard six warmup rotations
and take each query's median over the remaining 18. After timing, collect
telemetry for each forced and automatic SELECT and drain each automatic
query once more. All 576 timed executions including warmups and 24 automatic
executions matched the expected counts. These checks cover cardinalities.
The repository tests separately check subject multiplicities and projected
literal identity on synthetic data.

All 24 automatic plans chose `irKernel`. All 12 candidate automatic plans
used membership. On the larger input CONTAINS moved from about one million
scalar tests to about one thousand page masks with no scalar tests reported.
Both arms retained the same membership charge of 28,298 or 232,724 bytes
depending on sample size. All eight stores refunded the adjacency charge.
These are warm, in-process SELECT measurements after learning. They exclude
learning, HTTP serialization and physical I/O measurements. They do not
establish performance for unseen terms or the full Truthy workload.

## Learning during ordinary SELECT, 21 December 2026

This isolates the reverse direction. Use the 131,072-label sample and JVM
settings above. Replace each original subject with `<urn:row:N>` using its
zero-based row number in decimal, preserving the rest of the line. The
resulting N-Triples SHA-256 is
`c48aeee49e97824192a22a36d9cfaa4e3d076f7b92dbc0c19f97ebddd4466c6a`.
Distinct synthetic subjects make both versions choose incoming traversal.
This fixture changes the subject distribution and cannot predict how often
an unseeded query on real Wikidata would choose that traversal.

Use ABBA with control `865204bb14` and candidate `ba6368ae03`. As above,
compile the changed production sources at the control revision ahead of
the candidate classpath. Omit the COUNT seed. Warm the generated SELECT
four times with `xyz` in place of `com` before running the same three
rotating SELECT queries. Perform the automatic checks after measurement.
Finally explain and evaluate the original CONTAINS and dot regex queries
using structuralCount(serial).

| Run order | First CONTAINS | First fixed regex after CONTAINS | First dot regex | Sum of three warm medians |
| --- | ---: | ---: | ---: | ---: |
| AB, control → candidate (ms) | 47.419 → 52.857 | 26.299 → 4.306 | 61.255 → 77.734 | 60.371 → 6.110 |
| BA, control → candidate (ms) | 48.644 → 53.320 | 27.771 → 4.277 | 66.505 → 66.631 | 59.578 → 6.276 |

The first CONTAINS cost an extra 4.7–5.4 ms in these two pairs. The fixed
regex could immediately reuse that same membership. Warm totals fell by
89.88% and 89.47%. All 288 timed SELECTs, 12 automatic checks and 8 counts
matched expected cardinalities. The four candidate counts used 128 masks
each where controls scanned 128 lexical pages each. All six candidate
automatic plans used membership. After the count checks, membership charges
were 28,292 bytes on controls and 41,988 on candidates, which also retained
the warmup feature. All four stores refunded their charges at shutdown.

### Learned filters in ASK and joins on synthetic data

Compared `11414f980c` with `2522fb7346` on JDK 25.0.1, five active processors,
1–3 GiB heap, SPOC and POSC, native execution on, direct adjacency preferred
with a 1 GiB allowance, two lexical workers and synchronous Janino threshold
zero. Each of four JVMs in ABBA order built a fresh store. For i from 0 to
131071, add a label to subject i modulo 32. Use English literals with the
prefix "other" for the first 130944 labels and "com" for the final 128,
followed by i. Give subjects 0 through 3 one gate triple each.

Seed both needles with forced serial structural COUNT. Rotate the four
automatic queries by one per pass. Include preparation and complete result
consumption. Discard six warmups, then take the median of 18 passes per JVM.
For each needle, run ASK over the label pattern with CONTAINS and SELECT
?s over the same body joined to `?s <urn:gate> ?g`. All 384 executions agreed
on ASK truth and SELECT cardinality (16 or zero). Both revisions charged
27,520 bytes to lexical search and fully refunded store charges on shutdown.

| Query and needle | AB, control → candidate (ms) | BA, control → candidate (ms) |
| --- | ---: | ---: |
| ASK com | 2.263 → 1.256 | 2.257 → 1.155 |
| ASK zzz | 34.010 → 1.201 | 34.560 → 1.198 |
| Join com | 9.405 → 3.247 | 9.214 → 3.054 |
| Join zzz | 9.147 → 3.010 | 8.867 → 2.852 |

Separate telemetry showed 128 mask pages for ASK and about 16.3K individual
position checks per join, with zero ordinary row term-domain evaluations.
Insertion order does not establish physical match order. The control ASK
for "com" evaluated only about 4K roots. These are warm, fully covered
synthetic queries. First-use cost, sparse coverage, disk pressure and the
full Truthy HTTP workload remain separate questions.

### Compound lexical filters on synthetic data

Compare `0937438eef` with `de85d044b3` (measured before final whitespace formatting).
Recompile the changed LMDB sources from the control
revision and prepend them to the same test classpath for the control.
Use the preceding JVM settings and ABBA protocol with one subject per
label. For i from 0 through 131071, construct an English literal by
concatenating "com" if i is divisible by 256 or "other" otherwise,
then "cat" if i is divisible by 384, then the decimal digits of i.
Seed the two membership sets with serial structural counts for CONTAINS
on each needle. The counts are 512 and 342.

Run both SELECT ?s and SELECT (COUNT(*) AS ?count) with automatic dispatch
over the following body, testing both `||` and `&&`.

```sparql
WHERE {
  ?s <urn:label> ?o .
  FILTER(CONTAINS(?o, "com") || REGEX(?o, "cat"))
}
```

All 384 calls including warmups returned the expected cardinality or count,
683 for OR and 171 for AND. Prepared query creation and result consumption
are included. The table gives medians after six warmups per shape per JVM.

| Query | AB, control → candidate (ms) | BA, control → candidate (ms) |
| --- | ---: | ---: |
| SELECT AND | 24.188 → 1.957 | 23.880 → 1.875 |
| SELECT OR | 25.158 → 2.272 | 24.830 → 2.177 |
| COUNT AND | 11.603 → 3.013 | 8.756 → 3.135 |
| COUNT OR | 20.899 → 2.847 | 16.116 → 2.831 |

| Across 72 measured calls per JVM | AB, control → candidate | BA, control → candidate |
| --- | ---: | ---: |
| Total ms | 1469.145 → 195.284 | 1332.783 → 192.405 |
| Arithmetic mean ms | 20.405 → 2.712 | 18.511 → 2.672 |
| Geometric mean ms | 19.362 → 2.573 | 17.147 → 2.526 |
| Median ms | 23.534 → 2.577 | 20.210 → 2.467 |
| P95 ms, nearest rank | 26.403 → 3.723 | 25.592 → 3.692 |

Separate telemetry showed batch SELECT on both sides. The candidate used
128 page masks with zero ordinary term-domain evaluations. COUNT switched
from parallel IR aggregation to parallel structural counting, so those
times include the strategy change. Parallel workers can touch the same
page at a partition boundary. All four stores charged 29,100 bytes to
lexical search and refunded all charges. The comparison covers repeated
queries after both features were learned. It leaves first-use costs and
performance on the full Truthy store open.

### Nested lexical filters and generated word operations

Compare `44b28f0375` with `58afd84d63` using the same JVM settings and
ABBA protocol as the compound filter study. For i from 0 through 131071
construct each English literal as in that study, inserting "dog" when i
is divisible by 5 and then "bee" when i is divisible by 7 before appending
the digits. Seed four serial structural counts using CONTAINS, one per
needle. Run SELECT ?s and SELECT (COUNT(*) AS ?count) for each expression.

```sparql
FILTER((CONTAINS(?o, "com") || REGEX(?o, "cat")) &&
       (CONTAINS(?o, "dog") || CONTAINS(?o, "bee")))
```

```sparql
FILTER(CONTAINS(?o, "com") ||
       (REGEX(?o, "cat") && (CONTAINS(?o, "dog") || CONTAINS(?o, "bee"))))
```

With one unique subject per label the counts are 215 and 565. The control
declined forced IR for this shape before timing. Keep automatic dispatch
on that dataset. For a separate generated comparison use two distinct
subjects per label on both revisions (430 and 1130 results), forcing
`irKernel` and `irAggregate`. Compare revisions only within each dataset.
Each JVM runs 24 passes rotating the four queries and discards the first
six passes for timing. Preparation and full result consumption are included.

| Fixture and query | AB median ms, control → candidate | BA median ms, control → candidate |
| --- | ---: | ---: |
| Automatic SELECT AND | 43.664 → 1.915 | 43.741 → 1.914 |
| Automatic SELECT OR | 43.389 → 2.274 | 43.477 → 2.182 |
| Automatic COUNT AND | 16.635 → 2.843 | 16.782 → 2.817 |
| Automatic COUNT OR | 16.207 → 2.758 | 16.571 → 2.638 |
| Forced SELECT AND | 43.703 → 2.177 | 43.473 → 2.080 |
| Forced SELECT OR | 43.831 → 2.340 | 43.768 → 2.381 |
| Forced COUNT AND | 45.587 → 2.286 | 45.196 → 2.161 |
| Forced COUNT OR | 45.462 → 2.156 | 44.978 → 2.025 |

| Fixture and order, 72 measured calls | Total ms | Arithmetic mean ms | Geometric mean ms | Median ms | Nearest-rank p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Automatic AB | 2107.905 → 186.685 | 29.276 → 2.593 | 26.292 → 2.467 | 22.413 → 2.438 | 44.484 → 3.603 |
| Automatic BA | 2114.473 → 182.681 | 29.368 → 2.537 | 26.432 → 2.423 | 22.285 → 2.390 | 45.018 → 3.414 |
| Forced AB | 3232.950 → 166.757 | 44.902 → 2.316 | 44.886 → 2.277 | 44.923 → 2.238 | 46.575 → 3.235 |
| Forced BA | 3198.566 → 162.961 | 44.425 → 2.263 | 44.414 → 2.225 | 44.473 → 2.179 | 46.347 → 3.132 |

All 768 calls including warmups matched expected cardinalities. All eight
stores charged 89,260 bytes to lexical search and refunded all charges.
The automatic SELECT route used batch on both revisions. Automatic COUNT
switched from parallel IR to parallel structural counting. All eight forced
candidate telemetry checks reported generated mask words. These comparisons
measure the combined effect of reusing four learned conditions and fusing
their evaluation. They do not isolate the benefit of code generation over
an interpreter with the same masks. Cold queries and partial coverage are
outside this timing experiment.

### Compound lexical probes in factorized joins

Compared 08aa43a152 with 67cc24e9a2 on JDK 25 using four fresh JVMs in
ABBA order, five active processors, 1–3 GiB heap, SPOC/POSC, 1 GiB
adjacency and two lexical workers. The control overlaid the four changed
production sources compiled against the same dependencies. Each store had
131,072 English labels. For zero-based row i the subject was i modulo 32.
The text was `other` plus i except for the last 128 rows, which used
`com` plus i. Append `cat` when i is divisible by 64. Subjects 0–3
each had one gate triple. Three serial structural counts learned
`com`, `cat` and `zzz` before measurement on both arms.

Each query projected the subject of a gated label and applied a FILTER
to its object. Each operand below denotes CONTAINS on that label.
Rotate the four queries by one each pass, warm up six passes and measure
18 including preparation and draining. All 384 calls returned the expected
cardinality with bound subjects. All 16 final telemetry checks selected
`factorizedRows`. The nested hit changed from 16.3K reported row term
evaluations to zero with 16.3K learned probes. All stores charged 45,312
bytes to lexical search and refunded all charges on shutdown.

| Filter | Rows | AB median ms, control → change | BA median ms, control → change |
| --- | ---: | ---: | ---: |
| com | 16 | 2.782 → 2.681 | 2.759 → 2.746 |
| cat OR (com AND zzz) | 2,048 | 10.498 → 3.427 | 10.424 → 3.466 |
| com OR cat | 2,062 | 10.421 → 3.495 | 10.210 → 3.467 |
| zzz OR (cat AND zzz) | 0 | 9.837 → 2.787 | 9.845 → 2.830 |

| Pair, control → change | Total ms | Arithmetic mean ms | Geometric mean ms | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| AB | 609.869 → 224.292 | 8.470 → 3.115 | 7.460 → 3.055 | 10.130 → 3.110 | 11.111 → 4.162 |
| BA | 607.345 → 227.686 | 8.435 → 3.162 | 7.424 → 3.108 | 10.082 → 3.149 | 11.005 → 4.229 |

These warm synthetic results isolate reuse of learned positions for
compound join filters. The single-condition control already used positions.
First-use acquisition, cold dictionary reads and full Truthy performance
remain outside this comparison.

### Short lexical filters in generated projection

Compared 3479b56d4f with ac5eccc377 using four fresh JVMs in ABBA order.
The control overlaid the four changed production sources compiled against
the same dependencies. Used Temurin 25.0.1, five active processors, 1–3 GiB
heap, synchronous Janino at threshold zero, SPOC/POSC, 1 GiB adjacency and
two lexical workers. Each store contained 131,072 English labels with one
subject per label. For each zero-based i, start with decimal i, prepend
`x` when divisible by 16, append `🐾x!` when divisible by 32 and finally
append `x` when divisible by 13. Repeat the statement in a named graph
when divisible by four.

Run `SELECT ?s WHERE { ?s <urn:label> ?o FILTER(expression) }` forced to
`irKernel`. Rotate query order by one each pass. Include preparation and
full drain, six warmup passes followed by 18 measured passes. No counts
or telemetry ran before or during measurement. All 384 calls matched
expected cardinalities. After measurement, all 16 subject multiplicity
checks passed. All 12 automatic ASCII counts used weighted predicate
character summaries and returned the expected totals.

| Expression | Rows | AB median ms, control → change | BA median ms, control → change |
| --- | ---: | ---: | ---: |
| STRSTARTS(?o,'x') | 16,384 | 20.481 → 4.925 | 19.841 → 5.059 |
| STRENDS(?o,'x') | 12,604 | 20.989 → 5.108 | 20.451 → 5.212 |
| CONTAINS(?o,'x') | 27,726 | 23.472 → 8.268 | 22.742 → 8.293 |
| CONTAINS(?o,'🐾x') | 8,192 | 19.384 → 3.265 | 19.138 → 3.352 |

| Pair, control → change | Total ms | Arithmetic mean ms | Geometric mean ms | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| AB | 1523.906 → 390.276 | 21.165 → 5.421 | 21.100 → 5.121 | 20.770 → 5.055 | 24.707 → 8.666 |
| BA | 1490.315 → 393.891 | 20.699 → 5.471 | 20.646 → 5.176 | 20.282 → 5.091 | 23.393 → 8.744 |

Each final control plan reported 131.0K value filter evaluations. Each
candidate used learned positions on 128 pages. Lexical search charges rose
from zero to 109,696 bytes and all adjacency charges were refunded on
shutdown. The first four queries together were slower, 444.738 → 487.891 ms
and 472.462 → 475.388 ms. Those first passes include JVM startup effects
such as class loading and compilation during execution. The comparison
does not isolate the cost of learning or predict cold Truthy performance.
These four conditions fill the current four-entry budget per block.

### Weighted counts from learned lexical positions

Compared 012ce2ab33 with d4ac4306c6 using the same JVM settings, store
configuration and four expressions as the short projection experiment.
Only LmdbNativePageProgram changed in production. Each fixture used
four fresh JVMs in ABBA order. The sparse fixture repeats the projection
data. In the dense fixture, insert `🐾x!` when i is **not** divisible
by 32 and append the final `x` when i is **not** divisible by 13.
Keep the prefix rule and duplicate graph unchanged.

For each expression prepare
`SELECT (COUNT(*) AS ?n) WHERE { ?s <urn:label> ?o FILTER(expression) }`.
Learn all four with `structuralCount(serial)` on both revisions, then
force `irAggregate` for six warmup and 18 measured passes, rotating by one
per pass. Time preparation through result closure. In projection table
order the expected counts were 16,384 / 12,604 / 27,726 / 8,192 for sparse
and 16,384 / 151,236 / 163,840 / 155,648 for dense.

| Pair, control → change | Total ms | Arithmetic mean ms | Geometric mean ms | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sparse AB | 209.636 → 147.241 | 2.912 → 2.045 | 2.879 → 2.022 | 2.855 → 2.018 | 3.619 → 2.592 |
| Sparse BA | 201.851 → 142.746 | 2.803 → 1.983 | 2.775 → 1.956 | 2.827 → 1.928 | 3.601 → 2.674 |
| Dense AB | 225.553 → 140.771 | 3.133 → 1.955 | 3.101 → 1.931 | 3.162 → 1.900 | 3.890 → 2.615 |
| Dense BA | 233.471 → 140.508 | 3.243 → 1.952 | 3.210 → 1.927 | 3.231 → 1.931 | 4.183 → 2.542 |

All 768 warmup and measured results were exact. All 16 post-run control
plans scanned 128 lexical pages each. All 16 candidate plans consumed
128 learned masks each. Lexical search charges were unchanged at 109,696
bytes on sparse and 94,338 bytes on dense, with full refunds. A separate
65-root test reduced weight reads from 64 to one by subtracting the
single rejected root's weight. Only complete masks allow that subtraction.
The timings cover warm global counts with one forced strategy. They
exclude acquisition and do not establish a gain for automatic counts,
grouped queries, or the full Truthy workload.

## Learning positions during weighted counts

Compared `35e0424b80` (A) with `aa16a5aa0c` (B). Each process started
with a fresh store and no earlier query to teach it match positions.
The candidate records the accepted positions as it computes the weighted
count. A later SELECT can use those positions even though it needs the
individual subjects. Incomplete page reductions cannot publish a mask.

Use JDK 25 with five active processors, 1–3 GiB heap, synchronous Janino
at threshold zero, two lexical workers, SPOC/POSC, direct adjacency in
PREFER mode and value overlays disabled. For each integer i from 0 through
131071, add one English label to subject `urn:s{i}` under `urn:label`
in the default graph. Repeat it in graph `urn:label` if divisible by four.
Concatenate the following in order to construct each label.

1. Include `x` if i is divisible by 16.
2. Append i in decimal, then 256 copies of `y` for the padded fixture only.
3. Append `🐾x!` if i is divisible by 32.
4. Append `x` if i is divisible by 13.

After rebuilding adjacency, prepare and drain
`SELECT (COUNT(*) AS ?n) WHERE { ?s <urn:label> ?o FILTER(...) }`.
In order, test STRSTARTS, STRENDS and CONTAINS with `'x'`, then CONTAINS
with `'🐾x'`. Expected counts were 16,384, 12,604, 27,726 and 8,192.
Rotate the starting query by one each pass. Force `irAggregate` with
1 GiB adjacency for short labels and `irAggregateParallel` with four
threads, minimum work estimate one and 256 MiB adjacency for padded labels.
Compare revisions within each fixture. Differences between fixtures
also include strategy and memory configuration.

Each row compares 72 measured requests after six four-query warmup passes.
All times are milliseconds, control → candidate, with nearest-rank p95.
The first pass is part of warmup and includes preparation and JVM startup
effects within the queries. It cannot isolate the cost of learning.

| Order | First pass | Warm total | Mean | Geometric mean | Median | p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Short AB | 231.792 → 247.182 | 195.312 → 146.485 | 2.713 → 2.035 | 2.671 → 2.007 | 2.720 → 1.980 | 3.622 → 2.716 |
| Short BA | 233.146 → 242.278 | 197.591 → 149.005 | 2.744 → 2.070 | 2.703 → 2.044 | 2.697 → 2.052 | 3.656 → 2.695 |
| Padded AB | 400.374 → 424.761 | 634.643 → 211.824 | 8.814 → 2.942 | 7.592 → 2.901 | 6.132 → 2.890 | 18.768 → 3.687 |
| Padded BA | 436.784 → 487.171 | 672.644 → 221.129 | 9.342 → 3.071 | 8.138 → 3.037 | 6.584 → 3.024 | 20.182 → 3.793 |

All 768 warmup and measured answers matched. A separate pass checked
32 more answers and collected telemetry. Each short control scanned 128
lexical pages. Each padded control scanned 30 and processed about 100,300
roots in dictionary batches. All candidate plans used 128 position masks
with no residual lexical scans or dictionary batches. Lexical search
charges rose from zero to 109,696 bytes for short labels and 110,200
for padded labels. All eight stores returned their full charges on close.
The first pass was slower in both orders on both fixtures. Warm totals
fell 25% and 67% respectively. These forced synthetic counts do not
measure automatic selection, physical disk reads or Truthy latency.

## Reusing a fifth filter after the first four

Each 64-page block holds at most four sets of positions. On `3ce040909a`
(A), those first four filters occupied all slots until the block expired.
On `56cf9f9f10` (B), a new filter can displace the oldest idle entry by recorded use if the same filter completes the same page twice and at least one
resident was idle between observations. A scan over many different pages
does not by itself qualify. Each block tracks one candidate, so interleaved
new filters can still miss. Hit tracking begins when a challenger appears. Planner samples do not count as use. A failed
reservation preserves the old entry.

Repeat the preceding padded-label fixture with the same JDK and parallel
settings. Seed all four filters in order. Execute five counts per pass for
six warmup and eighteen measured passes in fresh JVMs in ABBA order.

* **New favorite** repeats `CONTAINS(?o,'7')` five times per pass.
* **Cycle** runs the original four then the same digit filter.
* **One-off** runs the original four then CONTAINS with a new three-digit
  substring on each pass, from 100 to 123 inclusive.
* **Stable** uses only the original four, taking five consecutive filters
  cyclically and advancing the starting index by one per pass.

Control → candidate in milliseconds for 90 warm requests per process.
First run the workloads in listed order, ABBA per workload. Repeat in
reverse workload order with BAAB per workload.

| Workload | Total | Mean | Geometric mean | Median | p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| New favorite AB | 583.811 → 244.249 | 6.487 → 2.714 | 6.349 → 2.666 | 6.163 → 2.661 | 9.694 → 3.656 |
| New favorite BA | 603.504 → 243.393 | 6.706 → 2.704 | 6.552 → 2.648 | 6.448 → 2.714 | 9.708 → 3.789 |
| Cycle AB | 292.731 → 302.919 | 3.253 → 3.366 | 3.039 → 3.093 | 2.859 → 2.855 | 6.125 → 6.779 |
| Cycle BA | 308.619 → 303.022 | 3.429 → 3.367 | 3.120 → 3.080 | 2.782 → 2.676 | 7.307 → 7.003 |
| One-off AB | 318.301 → 362.923 | 3.537 → 4.032 | 3.141 → 3.366 | 2.848 → 2.857 | 7.992 → 10.925 |
| One-off BA | 303.509 → 326.752 | 3.372 → 3.631 | 3.114 → 3.209 | 2.796 → 2.736 | 6.726 → 7.983 |
| Stable AB | 243.376 → 250.244 | 2.704 → 2.780 | 2.663 → 2.726 | 2.622 → 2.755 | 3.567 → 3.669 |
| Stable BA | 244.069 → 247.909 | 2.712 → 2.755 | 2.668 → 2.710 | 2.628 → 2.626 | 3.698 → 3.755 |
| Stable BA | 248.376 → 249.210 | 2.760 → 2.769 | 2.708 → 2.719 | 2.644 → 2.797 | 3.810 → 3.654 |
| Stable AB | 240.929 → 246.288 | 2.677 → 2.737 | 2.633 → 2.690 | 2.570 → 2.644 | 3.559 → 3.744 |
| One-off BA | 309.953 → 298.265 | 3.444 → 3.314 | 3.112 → 3.043 | 2.808 → 2.899 | 7.505 → 6.375 |
| One-off AB | 302.503 → 329.441 | 3.361 → 3.660 | 3.035 → 3.160 | 2.770 → 2.666 | 7.000 → 9.998 |
| Cycle BA | 328.063 → 308.338 | 3.645 → 3.426 | 3.195 → 3.101 | 2.806 → 2.746 | 9.599 → 7.280 |
| Cycle AB | 300.505 → 323.977 | 3.339 → 3.600 | 3.079 → 3.204 | 2.817 → 2.770 | 6.438 → 7.950 |
| New favorite BA | 628.708 → 242.882 | 6.986 → 2.699 | 6.861 → 2.644 | 6.628 → 2.676 | 10.005 → 3.599 |
| New favorite AB | 511.209 → 241.778 | 5.680 → 2.686 | 5.642 → 2.637 | 5.567 → 2.680 | 7.163 → 3.466 |

All 4,128 counts matched, including seeds and five additional checks per
process. The digit filter counted 61,735 statements. In the new favorite
workload each of twenty control telemetry executions scanned 30 lexical
pages and batched about 100,300 dictionary roots. All twenty candidate
executions instead read 128 cached masks. Final lexical charges there
were 110,200 → 110,768 bytes. All 32 shutdowns refunded all charges.
Telemetry executes the filter again and can itself trigger admission.
The cycle and one-off diagnostics showed four hits followed by a miss
on both revisions. Before diagnostics both revisions retained
110,200 bytes in each of the three control workloads.

Across four pairs the new favorite took 58.2% less total time. The
stable set took 1.7% more (slower in four pairs), the cycle 0.7% more
(two pairs), and one-offs 6.7% more (three pairs). In the one-off
workload most of the difference came from the uncached fifth requests.
The fixture demonstrates a trade-off when the working set changes.
It does not measure disk page faults or establish a general speedup.

### Cost on individual join probes

In the first prototype, tracking recency on every hit coincided with
slower automatic factorized joins, even with only three keys. Warm
totals were 252.941 → 272.131 and 251.294 → 267.434 ms. The published
version updates hit recency only while a new key is waiting. To isolate
that change I compiled the five affected production sources with the
guard against the same test classpath, then ran the three-key nested
join fixture above in ABBABAAB order against the original control.
Each JVM ran six warmup and eighteen measured passes of the four
queries. All 768 answers matched. All 32 diagnostics selected
`factorizedRows` and reported about 16,300 membership probes.

| Pair | Warm total, ms | Median, ms | p95, ms |
| --- | ---: | ---: | ---: |
| AB | 230.972 → 233.599 | 3.224 → 3.188 | 4.317 → 4.497 |
| BA | 257.976 → 235.116 | 3.489 → 3.211 | 5.383 → 4.263 |
| BA | 258.156 → 241.949 | 3.390 → 3.233 | 5.312 → 4.841 |
| AB | 266.984 → 247.701 | 3.584 → 3.282 | 5.145 → 4.879 |

The earlier consistent slowdown did not recur. Variation between
control processes is substantial. This check cannot establish a join
speedup or exclude contention under many concurrent clients.

## First-use counts under dictionary pressure

Compared `e8e4eb97f6` with `eefe4ebf52`. The candidate counts lowercase
ASCII letter triples and pairs of lowercase ASCII letters separated by
one regex dot during lexical construction. Each object contributes its
statement weight at most once per pattern. Dot consumes one Unicode
scalar and excludes Java's unflagged line terminators. Unsupported
patterns keep the existing evaluator. The table can answer a weighted
predicate count. It cannot identify which subjects matched.

The policy considers incoming domains with at least 262,144 keys when
a 32-byte estimate per label exceeds the store's lexical run budget.
This is a cost estimate. Every contributing worker must have a complete
table, and both worker and published copies must fit the shared lexical
search and adjacency budgets. Refusal keeps the cheaper character facts.
The threshold is provisional pending larger-scale measurements.

Take the first 1,048,576 rdfs:label statements in source order from
the Truthy archive described above. The unmodified N-Triples lines have
SHA-256 `31961913cfd41b6bea8a628b28be324f54b6db1bd0ad5d900fe7ee3ec14bcda8`.
Use JDK 25, five active processors, 1–3 GiB heap, SPOC/POSC, direct
adjacency in PREFER mode with a 256 MiB allowance, native evaluation,
two lexical workers and automatic query selection. Use four fresh JVMs
in ABBA order. Rebuild each store six times before querying. Report
the median of rebuilds 2–6 and their lexical phase in milliseconds.
The first query includes compilation. The fixed regex follows the
equivalent CONTAINS and can reuse it on the control.

| JVM | Rebuild | Lexical phase | First CONTAINS com | Fixed regex | First c.m | Eight unseen total | Unseen mean | Unseen geometric mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A1 | 142.767 | 86 | 193.548 | 3.802 | 63.360 | 190.773 | 23.847 | 23.760 |
| B1 | 157.834 | 102 | 32.931 | 3.750 | 3.880 | 11.357 | 1.420 | 1.416 |
| B2 | 166.366 | 107 | 33.271 | 3.444 | 3.636 | 11.651 | 1.456 | 1.449 |
| A2 | 139.295 | 85 | 195.881 | 4.096 | 74.721 | 169.784 | 21.223 | 21.165 |

Rotate the three original queries for 24 passes. Their expected counts
are 1,470, 1,470 and 5,840. After those passes, substitute five unseen
CONTAINS literals (ing, the, ent, and, zzz) and three unseen regex
patterns (x.y, a.e, t.n). Expected counts from an independent source
scan were 17,172, 6,880, 11,928, 19,760, 0, 46, 53,394 and 32,620.
All 320 answers matched. The last 18 passes of the original queries
totaled 94.471, 93.077, 91.138 and 91.623 ms respectively. The benefit
was concentrated in first use. Repeated requests could already reuse
learned counts.

The added table retained 182,712 charged bytes. All four stores returned
their full charges on shutdown. The sample was warm and the build took
longer. This comparison does not measure physical reads avoided on a
full cold repository, nor the cost on a workload that never requests
these filters.

### Dictionary order in scattered filter batches

On 21 December, sample the first 65,536 addressable literal IDs in
partitions 0, 16, 32 and 48 of the 64 POSC ranges for labels, and
partitions 0 and 32 for descriptions and alternative labels. As in the
page survey above, skip the initial object in nonzero partitions and
record the payload start page in the read transaction. For each span
below, split each sample into consecutive non-overlapping spans.
Seed java.util.Random with 101 plus partition number plus predicate
index (label 0, description 1, alternative 2) for each sample and span
size. Draw 1,024 keys with replacement per window and use
floor(span / 1,024) + 1 windows per span.

| Span | Input requests | Distinct requests per window, summed | Page runs in draw order | Page runs in ID order |
| ---: | ---: | ---: | ---: | ---: |
| 256 | 2,097,152 | 514,745 | 1,476,003 | 47,484 |
| 1,024 | 1,048,576 | 662,576 | 957,202 | 75,121 |
| 4,096 | 655,360 | 579,898 | 640,464 | 112,104 |
| 65,536 | 532,480 | 528,295 | 531,752 | 321,070 |

A run includes the first page or a change of page in a window.
The sorted replay visited each distinct payload start page once per
window on this sample. These are synthetic request sequences over
real mapped addresses. Both orders touched the same set of pages.
This experiment measures potential reuse and says nothing about the
frequency of scattered batches in the benchmark or actual disk misses.

The implementation groups eligible pure unary text filters by full
dictionary ID in windows of at most 1,024 lanes, then restores input
order and multiplicity. It checks the first 64 lanes for at least four
non-increasing steps and avoids sorting already ordered scans. Bounded
demand, incompatible IDs and workspace refusal retain scalar execution.

## Comparison coverage on 2df2ec502b

The audit classified 195 named functions (162 native census entries,
33 generic), 48 algebra entries and 36 physical tags. A census entry
describes availability. It does not establish that every strategy
removes the general evaluator.

For the two-variable case all possible first producers of both inputs
must be eligible object bindings with certified ordered integer IDs.
The comparison uses the numeric payload. It preserves equal values
carried by distinct RDF terms. The compiled shape includes operand order
through the normalized operator. A third producer with a decimal that
does not survive the join still prevents the shortcut.

Run LmdbNativePackedFilterTest#orderedIntegerPair and
LmdbNativeKernelIrEmitterTest#orderedIntegerPairUsesBothPayloadsAndKeysTheOperator.
The first compares complete bags against MemoryStore for six comparisons
in both directions. Twelve forced consumers per comparison include
nested loop, batch, generated and interpreted rows and global and
grouped aggregates with serial and parallel execution. The fixture
lowers the minimum hash join size to exercise the small batch case.
It also checks automatic row results, decimal insertion and deletion
on either input, and the additional producer. The second checks shape
keys, emitted operators, payload extremes and interpreted execution.

Nullable or unproven domains retain the general evaluation paths.
The direct two-variable instruction covers ordered integers. Constant
proofs for floating-point, decimal, text and temporal expressions do
not license a direct comparison of two arbitrary stored IDs. This
coverage establishes correctness and execution paths, without a
pair-specific latency claim.

## Write cost and retained readers

On 21 December 2026 compare f3d3797f93 (A) and 622553e927 (B).
Build each complete LMDB module from its committed production sources
with Temurin 25.0.1 and the same 131 dependency jars. Run two ABBA
sequences of fresh JVMs on the same Mac, with five active processors,
512 MiB initial heap, 2 GiB maximum heap, SPOC and POSC, native
evaluation, synchronous maintenance, direct adjacency preferred with a
256 MiB allowance. Keep this workload separate from HTTP.

Create 262,144 distinct French literals on one subject with prefix
"com " for every eighth value and "abc " otherwise, followed by
1,000,000 plus the zero-based ordinal. Give another subject one
English (en-gb) four-code-point label containing "com", one French
"bonjour" and a second copy of the French label in a named graph.
After query warmup, rebuild, wait for compaction and disable eager
folding for the test. Alternate the named-graph occurrence between
these two existing objects. Time commit after staging, check for
a single applied generation, explicitly fold and check the new
revision and weighted values. Keep the initial two revisions pinned
with one continuously validating reader each. The readers inspect
immutable summaries directly. This is a concurrency test, with no
claim about simultaneous HTTP client throughput.

Discard ten warmups per process. Each row below reports 100 further
observations in milliseconds, with nearest-rank p95 and p99.

| Sequence | Process | Build | Commit median | p95 | p99 | Fold median | p95 | p99 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | A1 | 179.916 | 2.426 | 2.797 | 2.907 | 1.107 | 1.312 | 1.530 |
| 1 | B1 | 175.991 | 2.408 | 2.754 | 2.989 | 1.087 | 1.304 | 1.364 |
| 1 | B2 | 153.390 | 2.493 | 2.982 | 3.473 | 1.377 | 2.136 | 2.422 |
| 1 | A2 | 141.405 | 2.372 | 2.827 | 2.906 | 1.068 | 1.266 | 1.395 |
| 2 | A1 | 177.498 | 2.387 | 2.757 | 2.972 | 1.086 | 1.329 | 1.401 |
| 2 | B1 | 187.180 | 2.417 | 2.800 | 3.145 | 1.111 | 1.272 | 1.331 |
| 2 | B2 | 138.283 | 2.395 | 2.886 | 3.114 | 1.080 | 1.384 | 1.544 |
| 2 | A2 | 157.236 | 2.424 | 2.772 | 2.884 | 1.081 | 1.300 | 1.367 |

Commit p99 rose in all four comparisons by 2.84%, 19.49%, 5.83%
and 7.95%. Fold p99 changed by −10.88%, +73.68%, −4.96% and +12.92%.
The large fold change led to the second complete sequence. All
measurements are retained here. With 100 observations per process,
the tail is sensitive to a few events. This comparison covers the
combined change set. It cannot isolate the cost of a single summary.

| Tracked adjacency bytes | Control | Candidate |
| --- | ---: | ---: |
| Initial | 1,737,951 | 1,920,671 |
| Two old revisions held | 1,832,039 | 2,380,199 |
| Settled after releasing pins | 1,748,305 | 1,931,025 |
| High water | 19,063,447 | 19,611,607 |
| After shutdown | 0 | 0 |

Before the first query the candidate already supplied the exact counts
32,769 and 32,770 on the two pins. Each revision preserved both the
weighted length and language distribution. The separate fanout check
grew a second predicate from one outgoing key to 2,049 and back, with
page counts 1, 3 and 1. All eight processes refunded their tracked
bytes. Both revisions logged a debug message about missing metadata
when attempting to renew a bulk startup certificate on shutdown of
these disposable stores. This test does not cover bulk-certificate
renewal.

The separate incoming continuation tests in
LmdbDirectAdjacencyEagerFoldQueryTest grow a label by 80,000 subjects,
then remove them. The fold compares the ordered logical roots of
rewritten gaps and applies the weight change once across fragments.
The singleton needs one incoming lookup per fold. The mixed fixture
allows one additional 1,024-root page to be rebuilt at split and
requires one lookup at merge. Existing readers retain the old counts.
A lagging dictionary, unproven identity or an unmatched fragment
without a corresponding logical root can still require fallback.

## Follow-up on mixed case, longer filters and maintenance

These experiments follow the [full rerun](semantic-rerun.md). They use
local stores and no HTTP server. The full rerun's timings predate these
changes.

### Label searches

Use the first 1,048,576 RDFS label statements from the same Truthy input,
preserving original N-Triples lines. The sample SHA-256 is
`31961913cfd41b6bea8a628b28be324f54b6db1bd0ad5d900fe7ee3ec14bcda8`.
Use JDK 25, five active processors, 1–3 GiB heap, two lexical workers,
SPOC/POSC, PREFER and a 256 MiB adjacency limit. Use a fresh store and JVM
for each process, alternating 622553e927 (A) and 4680cbbc2c (B)
in ABBA order. Rebuild six times and report the median of the final five.
Before the extra probes, run the three regex-3 queries 24 times each,
rotating their order. These are warm data with previously unseen filters.

Run the 14 needles below in order with the label COUNT query from the
full rerun. Use unflagged REGEX for needles containing a dot and CONTAINS
otherwise. For each, evaluate once, then three immediate repeats, then a
separate telemetry explanation. All 224 timed probe counts matched direct
checks on the sample, including statement multiplicity. The list gives
the expected counts in parentheses.

    Com (1444), COM (4), C.m (4193), zxyzzq (0), zxy (0), t.e (25911),
    University (182), scientific (1), ComCom (0), Amsterdam (99),
    AmsterdamX (0), zzzzzz (0), Cat (1711), cOm (0)

| Process | First requests summed (ms) | Sum of repeat medians (ms) | Median rebuild (ms) | Lexical search bytes |
| --- | ---: | ---: | ---: | ---: |
| A1 | 553.17 | 165.26 | 154.07 | 182,712 |
| B1 | 218.58 | 15.88 | 173.45 | 5,299,648 |
| B2 | 208.00 | 19.12 | 179.37 | 5,299,648 |
| A2 | 403.24 | 121.03 | 145.30 | 182,712 |

First-use Com fell from 114–170 ms to 1.25–1.35 ms. For zxyzzq the
range fell from 46–63 ms to 1.18–1.76 ms. The sample has no zxy,
whereas the full dataset has three matching statements. A separate
fixture tests nonempty intersections, repeated substrings and false
candidates. Common triples still require work. University took 136–148 ms
on B versus 34–50 ms on A. Fixed probe order moves the first expensive
scan in the process, so the comparison includes initialization effects.

The index counts case-sensitive ASCII letter triples and single-dot
patterns on admitted incoming predicates. For a longer substring it
intersects complete lists of up to four object IDs per literal triple.
Survivors require a visibility check, the full filter and the current
statement weight. An overflowed list supplies no negative evidence.
Complete unrestricted counts of four to ten ASCII alphanumeric characters
can also be learned on the current snapshot. This optimization targets
global counts. Its measured costs and gains cannot be extrapolated to
arbitrary projections, Unicode case folding or the full store.

### Fold allocation and retention

Using the write fixture above, run ten warmups and 100 measured swaps per
fresh JVM. Take JVM-wide thread allocation deltas around commit, wait and
explicit fold separately. Compare active readers, two inactive pinned
readers and released pins. Report process quantiles separately in both
orders. This measures heap allocation across threads. Live charges come
from the adjacency account.

In the first 16 processes, compare the original f3d3797f93 control with
622553e927, then isolate trigram maintenance by disabling that table alone
in a diagnostic build. A further variant reserves, allocates and releases
an empty table during folding. With active readers the table accounts for
182,672–182,696 of the extra 182,944–182,952 median bytes per fold.
The empty table reproduced the allocation within 40 bytes. It changed
fold p95 by −20 and +69 microseconds relative to disabling the table.
Latency outliers also occurred without the table and without pins.

The second comparison used 12 fresh processes with the new index and
its storage integration over 622553e927 versus unchanged 622553e927.
The index shares immutable 128-entry blocks and copies touched blocks
during a fold. Each pair below reports candidate minus control in
microseconds, forward and reverse order.

| Reader state | Commit p95 | Commit p99 | Fold p95 | Fold p99 |
| --- | ---: | ---: | ---: | ---: |
| Two active | −90.9 / −94.3 | −223.0 / +33.0 | −2.1 / +15.6 | −34.3 / −34.3 |
| Two idle pins | −227.8 / −156.4 | −1,680.4 / −259.9 | +14.4 / −32.9 | −2,549.9 / +12.0 |
| Pins released | −23.1 / −6.5 | +57.5 / −136.9 | +5.7 / +84.3 | −31.9 / +36.4 |

Median heap allocation per fold fell by 115,200–118,288 bytes. The extra
charge for two pinned revisions fell from 438,382 to 212,350 bytes. This
fixture has very few distinct triples of letters. The more varied sample
above uses considerably more memory. All 28 processes returned their
tracked charges on shutdown. These runs support allocation and retention
attribution. They do not establish a stable percentage of tail latency
caused by either factor.

### Variable comparisons

Run LmdbNativePackedFilterTest and LmdbNativeKernelIrEmitterTest. The
two-input specialization extends ordered integers to certified inline
decimals with scales 0–4, float and double including mixed promotion,
short strings, and compatible packed date, dateTime or dateTimeStamp
values with the same explicit offset. Both operand encodings and the
combined scale mask participate in generated code identity. The tests
compare result bags with MemoryStore across all six comparisons, both
operand directions and row and aggregate strategies. Grouped parallel
cases cover equality. Incompatible domains retain general evaluation.

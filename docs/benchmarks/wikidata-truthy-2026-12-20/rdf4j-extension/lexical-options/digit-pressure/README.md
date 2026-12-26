# Twelve lexical workers under a shared memory limit

With digit postings enabled, the mixed 10% replay went from **125,981 optional search budget refusals to zero**. The earlier build changed route or candidate work for 11 of 19 label probes when digits were enabled. The later build kept all 19 unchanged. Both builds narrowed the P528 probe to 331 candidate IDs for 257 hits. The improvement was in preserving label coverage while retaining numeric selectivity.

## Inputs and work

The format-10 Truthy source held 7,919,157,949 statements. Each replay used original dictionary IDs and statement multiplicities with synthetic blank subjects in the default graph. The three source domains were rdfs:label (695,154,989 keys, 741,215,281 statements), P528 (28,774,662 and 28,925,254) and P217 (1,528,985 and 1,732,780).

Labels stayed fixed at 6,951,500 object IDs and 7,405,149 statements. The collector took the first 69,515 POSC keys in each of 100 equal rank strata. Only P528 and P217 varied. Using zero-based indices, in each 12,800-key block b, 128-key stripe s qualified when `(37s + 17b) mod 100` was below 1 or 10, clipping at the domain end. Both samples are deterministic. Mixed keeps all sampled IDs. Pure removes the 74 P528 and 89 P217 nonliteral IDs, each of weight one.

| Sample | P528 keys / statements | P217 keys / statements | Incoming keys | Statements | Eligible / installed pages | Lexical key visits |
|---|---:|---:|---:|---:|---:|---:|
| 1% mixed | 287,744 / 295,432 | 15,360 / 19,862 | 7,254,604 | 7,720,443 | 14,627 / 14,629 | 14,973,467 |
| 1% pure | 287,670 / 295,358 | 15,271 / 19,773 | 7,254,441 | 7,720,280 | 14,629 / 14,629 | 14,974,721 |
| 10% mixed | 2,877,440 / 2,900,638 | 152,960 / 175,280 | 9,981,900 | 10,481,067 | 19,989 / 19,991 | 20,462,670 |
| 10% pure | 2,877,366 / 2,900,564 | 152,871 / 175,191 | 9,981,737 | 10,480,904 | 19,991 / 19,991 | 20,462,641 |

Incoming keys sum distinct IDs per predicate. Statements sum weights once. Each explicit direction had that many pairs and both inferred planes were empty. Every page was processed and installed, including two pages outside literal eligibility in each mixed replay. Every eligible page was installed. Logged lexical key visits equalled outgoing synthetic rows plus the coordinator's literal-row counter in all 48 cells. For example, mixed 10% recorded 10,481,067 outgoing rows plus 9,981,603 literal rows. The literal counter includes only accepted page work. For mixed 10% the forecast included 9,828,940 label and P528 keys. P217 stayed below the 262,144-key cutoff and never opened digits.

## Twelve-worker comparison

A is `825478845714` and B is `c0184f534e90`. B includes partial-batch saturation credit reclamation and deferral of competing digit work. Other commits also differ. The later compact inline ID and reduced posting growth proposals are outside both builds. This comparison cannot isolate either change. Paired entries give **digits off / on** in that order. Changed probes count differences within the pair. Free MiB is the minimum remaining shared budget at the recorded high-water mark.

| Sample | Build | Budget refusals | Refused anchor buckets | Missing trigram blocks | Text fallbacks of 19 | Changed probes | Free MiB | Lexical ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1% mixed | A | 1,984 / 2,066 | 0 / 0 | 0 / 0 | 1 / 1 | 0 | 4.0 / 4.0 | 4,100 / 4,200 |
| 1% mixed | B | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 0 | 47.4 / 47.3 | 3,073 / 3,060 |
| 1% pure | A | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 0 | 14.9 / 10.4 | 3,912 / 4,340 |
| 1% pure | B | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 0 | 50.6 / 48.4 | 2,902 / 3,026 |
| 10% mixed | A | 6,480 / 125,981 | 6,418 / 125,739 | 0 / 0 | 2 / 9 | 11 | 18.1 / 17.9 | 5,542 / 5,830 |
| 10% mixed | B | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 0 | 44.4 / 46.6 | 3,674 / 4,375 |
| 10% pure | A | 106,710 / 67,927 | 106,542 / 64,784 | 3 / 1 | 10 / 8 | 7 | 18.0 / 15.5 | 4,540 / 6,151 |
| 10% pure | B | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 1 | 0 | 45.3 / 46.6 | 3,566 / 4,370 |

A refusal counts a denied optional allocation. An incomplete anchor bucket is a coverage outcome. Several requests may affect one bucket, and other structures can also be refused. All twelve-worker incomplete buckets were classified as refused. Both builds reported zero heap refusals, zero hard refusals and zero page-publication refusals. One-worker runs always had one saturated bucket and zero refused buckets. The two causes never overlapped.

The 19-probe comparison includes route, candidate count, weight and ID/weight digest, digit observations and hits. Both settings of B at twelve workers matched A at four and eight workers. The remaining fallback was `new york`. At one worker both builds also fell back on `ation`. For `helmet`, B at twelve workers examined 85 IDs for 85 hits throughout. A at twelve workers examined 323 for those 85 hits in pure 10% with digits on.

| P528 sample | Needle | IDs off | IDs on | Hits | Enabled route |
|---|---|---:|---:|---:|---|
| 1% mixed | `0824` | 287,744 | 384 | 310 | corrected |
| 1% pure | `0824` | 287,670 | 310 | 310 | array |
| 10% mixed | `08020` | 2,877,440 | 331 | 257 | corrected |
| 10% pure | `08020` | 2,877,366 | 257 | 257 | array |

All widths gave those same P528 counts. The corrected route retains all 74 nonliteral IDs for verification. Each selected probe opened the digit index once when enabled. In mixed 10% at twelve workers the supplemental scan went from one attempt and 2,861,568 dictionary reads to two attempts and 2,869,760 reads. Both added 52,253,496 bytes. These are logical reads. Neither physical I/O nor service latency was measured.

## Controls and provenance

Zulu 27.0.1+9 exposed 16 processors. Every JVM used a 16 GiB maximum heap, a 94 GiB direct-memory limit, native lexical postings and feature-first off. The structural builder requested three workers. Reservations left exactly 420 MiB available inside a 90 GiB adjacency account before lexical launch. The account includes artificial occupancy. Its high-water mark does not measure process memory.

| Replay tag | Build | Requested / observed peak | Passed pairs | Mixed 10% off / on ms | Anchor sampling numerator at 1% / 10% |
|---|---|---:|---:|---:|---:|
| `physical339b` | A | 1 / 1 | 4/4 | 11139 / 9560 | 32305 / 32261 |
| `physical340w4` | A | 4 / 4 | 4/4 | 3540 / 4313 | 32296 / 32251 |
| `physical340w8b` | A | 8 / 8 | 4/4 | 3410 / 4109 | 32296 / 32251 |
| `physical339a` | A | 12 / 12 | 1/4 | 5542 / 5830 | 32296 / 32251 |
| `physical343w1` | B | 1 / 1 | 4/4 | 11235 / 9511 | 32305 / 32261 |
| `physical343w12` | B | 12 / 12 | 4/4 | 3674 / 4375 | 32296 / 32251 |

Anchor sampling uses 65,536 as the denominator. A passing pair required ready publication, no recorded allocation refusals, unchanged text probe work, selective helmet and P528 access, P217 exclusion and the replay's coverage checks. One saturated bucket was compatible with passing. All 2,544 probe results (19 label and 17 per numeric predicate per cell) matched retained oracle counts, weights and ordered ID/weight digests. All cells refunded their accounts. The six replay receipts report cleanup and unchanged sources.

All six receipts mark the separate synthetic full-population primary-worker admission check as ineligible. The physical samples exercised supplemental digit work. The replay explicitly leaves both the sample release gate and service sign-off unset.

These are single observations per setting in fresh JVMs, with digits disabled first. Lexical milliseconds cover the coordinator phase. Missing coverage changes how much work the builder completes. No repeated or reversed comparison, full-store qualification, planner selection or HTTP performance claim follows from this diagnostic.

### Reproduce the tables

Run `python3 -B read.py` beside `cells.tsv` with Python 3.10 or newer. The portable table includes per-cell log digests. With the retained evidence tree available, `python3 -B read.py --source ..` additionally verifies the three input tables and rebuilds every row from the six tagged replay directories. This offline check reads receipts only. It does not recompute the dictionary sample or rebuild the binaries.

- Build A used `825478845714fd453fd7a795d473afbacb42d626` with recorded boot SHA-256 `c4236fe18ec433bfa2dd89b27a99417df1c9849092d4d236d243d00e9062fc30`.
- Build B used `c0184f534e90cfb44c06a25cdc2309f86081d2f1` with recorded boot SHA-256 `cee5a18792dfaffcbedd8fac97fdfc58c625eae80014d4f2ff141709eeaa9743`.
- `pressure325/current339.tsv` has SHA-256 `0388796b711fedd416127697c54bed15680679c8b1a0c36c2cb85b4b519f2be4`.
- `pressure325/current340.tsv` has SHA-256 `6b7c5847e60126b2f0c2380349ffa07e6c48a38c9ace348d22b148f2c0079af2`.
- `pressure325/current343.tsv` has SHA-256 `881c7d627bf620ca89b6b13bb3f004fc4a23d7cf2611bdf045df657941a0ab83`.

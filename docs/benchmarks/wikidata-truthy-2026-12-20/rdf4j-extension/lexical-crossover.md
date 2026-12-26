# When does a lexical index repay its build cost?

A count over 1,024 dictionary values illustrates why population alone is a poor guide. For a substring present in three labels, the modeled break-even point for character metadata and postings was **37 searches** on consecutive values and **8 searches** on spaced values. A substring present in every label made the indexed route slower in all four processes at both spacings. An exact character count needed only a small summary.

These are warm, single-worker component measurements. They describe how much reuse would justify construction for a particular pattern of reads. They cannot establish a production cutoff or predict end-to-end SPARQL latency.

## Measured crossovers

Each row compares a complete dictionary scan with a summary lookup or a posting lookup followed by verification. Times are microseconds per count, rounded from the median of four process medians. Each process contributes the median of five warm observations. Wins count processes where the indexed median was lower.

| Values | Stride | Needle | Matches | Direct µs | Indexed µs | Wins | Searches to repay full build | Searches to repay added postings |
|---:|---:|:---|---:|---:|---:|:---:|---:|---:|
| 32 | 1 | helmet | 1 | 1.85 | 2.46 | 2/4 | — | — |
| 128 | 1 | helmet | 1 | 6.04 | 1.27 | 4/4 | 69 | 55 |
| 1,024 | 1 | helmet | 3 | 45.98 | 2.02 | 4/4 | 37 | 33 |
| 1,024 | 16 | helmet | 3 | 189.31 | 1.96 | 4/4 | 8 | 7 |
| 1,024 | 1 | company | 256 | 40.62 | 23.02 | 4/4 | 95 | 83 |
| 1,024 | 16 | company | 256 | 184.27 | 64.02 | 4/4 | 13 | 10 |
| 1,024 | 1 | nomatchxxx | 0 | 39.92 | 0.31 | 4/4 | 41 | 36 |
| 1,024 | 1 | factory | 1,024 | 37.38 | 72.40 | 0/4 | — | — |
| 1,024 | 16 | factory | 1,024 | 178.29 | 208.21 | 0/4 | — | — |
| 65,536 | 1 | company | 16,384 | 2,514.12 | 2,521.83 | 2/4 | uncertain | uncertain |
| 65,536 | 16 | company | 16,384 | 12,928.81 | 7,373.96 | 4/4 | 17 | 13 |
| 262,144 | 1 | helmet | 522 | 11,546.92 | 203.17 | 4/4 | 21 | 18 |
| 262,144 | 1 | company | 65,536 | 10,123.29 | 4,610.94 | 4/4 | 43 | 37 |
| 262,144 | 1 | factory | 262,144 | 9,332.69 | 11,573.17 | 0/4 | — | — |

A dash means there was no positive median paired saving. The uncertain row warrants special care. For the 65,536-value consecutive case, the direct time minus the posting time was −585, +549, −541 and +548 µs across the four processes. The sign tracked the alternating order. The median paired saving of just 3.375 µs would imply more than 21,000 searches to recover construction cost. That estimate is too sensitive to order to guide admission.

For consecutive values, the rare lookup moved from mixed results at 32 to four wins at 128. This brackets two sampled points. At 32 spaced values, it already won four times, with an estimated 36 searches to repay construction. For the universal match, all 15 size and stride combinations that actually used postings lost in all four processes. At 524,288 consecutive values the requested posting path fell back to a complete scan.

## What drives the difference?

**Locality.** At 1,024 values the median complete scan touched 5 distinct 16 KiB mapped address regions for consecutive IDs and 66 for spaced IDs. The rare posting reduced verification to three IDs in three regions in both cases. The quarter-match posting reduced verification to 256 IDs but still touched 5 and 66 regions respectively. These figures count regions containing the start address of a returned dictionary record. They do not measure physical reads, page faults or the full byte range of a record.

**Memory.** The 1,024-value full build retained about 3.2 MiB against roughly 5 KiB for character facts alone. At 262,144 consecutive values it cost 233.32 ms and retained about 45.3 MiB. These are charges to the component account after combining the representation. Total heap use, dictionary storage, page tables and the cost of displacing other data are outside that figure.

**Cheaper alternatives.** For the single character `z`, an exact character count at 1,024 values took 0.25 µs at either spacing. Using the separately measured character-only construction cost gives an estimated four consecutive or two spaced searches to repay it. This is a proxy. The harness called the character counter on the full object and never timed a standalone character-only query. This operation supplies a count, so it cannot replace retrieval of matching IDs for a projection or join.

## How the comparison was made

The [per-process observations](lexical-crossover.tsv) give all 320 combinations of population, spacing, needle and JVM. The LMDB jar came from the coordinator admission test build associated with `c66175d769`. Its SHA-256 was `069eafbf558ac5c0ebb427241cb84a54ccf0f316c0b98dba8e061e0e87411f4c`. This synthetic study is separate from both the 105-query benchmark and the RDF4J extension.

For insertion number `i` starting at zero, construct a space-separated label from these fields.

1. The unsigned base-36 representation of `i`.
2. The word `helmet` if `i % 503 == 0`.
3. The word `company` if `((i ^ (i >>> 4)) & 3) == 0`.
4. The word `factory`.
5. The unsigned base-36 representation of the low 32 bits of `0x5bd1e995 * i`.

The two other probes were `nomatchxxx` and `z`. At sample size `n` and stride `s`, take insertions `0, s, …, (n − 1) × s`.

The recorded environment was Apple Silicon with Temurin 25.0.1. The launcher selected Java from the environment, set a 2 GiB maximum heap and exposed two processors to each of four sequential JVMs. The archived commands and logs do not independently identify the hardware or exact JDK binary.

Each process built a fresh LMDB dictionary of 1,048,576 deterministic, untagged ASCII strings with literal inlining disabled. Base-36 row numbers, a deterministic suffix and inserted words made the values distinct. Each predicate-sized sample took consecutive insertions or every sixteenth insertion, then sorted the resulting IDs. The 16 size and stride combinations ranged from 32 to 524,288 consecutive values and from 32 to 65,536 spaced values. Every key had weight one. The balanced selector kept `company` at 25% for both strides. An earlier pilot that changed prevalence with stride was excluded.

The harness compared character-only construction with construction of character metadata plus postings. A lexical worker visited the real value store in both cases. The study requested full fingerprint sampling, bypassed normal coordinator admission and explicitly combined the smaller populations below 1,024 values. It retained neither compressed lexical runs nor a published page table. Each process supplied one build observation per representation and population. Every component account returned to zero on close.

Queries ran while the full representation was resident. A pinned worker read dictionary IDs in batches of up to 32. Direct scans and candidate verification used the same case-sensitive ASCII byte comparison. Candidate IDs came from a materialized array or a stream. If neither was available, the harness scanned every ID. All 4,480 recorded evaluations matched the independent Java `String.contains` count. This checks counts, with no assertion of matching row identities or binding order.

Four warmup cases preceded the recorded cases. Odd processes reversed population, construction and needle order. Within a case, the first arm alternated by iteration and process. Of the 4,480 records, 640 were initial iterations and 640 collected address statistics. The latency analysis used the remaining 3,200. The four processes supplied 128 build observations in total.

For each process, subtract the indexed median from the direct median. Take the median of those four differences. Divide the median full construction cost by this saving and round up to the next whole search. For added postings, subtract the character-only build cost within each process before taking the median. The displayed time columns are separate medians, so subtracting those rounded columns need not reproduce the paired saving. The estimates assume repeated searches would otherwise continue to pay the measured direct cost.

## What to verify before adoption

Use these measurements to select follow-up experiments. First verify which real queries still scan after existing page proofs, learned results, compressed runs and structural restrictions. Compare against the fastest applicable alternative for the same result. Estimate savings across the expected mix of searches over the lifetime of the predicate, then account for construction, updates, eviction and retained bytes under the shared memory limit. A full-scan saving should receive no credit when another route already answers the query.

Repeat with representative multilingual labels, skewed multiplicities, shared IDs, cold and pressured caches, selective joins and early limits. Confirm exact answers, actual selected routes and work, memory refunds and update costs. The present study supports testing small character summaries separately from postings and retaining a scan option for common matches. It does not justify lowering the global admission threshold.

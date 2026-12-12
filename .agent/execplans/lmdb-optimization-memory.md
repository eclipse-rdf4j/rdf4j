# Charge native optimization workspaces to the active query

## Purpose

Concurrent native LMDB optimizations should respect the same process and per-query memory limits as their input operators. OPTIONAL can spend spare memory on a repeatedly requested right-hand scan. Fused execution can use spare memory for intermediate batches and membership filters. Distinct-root counting can reduce its parallelism when fewer workers fit.

## Progress

- [x] Locate allocation and lifetime owners.
- [x] Reproduce limits and benchmark the baseline.
- [x] Implement shared admission and cleanup.
- [x] Cover interpreted OPTIONAL recording and sweeps.
- [x] Repeat the benchmarks and prepare publication.

## Decision log

Keep OPTIONAL recordings in memory. Preserve the existing hit-rate test, per-entry row bound, and kernel-wide cache budget. A bounded site can borrow idle kernel capacity only after it shows reuse. Fused and distinct-root workspaces may claim available regular memory without evicting other query operators. Preserve an explicitly configured fused limit.

The OPTIONAL site ceiling for a profitable window is the greater of 2 MiB and its equal share of the 8 MiB kernel allowance. Worker batches release their own allocations when workers exit, while installed membership filters live with the fused root. The counter reserves catalog metadata first. It adds bitmap, cursor and worker scratch only when domain ranges overlap.

The interpreted OPTIONAL fragment cache had only a per-key row limit. Per-key recordings and whole-fragment sweeps now reserve their keys, row lists and batch workspace on the enclosing query ledger. A refused or incomplete sweep restores the input bindings and releases all of its staging memory before per-key evaluation. Incomplete per-key recordings release their own allocation. The sweep reuses the completed table directly. The 16,384-row per-key safeguard and the configurable sweep work bound of 1,000,000 rows still limit speculative work.

QueryLedger.reserveIfAvailable and AggregateMemory.tryReserveIfAvailable are public and marked @InternalUseOnly because the LMDB storage, evaluation and generated-kernel runtime live in separate packages. They extend the existing non-evicting growth contract to the first allocation. The same query and process caps govern both operations.

## Verification

Use KernelOptionalReplayTest, LmdbFusedRuntimeTelemetryTest and LmdbNativeDistinctRootCountTest for repeat keys, independent operators, refusal, fewer workers and cleanup. Run related compiled kernel, census and wildcard tests. Compare OptionalMemoAdmissionBenchmark.invoiceDiscounts, WildcardBoundPredicateBenchmark.sharedPredicateChain and DistinctRootCountBenchmark.count on the baseline and candidate, with the same JMH settings and correctness checks.

The pre-change tests reproduced four admission failures across the compiled memo, fused filters and distinct counter. A separate repository query reproduced an interpreted sweep build with just one byte free. The final run of 17 selected LMDB test classes passed all 201 tests. It included result multisets, partial sweeps, early close, reservation release, independent queries, reduced worker counts and pressure from sibling operators.

## Measurements

Baseline is `218c33583a`. The AArch64 Java 27 JMH comparison used two forks, three one-second warmups and five one-second measurements per fork. Times are means in milliseconds per operation. Error is JMH's 99.9% confidence interval. Each fixture validates its result. The OPTIONAL discount and fused membership fixtures exercise the operators against a real LMDB store. The wildcard chain and interpreted fragment cases execute SPARQL through the repository. The distinct-root benchmarks use generated adjacency domains.

| Workload | Baseline | Shared memory |
| --- | ---: | ---: |
| Discount OPTIONAL, 24,576 customers, one invoice each | 9.002 ± 0.847 | 8.181 ± 0.477 |
| Discount OPTIONAL, four invoices each | 15.912 ± 2.327 | 14.400 ± 3.584 |
| Unsorted eligibility filter, 1.1 million IDs, four invoices each | 37.264 ± 5.686 | 8.369 ± 1.718 |
| Disjoint distinct roots, 1,048,576 entries across 65,536 predicates | 15.321 ± 1.289 | 6.092 ± 0.587 |
| Interpreted correlated OPTIONAL, 1,000 outer rows and fan-out 16, per-key memo | 13.156 ± 2.211 | 14.652 ± 1.687 |
| Same interpreted query, whole-fragment sweep enabled | 10.042 ± 3.559 | 10.633 ± 1.435 |
| Fused wildcard chain, 4,096 seeds and 512 predicates | 6.982 ± 2.533 | 9.681 ± 5.274 |
| Interleaved distinct roots, 64 predicates, one worker | 4.230 ± 0.254 | 4.918 ± 0.409 |
| Same interleaved roots, four workers | 1.295 ± 0.282 | 1.909 ± 0.663 |

The compiled memo reduced discount index scans from 29,925 to 24,576 on repeated inputs. Both revisions performed 24,576 scans on one-off inputs. The fused filter reduced index lookups from 98,304 to 6,144. Metadata alone admitted the wide disjoint count at 8,389,120 bytes. The baseline took the generic domain-union path because it priced scan scratch for all 65,536 predicates.

The host showed substantial timing variation. Additional one-fork JMH controls alternated revision order, with four one-second warmups and five one-second measurements. Two further pairs for the wildcard chain were 9.320 → 6.930 ms and 8.992 → 8.898 ms. The corresponding four-worker distinct pairs were 1.728 → 1.538 ms and 3.027 → 2.769 ms. Repeated discount lookups took 19.082 → 15.414 ms. Interpreted per-key replay took 12.059 → 12.821 ms in reversed order, with overlapping confidence intervals. Its gain is bounded memory under pressure.

For the ordinary one-worker distinct count, the separate JVM measurements suggested a slowdown. A second diagnostic alternated both binaries in one JVM using independent class loaders and the same benchmark harness. Each revision warmed up for 150 counts, then ran twelve blocks of 32 checked counts, alternating the order within each pair. Across two fresh JVMs with opposite initialization orders, median query-thread CPU time was 4.179 → 4.283 ms and 4.117 → 4.243 ms. This overlapping-domain case showed a small repeatable CPU cost of roughly 2.5–3.1%.

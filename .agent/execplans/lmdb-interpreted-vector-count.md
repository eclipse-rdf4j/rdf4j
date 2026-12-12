# Give interpreted aggregate kernels the same count shortcuts


## Purpose and context


A parallel query can run before its generated Java class is ready. On DBLP, Q13 repeatedly paid for every OPTIONAL match and Q94 and Q95 paid for scalar ID comparisons. The interpreter should do the same amount of data access as the generated aggregate for these shapes. A run is the sequence of neighbors for one adjacency key. Its length is sufficient when no group or aggregate reads the varying neighbor and no filter needs it.


## Progress


- [x] (2026-12-12 21:23 CET) Identify repeatable gaps using paired HTTP requests and JFR.
- [x] (2026-12-12 21:34 CET) Reproduce excess neighbor reads and incorrect work estimates.
- [x] (2026-12-12 21:36 CET) Reuse the same eligibility proof in both executors and the planner.
- [x] (2026-12-12 21:39 CET) Verify the five focused result, data access and costing assertions.
- [x] (2026-12-12 22:08 CET) Run 285 selected tests and 372 matched pairs spanning 45 DBLP queries.
- [x] (2026-12-12 22:10 CET) Skip redundant register copies for terminal projections and repeat 139 tests.
- [x] Repeat the 45 parallel and 17 serial DBLP comparisons. Record follow-up measurements and CI status in the handoff.


## Surprises and discoveries


The kernel already selects a vector tail, the last expanding operation followed solely by filters. Schedule selection can give up a projection in anticipation of that optimization. The interpreter continued with a scalar loop.


## Decision log


Use a structural proof at bind time. Preserve scalar execution for nested witnesses and tails requiring context checks or changing group inputs. Empty OPTIONAL runs must pass a single unbound row through their filters. A nonempty run that loses every match to a filter contributes nothing. Keep the interpreter independent of Java compilation.


Follow-up profiling found that terminal projections were saving and restoring registers at every physical level even when the entire remaining program was a read-only aggregate. Skip the frames only for schedules without scalar programs or overlapping writes. Preserve the general restoration protocol for all other schedules.

## Plan of work and interfaces


In core/sail/lmdb, share the decision in LmdbNativeProducerSchedule with LmdbNativeKernelEmitter, LmdbNativeKernelInterpreter and NativeAggregateKernelInput. Reuse KernelRuntime selection on bounded slices. Weight counts and insert invariant distinct inputs once per nonempty selection. Keep existing cursor ownership and cancellation checks. This requires no public API or new dependencies.


## Concrete steps and acceptance


Run python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeKernelIrEmitterTest --retain-logs and repeat for NativeAggregateMetadataCostTest. Compare compiled and interpreted results, including duplicates, empty groups, multiple slices and rejected matches. Verify zero unused neighbor reads and identical weighted group update estimates. Run DBLP SPARQLoscope cases with forced irAggregateParallel and irAggregateParallelInterpreted in both orders. Check served strategies and JSON results before comparing timings.


## Idempotence and recovery


Use a fresh benchmark output directory for each run. Rebuild the isolated server from the same sources used in tests. Leave previous measurements and other working changes untouched.


## Outcomes and artifacts


The filtered reproduction made 4,100 scalar reads and the unfiltered reproduction touched all four neighbors. Both now make zero scalar reads. The OPTIONAL quote fell from 1,024 expected group updates to 64, matching the compiled plan.

The first revision brought Q13 and Q94 within 1% and Q95 within 6% of generated execution over 20 alternating pairs each. The strongest remaining differences included simple MIN, MAX and AVG projections. JFR showed time spent restoring the same bindings. LmdbNativeProducerScheduleTest, LmdbNativeKernelInterpreterParityTest, KernelTierParityContractTest and FactorMarginalKernelTest passed before and after removing the redundant copies.

Keep Surefire reports with the isolated build and retain timing pairs, query identities and result checks in the local JSON benchmark reports. Record the measurements in the handoff.

## Extension to remaining kernel pairs

Compare both tiers on identical cursor fixtures and JSON result sets. Use access counts to separate redundant work from JVM timing noise. Retain a single bounded vector across consumer pauses. Share the leading pure ID filter prefix while preserving callback order, null arms and context visibility. Verify concrete decoded cursor dispatch, flat witnesses, weighted factor reductions and contiguous DISTINCT proofs with focused tests. Preserve generic exact fallbacks for unsupported inputs. Run the affected parity suites and compare the same DBLP strategies in alternating order.

- [x] Reproduce scalar reads and repeated copies across fills.
- [x] Align vector streams and blocking consumers.
- [x] Verify decoded access, existential counts, factor guards and root ordering.
- [x] Verify focused tests and the instrumented read comparison.
- [x] Verify the expanded test selection and start the paired DBLP measurements. Report final timings in the handoff.

The two-key test now copies 4,101 neighbors once in both tiers at fills of 1, 64, 256 and 4,099. Short copies and graph-dependent comparisons exposed incorrect generated output and have dedicated regressions. Decoded domain, key and witness tests check cursor binding, first-match termination and release. The first five-class verification passed 162 tests.

The 15-case instrumented run matched every result, read count, copy count and callback count. The 47 factor tests passed with the same specialization guards and scalar overflow checks. A forced compiled nested OPTIONAL query now partitions DISTINCT by award and peaks at four keys. Omitting the award still requires global deduplication. The wider test run exposed context read-ahead. Both ordinary and scheduled paths now pass the first-visible-row and LIMIT checks in both tiers.

The factor predicate methods on the package-private interpreter implement the existing KernelFactorPredicate contract and make both tiers available to the same independent oracle. No new externally visible Java type, configuration option or persisted format is introduced.

The retained vector still passed every output through the pull stack. The two-fill regression measured five restores for five outputs. The terminal row path now resumes the vector once and writes the selected rows directly into the caller buffer, observing the same callback order, offsets and limits. The expanded selection passed 561 tests across 23 classes. A timing harness must obtain a fresh kernel for each bind in accordance with the JaninoKernel contract.

The first timing comparison exposed a remaining restore on every consumer pause. When the terminal vector still has selected rows, no downstream operator can have changed the outer bindings. Resume these rows directly across fills as well. A test with one-row fills, rejected callbacks and a change of key verifies that only the transition needs a restore. All 562 selected tests passed.

In three JVMs per variant with rotating order, returning the same 4,099 rows one at a time took 58.8 microseconds before direct output, 57.1 with direct output inside a fill and 40.4 with direct resumption across fills. At 64 rows per fill the corresponding medians were 44.5, 25.5 and 23.7 microseconds. The generated kernel still has lower dispatch overhead on this in-memory fixture. The 15 instrumented cases matched between tiers on results, reads, copies and callbacks.

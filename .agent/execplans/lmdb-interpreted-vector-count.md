# Give interpreted aggregate kernels the same count shortcuts


## Purpose and context


A parallel query can run before its generated Java class is ready. On DBLP, Q13 repeatedly paid for every OPTIONAL match and Q94 and Q95 paid for scalar ID comparisons. The interpreter should do the same amount of data access as the generated aggregate for these shapes. A run is the sequence of neighbors for one adjacency key. Its length is sufficient when no group or aggregate reads the varying neighbor and no filter needs it.


## Progress


- [x] (2026-12-12 21:23 CET) Identify repeatable gaps using paired HTTP requests and JFR.
- [x] (2026-12-12 21:34 CET) Reproduce excess neighbor reads and incorrect work estimates.
- [x] (2026-12-12 21:36 CET) Reuse the same eligibility proof in both executors and the planner.
- [x] (2026-12-12 21:39 CET) Verify the five focused result, data access and costing assertions.
- [ ] Run the wider parity tests and compare warm DBLP timings during CI.


## Surprises and discoveries


The kernel already selects a vector tail, the last expanding operation followed solely by filters. Schedule selection can give up a projection in anticipation of that optimization. The interpreter continued with a scalar loop.


## Decision log


Use a structural proof at bind time. Preserve scalar execution for nested witnesses and tails requiring context checks or changing group inputs. Empty OPTIONAL runs must pass a single unbound row through their filters. A nonempty run that loses every match to a filter contributes nothing. Keep the interpreter independent of Java compilation.


## Plan of work and interfaces


In core/sail/lmdb, share the decision in LmdbNativeProducerSchedule with LmdbNativeKernelEmitter, LmdbNativeKernelInterpreter and NativeAggregateKernelInput. Reuse KernelRuntime selection on bounded slices. Weight counts and insert invariant distinct inputs once per nonempty selection. Keep existing cursor ownership and cancellation checks. This requires no public API or new dependencies.


## Concrete steps and acceptance


Run python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativeKernelIrEmitterTest --retain-logs and repeat for NativeAggregateMetadataCostTest. Compare compiled and interpreted results, including duplicates, empty groups, multiple slices and rejected matches. Verify zero unused neighbor reads and identical weighted group update estimates. Run DBLP SPARQLoscope cases with forced irAggregateParallel and irAggregateParallelInterpreted in both orders. Check served strategies and JSON results before comparing timings.


## Idempotence and recovery


Use a fresh benchmark output directory for each run. Rebuild the isolated server from the same sources used in tests. Leave previous measurements and other working changes untouched.


## Outcomes and artifacts


The filtered reproduction made 4,100 scalar reads and the unfiltered reproduction touched all four neighbors. Both now make zero scalar reads. The OPTIONAL quote fell from 1,024 expected group updates to 64, matching the compiled plan.

Keep Surefire reports with the isolated build and retain timing pairs, query identities and result checks in the local JSON benchmark reports. Record the measurements in the handoff.

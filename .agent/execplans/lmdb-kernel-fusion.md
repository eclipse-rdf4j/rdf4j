# Reduce work in the LMDB native IR kernels

## Purpose and orientation

Starting at a1c9605afb66bc55326ea19c4fba8daa9fd465e9 on GH-0000-lmdb-native-string-filters, carry less data through each query and avoid repeating an operation when its inputs are unchanged. IR is the intermediate program shared by the interpreter and Janino Java generator. Work in core/sail/lmdb/src/{main,test}/java/org/eclipse/rdf4j/sail/lmdb/evaluation. NativeScalarPlan owns pinned SPARQL semantics. LmdbNativeKernelLowering builds symbolic programs. LmdbNativeKernelBindings supplies values separately per worker. Keep both row and aggregate consumers consistent across serial and parallel execution.

## Progress

- [x] M1 Lower specialized scalar instructions once
- [x] M2 Emit Java for specialized instructions
- [x] M3 Bypass redundant scratch row operations
- [x] M4 Fuse numeric arithmetic and reductions
- [x] M5 Propagate multiplicity through correlated joins
- [x] M6 Reuse repeated path start traversals
- [x] M7 Generalize bounded dictionary work partitioning
- [x] M8 Stop comparing losing string candidates
- [x] M9 Share physical rejection before decoding
- [x] M10 Share termination and wildcard eligibility
- [x] M11 Remove structurally useless kind proofs
- [x] M12 Verify composition and review changes
- [x] (2026-12-14 03:07Z) R2 Reproduce and correct malformed numeric ordering
- [x] (2026-12-14 03:36Z) R1 Protect counts against loop-carried dependencies
- [x] (2026-12-14 03:38Z) R3 End rejected predicate scans immediately
- [x] (2026-12-14 03:43Z) R4 Remove exception-based overlay end detection
- [x] (2026-12-14 03:43Z) R5 Review fixes and rerun focused controls

## Review follow-up

Start from b096abb531 on 2026-12-14. Use the commands below with workspace ir-review, one reactor thread and two visible processors. The sandbox declined nice. Keep initial-evidence.ir-review.txt beside the earlier evidence. Test each finding before editing that path. In core/queryalgebra/evaluation compare the same malformed literal and a separate copy with every operator. In the LMDB module use LmdbNativeWeightedPipelineTest for register reuse, LmdbNativeWildcardPredicateKernelTest for predicate cursor advancement and valueoverlay/ValueOverlayPageAccessTest for record bounds. Run both IR tiers where applicable. Commit each verified correction separately.

## Plan of work and acceptance

M1–M4. Add a shape-only scalar description alongside filter and bind sites. Carry operands, typed operations and a fallback, respecting the bound plan, effect class, scope and strictness. Reuse fragment semantics and the existing typed readers for numeric, Boolean, string, metadata, calendar, conditional and cast expressions. Bind mutable storage per execution. Generate simple direct Java guarded operations, keeping query data out of the cache. Prove direct evaluator use, scratch independence, lazy errors, replacement functions and exact numeric promotion including large integers, decimals, floating exceptions and DISTINCT. Compute shared pure values only on demand.

M5–M6. For count-only tails consuming a complete visible run of weight w and n compatible right solutions, multiply w by n for joins, by max(1,n) for OPTIONAL and by membership or absence for semijoins or anti joins. MINUS needs shared bound variables. Keep exact correlation, context and checked arithmetic. Verify repeated probes and paths with counting cursors. A path counts distinct endpoints for one seed, including cycles and the different zero-hop rule for star. Decline incomplete runs, observable bindings or unsafe effects.

M7–M8. Extend the existing bounded incoming window scheduler to independent dictionary reductions, testing complete disjoint ownership and metadata-only controls. Compare string candidates from raw and overlay records, stopping at a decisive losing prefix. Preserve winning terms, equal-term policies and full fallback.

M9–M11. Share rejection before reading neighbors, wildcard bulk counts and safe unordered limit termination. Preserve DISTINCT before slicing, order and continuation cleanup. Elide unknown proofs only when the entire expression is uninformative. Count reads, callbacks and emitted instructions on both tiers.

M12. Check normal and forced routes against reference bags or ordered rows. Exercise serial, parallel, interpreted and Janino, nested OPTIONAL, UNION, MINUS, EXISTS, GRAPH, subqueries, temporary IDs, query reuse, cancellation and refusal. Inspect the complete diff and update engine documentation.

## Concrete steps, recovery and artifacts

Use JDK 25+, JAVA_TOOL_OPTIONS=-XX:ActiveProcessorCount=2 and one low-priority reactor. From repository root run python3 scripts/mvn-agent.py --workspace lmdb-ir --threads 1 -- -B -ntp -o -Dmaven.compiler.showWarnings=false -Pquick clean install. For each selector listed below use python3 .codex/skills/mvnf/scripts/mvnf.py --workspace lmdb-ir --threads 1 --retain-logs SELECTOR. Save the first report to initial-evidence.lmdb-ir.txt and retain .mvnf/workspaces/lmdb-ir/logs. Check failing assertions before editing their production path and repeat the same selection. Keep tests small and serialized. Check headers, formatting and git diff --check before delivery. No benchmarks. Commit and push each verified milestone. No persisted changes, new switches, unbounded caches or data migration. On refusal retain exact behavior and never replay output. Restore scopes on every exit.

## Surprises & Discoveries

2026-12-14. The visitor used the same exception for an ordinary end of label and a failed read within its bounds. Run 033009 recorded 573440 bytes allocated for 256 end-of-label reads on a token record. Each sample began with a freshly opened record.

2026-12-14. The generated predicate-only loop advanced once more even after accepting a predicate. A rejected proof exhausted the entire key cursor. The interpreter stopped at the first decisive run in both cases.

2026-12-14. Replaying an OPTIONAL can return the previous invocation's match count when a continuation writes an arm input. A separate lexical-frame issue emerged during review. Interpreted synchronous traversal cleared the right binding and generated traversal left the caller's value installed. Both projected neighbors 20 and 21, but an overwrite by the caller made COUNT return only one. The original synthetic check assumed clearing was authoritative. The revised test uses the two projected rows as the reference for COUNT.

2026-12-14. An inner probe can write the value that the next outer iteration reads. Skipping its output or projecting an OPTIONAL filter once per key can each reproduce the same overcount after weighting declines. A local witness definition and a lexical frame restoration must also be distinguished from a write visible to the next caller.

2026-12-14. The old floating-point identity test required a malformed double to pass GE and LE when compared with itself. The corresponding comparison with an equal copy raised an error. The same-variable regression also exercises projected expression errors as absent bindings.

The existing fragment representation already supports arithmetic. RowState.replaceSlot already returns early for an unchanged ID. The additional opportunity is to avoid the installation protocol entirely.

The first wildcard test used an existing projection specialization. Selecting a streaming group exposed the extra bound checks. A synthetic fixture needed the same term-key semantics as real bindings. The feedback probe emits five rows but evaluates three distinct input pairs. Both counts are asserted separately.

The initial path cursor kept separate sets for nodes queued and endpoints emitted. They differ only at the starting node of a positive-length traversal. Run 015900 recorded 262,288 bytes for each cyclic traversal and 131,008 for a single discovered set. The same run exposed a lost direct fragment when a lease owned a feedback recorder.

Run 020146 reproduced incomplete view handling in both tiers. A missing key and a key outside the snapshot view are different outcomes. A partial view cannot answer an exact count, even inside a negated witness.

## Decision Log

2026-12-14. Use a byte-or-end operation on the internal record source. Fixed-size records have cheap lengths. Token records inspect commands only until reaching the requested byte or the end. Keep strict byteAt for header validation and propagate in-range access errors.

2026-12-14. Break only the current predicate's key loop when a predicate-only proof rejects. Check the acceptance flags before asking the cursor to advance. Pair-level proofs can still reject one key and continue to the next.

2026-12-14. An ordered count declines OPTIONAL replay. A compatible lexical match temporarily installs the caller's bindings and restores the right arm's own values in a finally block. The interpreter reserves a register-sized array per operator and the emitter uses local longs.

2026-12-14. Compute the COUNT decision once in the kernel. Preserve row order for a replay-safe plain count when a later iteration may observe an earlier write. Keep ordinary weighting when an assignment always precedes the read, including inside a witness.

2026-12-14. Use unorderedEqual for both forms of equal malformed numeric terms. Keep the malformed double in the six-operator predicate test and check sorting separately.

2026-12-14. Keep query-specific state out of code generation and reuse existing compilers and reader ownership. CPU limits apply only to development. Use deterministic observations in place of latency claims.

2026-12-14. Reuse the shared arithmetic and packed value semantics. Only pure, restartable arithmetic can try a primitive operation. Restrict direct Java to closed Boolean fragments and existing ID specializations. Track selectivity at the same physical evaluation site as before. Preserve independent fallback when a proof is inconclusive.

2026-12-14. Sum an independent OPTIONAL arm before evaluating its continuation. Retain per-match execution when the suffix reads its payload. Defer weight overflow until acceptance. A path memo belongs to one physical site and activation, with distinct context tuples and reservation refusal. Decline an incomplete blocking count before output.

## Outcomes & Retrospective

R5. Reviewed d228db9bb6, 45b014250b, a362d45c63 and 79e3c72cae. The copyright and SPDX check, scoped single-thread formatting and git diff --check passed. The post-format LMDB run 20261214T034008.813507Z-96895-47f6422d/evidence.txt records 366 passing tests with no failures, errors or skips. Together with the 50 core utility cases this covers 416 tests. No benchmark or full suite was run. Use the same workspace and set JAVA_TOOL_OPTIONS to -XX:ActiveProcessorCount=2 -XX:TieredStopAtLevel=1 to repeat the final selections.

    python3 .codex/skills/mvnf/scripts/mvnf.py --workspace ir-review --threads 1 --retain-logs QueryEvaluationUtilityTest
    python3 .codex/skills/mvnf/scripts/mvnf.py --workspace ir-review --threads 1 --retain-logs core/sail/lmdb -- -DskipITs -DforkCount=1 -Dtest=LmdbNativeWeightedPipelineTest,LmdbNativeProducerScheduleTest,WeightedPlanKernelContractTest,LmdbNativeIrAggregateParityMatrixTest,LmdbNativeProducerRecurrenceTest,KernelOptionalReplayTest,LmdbNativeOptionalScanReplayTest,NativeLexicalLeftJoinReplayTest,LmdbNativePullRestoreTest,KernelTierParityContractTest,LmdbNativeWildcardPredicateKernelTest,LmdbNativeKernelTermKindProofTest,ValueOverlayPageAccessTest,LmdbNativeStringExtremaTest,LmdbNativeValueOverlayTest,LmdbNativeExpressionSemanticsDivergenceTest

R4. Run 034008 passed 23 ValueOverlayPageAccessTest, 16 LmdbNativeStringExtremaTest and 22 LmdbNativeValueOverlayTest cases. All five page modes distinguish the lexical end from strict invalid indexing. The minimum of three 256-read samples was zero bytes, including first discovery of the token record's end, excluding record and callback setup. The in-range failure reached the caller.

R3. The generated fallback advanced 6 times on rejection and 4 on acceptance in 030411. Run 033627 passed 33 LmdbNativeWildcardPredicateKernelTest and 15 LmdbNativeKernelTermKindProofTest cases without skips. Both tiers advanced twice across two predicates and read zero neighbor payloads.

R1 follow-up. Run 032339 reproduced an OPTIONAL replay count of 2 instead of 3. Run 032622 corrected replay and exposed a lexical discrepancy. In 033009 both tiers projected the two right neighbors but could count only one. In 033323 all 220 tests passed with no skips. The exact command and reports are in that run's evidence.txt. This includes reinitialized registers, multiple scopes, terminal producers, both tiers, the aggregate route matrix and replay with a live memory ledger. Counts with proven feedback conservatively retain serial traversal for the full kernel.

R1. In 030411 all five variants of weightedRunsPreserveLoopCarriedComparisons returned 2 instead of 1 in both tiers. Runs 030901 and 031315 reproduced the nested register write with and without a trailing alias. Run 031619 fixed those bindings but the witness and lexical-frame control measured four avoidable payload reads. Run 032025 passed 141 tests, including zero reads in that control. Review added two further OPTIONAL checks before sign-off.

Review runs below use UTC prefixes under .mvnf/workspaces/ir-review/logs. R2. QueryEvaluationUtilityTest#equalMalformedNumericTermsHaveNoNumericOrder failed GE in 025526 (initial-evidence.ir-review.txt). The old identity test errored in 025809. All 50 QueryEvaluationUtilityTest methods passed in 030116. In 030411 LmdbNativeExpressionSemanticsDivergenceTest#malformedNumericTermEqualityDoesNotImplyOrdering passed the generic and native comparison, including the same-variable projection. The same run captured the remaining pre-fix failures and exact selectors in evidence.txt.

The tests measure work and correctness. They establish no elapsed-time improvement. All run numbers below identify UTC prefixes in .mvnf/workspaces/lmdb-ir/logs/20261214T*. Each run directory includes invocation.json and the Maven logs. The compact evidence files retain the exact selectors and Surefire report directory. The runner used core/sail/lmdb followed by -- -DskipITs -DforkCount=1 -Dtest=SELECTORS for grouped verification. Checks ran in one reactor at a time on the evolving worktree. Separate commits isolate related hunks. The final pass covers their combination.

Baseline evidence in .mvnf/workspaces/lmdb-ir/logs and initial-evidence.lmdb-ir.txt. Clean install 20261214T013256 passed. Run 013548 had eight failing assertions in nine tests. The initial LIMIT fixture was resumable. After selecting the non-resumable mode, run 013853 had ten failures among seventeen tests and no errors or skips. Generated LIMIT consumed six instead of four, path probes performed 20,000 lookups instead of 200 and two losing candidates visited ten chunks instead of two. Wildcard controls passed at baseline. Work counts only.

2026-12-14 01:44Z M1. Run 014217 green.txt, 130 tests passed including LmdbNativeKernelLoweringTest#pureKernelScalarsReadOperandsWithoutInstallingScratchSlots, LmdbNativeScalarPlanTest and LmdbNativeProducerScheduleTest. CONTAINS reads live register inputs. An unplanned evaluator retains its row hook. New default KernelHooks.testScalar bridges the internal Janino SPI without changing custom bindings.

2026-12-14 01:45Z M11. Run 014217 passed LmdbNativeKernelLoweringTest#loweringOmitsAlwaysUnknownKindProofsAndRetainsUsefulUnknownConjuncts. Unknown-only proof and absent proof produce identical shape and generated code. Partial proofs retain their outcomes.

2026-12-14 01:45Z M7. Run 014217 passed LmdbNativeIrAggregateParityMatrixTest#dictionaryRangesPreserveIndependentNumericAndExtremaReductions. Both worker tiers took nine windows for SUM, AVG and object extrema instead of eight on 36,864 keys. Changed orientation only for a covered global object extrema when the incoming key set is no larger.

2026-12-14 01:45Z M9. Run 014217 passed all 15 LmdbNativeKernelTermKindProofTest cases including fallback payload reads and callback ordering. Rejected roots no longer read context or neighbor. Only an unbroken prefix of settled physical proofs may reject.

2026-12-14 01:52Z M2. Run 014959 check.txt. Four lowering checks passed, including generatedBoundGuardNeedsNoValueCallback with a throwing fallback. All five rows reached both generated and interpreted consumers. Separate weighted and wildcard checks failed and remain active work.

2026-12-14 01:52Z M3. Run 014959 check.txt. LmdbNativeKernelLoweringTest#pureBindBypassesScratchRowAndRetainsDuplicates kept five rows including two repeated pairs. All 27 LmdbNativeKernelHooksIdentityTest and LmdbNativeKernelHooksMemoryTest cases passed. The internal reader contract now supplies the unchanged-input check for row and register views.

2026-12-14 01:53Z M8. Run 014959 check.txt. All 16 LmdbNativeStringExtremaTest cases passed. Two long ASCII losers visited two chunks instead of ten on both stores. Overlay consumed two lexical bytes, no length walk or copy. One short incumbent survived a codec collision. The internal cross-package Record.lexicalByteAt accessor keeps the token stream cursor scoped to the visitor.

2026-12-14 01:57Z M10. Run 015226 red.txt showed one surplus isBoundValue call in each interpreted streaming wildcard case. Run 015533 green.txt passed all 29 wildcard cases and eight LIMIT cases, including DISTINCT with offset (four source reads instead of six), zero input demand, ordered controls and failing cleanup.

2026-12-14 01:58Z M4. Run 015226 red.txt showed eight inlineNumber calls on four comparisons and two more on the computed decimal SUM. Run 015533 passed all six BooleanIntegerSumTest checks, 13 ExactArithmetic tests and four aggregate datatype tests. No such calls for compact inputs. The product 6.75 with weight three yielded 20.25. Overflow widened exactly. Values.packCompactExact is internal cross-package access for canonical result IDs. Decimal division and mixed scaled/IEEE promotion use the original evaluator.

2026-12-14 01:59Z M5. Run 014959 reproduced three membership probes for two streams. An OPTIONAL with multiple matches still called an independent continuation per arm row. Run 015533 passed both tiers with at most two probes, zero publication and superclass payload reads, plus refusal when either UNION branch observes the value. KernelRuntime.CountWeights and completeRunCount are internal calls from generated Java. Checked products apply only at acceptance.

2026-12-14 02:09Z M6. Run 020715 green.txt. The path fixture issued 200 lookups instead of 20,000 on each tier. All 16 weighted checks and four path allocation and ownership checks passed, with zero skips. Both cyclic traversals fit below 1.5 times a single discovered set. No exact final byte count is inferred. The internal KernelPathCountMemo and KernelRuntime.requireCovered bridge the package boundary for generated Java. Incomplete probes and paths signal refusal before publishing a blocking result.

2026-12-14 02:10Z M2. Review follow-up. Run 020715 passed leasedDirectPredicatesRetainOutcomeFeedbackAndErrorPolarity. A leased, recorded negated sameTerm retained a direct fragment. Five rows caused three evaluations and three recorded outcomes. KernelHooks.recordScalarOutcome is the internal cross-package bridge for recording without a second evaluation.

2026-12-14 02:10Z M4. Review follow-up. Require known store format, canonical integer scale and a store-owned output ID. In 020715, arithmeticAndWeightedCountsReachEveryKernelRoute compared generic results to forced generated and interpreted routes, both serial and parallel. Telemetry confirmed two workers on parallel runs. The join and OPTIONAL each counted 576. The arithmetic sum matched its independent computation.

2026-12-14 02:10Z M12. Reviewed the generated and interpreted diffs and worker ownership. Copyright and SPDX checks, single-thread process-resources formatting and git diff --check passed. The combined post-format run 20261214T020715.079867Z-56258-31d4ad7a/green.txt reports 681 tests across 31 report files, zero failures, errors or skips. These are focused checks. No benchmark, full module test, storage migration or change to runtime worker configuration.

Reproduce the combined verification from the repository root with JAVA_TOOL_OPTIONS set to -XX:ActiveProcessorCount=2 -XX:+UseSerialGC.

    python3 .codex/skills/mvnf/scripts/mvnf.py --workspace lmdb-ir --threads 1 --retain-logs core/sail/lmdb -- -DskipITs -DforkCount=1 -Dtest='LmdbNativeKernelLoweringTest,LmdbNativeKernelTermKindProofTest,LmdbNativeIrAggregateParityMatrixTest,LmdbNativeScalarPlanTest,LmdbNativeProducerScheduleTest,LmdbNativeKernelIrEmitterTest,LmdbNativeWeightedPipelineTest,LmdbNativeWildcardPredicateKernelTest,LmdbNativeStringExtremaTest,LmdbNativeKernelHooksIdentityTest,LmdbNativeKernelHooksMemoryTest,LmdbNativeBooleanIntegerSumTest,LmdbNativeExactArithmeticTest,LmdbNativeInlineIdEncodingTest,LmdbNativeAggregateDatatypeErrorTest,KernelPathAllocationTest,KernelExpansionContractTest,WeightedPlanKernelContractTest,KernelTierParityContractTest,LmdbNativeKernelInterpreterParityTest,LmdbNativeKernelInterpreterRowParityTest,LmdbNativeIrAggregateParallelTest#nestedStringAggregatesBindAndExecuteEveryWorkerRung+correlatedExistsAggregatesExecuteIndependentWorkerPredicates+lexicalExistsAggregatesKeepIndependentWorkerFrames+unionSplitsEveryDisjointDriverWithoutDuplicatingGroups,LmdbNativeIrKernelParallelTest#earlyCloseReleasesParallelKernelWorkersAndKeepsStoreUsable+optionalKernelRunsParallelWithoutLosingParity+unionRootPreservesMultiplicity,KernelCancellationOrdinaryExecutionTest,KernelRuntimeFailureControlTest,NativeKernelExpansionCancellationTest,LmdbNativeFilterFusionTest,KernelTermKindProofTest,LmdbNativeExpressionRepeatabilityTest,LmdbNativeFunctionLibraryDifferentialTest,LmdbNativeKernelPartitionSafetyTest'

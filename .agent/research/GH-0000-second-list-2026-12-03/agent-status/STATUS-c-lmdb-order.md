# Agent c status (core/sail/lmdb, ORDER BY / DISTINCT classes)

Baseline run: lb-c*; my runs: c2-cmp, c2-all, c2-r3, c2-r4 (logs in scratchpad). No query returned a wrong row or wrong
order in any of these classes (row/bag assertions before the failing assertion passed everywhere).

## DEFECT (production, core/queryalgebra, flagged on purpose)
- NativeOrderComparatorExceptionBoundaryTest#volatileExplicitKeyComparisonFailureKeepsTheActualComparatorBoundary (8 cases)
  - defect in `core/queryalgebra/evaluation/.../util/OrderComparator.java` `compareSortKeys`.
  - 5e167b376c (2026-11-24) replaced `prepareVolatileKeyOrder` (a comparator that did NOT catch comparison failures; its
    comment said swallowing would hide query-fatal errors) by the shared OrderComparator, whose `compareSortKeys` catches
    `QueryEvaluationException | IllegalArgumentException` and returns 0. A non-repeatable ORDER key therefore lost its
    "comparison failure propagates" contract in the ordinary evaluator; the native ORDER (NativeRootPipeline.OrderState.compare,
    "Ordinary volatile ORDER propagates ...") still implements it, so the two diverged.
  - Fix: when `snapshotExpressionRows` (exactly the non-repeatable-key case, set by DefaultEvaluationStrategy.prepare(Order))
    the key comparison runs outside the catch; the visible-binding tie-break keeps the catch. 1 file, +20 lines.
  - Evidence: baseline red (lb-c*), c2-cmp red (8), c2-all/c2-r3/c2-r4: the 8 cases green.
  - NEEDS the queryalgebra tests run (OrderComparatorTest, OrderIteratorTest, OrderKeyEvaluationTest,
    OrderIteratorConcurrentCloseTest, BlankNodeOperatorOccurrenceTest, OrderQueryEvaluationStepTelemetryTest, BlankNodeOrderSpill/ConstantCapture) all green.
- NativeOrderComparatorExceptionBoundaryTest#directPrecompileKeepsAnUnpinnedDeterministicCallOnTheVolatileBoundary
  - ordinary half is now green (needs the same fix); the NATIVE half still returns failure=null (line 183). Lead: the
    native ORDER treats the unpinned deterministic key as stable (OrderSpec.stableKeys true) or does not reach the
    comparator; `compileOrderKeys` (NativeRootPipeline:411-425) reads `isRepeatable` before compiling the key, so some
    earlier precompile step probably already pinned the call. UNDECIDED, not investigated further.

## OUTDATED TESTS (rewritten, strict)
- LmdbNativeFusedDistinctQuoteTest (8), LmdbNativeBatchDistinctSampledBoundTest (4): 437fd596ea introduced
  BATCH_HASH_JOIN = "batch(hashJoin)" / BATCH_MERGE_JOIN as the recorded decision id; forcing "batch" still matches by base id.
  Tests now assert the precise id "batch(hashJoin)" (fixtures are hash joins). Green in c2-r3 / c2-r4.
- LmdbDistinctStableOrderStrategyTest (4 red): 437fd596ea wraps every physical DISTINCT in `distinctOutput` (ProducedIteration,
  declared-output event), so `iteration.getClass().getSimpleName()` is never LmdbPartitionedDistinctIteration. Tests now use the
  existing `LmdbPartitionedDistinctProbe` (counts partitioned iterations where built). The two `assertNotEquals(...)` checks had
  become vacuous; they now assert `opened()==0`. Green.
- LmdbNativeOrderedPatternAdmissionTest (8): 437fd596ea turned the general sort into ORDER candidates (addGeneralSort,
  LmdbNativeOrderArm.Frame#admits) so (a) a second ORDER selection is recorded, (b) a bounded query has both orderedTopK and
  orderedFullSort admitted, (c) arms that cannot apply (factorized sorts on a single pattern) are not offered at all instead of
  declined with "not-multi-join". Tests rewritten to pin exactly that (renamed
  previewDeclinesImpossibleOrderedFactorizationByExactId -> previewDoesNotOfferImpossibleOrderedFactorization).
- NativeSealedProjectionFallbackTest (6): 26f0bc9757 (2026-11-23) deleted BoundStatementPatternLeftJoinIteration from the
  ordinary evaluator; the experimental policy now also runs JoinIterator. Test now expects JoinIterator for all non-hash shapes.

## UNDECIDED (not touched)
- NativeDuplicateProjectionParameterTest (6): rows and path are right (bag assertion and path/no-fallback assertions pass);
  only `physical.nativePhysicalPlan().contains("Values")` fails, plan is `RootPipeline(stages=[...], plan=NativeDistinct|NativeTopK|NativeOrder)`.
  compose() in NativeRootPipeline renders only the outermost stage and has done so since be1f4ad254, so I could not find
  what made "Values" appear earlier; likely outdated rendering assertion but unproven.
- LmdbNativeParallelDistinctScanMergeQuoteTest (3), LmdbNativeParallelHashProbeOpenQuoteTest (3): 437fd596ea changed
  LmdbNativeKernelLowering.lowerDistinctRows (distinctSpineObserved / existential components), SharedInput.preferScans and
  scan sites (selectedAccess). `lowerDistinctRows(..., preferScans=true, ...)` returns null for the test fixture (line 68) and
  the scan root is no longer partitionable (`partitionableRootScan` -1, line 199); hash-probe: forced
  irKernelParallelInterpreted declined (opener returned null). Not investigated; could be fixture drift or a lost route.
- LmdbDistinctStableOrderPlanningTest (5), LmdbDistinctStableOrderAdjacencyTest (1): rows are correct. Packed planner now
  drives with `?b q ?c` (posc) instead of the p pattern, so no statementOrder / partitioned DISTINCT. The planning test
  (written in 437fd596ea itself, never green on this tree) expects with sharedKey=true the p-led EXISTS witness plan
  (Filter(Exists), partitioned iteration used). The old LmdbDistinctAnchorJoinOptimizer discount is only in the standard
  pipeline (LmdbStandardQueryOptimizerPipeline), not in the packed one. Probably a planner/cost question (PackedDistinctWitness
  / PackedJoinEnumerator, which has uncommitted edits in the main checkout), not for me to decide.

# Agent b - core/sail/lmdb, package evaluation, kernel / packed / pipeline tests

Runs (all in $S): b5-r1 (all 40 classes, current HEAD da18efa378, no edits) = 96 red of 962;
b5-p1/p2 (scratch probes, removed); b5-f1 (NativePathProjectionProvenanceContractTest after my edit);
b5-r2 (40 classes + LmdbStoreConnectionTest + LmdbStoreTest, with my edit) = 93 red of 1480, NO new red against b5-r1.
Message dumps: $S/b5-r1-msgs.txt (one line per red), $S/b5-r1-src.txt (assert source lines).
Drift vs baseline lb.fail: 5 baseline reds are green now (ParallelAdmission[1], RangeSpecializationMatrix[7],[10],
RootPipeline x2 - the RootPipeline pair is the tuple-function UNDEF fix d0d3422c2f). 3 reds not in lb.fail appeared in r1
and vanished in r2 = flaky/order dependent: GeneratedQueryCoverage#everyLocalGenerated..., KernelDeclineCensus#everyCompiledKernelStrategyWins...
(both "Interrupted/cancelled" time-cap messages), KernelRowsPrimaryContract#actualLiveProbeDeadline....
(KernelDeclineCensus#pharmaQ11..., QueryExplanation#telemetryExplanationCountsExactValuesMatchesConsumedByDirectAggregation are also
outside lb.fail but stayed red in r2: baseline file was cut at the class range / they are the same causes as their siblings.)

## ONE PRODUCTION EDIT (defect, wrong answer)
LmdbStoreConnection.copyBindings (core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStoreConnection.java, ~line 1487):
it copied only the VISIBLE bindings into a MapBindingSet, dropping the BindingSetOrigin (hidden request names/parameters) and
the private graph frame of the caller's input. A hidden request (empty visible mapping + parameter x) therefore vanished:
`SELECT ?x ?o WHERE { ex:a ex:p+ ?o }` with hidden request x=b returned rows WITHOUT x on LMDB (ordinary evaluator, native off) but
WITH x on MemoryStore (probe b5-p1; rows [o=b],[o=c] vs [o=b,x=b],[o=c,x=b]).
Edit: after copying, `BindingSetOrigin.mutableCopy(bindings, copy)` when `isTrackedInput(bindings)`, then
`GraphFrameBindings.preserve(bindings, ...)`; untracked inputs are unchanged (same MapBindingSet as before).
Evidence: b5-f1 - NativePathProjectionProvenanceContractTest: the failing line moved from the bag comparison
(line 389, "Memory vs real ordinary LMDB bag") to line 260 (`assertSame(representative, row.values.get("x"))`: the returned x is
a PreparedLmdbValue$PreparedIRI, not the caller's SimpleIRI representative). 31 of 32 cases green (as before). The remaining
red is a second, separate problem (value preparation replaces the request representative); not fixed, see U-path below.
No new red in b5-r2 (1480 tests incl. LmdbStoreConnectionTest, LmdbStoreTest).

## WRONG ANSWERS / correctness findings (top priority)
W1 LmdbNativeScopeAndValuesRegressionTest#externalBindingConflictingWithInlineValuesYieldsNoRows - DEFECT, NOT FIXED (core/queryalgebra)
   Generic (native OFF) returns [s=focus; v=match] although external ?v=wrong conflicts with VALUES ?v {match}; native ON returns [] (correct).
   Plan (probe b5-p2): Join(JoinIterator)(BindingSetAssignment [[v=match]], StatementPattern o: Var v value=wrong) - VALUES first (cost based),
   the request value was folded into the pattern Var (api-input origin) and is not in the incoming bindings, so the VALUES step cannot see the conflict.
   BindingSetOrigin.materializeParameters (core/queryalgebra/evaluation/.../BindingSetOrigin.java:306-318) SKIPS a valued Var when
   `bindings.hasBinding(name)` (the VALUES row's v=match) instead of requiring equality with the supplied value, so no incompatibility is detected.
   The MemoryStore shows the same wrong answer in the VALUES-first order (probe: `{ VALUES ?v {<_:match>} ?s p ?v }` with v=wrong -> [focus, match]).
   Proposed fix: in StatementPatternQueryEvaluationStep.evaluate/prepareBindings (via materializeParameters): if the Var is valued, has api-input origin
   (or a matching request parameter) and the incoming bindings carry a DIFFERENT value for the name -> empty result. Touches core/queryalgebra, so left to the owner of that module.
W2 NativePathProjectionProvenanceContractTest#explicitProjectionRestoresAnUnproducedHiddenRequest - first half FIXED (above), second half U-path.
W3 NativeExtraValuesSummaryCollisionTest (3 cases) - DEFECT CANDIDATE, undecided: `NativeValuePositionAnalysis.aggregateDemand` returns LEXICAL_LENGTH where the test
   requires FULL_VALUE (an RDF-equality observer such as VALUES equality, or a header that does not prove the aggregate name cannot be bound by a later row).
   Rows of the test query are correct (the row assertion before it passes), so this is a missing-safety-proof, a possible wrong answer in shapes where a summary cell meets an RDF equality.
   NativeExtraValuesSummaryCollisionTest.java:94 and :114.
No other class in my list returned different ROWS from its oracle; the other row-count differences below are internal counters, not answers.

## GROUPS (message, classes, count). Class = defect / outdated test / undecided; "route" = which physical route ran

G1 "Expecting actual N to be greater than N" (a route counter did not move)  - undecided (route changed, rows equal) - 12
   LmdbNativeChunkPipelineTest x7 (ENGAGED passes, RUN_REPLAYS/MEMO_REPLAYS/MERGE_WALKS/HASH_BUILDS/SIP_MASKS/adjacency lookups do not; sipMaskFiltersRootRowsForStarStage: ENGAGED itself does not),
   LmdbNativeTermDomainTest (NativeExpressionDomain.EVALUATIONS), LmdbNativeProjectedWitnessPlanningTest:76 (no replayOnly certificate),
   LmdbNativeLazyTopKQueryTest:113 (NativeRowsStep.ORDERED_FACTORIZED_TOPK), LmdbNativeVariablePredicateKernelTest:737 (Janino openedAny),
   LmdbNativePackedSortTest#declaredLimit...:184 (TOP_K_CANDIDATES expected 500 got 0).
   Likely cause (not proved): Frontier physical planning choosing another join/ORDER/aggregate arm after 437fd596ea (hash join, ORDER candidates, IR aggregate). Needs a plan diff per test.
G2 root projection evaluated over native leaves -> `ProjectionBoundary[...]` / path `nativeProjectionBoundary`  - OUTDATED TEST (437fd596ea), rewrite not done - 6
   LmdbNativeKernelGroupedDistinctTest x2 (expected irKernelInterpreted, was nativeProjectionBoundary), LmdbNativePackedAlgebraTest#aPreferenceListLedByPackedFtree... (expected packedFtree(serial) was nativeProjectionBoundary; the query has BIND(UUID()) so the root names are not all proved bound),
   LmdbNativeZeroEstimateHashQuoteTest (ordinary compiler now returns ProjectionBoundary[Choice[nativeStep=NativeRowsStep...]], class check `isInstanceOf(NativeRowsStep)` fails),
   LmdbNativeQueryExplanationTest#optimizedExplanationRetainsNativeFragmentsCreatedByJoinOptimization (`NativeProjection(arg=DefaultEvaluationStrategy$$Lambda)`),
   (LmdbNativeQueryExplanationTest#exactDomainDriveSurvivesNullRejectedOptionalJoin: the plan now has the exact-domain Values -> Pattern chain but test wants "ExactDomainDrive(slot=" text: undecided, same family).
   Not rewritten: each needs its own current-contract assertion (unwrap the Choice's nativeStep or assert the ProjectionBoundary render) - ask to do next.
G3 packed route id "packedFtree(serial)" vs "packedFtree" - 3, outdated-test candidate
   LmdbNativePackedFtreeTest#singlePatternProposal...:1112 (tag is ROWS_SERIAL = "packedFtree(serial)", LmdbNativePackedFtree.java:73,164,286),
   LmdbNativePackedAlgebraTest x2 ("Missing packedFtree in ... strategy: packedFtree(serial)" - hasPath compares the exact id; the executed plan DID run packedFtree(serial)).
   Tag was already ROWS_SERIAL before 437fd596ea (git show 437fd596ea^), so the assertions are stale since 855a77e816 or never held: rewrite to the "(serial)" ids.
G4 telemetry metric nativeExactValuesMatchedRowsActual missing (probes=2 is present) - undecided/defect candidate - 3
   LmdbNativeQueryExplanationTest#telemetryExplanationSeparatesExactValuesProbesAndMatchedRows, #exactValuesTelemetryExcludesMissingIdsBeforePhysicalProbing, #telemetryExplanationCountsExactValuesMatchesConsumedByDirectAggregation.
   RowState.ExactValuesRuntimeMetrics.recordMatchedRows (RowState.java:1008) is only reached from RowState.java:594/967; executed routes were `nestedLoop`/`batch` and an aggregate with strategy NOT_ACTIVATED (IR aggregate route) which never call it.
   The aggregate one belongs under "IR aggregate route"; the two row ones are a missing call on the row route.
G5 forced strategy refused: "was never a candidate" / "offered and declined" - 3
   LmdbNativeMedicalQ0SemanticTest (orderedDistinctGroups never a candidate), LmdbNativeRangeSpecializationMatrixTest (case [10] adjacencyAggregate; now green in r1 - order dependent),
   LmdbNativeIrKernelParallelTest (irKernelDistinctParallelInterpreted offered and declined, opener returned null: undecided, may be a real decline).
   Medical q0 and Range[10] match 437fd596ea ("an arm that cannot apply is not offered at all") -> outdated-test candidates (rewrite to expect the new refusal text).
G6 kernel decline census: "irKernelInterpreted:The ..." reasons, "no-fusion-opportunity" - undecided - 5
   LmdbNativeKernelAdversarialDeclineTest (19 of 48 declining), LmdbNativeKernelDeclineCensusTest x2 (+ timeouts "Interrupted while capturing dictionary identity" = load/timeout, rerun),
   LmdbNativeGeneratedQueryCoverageTest x6 (serialDeclinesAreNonCapability, optional-union route text, Service+Values cancelled at 1291...).
   Probably related to G2 (ProjectionBoundary arm no longer a kernel arm) and cost-based Group dispatch; needs per-query reasons.
G7 NativeExternalFactorSourceOwnerTest x7 - undecided: the Edge factory now returns LmdbBorrowedAdjacencySource, the test expects its own RuntimeFailureSource (:1041,:1103);
   "SETUP_PREMISE: actual key/bound cursor exports must be observed" (:784) = no exports happen (route no longer reaches the chunk cursor).
G8 NativeGenericSpillReceiptAdmissionTest x6 - undecided: `rows.physicalPlan(original)` null (:87) and result request names [] vs [o,s] (:336).
   Same family as the copyBindings loss (request authority missing) but my edit did not change it (b5-r2): the fixture goes through the NativeRowsStep API, not LmdbStoreConnection.
G9 LmdbBenchmarkNativePreparationTest x6 - undecided: Receipt coverage ROW is UNOBSERVED where OBSERVED expected (:463, :271) - the observation capture is not attached on the current route.
G10 NativeNestedSelectInvocationScopeTest x4: aSuppliedPrivateGraph... x2 (`LmdbNativeAggregateCompiler.tryCompile` returns null, :401) = probable "guard-less graph slot" (test supplies a private graph without dataset);
    realLateralInput... x2 (Group nativeExecutionPath metric null, :434) = "IR aggregate route".
G11 KernelRows primary contract x4 remaining (cancellation / close failure reporting, suppressed-exception contract) - undecided, concurrency/IO semantics, not touched:
    actualQueryCancellationRemains... ("kernel execution cancelled by query evaluation"), actualCursorCloseReports... x3 (primary failure expected, distinct cleanup failure reported).
G12 LmdbNativeKernelInterpreterRowParityTest x2 - undecided: rows equal; KernelExecutionTestAccess.kernelRows() is 22 vs 20 and 31 vs 26 = the DISTINCT-before-nested-OPTIONAL test (distinct sinking) no longer filters before the OPTIONAL body.
    Performance/shape regression of the kernel (more optional invocations), not a wrong answer. LmdbNativeKernelInterpreterRowParityTest.java:212,232.
G13 Packed ftree witness (4) - undecided: packedAggregateOwnsIslandDispatch... (no positive one-pass packed opens, :356), originalValuesWitnessOwners... (route strategy packedFtreeAggregate(serial) is there, a required metric text is missing, :309),
    legacyOrderedValues... x2 (forced strategy no longer throws: "Expecting code to raise a throwable", :409 - forced `legacy` ordered values now succeeds, may be intended after 437fd596ea).
G14 Remaining singles, undecided: LmdbNativeCorrelatedBodyQuoteTest x2 (BRANCH_OPEN feature 4000 expected 0, :136/:157 = cost-model quote changed),
    LmdbNativeNeutralRangeOrderTest (:271 SETUP: fanout no longer overflows the point channel), LmdbNativeParallelPipelinesTest (:498 LAST_REJECTION "disabled"),
    LmdbNativeOrderedDistinctTest (:262 plan lacks distinctChannels=[HASH]), LmdbNativeValuesFilterFoldShapesTest[20] (VALUES+equality FILTER no longer exact-domain drive, :114),
    LmdbNativeFilterAttemptCompletionTest[2] (:2000 selected generic fallback observation completed=true, expected false), LmdbNativeApiParameterParityTest (:146 plan text),
    LmdbNativeLegacyScalarExpressionTest x2 (:159 scalar invocations [] ; :199 no native scalar owners captured - probably 5e167b376c precompile wrapper, test must obtain the step through compileRoot),
    LmdbNativeFeatureFlagForkTest (forked JVM AssertionError, log is logback noise; read target of fork), LmdbNativePackedRootFactorTest (:145 no borrowed root factor exported),
    LmdbNativePackedFtreeTest#onePassFullRowDistinct... ("Aggregate replay is closed", NativeReplayBindingList.openReader:233), LmdbNativePackedSortTest#forcedSpill... (:117 plan text still has orderSlots=[]),
    NativeResultRowProvenanceTest x2 (:487 replay with schema {payload,written} drops the supplied graph binding privateGraph from the row mapping; the frame is kept - NativeResultRow.toBindingSet:119-140).
G15 Environment / pinned constants - 2
    NativeProjectedBindingSetSerializationCaptureTest: needs system property rdf4j.nativeProjectedRowPreimage (a preserved byte file); NPE at :132 because nothing sets it (not in pom). Environment premise, not a product defect.
    NativeSortedNamesCompatibilityTest#detached...:72 pins ORIGINAL_UID=-5726858793461980591 but NativeProjectedBindingSet.serialVersionUID = -7813114252830058655 (set by upstream 2a80996e23, "serial form before compact snapshot metadata").
    Decision needed: which stream form is canonical (the two tests, both branch-only, disagree with upstream).

## Lists asked for
IR aggregate route (do NOT rewrite): NativeNestedSelectInvocationScopeTest#realLateral... x2; telemetryExplanationCountsExactValuesMatchesConsumedByDirectAggregation; probably LmdbNativeTermDomainTest, LmdbNativeLegacyScalarExpressionTest, LmdbNativeKernelGroupedDistinctTest-like counters.
guard-less graph slot (do NOT rewrite): NativeNestedSelectInvocationScopeTest#aSuppliedPrivateGraph... x2 (probable).
Outdated-test rewrites NOT done by me (ran out of time): G2, G3, and the 437fd596ea part of G5.

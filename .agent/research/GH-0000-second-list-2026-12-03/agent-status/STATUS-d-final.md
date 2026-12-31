# Agent d, task 3: native Group / aggregate / sub-select reds (core/sail/lmdb, evaluation package)

No production or test code changed (worktree is clean; all temporary DDBG prints removed). Findings only.

Method: temporary System.err prints at every decline of the admission path (runs d3-r1 .. d3-r8), all removed.
The first-job premise ("some rule refuses the Group and the generic evaluator takes it") is only true for ONE of the
causes. There are four separate causes.

## Cause 1: top-level precompile wraps the native step in a lambda (LmdbNativeQualifiedFilterFeedbackTest, 3 red)
- Test: prepareNestedGroup (LmdbNativeQualifiedFilterFeedbackTest.java:1109-1113) calls
  strategy.precompileRuntimeSubtree(group, context) at compilation depth 1 and expects NativeGroupStep.
- Trace (d3-r2): LmdbNativeEvaluationStrategy.precompileWithPreparedValues -> tryCompile(Group) returns a NativeGroupStep.
  Nobody refuses the Group. DefaultEvaluationStrategy.precompileTupleEntry (DefaultEvaluationStrategy.java:~935-948) then
  wraps the result in `bindings -> { reserveInvocationBindings(...); return prepared.evaluate(bindings); }` because
  admitInvocationInputs is true for precompile() and LmdbEvaluationStrategy.usesAdmittedBlankNodeInputs() is
  `pinnedStatementSource` (LmdbEvaluationStrategy.java:106). That lambda is the DefaultEvaluationStrategy lambda seen.
- Introduced by 5e167b376c (2026-11-24, "Prepare blank-node effects ...", usesAdmittedBlankNodeInputs). Test is from
  cce41a89a5 (2026-11-04).
- Classification: outdated test. Fix the test to reach the unwrapped step: either compile with
  LmdbNativeAggregatePlanner.compileGroup / LmdbNativeAggregateCompiler.compileRoot (green neighbours do this:
  NativeGroupObservationRetirementTest:171, LmdbNativeFilterAttemptCompletionTest:1783) or unwrap through the plan
  accessor. Not done (needs a decision which accessor to pin, and the test then also has to keep its recorder lookup).

## Cause 2: NativeContextSelection.supports() refuses an unselected runtime graph variable (12 red)
Tests: NativeNestedAggregateProjectionAuthorityTest.loweredGraphInput... (4), NativeSubqueryNullWritebackTest
.aNormallyScannedGraphSlot... (4), NativeNestedSelectInvocationScopeTest (aSuppliedPrivateGraph... 2 and probably
realLateralInput... 2, the latter fails one step later at the path metric, unverified).
- Trace (d3-r6): tryCompile returns null at LmdbNativeAggregateCompiler.compilePhysical first statement
  (`if (!NativeContextSelection.supports(expr, context)) return CompileResult(null...)`, ~line 286 in HEAD), for the
  QueryRoot. The Group, Extension and Projection compile fine below it (d3-r5).
- Condition: NativeContextSelection.supports(Scope, Var, ctx, path) at the `if (operand != null)` branch
  (NativeContextSelection.java:~196-200): a StatementPattern whose context Var has no value, with Dataset null (the tests
  use Minimal((Dataset) null)), is `selected=false`, so the result is
  `selected && graphs.stream()...` = false unless guardedSelector(operand) holds. This also fires for DEFAULT_CONTEXTS
  with a context Var (NativeSubqueryNullWritebackTest scope DEFAULT_CONTEXTS fails too).
- History: that `selected && ...` line is unchanged since cce41a89a5 (2026-11-04), the same commit that added all three
  tests, so these tests were never admitted by this rule (never green, or green only through a path that no longer
  exists; not verified). 437fd596ea (2026-12-01) added the Guard escape (guardedSelector) but only NativeGraphFusion.prepare
  sets it, and only for a real Graph node it can lower (hasSafeSelectorAndDataset + hasEntrySelector). The tests build the
  already-lowered shape by hand (a NAMED/DEFAULT StatementPattern with an unvalued context Var, no Graph node), so no guard exists
  (d3-r6: guard=null).
- Classification: undecided, leaning outdated test. The rule is deliberate ("aliases/absence need a two-branch selector",
  comment at NativeContextSelection.java:~194) and nothing in the design docs says a guard-less runtime graph slot must be
  admitted. If the owner wants that shape native without a Graph node, the rule has to change: that is a design decision, not
  a small fix. Safe test rewrite: give the tests a real `GRAPH ?g { ... }` (so NativeGraphFusion makes the guard) or a
  Dataset with named graphs selected.

## Cause 3: the Group IS native; a cost-based dispatch picks irAggregateInterpreted, test witnesses the old renderer
(NativeQueryRootFeedbackLifecycleTest LENGTH variants, e.g. uninstrumentedPublicRootHasTheSameExactBagAndCompleteReceipt)
- Trace (d3-r4, r7, r8): hosted outcome supported=true, plan
  NativeProjection(NativeBindingSetExtension(NativeSubSelectScope(NativeProjection(NativeGroup(... aggregateResultDemands=
  [cat:LEXICAL_LENGTH]))))). Group runs through NativeGroupResultCursor.physicalSite (GROUP_PHYSICAL decision): 7 offers,
  selected id = `irAggregateInterpreted`. Rows are right.
- NativeGroupIteration.LENGTH_SUMMARY_RESULTS and the metric aggregateLengthSummariesActual are only incremented in
  NativeGroupIteration.toPhysicalRow (NativeGroupStep.java:~3420). The IR aggregate producers build their typed cells
  elsewhere, so the counter does not move. The failures `native typed Group execution is witnessed ...` (line 168) and
  `this invocation actually produced a native typed lexical-summary aggregate cell` (line 125) are therefore witnessing
  one renderer, not "native vs generic".
- Same family: LmdbNativeIrAggregateCompletenessTest (`count-distinct-star-undef must bind irAggregate[Interpreted]`) and
  LmdbNativeParallelAggregationTest (default arbitration picks aggState, test wants indexedCount): the selection among
  physical alternatives changed with the Frontier integration (437fd596ea touched NativeGroupResultCursor.physicalSite and
  the offers). Needs a per-case decision whether the old or new winner is intended: undecided.
- The other NativeQueryRootFeedbackLifecycleTest reds (`assertLearned`: learnedFilterCount == 0; `assertNoLearning`;
  `genericFallback expected but was null` at line 285) were NOT explained by this work: the Group is native and no refusal is
  involved. Possibly the feedback publication of the irAggregate route (real defect?) or a stale expectation: undecided,
  needs a trace of NativeQuerySourceAccess.learnedFilterCount after a drain with forced `aggState`.

## Cause 4: forced parallel strategies on small data (LmdbNativeIrAggregateParallelTest 2, LmdbNativeGroupedOptionalStabilityTest 2, LmdbKernelExistsIntersectTest 1)
Declined reasons, from the saved messages, with the sites:
- `root-too-small` (GroupedOptionalStability, irAggregateParallel and ...Interpreted): LmdbNativeParallelKernelAggregate.java:~457
  `rootKeys < 2L * desiredWorkers`: depends on desiredWorkers, i.e. on the CPU/worker budget of the machine the baseline ran on
  (test data is small). Environment-dependent: rerun with the worker count fixed before classifying.
- `snapshot-unavailable` (LmdbKernelExistsIntersectTest case [3]): LmdbNativeParallelKernelAggregate.java:~524 / ~636,
  `emitter.source.openParallelSources(workers)` returned null or the wrong length.
- `filter-not-forkable` (lexicalExistsAggregatesKeepIndependentWorkerFrames): LmdbNativeParallelKernelAggregate.java:287,
  `LmdbNativeKernelPartitions.filterHooksForkable(bindings.filterHooks)` false for the lexical EXISTS aggregate: probably a genuine
  decline; not traced.
- Classification: undecided for all five; nothing here involves the Group admission.

## Not examined
LmdbNativeKernelAggregateTest (3; "factorization disabled ... direct semantic materializer owns sorting"),
LmdbNativeAggregateDemandTest (1), NativeSubquerySummaryNullCompatibilityTest (1; `expected: not null` at line 107, tryCompile of a
nested shape, probably Cause 2), NativeNestedSelectInvocationScopeTest.realLateralInput (2).

## Evidence tags
d3-r2 (cause 1), d3-r5/d3-r6 (cause 2), d3-r4/d3-r7/d3-r8 (cause 3). All red before; no test was changed, none turned green.


## Follow-up (tags d4-r1, d4-r2)

### Cause 1 rewrite done, tests NOT green (new reason)
LmdbNativeQualifiedFilterFeedbackTest.prepareNestedGroup now compiles the Group with
LmdbNativeAggregateCompiler.compileRoot(group, context, fixture.strategy, fixture.dataset) and keeps its
`NativeGroupStep` / recorder assertions (comment cites 5e167b376c). That assertion is now met (d4-r1: 54 green, same 3 red).
The 3 remain red for a NEW reason, unrelated to the rewrite (the root step is built by precompileFinalTupleResult as before):
- normallyPrepared... and actualGroupCleanupFailure...: `fixture.assertLearned`, learnedFilterCount == 0 after the root
  drained (QualifiedFilter test line ~1352). Identical to the NativeQueryRootFeedbackLifecycleTest assertLearned reds: the
  executed root does not publish its FILTER feedback receipt. The Group is native but cost dispatch picks
  irAggregateInterpreted (cause 3), so the publication on that route is the suspect: probably a real defect (or the
  route changed in 437fd596ea and publication was not wired). Undecided, needs a trace of the receipt publication.
- failedNestedCompatibility...: expected IllegalStateException from ScopeJoinCursor.compatible, nothing thrown: with the
  selected route the compatibility check is apparently not reached on the failing literal. Same family, undecided.

### Cause 2: nothing rewritten
Ever admitted? No evidence: the `selected && ...` line in NativeContextSelection.supports is byte-identical from cce41a89a5
(2026-11-04, which also created every one of these tests, single commit per file) to HEAD; the guard escape arrived only in
437fd596ea (2026-12-01) and is set solely by NativeGraphFusion.prepare for a real Graph node, which additionally needs
AdaptiveFilterEvaluationStep.includesGraphRestrictionRegion(context) (not true for Minimal contexts the tests pass).
- Hand-lowered shape is the point, leave as is: NativeNestedAggregateProjectionAuthorityTest.loweredGraphInput... (name and
  setInheritedGraphParameter/withInheritedGraphInput), NativeNestedSelectInvocationScopeTest.aSuppliedPrivateGraph...
  ("lowered GRAPH"), NativeSubqueryNullWritebackTest.aNormallyScannedGraphSlot... (asserts the StatementPattern
  context-variable converter itself, including DEFAULT_CONTEXTS which has no SPARQL form), NativeLexicalOptionalNullDomainTest
  (asserts the source marker "on the actual ordinary statement converter" via pattern(..., "marker")).
- NOT cause 2 (d4-r2, no decline in NativeContextSelection or compileGroup): NativeNestedSelectInvocationScopeTest.realLateralInput...
  (pure SPARQL; fails `Group ... owns its actual aggregate path`: nativeExecutionPath metric null on the group) and
  NativeSubquerySummaryNullCompatibilityTest (admission succeeds; `row.summaryCell(0)` is null after the subquery plan opens,
  i.e. the group did not hand over a lexical-summary cell: cause-3 family, route chosen by the new GROUP_PHYSICAL dispatch).
- Open: if hand-lowered guard-less shapes must be natively admitted, NativeContextSelection.supports must change (design
  decision, not touched).


## Follow-up 2: why feedback is not learned on the IR aggregate route (tags d5-r1 .. d5-r14)

Claim "IR route never publishes the receipt": REFINED. The receipt IS published, but as incomplete.
- Control (scratch, deleted): a row query over the same data learns 3 cells (outcome opens=1 terminals=1 exhausted=1,
  record completed=true). The same FILTER under the COUNT/GROUP_CONCAT Group, route irAggregateInterpreted (default winner),
  learns 0: Outcome.publish sees opens=1 terminals=1 exhausted=0 incomplete=true, so `LmdbPreparedFilterOutcome.record`
  gets completed=false, poison=native-filter-input-incomplete and records nothing. Forcing other group strategies is not
  possible for this query (irAggregate: COMPILE_PENDING decline; janinoAggregate, parallelAggregation, orderedSinglePatternGroups,
  factorizedTail, packedFtreeAggregate, termDomain, rowTermDomainHash: "never a candidate"), so the classic route could not be
  compared directly; the row route above is the comparison.
- Exact place: LmdbNativeKernelHooks.java:~176-181 (constructor, filter hook opening):
  `if (hook.source.filter.pageProof(hook.argSlots) != null) opened.incompleteInput();` marks the Invocation incomplete
  (NativeFilterLease.Invocation.close, NativeFilterLease.java:~790: `terminal(passed, rejected, clean && eof && !incomplete)`).
  Evidence d5-r10: eof=true, incomplete=true, passed=32 rejected=96 (exact 128 inputs); pageProof printed `unknown`.
  The completion call itself is symmetrical and present (closeFilters(kernel.filterInputExhausted()) at
  LmdbNativeKernelExecution.java:872 sets eof=true); the poison is deliberate ("page-level proofs may bypass testFilter").
  The REGEX(STR(?v)) filter exposes the proof `KernelTermKindProof.unknown()` (NativeBooleanFilter wrapper at
  NativeBooleanFilter.java:~542-545 returns and(unknown, proof)), which evaluates to ALL_OUTCOMES and can never prune a page,
  so the poison was needlessly applied.
- Fix made (one hunk, uncommitted): poison only when the proof is non-null AND not equal to KernelTermKindProof.unknown();
  import added. Not a lifecycle change. A proof that can actually decide a page still poisons.
  Results (d5-r11, 14 learning-related classes, 211 tests): LmdbNativeQualifiedFilterFeedbackTest 3 red -> 1 red
  (normallyPrepared..., actualGroupCleanupFailure... now green); NativeQueryRootFeedbackLifecycleTest 15 red -> 9 red.
  New reds vs baseline: only LmdbLearnedFilterResidualWiringTest [2][3][4][6]; this is NOT caused by the fix: run alone with
  and without the hunk it is red 6/6 both ways (d5-r12 with, d5-r13 without), baseline's 2 reds was an order effect.
  Other learning classes unchanged (LmdbFilterReinvocableLearning 2, LmdbDeferredLearnedFeedbackRegression 2,
  LmdbDeferredProviderFeedbackLifecycle 5 red as in baseline: different causes, not looked at).
- Dispatch history: irAggregateInterpreted exists since be1f4ad254 (2026-10-20); the page-proof poison comment/line arrived
  with 855a77e816 (2026-11-06, "one measured selector"). What changed with 437fd596ea is only that the GROUP_PHYSICAL
  decision now picks the IR producer for these tests.
- Remaining NativeQueryRootFeedbackLifecycleTest reds (9): assertNoLearning (learning where the test expects none, limit/
  union-tail cases, same in baseline), genericFallback expected but null (line 285), the LENGTH_SUMMARY counter witness
  (cause 3), not touched.

failedNestedCompatibilityVetoes...: ScopeJoinCursor.compatible IS still called (d5-r14: NativeSubSelectScopeBoundaryStep
.evaluateNative with input [count], needsFullComparison=false, compatible() entered) but it does not throw: the equality
`cell.value().equals(binding.getValue())` on the COUNT result never reads the caller literal's overridden getLabel()
(the integer literal compares by value), so nothing is thrown; this looks like the test's trap literal no longer being
reached by that equality, not a skipped boundary. (The exact equals implementation was not traced.)

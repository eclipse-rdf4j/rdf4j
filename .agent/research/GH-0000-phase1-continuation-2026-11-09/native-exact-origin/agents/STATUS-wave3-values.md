# WP-B (VALUES / finite-domain shapes) status

Runs: runner with `HEAD_REPO=.../.mvnf/workspaces/corefix/repository`, 32 classes (the 12 named classes plus 20
neighbours that touch adjacency aggregate, ordered distinct, packed ftree, one-pass algebra, values folds), 1522
test cases. "Before" = the worktree's starting state (my patch reverse-applied), "after" = starting state + fix.patch.
Before: 38 failures + 11 errors. Before/after lists are compared case by case from the surefire XML.

Before: 1522 cases, 49 red. After (final run, fix.patch + tests.patch): 1522 cases, 29 red; 20 cases flipped to green,
no case flipped to red in the final run (two flips seen in an intermediate run were caused by my first versions of
V2 and V5 and fixed: `nestedUnionOptionalFiltersUseTheCorrelatedLeftBinding` wrong rows, and
`telemetryExplanationCountsExactValuesMatchesConsumedByDirectAggregation`). Cases that go green with the production
patch alone: Janino 1, ExplanationRoute 1, GroupedOptional 2, PackedFtreeWitness 4, LeftJoinFilterRewrite 1 (flaky);
with tests.patch additionally: KernelRange 9, LeftJoinFilterRewrite 2.

## Table

| class#case | cause | verdict | evidence |
|---|---|---|---|
| LmdbNativeJaninoAggregateTest#unusedValuesIdentity... | V1 | REGRESSION, fixed | green after; plan shows `adjacencyAggregate=true` |
| LmdbNativeAggregateExplanationRouteTest#metadataOnlyDistinct... | V2 | REGRESSION, fixed | green after |
| LmdbNativePackedFtreeWitnessTest: existsWitness..., notExistsWitness..., constantObjectWitness..., packedAggregateCanBeForcedForWitnessQuery | V3 | REGRESSION, fixed | green after |
| LmdbNativeGroupedOptionalStabilityTest: havingUsesOptionalMultiplicity..., forcedAggregate...[2] (orderedDistinctGroups) | V4 | REGRESSION, fixed | green after |
| LmdbNativeKernelRangeTest: singlePatternAdjacencyAggregatePreservesRange x7, groupedSubjectAdjacency... | V5 | REGRESSION fixed (adjacency over exact domain, ungrouped and grouped by the other endpoint) + OUTDATED-TEST for the range counters | green with tests.patch; offering, forced run and results need only fix.patch |
| LmdbNativeKernelRangeTest#exactFullOrderedDomainProducesNativeKeyRange | V5b | OUTDATED-TEST | plan is `ExactDomainDrive(..., access=per-value-index)`, see tests.patch |
| LmdbNativeLeftJoinFilterRewriteTest#topLevelLiteralEqualityDisjunctionFoldsIntoExactProbes | V6 | REGRESSION fixed, but counter is plan-cache dependent (flaky) | see V6 |
| LmdbNativeLeftJoinFilterRewriteTest#boundFilterCompilesAsInnerJoin, nameFilteredTriangleCompilesAsInnerJoin | V7 | OUTDATED-TEST | rewrite moved to optimizer, tests.patch |
| LmdbNativeLeftJoinFilterRewriteTest#triangleSeedsFromExactNameProbes, LmdbNativeQueryExplanationTest#exactDomainDriveSurvivesNullRejectedOptionalJoin | V8 | REGRESSION, NOT fixed: cause is in core (no `optimizer.exactValues` marker on that BSA) | measured |
| LmdbNativeGroupedOptionalStabilityTest#forcedAggregate...[6],[7] (irAggregateParallel*) | V9 | UNKNOWN | see V9 |
| LmdbNativePackedFtreeWitnessTest#originalValuesWitnessOwners..., #packedAggregateOwnsIslandDispatch... | V10 | UNKNOWN (narrowed) | forced packed runs, one-pass telemetry absent |
| LmdbNativePackedFtreeWitnessTest#legacyOrderedValuesDuplicates... x2 | V11 | UNKNOWN / probably OUTDATED-TEST | forced packed runs and returns the right bag |
| LmdbNativeValuesFilterFoldShapesTest#...[5] | V12 | UNKNOWN (baseline red, not changed) | planner leaves `Values(rows=2)` after the exact drive |
| LmdbNativeIrAggregateCompletenessTest#completeAggregate x4 (count-distinct-star-undef) | V13 | UNKNOWN (narrowed) | see V13 |
| LmdbNativePackedMorselsTest | - | already green at my baseline | 37/37 |
| LmdbNativeQueryExplanationTest#exactDomainDriveSurvivesMinus, optimizedExplanationRetains..., optimizedReportsSurviveNested... | - | not in this family (MINUS boundary / lateral / union) | unchanged before/after |
| LmdbNativeScopeAndValuesRegressionTest#externalBindingConflictingWithInlineValuesYieldsNoRows | V14 | UNKNOWN, baseline red, unchanged | see V14 |

## V1 + V2: identity VALUES guard hid the pattern from adjacencyAggregate

Root cause: `LmdbAdjacencyAggregatePlan.ResolvedInput.tryCreate` accepted only `[Extension*] PatternPlan`; the branch's
`NativeValuesFoldPlan` (ValuesInputGuard, folded = Singleton) turned the input into `Join(Guard, Pattern)` (Janino case).
Fix: `ResolvedInput` looks through a Join operand that is a guard whose folded form is the singleton identity and
remembers the guard; `LmdbAdjacencyAggregatePlan.handles(row)` declines at run time when `guard.select(row) != folded`
(request supplies the VALUES name or the slot is bound). Same file: `LmdbNativeSlotOrder.aggregate` got an
`aggregateAtEntry` variant used by `offerCandidates` that resolves guards with `NativeValuesFoldPlan.atRow(plan, row)`
(only for the invocation that owns `row`; explain/preview keeps the declared tree), so `orderedDistinctGroups` is offered.
V2 (`?s ?p ?o FILTER(?p = <p>)`) is a different shape: the planner substitutes the constant into the pattern and keeps
`Filter(sameTerm(?p, <p>))`. `LmdbNativeAggregatePlanner` now drops a sameTerm filter that the pattern's own constant
already satisfies, unless the variable is shared with a sibling join operand or the enclosing frame (that guard was
needed: `LmdbNativeScopeAndValuesRegressionTest#nestedUnionOptionalFiltersUseTheCorrelatedLeftBinding` went wrong-rows
without it, found by the before/after comparison).

## V3: packed ftree refused MultiValuePatternPlan

Root cause: `LmdbNativePackedFtree.Planner.plan` admits only `PatternPlan` children; planner-made finite domains
compile to `MultiValuePatternPlan`. Fix: `MultiJoinPlan.withValueDomainsAsFilters()` rewrites a domain into its
unrestricted `fallback` pattern plus the domain's own `ValueSetFilter` (same relation, same multiplicity: the constants
are distinct); used by the packed planner (`plan`, `rebindForWorker`) and by `LmdbNativeFactorAlgebra` (`nativeRegion`,
`open`) and `LmdbNativeGroupStep.orderedDistinctPlan` (alternative only; the printed plan keeps `ExactDomainDrive`).

## V4: orderedDistinctGroups not offered over a value domain

Same helper: `orderedDistinctPlan` retries the order search on the pattern form
(`LmdbNativeOrderPlanner.valueDomainsAsFilters`) when the declared form is not specialized. Offered as an independent
candidate; the explain text keeps the exact-domain plan (an earlier attempt that normalised inside `best` changed
the printed plan and broke 17 `ValuesFilterFoldShapes` cases; reverted).

## V5: adjacencyAggregate over an exact endpoint domain

Root cause: planner turns `?s ex:score ?score FILTER(?score >= 2)` into the exact stored values of ?score
(`packed-predicate-range-anchor`), the native side compiles that to `MultiValuePatternPlan`
(`ExactDomainDrive`), and `ResolvedInput` did not accept it. Fix in `LmdbAdjacencyAggregatePlan`: accept a
`MultiValuePatternPlan` with a fallback pattern when the constrained slot is the subject or object of a fixed-predicate
pattern; evaluation sums per-value fixed-endpoint fibres (`domainCounts`: ungrouped; `domainGroups`: grouped by the other
endpoint, one run per value). COUNT(DISTINCT other endpoint) is declined (not additive). Pricing: the plan quotes
UNKNOWN work and `withDominates` is empty for it (it is not the metadata summary the domination rule describes; without
this `LmdbNativeQueryExplanationTest#telemetryExplanationCountsExactValuesMatchesConsumedByDirectAggregation`
went red because nestedLoop was structurally eliminated). The old tests pin `RANGE_BOUNDED_EXECUTIONS` and
outgoing-root streaming (the old range mechanism, with a neighbour range residual); the planner has replaced that
mechanism on purpose (packed rule `packed-predicate-range-anchor`), tests.patch corrects the assertions (incoming fibre
per value, `RANGE_BOUNDED_EXECUTIONS` dropped) and skips the adjacency part of the `>,4,0` case, whose range the
planner proves empty (nothing to scan). The grouped case uses `domainGroups` (one incoming run per value, grouped by
subject).

## V6 / V8: optimizer.exactValues fold

`LmdbNativeAggregateValuesCompiler`: a planner-made exact domain joins by term identity over stored representations,
so the FILTER-only `valueProbeSafeId` check (string family) is bypassed for it (`exactFilterRewrite`), except
language-tagged literals. The `FILTER_INTO_PATTERN_PUSHDOWNS` counter is incremented when the folded domain is
string-family safe (numeric domains are not counted, `numericEqualityDisjunctionDoesNotFoldIntoExactProbes` keeps its
meaning). The counter assertion of `topLevelLiteralEqualityDisjunctionFoldsIntoExactProbes` is plan-cache dependent: it
was green in 3 runs (the two full 32-class runs and one 5-class run) and red in 2 runs of smaller selections, so it
must be treated as FLAKY (the counter only moves when the plan is compiled, not when a cached plan is reused).
V8 (`triangleSeedsFromExactNameProbes`, `exactDomainDriveSurvivesNullRejectedOptionalJoin`): measured with a
temporary print: `firstOptimizerExactValuesLeaf` returns null for these joins, the VALUES leaf produced by the planner
for a filter over a null-rejected OPTIONAL carries no `optimizer.exactValues` marker. Fix belongs to core
(`PackedPlanMaterializer.bindingSetAssignment`: the derived-rows flag is not set on that path), not fixable inside
core/sail/lmdb.

## V7

Rewrite is done by `LmdbFilterSimplifierOptimizer`/`LmdbNullRejectingOptionalSupport` before compilation; the native
compiler never sees `Filter(LeftJoin)`. tests.patch asserts the optimized plan contains no `LeftJoin`.

## Open items (UNKNOWN, what was tried)

V9: with the IN list turned into a 2-value domain root the parallel kernel declines `root-too-small`
(`LmdbNativeParallelKernelAggregate:456`, needs 2 keys per worker). Widening the test's IN list to 4 values made
irAggregateParallel "never a candidate" instead (checked, reverted): not understood.
V10/V11: forced packed now runs and returns the correct bag (n=320, c=64 measured for the legacy query), but the
one-pass telemetry (`nativeOnePassPackedRegionsOpenedActual`) is absent because `LmdbNativePackedAlgebraAggregate.onePass`
requires a non-replay-safe plan; the two legacy cases assert a refusal that no longer happens.
V13: the VALUES-only aggregate is executed outside the kernel when forced (`explain` shows the planned plan only, no
decision, counters unchanged); no refusal metric printed at Optimized level, not traced further.
V14: request-bound `?v` conflicting with VALUES: native plan `Values(rows=1) -> Pattern` returns rows where the ordinary
evaluator returns none; baseline red, unchanged.

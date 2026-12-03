# RCA: bounded/budgeted search and seed-ordering cluster (Unified phase 1 working tree vs HEAD 4ab0c09438)

Scope: root-cause analysis only. No file under the repository was edited, formatted, staged or reverted; no Maven
run was made. All experiments ran from copies of the two existing builds (working tree:
`.mvnf/workspaces/phase1-continue-20261109-vqjv/build/...` taken at 21:55, verified against
`qualify-01-core-module/source-after.json`: 663/663 `core/queryalgebra/evaluation/src/main` hashes match; HEAD:
`wt-head/.mvnf/workspaces/head-cf/build/...`) using the classpaths recorded in the surefire XML reports. Scratch
harness sources and logs:
`/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/rca-seed/`
(`src/.../RcaRunTests.java`, `RcaBudgetProbe.java`, `RcaProbe2..14.java`; logs in `wt/*.log`, `head/*.log`).

The brief lists 16 cases; the names enumerate 15 (5 + 3 + 1 + 1 + 1 + 2 + 1 + 1). The parameterized
`rejectedDependentValuesContinuationRetainsLegalIndependentPlans` fails only for `[1]` = `filtered=false`.
All 14 fast cases were reproduced red on the working tree and green on HEAD by invoking the unchanged test
methods reflectively (`wt/run-all.log`, `head/run-all.log`); the kernel case was reproduced by probe.
None of the failing test methods changed (`PackedSearchTest.java` changed elsewhere; the five failing method
bodies are byte-identical to HEAD).

## Root causes found: 3

| Rank | Root cause | Tests | Verdict |
|---|---|---|---|
| RC-1 | Provider callbacks are admitted against the shared search budget by `WorkAdmittedPackedCostSession`, and a refusal is thrown as `PackedProviderWork.Exhausted` out of the whole search | 12 | split: (a) refusal unwinds the search and discards complete costed plans; (b) literal budgets pinned in the old unit. Kernel + infeasible are pure (a). |
| RC-2 | OPTIONAL right side: an isolated (non-contextual) estimate no longer prices bound (per-left-row) evaluation | 2 | (b) |
| RC-3 | Written-order JOIN: a context-free RHS winner no longer prices a dependent RHS whose input the prefix may change | 1 | (b) |

---

## RC-1: provider-callback admission (12 tests)

### The change

* `PackedCostSession.java:222-339` (new `WorkAdmittedPackedCostSession`): `invoke` (line 261-263) and the
  pass-throughs `supportsPhysicalJoinRefinement`, `objectiveScore`, `exactContinuationIdentity`, both
  `realizeEvidenceState`, `detachEvidence` (lines 301-331) each call `work.require(1L)`.
* `PackedCascadesPlanner.java:705-746` (`optimize`): binds `ProviderWorkBinding` to the same `PackedSearchBudget`
  the search charges, pre-charges the session open (707) and one completion unit (713), and wraps the opened
  session in the admitting session (722). `ProviderWorkBinding.require` (831-843) throws `PackedProviderWork.Exhausted`
  whenever `PackedSearchBudget.tryReserve` refuses; that refuses on work exhaustion **and** whenever
  `resourceLimitReached`/`deadlineReached` is latched (`PackedSearchBudget.java:105-122`).
* No search code catches `Exhausted`. It unwinds `PackedIncumbentSearch.build()` to
  `PackedCascadesPlanner.compute` 1118-1128, which keeps only `search.retainedRootWinnerId()` (the memo's current
  root winner), or, if the root group has no winner yet, rethrows to `optimize` 741-746 -> `fallbackFromQuery`
  (canonical written order, NaN price, `optimizer.mandatoryFallbackWorkUnits` set).
* At HEAD there was no admitting wrapper: provider callbacks were never refused, every refusal happened at the
  search's own admission points (`budget.tryConsume()` / `tryReserve(n)`), which `break` out of the kernel loops
  into epilogues that publish the best retained complete state (e.g. `PackedJoinEnumerator.optimizeDense`
  5606-5628 -> `emitRetainedDenseWinner`), after which `build()` continues to cost canonical parents.

### Two distinct effects (verified)

**(i) Unit redefinition — deliberate.** Every callback now costs one unit on the same budget as one search step.
Callbacks per search step are large and dominated by bookkeeping accessors: for the 3-factor fixture an unbounded
run makes 226 callbacks (127 `realizeEvidenceState`, 53 `objectiveScore`, 16 `refineIntermediateJoin`, ...) for
13 search units; for the 9-factor fixture 2,348 callbacks for 121 units (`wt/probe1.log`). Thresholds moved
accordingly (`*/probe3-sweep.log`, `*/probe5*.log`, `*/probe7.log`, `*/probe14.log`):

| fixture | HEAD first complete / passing budget | working tree |
|---|---|---|
| greedy 3-factor (`boundedGreedySeed…`) | complete at 8 (seed wins already at 3-7) | complete at 235 |
| dense 6-factor (`boundedSeedsLeave…`) | complete at 54 (test uses 255) | complete at 1,298 |
| reverse 9-factor (`boundedSearchReaches…`) | complete at 104 (test uses 256) | complete at 2,453 |
| access-enabling seeds (`seedsEveryLate…`, test 23) | all four recipes seeded from 11 | from 920 |
| endpoint seed (`budgetedSeedSearch…`, test 20) | passes only at 20-25 and 40-46 | passes at 7 scattered budgets in 1,125-1,263 |
| star, 24 text orders (`budgetedPlanChoice…`, test 6) | 1 plan only at budgets 3-14 | never 1 plan (1-3,000) |

Below a fixture-dependent threshold (the budget cannot pay for the canonical incumbent's own callbacks) the
working tree returns the evidence-free mandatory fallback (written order, NaN): greedy 1-56, dense 1-131, reverse 1-206, access 1-480, star 1-90. The ExecPlan
records this as intended: line 5761-5764 ("a one-unit request previously opened one provider and made six
uncharged estimate/refinement calls ... A first shared borrowed-work owner now admits the session before opening
and charges opaque compatibility callbacks") and 5745 (stop paths "encode the executable canonical source").

**(ii) Refusal unwinds the search — not deliberate, real behaviour loss.** The ExecPlan itself flags it as an open
defect, line 5767-5769: "the current candidate abort path can discard a complete provider incumbent after later
refusal; preserve a detached, validated incumbent before adjusting those fixture budgets." Evidence:

* `RcaProbe4` (`*/probe4.log`): over every budget, count runs in which the provider had already costed the complete
  optimal order but a different (written-order, dearer) plan was returned. HEAD: 0 / 0 / 0. Working tree: 38
  budgets (greedy, 195-233), 17 (dense, 1,280-1,296), 57 (reverse, 2,391-2,451).
* Kernel fixture (`*/probe9.log`), sweeping only the retained-byte limit: HEAD returns the cost-17 plan with a hash
  child at every limit 16-256 MB; the working tree returns it at 16 MB and >= 70 MB but returns the canonical
  150,001 plan at 32-66 MB (the default 64 MB is in that hole). Retained bytes at the stop are identical
  (54,371,196) in both builds, and the working tree made 831,176 of HEAD's 831,188 callbacks: the last admitted
  callback is an `objectiveScore` inside `continueRetainedRecipeUnderPrefix:7200`; the next one (HEAD #831,177)
  is refused because the byte refusal latched `resourceLimitReached` (`*/probe3-abort-ring.log`). The cost-17
  terminal state already existed (it is found by 16 MB) but the sparse kernel's publishing epilogue never runs.
* Infeasible-continuation fixture (`*/probe10.log`): HEAD returns a priced plan at every limit (8 MB: 1,284,488;
  32 MB: 5,893; 48/64 MB: 1,896.24, equal to the unbounded optimum). The working tree returns the NaN mandatory
  fallback at every limit 8-64 MB (`fallbackMetric=13`). The refusal hits during dense DPhyp enumeration of the join
  region, which `build()` enumerates (line 161) before the parent Projection/QueryRoot canonical incumbents exist,
  so `retainedRootWinnerId()==0` and `compute` rethrows to `fallbackFromQuery`. With 66 MB both builds complete at
  1,896.24.
* Access fixture: at 920-1,500 the working tree has costed all four seeded recipes yet returns a plan costing
  1.62E38 (HEAD at the same seeding stage, budget 23: 2.0E24), `*/probe6.log`.

### Per-test invariant and verdict

| Test | Invariant it protects | Verdict |
|---|---|---|
| `PackedFrontierSubsetKernelContractTest#sparseLongKernelRetainsLocallyLosingPhysicalContinuationNeededBySuffix` | a resource-limited sparse-long search keeps the globally cheap lineage it already found (hash child, cost < 100) | **(a)** RC-1(ii); no pinned number (default 64 MB unchanged) |
| `PackedInfeasibleContinuationTest#rejectedDependentValuesContinuationRetainsLegalIndependentPlans[filtered=false]` | discarding an infeasible alternative leaves a legal, priced plan with the right bag | **(a)** RC-1(ii); the run is memory-limited at both builds; the working tree loses the priced root |
| `PackedJoinOrderedPrefixTest#boundedSearchReachesTheSameCostedWinnerAsUnboundedSearch` (256) | truncation must not discard the cheapest complete costed plan | split: number 256 (b); retention (a) — 57 budgets lose a fully costed optimum |
| `PackedJoinOrderedPrefixTest#boundedSeedsLeaveEnoughBudgetForDensePlanThatBeatsEveryGreedySeed` (255) | greedy seeds must not starve the dense plan | split: 255 (b; HEAD needs 54, the tree 1,298); retention (a) — 17 budgets |
| `PackedJoinOrderedPrefixTest#boundedGreedySeedChoosesCheapestContextualExtension` (3) | the bounded greedy seed picks the cheapest contextual extension (a,c,b; directLookup) | split: 3 (b); retention (a) — 38 budgets |
| `PackedAccessEnablingSeedBudgetTest#seedsEveryLateAccessEnablingRecipeBeforeExhaustiveSearchInEitherInputOrder` (23) | every access-enabling recipe is seeded before exhaustive search, independent of input order | split: 23 (b; seeding order itself is intact, shifted to 920); the `assertSelectedAccessProofs` part is a window pin even at HEAD (false at HEAD for 920-3,000 because cheaper non-recipe plans win); 920-1,500 loss is (a) |
| `PackedSearchTest#budgetedSeedSearchConsidersEveryPotentialEndpointStart` (20) | the reverse-endpoint seed is considered and retained | (b) for 20 (HEAD itself passes only at 20-25 and 40-46 and returns 532,006 at 26-39); retention component inferred (a), not separately proven because HEAD is non-monotone here |
| `PackedSearchTest#contextualBoundedSeedRanksAnchorWithItsFirstExpansion` (10), `#finiteAlternativeReceivesTheBoundedJoinSearchBudgetBeforeItsParentIsEnumerated` (1), `#boundedFiniteFilterSeedKeepsAnchorFirstAndUsesConnectedSuffix` (3), `#boundedCorrelatedSeedAppliesSelectiveAntiJoinBeforeFiniteWeightFanout` (4) | the named seed is costed first and retained under a tiny budget | (b) for the numbers: 1-10 units cannot even pay the session open + completion + canonical leaf callbacks, so the result is the designed evidence-free fallback (all four show the written order). Retention component: same mechanism, inferred, not swept |
| `PackedPlanOrderIndependenceTest#budgetedPlanChoiceMustNotDependOnQueryTextOrder` (6) | budgeted plan choice is independent of text order | **(b)**: budget 6 now yields the designed evidence-free written-order fallback (NaN, incomplete). The invariant was not held at HEAD outside budgets 3-14; see pre-existing defect P-1 |

### Fix specification for RC-1(ii) (production)

Goal: a refused provider admission terminates the *current optional costing attempt*, which is what
`PackedProviderWork.require`'s own Javadoc promises ("terminates the optional provider attempt"), not the search.
Per-callback charging (effect i) stays.

1. **Kernel drivers absorb the refusal at the candidate boundary.** In `PackedJoinEnumerator`, wrap the seed and
   search phase of each kernel driver — `optimizeDense(int,int[],int)` (5474; lines 5494-5608),
   `optimizeSparseLong(int,int[],int)` (8558), `optimizeInternedMultiword(int,int[],int)` (9455),
   `optimizeGreedySeeds` (12066)/`optimizeGreedy`, the inherited-prefix and correlated/relocatable-filter lattice
   drivers — in `try { … } catch (PackedProviderWork.Exhausted refused) { if (budget.isStrategyFailure(refused))
   throw refused; budget.recordExhaustedWorkStop(); }` and fall through to the existing epilogue that emits
   `states.bestStateIds[fullSet]` (`emitRetainedDenseWinner`, 5609-5628, and the sparse/interned equivalents).
   This is the same control flow as the existing `if (!budget.tryConsume()) break denseSearch;`. It is sound because
   a candidate's state is appended only after all of its provider callbacks (`costDenseAppend` 7338: callbacks at
   +25..+125, `states.append` at +189), so the interrupted candidate leaves no partial state; verify the same
   ordering in the sparse/interned append helpers and, where a helper appends earlier, truncate to the pre-call
   state count in the catch. The epilogue reads retained arena state only (HEAD's kernel trace shows no callback
   between the last costing event and `detachEvidence`); keep it provider-free.
2. **Canonical parents are completed through the mandatory-completion path.** Callbacks issued by
   `PackedIncumbentSearch.offerSelectedLogicalImplementation` for a canonical parent whose children already have
   winners must be admitted through `canBeginMandatoryCompletion`/`tryReserveMandatoryCompletion`
   (`PackedSearchBudget` 130-160, whose Javadoc already defines this purpose), not through optional `tryReserve`.
   Route this in `ProviderWorkBinding.tryReserve` (`PackedCascadesPlanner` 814-829) with an explicit completion
   scope, as the existing `completing`/`completionCredit` pair does for extraction. In that scope a latched
   *retained-byte* stop must not refuse deterministic work: drop the `resourceLimitReached` term from the work check
   of `tryReserveMandatoryCompletion`/`canReserveMandatoryCompletion` (bytes stay authoritative at the actual
   reservation in `tryReserveBytes`/`ProviderMemoryBinding.tryReserve`; the work limit stays authoritative). If
   mandatory work is genuinely refused, offer the parent as an unpriced executable fallback over its priced child
   (`totalCost = NaN`, `markUnavailableCostComparison()`) instead of letting `Exhausted` escape `build()`.
3. `compute` 1118-1128 stays as last resort. Also protect `PackedSelectedPlanContextualizer.contextualize`
   (1136): it is outside any catch, so a refusal there discards a complete root (not observed in these tests).

Why this does not undo the intended behaviour: callbacks are still charged and counted; the session-open gate
(707) and the "too small to price -> evidence-free fallback" outcome are untouched; no price is invented (dropped
candidates are never offered; unpriced parents stay NaN with comparison UNAVAILABLE); status flags are unchanged.

Expected effect: kernel and infeasible green with the current fixtures (prediction from the evidence above, not
run). The 10 budget-pinned tests stay red until rewritten (effect i).

### Rewrites for the budget-pinned tests (effect i)

Obsolete assumption in all ten: "one work unit = one search step; provider callbacks are free". Do not raise
the literals to new magic numbers (they encode internal callback multiplicity, e.g. 127 `realizeEvidenceState`
calls for three factors, and will drift with refactors). Assert the surviving invariant over budgets instead:

* Retention (JoinOrderedPrefix x3, AccessEnabling selection part, PackedSearchTest seeds): with an observing cost
  model that records when the decisive candidate has been provider-costed (as each fixture already does, e.g.
  `maximumCostedOptimalPrefix`, `directLookup`, `endBound && !startBound`), sweep budgets from 1 to the first
  EXACT_COMPLETE budget (found by doubling) and assert: once the decisive candidate is fully costed, the selected
  plan is that plan or one with `totalCost() <=` its cost. Red on the tree today (RC-1 ii), green on HEAD for the
  three JoinOrderedPrefix fixtures; for the endpoint fixture HEAD is itself non-monotone (26-39), so gate on seed
  completion, not on the single path event.
* Seeding order (AccessEnabling): let `B*` be the smallest budget at which the written order observes all four
  recipes; assert the reversed order observes the same four at `B*` (holds at both builds: HEAD 11/11, tree
  920/920). Drop `assertSelectedAccessProofs` or replace it with the retention assertion.
* Tiny budgets (finiteAlternative = 1, boundedFiniteFilter = 3, boundedCorrelated = 4, contextualBoundedSeed = 10,
  endpoint = 20, order-independence = 6): if a "budget too small to price" case is wanted, assert the new contract
  instead: `workLimitReached()`, `totalPrice().isEmpty()`, comparison not COMPLETE, executable bag preserved.
* Order independence: assert it only where the comparison is COMPLETE, and see P-1.

---

## RC-2: OPTIONAL right side priced from an isolated estimate (2 tests) — verdict (b)

Tests: `PackedOptionalAlternativesTest#lastOfThreeIndependentBranchesCanBecomeTheFirstByCost`,
`#parsedOptionalWinnerFollowsCostsInBothDirections`. Invariant: OPTIONAL branch reordering follows provider
costs in both directions.

Change: `PackedIncumbentSearch.contextualizeOptionalRight` 1846-1854 returns `UNAVAILABLE_OPTIONAL_CONTEXT` when
no contextual winner for the exact input exists, or when the right winner has no measured contextual rows and
`prefixMayChangeFactorInput` holds; `offerSelectedLogicalImplementation` 815-846 then sets `childCost = NaN`, and
974-982 keeps the total NaN unless an INCLUSIVE provider price covers it. At HEAD (1803-1804) the method returned 0
and the isolated right-winner cost priced the dependent OPTIONAL.

Causal chain (verified, `wt/probe11.log`, `*/probe12.log`): the fixture models use the default
`PackedCostModel.estimate` (`setRows`, never contextual) and express the preference only as a LOCAL
`setLocalPhysicalCost` on the nested LEFT_JOIN. Every dependent OPTIONAL alternative becomes an unranked
(unpriced) candidate; only the independent hash OPTIONALs are priced, all at 171; the tie keeps the written order;
`comparisonCompleteness = UNAVAILABLE_COST`. With the same models but contextual right-side rows when a prefix
exists, the tree selects `d` (cost 16) and follows both directions (`b`->b, `c`->c, cost 20 = HEAD), with
COMPLETE comparison.

Deliberate: ExecPlan 527-538 ("an ordinary OPTIONAL could price unavailable bound work from an isolated child ...
OPTIONAL retains unavailable work separately from an executable fallback, and can select a finite independent
implementation without certifying a complete comparison"). Rewrite: in `costsPreferringOuter` and
`costsPreferringFirstOfThree`, override `estimate` to call `output.setContextualRows(rows, work)` when
`context.prefixRelationCount() > 0` (or give the LEFT_JOIN an INCLUSIVE price); keep both assertions. Add
companion assertions that with isolated-only estimates
`result.decisionSummary().comparisonCompleteness() != COMPLETE` and the bag is preserved. Do not change production.

## RC-3: written-order JOIN priced from a context-free RHS (1 test) — verdict (b)

Test: `PackedExecutableFallbackTierTest#physicallyRefinedWrittenJoinIsACostedCandidate`. Invariant: a written
JOIN with a physical costing event is a COSTED candidate, not an executable-only fallback.

Change: `PackedJoinEnumerator.refineWrittenJoinCandidate` 10499-10507 returns NaN when the RHS winner is
context-free, carries an explicit physical cost, and `prefixMayChangeFactorInput` (10525-10545) holds;
`PackedIncumbentSearch` 914-920 then sets the total to NaN, `physicalJoinCostRefined` stays false and 1007-1016
offers it as an executable fallback (tier 1). HEAD (10460-10466) priced it from the isolated RHS.

Causal chain (verified, `*/probe13.log`): with `PackedSearchBudget(0, …)` no contextual `appendFactor` event can be
admitted, so the only RHS price is the isolated leaf event; HEAD prices 7.0 (tier 0), the tree NaN (tier 1). With
any budget >= 1 both builds make the contextual event and select tier 0 at cost 4.0. Deliberate: ExecPlan
518-524 (unpriced written-order fallback; "the written-order safety check also walks prefix relations and at most
six existing binding masks"). Rewrite: run the search with `new PackedSearchBudget(1L, Long.MAX_VALUE)` (or
unbounded) and keep the COSTED assertion plus `winnerTotalCost == 4.0`; add a separate case asserting that with
budget 0 the written join is tier 1 with NaN cost.

---

## Pre-existing issues seen (not caused by the working tree)

* P-1: in BUDGETED mode a run that reaches EXACT_COMPLETE breaks exact cost ties by text order (equal-estimate
  star, budget 3,000: four orders give four plans at cost 1,124,002 on both builds; EXACT mode gives one plan),
  `*/probe7.log`, RcaProbe8 output. A rewritten order-independence test asserting complete-comparison independence
  will be red on HEAD too; track separately.
* P-2: HEAD's bounded results are non-monotone in the budget for several fixtures (endpoint 26-39 returns 532,006
  after 20-25 returned 21.2; access-proof assertion true at 23, false at 920-3,000). Several pinned budgets were
  window pins at HEAD.

## Risks and interactions

* RC-1(ii) fix changes results of every work- or memory-limited search from "canonical/fallback" to "best retained
  plan". Re-run the working-tree tests that encode current stop behaviour: `PackedPlanningBudgetTest`,
  `PackedPlannerResourceBudgetTest`, `PackedProviderMemoryBindingTest`, `PackedRegionProviderLifecycleTest`,
  `PackedPlanCacheTest` (incomplete results may become priced, which changes publish vs `publishTransient`), the
  continuation assertions calibrated at allowance 55 (ExecPlan 5790-5792), and the access test's
  `tooSmallBudgetKeepsAnExecutableFallbackWithoutPublishingAPartialAnchorSeed` /
  `ordinaryBinaryOrderDoesNotProbeProviderWithoutReservedWork`.
* Fix part 2 (mandatory completion after a byte stop) adds provider callbacks after a memory refusal; a test that
  asserts "no provider work after a memory refusal" would flip. Byte reservations remain refused.
* RC-2/RC-3 need test-only changes; changing production to make them green would reopen the ExecPlan reds 26-36.
* Rewriting the budget tests before fixing RC-1(ii) would turn their retention assertions red, which is correct.
* Optional design point (not required): charging the bookkeeping accessors (`realizeEvidenceState`,
  `objectiveScore`, `supportsPhysicalJoinRefinement`, `exactContinuationIdentity`) makes 85-97% of the
  charge depend on planner-internal call multiplicity (greedy 191/226, dense 34,120/35,748, reverse
  312,865/321,503 unbounded callbacks); charging only estimation callbacks would make budgets
  stable across refactors. This is the owner's call; the ExecPlan wording ("opaque compatibility callbacks")
  covers the current choice.

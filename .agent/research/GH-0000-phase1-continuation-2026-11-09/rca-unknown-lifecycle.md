# RCA: unknown-cost / handle-lifecycle cluster (groups A–E), 2026-11-09

Routine C (investigation only). No file under the repository was edited, formatted, staged or reverted, and no
Maven build ran against the repository tree. Every experiment ran in the scratchpad
`/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/rca/`:

- `wt-classes/` is a byte copy of the qualification workspace's compiled working-tree classes
  (`.mvnf/workspaces/phase1-continue-20261109-vqjv/.../classes`, built 21:48; no working-tree `.java` is newer).
  `cp.txt` and `cp-head.txt` are the exact Surefire classpaths from `qualify-01-core-module` and from
  `counterfactual-head-core-4`.
- `RcaRunner` (JUnit Launcher), `RcaBushy` (planner harness) and the variant tests are under `src/`,
  `runner-src/` and `variant-src/`. Repository test sources were compiled read-only into `tests/`.
- `proto-src/` and `proto-classes/` hold a scratch-only prototype of the A fix. `mutant-src/` holds a
  deliberate mutation that was used to check the discriminating power of the B rewrite.
- `wt-neighbors.txt` and `proto-neighbors.txt` record 552 neighbouring tests, run without and with the prototype.

The scratch runner reproduced exactly the 10 B–E failures and the 8 A failures that the qualification run
reported, so the copied classes match the working tree.

Verdict key: (a) production regression; (b) the test pins an obsolete assumption or approach (rewrite the test).

---

## A. PackedBushyOutputOverlapTest (8 cases): (a) production regression

**Invariant.** For BGPs made of disjoint or mixed components, at every subset width (dense, 17-bit long and
65-relation multiword), the planner returns a priced plan. The plan's result bag is exact, and its root row
estimate is the exact Cartesian or shared-output value (30 or 60).

**What actually happens (verified).** With the default 64 MiB retained-byte limit, these queries exhaust retained
memory during the optional DPhyp/sparse enumeration. This is already true at HEAD: HEAD reports
`INCOMPLETE_RESOURCE_LIMIT` for 6, 17 and mixed-15 relations, yet still returns a priced plan with exact rows
(totalCost 135 / 562 / 1686, rows 30 / 30 / 60). The working tree returns `totalCost=NaN`, the canonical written
order, and default-estimate rows (6.0E16 at 6 relations, 6.0E60 at 17). The failure is not specific to the test
fixture: it already reproduces at 6 relations.

**Causal chain (verified with jdb on the working tree; the stack traces are in the session):**
1. `PackedIncumbentSearch.build()` (line 124) enumerates the single canonical join region *before* the canonical
   child-before-parent incumbent pass (line 155). This order is unchanged from HEAD.
2. The enumeration latches `resourceLimitReached` in `PackedSearchBudget.tryReserveBytes` (line 212). The
   allocation that trips it is `PackedPhysicalMetadataArena.ensureAppendCapacity:819` (12,582,912 bytes requested;
   retainedBytes equals the limit) or `PackedCostingTraceArena.ensureAppendCapacity:1464` in the mixed case.
3. The working-tree change: every provider callback now passes through `WorkAdmittedPackedCostSession`
   (`PackedCostSession.java:263/301/307/…`, `work.require(1L)`), then
   `PackedCascadesPlanner.ProviderWorkBinding.tryReserve:824` (`owner.tryReserve(units)`), then
   `PackedSearchBudget.tryReserve:106`. That method refuses every request once `resourceLimitReached` is set.
   At HEAD, provider callbacks were not metered at all.
4. The next provider callback throws `PackedProviderWork.Exhausted`. For 6 and 17 relations it is the first
   `estimateLeaf` of the canonical incumbent pass (`offerSelectedLogicalImplementation:876` →
   `realizeEvidenceState`). For mixed-15 it is `objectiveScore` inside `optimizeSparseLong`, and it escapes the
   enumeration.
5. `compute()`, at lines 1120–1126, finds `search.retainedRootWinnerId() == 0` and rethrows. `optimize()`, at
   lines 741–745, treats the exception as a typed stop and returns `fallbackFromQuery`, which is the evidence-free
   canonical plan with no price.

A latched *retained-memory* stop is therefore being used as a *work* refusal for provider callbacks. That kills
the mandatory incumbent. Two ExecPlan statements say this must not happen: "Work, deadline and memory refusals are
separately classified" (around line 697), and "Keep a valid incumbent … Exhausting an optimization budget must
preserve that route" (lines 4922–4924). This is a real loss of behaviour, not an obsolete pin: any
provider-costed query whose enumeration overflows the retained-byte budget loses its join order.

**Minimal root-cause fix.**
- In `PackedSearchBudget`, add `boolean tryReserveProviderWork(long units)`. It has the same body as
  `tryReserve(long)` except that it does **not** refuse because of `resourceLimitReached`. It still refuses on
  `deadlineReached`, `unsupportedSemantics` and negative units. It still latches `workLimitReached` when the work
  limit overflows, and still latches `deadlineReached` when a sampled deadline has expired.
- In `PackedCascadesPlanner.ProviderWorkBinding.tryReserve`, at line 824, call `owner.tryReserveProviderWork(units)`.

What stays unchanged:
- `tryReserveBytes`/`canReserveBytes`, `ProviderMemoryBinding.tryReserve`, `tryReserveMandatoryCompletion` and
  `workRefusal`. Retention after the latch is still refused (`RESOURCE_REFUSED`), and the optional search still
  stops through its own `budget.tryReserve`.
- No price is fabricated: unknown prices stay unknown.
- Handles still expire: `requireOwner()` still throws after close.
- Callbacks are still charged against the work limit and the deadline, so the earlier fix for "six uncharged
  calls" holds.

**Verification in scratch.** With the prototype on the classpath:
- `PackedBushyOutputOverlapTest` passes 18/18 (8/18 fail without it).
- The harness reproduces HEAD exactly: 135 / 562 / 1686 with rows 30 / 30 / 60.
- 552 neighbouring tests give identical results with and without the prototype. These are PlanningBudget,
  PhysicalRegion, both PhysicalStrategy classes, PlannerResourceBudget, CostSessionLifecycle, SearchBudget,
  CompletionResourceAdmission, PhysicalCostContract, ScalarWorkDomain, CheckpointInputValidation,
  CacheRecipeOwner, RegionProviderLifecycle and the B–E classes. The only failures, in both runs, are the same 10
  B–E failures.

LMDB suites were not run.

**Alternative, not recommended.** Build the canonical incumbent before the prioritised region enumeration. This
changes search order and plan choices, which conflicts with the phase-1 compatibility contract.

**Second-order note.** If the work limit and a memory stop are both latched, `workRefusal` reports
`RESOURCE_REFUSED` first. That ordering already exists and this fix does not change it.

## B. PackedOperatorComponentRefinementTest (2 cases): (b) obsolete price pin; the invariant survives

**Invariant.** A component-only `refineOperator` estimate (`setComponentRows(2,2)` + `replacesChildWork`) must
not replace the complete OPTIONAL rows and work.

**Cause (verified).** The fixture's right side shares `?shared` with the left side, and the scalar provider has
only isolated estimates. In the working tree:
- `contextualizeOptionalRight` returns `UNAVAILABLE_OPTIONAL_CONTEXT`. The reason is the context-free or
  unmeasured winner plus `prefixMayChangeRightInput`, at `PackedIncumbentSearch:1849/1853`.
- `offerSelectedLogicalImplementation` therefore sets `childCost = NaN` (line 818), and `totalCost = NaN`
  (line 974).

HEAD's 30.0 was left 10 + isolated right 10 + local 10. That pricing (isolated RHS work used as bound-input work)
is what the roadmap deliberately replaced. ExecPlan lines 537–538: "OPTIONAL retains unavailable work separately
from an executable fallback". This is pinned in the working tree by
`PackedPhysicalCostContractTest#isolatedOptionalRightWorkDoesNotCertifyABoundInputPrice`.

`PackedSelectedPlanContextualizer` discards its cost model at both HEAD and the working tree, so the second test's
NaN comes purely from the base build.

The rows assertions (lines 42 and 61) still pass. Replacing 30.0 with NaN would be vacuous: the
unavailable-right guard at line 974 overwrites the total to NaN even when the component estimate is wrongly
accepted.

**Test change (verified green on the working tree, and red under a mutant that accepts component refinement).**
1. Add a fixture `boundOptionalCosts(int componentOperator)`. Its `estimate(...)` returns `setRows(10,10)` when
   `!query.prefixBindsStatementComponent(context, relationId, 0)`. Otherwise it returns
   `setContextualRows(n,n)`, `setInvocations(n)` and `setEvidenceStateId(101)`, with
   `n = max(1, context.prefixRows())`. Its `refineOperator` applies the component estimate only when
   `componentOperator != 0`.
2. `incumbentRejects…`: build a control with `boundOptionalCosts(0)` and a candidate with
   `boundOptionalCosts(LEFT_JOIN)`. Assert that the control total is finite, and that the candidate's rows and
   total equal the control's (20 / 40 here).
3. `selectedContextualizer…`: build with `boundOptionalCosts(0)` and contextualize with
   `boundOptionalCosts(LEFT_JOIN)`. Assert that rows and total are unchanged and finite. Note that the
   contextualizer never consults the model, so this test stays weak.
4. Optionally, document the new contract: with the scalar fixture, rows are 10, the total is NaN, and
   `budget.hasUnavailableCostComparison()` is true.

Do not touch `basePatternCosts`: `rootJoinEnumeration…` depends on it.

## C. PackedWinnerTableTest#unknownMemoryDoesNotAdmitInvalidPricesOrInvalidKnownMemory (4 cases): (b), split

**Invariant.** Unknown (NaN) memory is not a loophole for invalid prices or invalid known memory.

**Cause (verified).** Line 112 offers `total = NaN` with finite startup and comparison values. Since
`PackedWinnerTable.checkCandidate:824` the working tree admits NaN total as an "explicitly unavailable" price.
Such an offer ranks after any priced offer (`candidateIsBetter:619`) and marks the comparison unavailable for the
COSTED tier. This is deliberate: ExecPlan line 627, "Unknown physical objectives now remain unavailable through
winner selection …".

The other rows still throw: ±∞ prices; NaN startup or comparison with a finite total; ±∞ or −1 memory.

**Test change (verified 53/53 green).**
- In the second loop, guard the total-cost `assertThrows` with `if (!Double.isNaN(invalid))`. Keep the startup
  and comparison rows, and keep `assertEquals(0, winners.size())`.
- Add, on a fresh table with a `PackedSearchBudget`, the following checks:
  - An offer with NaN startup, total and comparison is admitted, and `totalCost` is NaN.
  - `budget.hasUnavailableCostComparison()` equals `tier == COSTED`.
  - A priced offer displaces the unpriced one.
  - A later unpriced offer does not displace the priced one.

**Optional hardening (not required).** Require `isNaN(total) ⇒ isNaN(comparison)`. Production already passes NaN
there (`PackedMemo.lifecycleComparisonCost:1837`), but first check the `materializeDecisionTraceCandidate`
lower-bound path.

## D. PackedProviderMemoryBindingTest (2 cases): (b) obsolete handle-revocation signal

**Invariant.** A borrowed memory view retained past its session is revoked and can never reserve against the
planner budget.

**Cause (verified).** At HEAD, `ProviderMemoryBinding.tryReserve` returned `false` once the handle was closed.
In the working tree (`PackedCascadesPlanner.java:1023–1026`) it throws `IllegalStateException("provider memory
handle is closed")`. That matches the working tree's handle-expiry design: the work handle, region factory and
regions all throw, and `PackedProviderWork` documents the throw. The new
`PackedRegionProviderLifecycleTest:138` pins `assertThrows(ISE, borrowedMemory.tryReserve(0))`, so the two tests
contradict each other. `PackedProviderMemoryBindingTest` was missing from the B/C qualification selection (it is
absent from `final-core-green`).

Revocation itself still holds: no reservation happens. Only the false-versus-throw signal is obsolete.

**Test change (verified green).**
- Line 40: `assertThrows(IllegalStateException.class, () -> reserved.memory.tryReserve(1L), "…revoked after close")`.
- Line 60: `assertThrows(IllegalStateException.class, () -> model.memory.tryReserve(1L))`.
- Keep every other assertion.
- Also add a javadoc line on `PackedProviderMemory.tryReserve` stating that a closed borrowed handle throws. Today
  that is only documented on `PackedProviderWork`.

Reverting production to `false` would turn `PackedRegionProviderLifecycleTest` red.

## E. PackedIndependentPhysicalOracleTest (new; 2 cases): (b), split

**Invariant.** Under independently declared typed prices:
- the planner selects the oracle minimum;
- it reports the oracle price;
- it quotes the declared typed work for each priced route;
- it preserves the bag.

**Cause (verified).** The `WRITTEN_ISOLATED` route (the written order costed as the isolated RHS reopened twice)
never reaches `refineIntermediateJoin`. In `PackedJoinEnumerator` (around line 10503), the written-order fallback
returns NaN when the RHS has an explicit physical cost and `prefixMayChangeFactorInput` holds (`?key` is bound by
the prefix). `PackedIncumbentSearch:916` then leaves the written JOIN unpriced.

This is the same deliberate "isolated work cannot price a bound input" rule as in B. The test file dates from
2026-11-07, before the 2026-11-08 change.

With `WRITTEN_ISOLATED` removed, the rest of the test passes:
- EXPENSIVE_SEEKS selects `CONTEXTUAL_SECOND` at 8.0, and EXPENSIVE_SCANS selects `CONTEXTUAL_FIRST` at 18.0.
- Both runs are `EXACT_COMPLETE`, with `comparisonCompleteness = UNAVAILABLE_COST`.

`WRITTEN_ISOLATED` was never the optimum (12 > 8, 32 > 18).

**Test change.**
1. Expect `Set.of(CONTEXTUAL_FIRST, CONTEXTUAL_SECOND)` at line 96.
2. Skip `WRITTEN_ISOLATED` in the `completeQuote` loop, or drop it from `alternatives`. If it is dropped, keep
   only an assertion that it is not cheaper.
3. Add `assertEquals(UNAVAILABLE_COST, result.decisionSummary().comparisonCompleteness())`. This records that the
   written fallback stays unpriced.

## Cross-group risk

- The A fix only changes provider work admission after a retained-memory latch. It does not change B–E: their
  failure sets were identical with and without the prototype. Residual risk: LMDB providers will keep being called,
  within work and deadline limits, after a memory stop. Their memory requests are still refused. The LMDB suites
  were not run.
- "Fixing" B, C, D or E in production instead of in the tests would turn tests that are green today red:
  - Restoring isolated pricing (B, E) breaks `PackedPhysicalCostContractTest` (`isolatedOptionalRightWork…` and
    `unknownOptionalRightWork…`).
  - Rejecting NaN totals (C) breaks the executable-fallback and unpriced-incumbent paths.
  - Returning `false` (D) breaks `PackedRegionProviderLifecycleTest`.

---

## E follow-up: is the unpriced written fallback a duplicate, and what does UNAVAILABLE_COST cost?

All observations come from scratch runs against the copied working-tree classes. The probes are
`RcaOracleAuditTest`, which drives the oracle test's own `SyntheticCosts` through `auditPlanQuality` with
unbounded limits; `RcaCommonJoin`/`RcaCommonOne`; and jdb on `PackedSearchBudget.markUnavailableCostComparison`.
They are stored in the scratchpad `rca/` folder. The raw audit dump is `rca/oracle-audit-nodes.txt`.

### 1. Is the unpriced written fallback physically the same plan as a priced candidate?

It has the same join order and operators, but it does not have the same physical identity. Verified:

- **Root candidates.** For both price sets the root decision has exactly 2 candidates (`rootCandidateCount=2`):
  - the selected contextual candidate, which is priced;
  - the written-order executable fallback, which is unranked, has `est=NaN` and has no `physicalJoinImplementation`.
- **Plan shape.** The written fallback materialises as `Join(SP first, SP second)`. This is the same tree and order
  as CONTEXTUAL_FIRST:
  - Under EXPENSIVE_SCANS the selected plan *is* CONTEXTUAL_FIRST (18.0), so the fallback mirrors the champion.
  - Under EXPENSIVE_SEEKS the selected plan is CONTEXTUAL_SECOND (8.0). CONTEXTUAL_FIRST was priced (34) and reached
    the physical callback, but it is not retained as a root candidate. In that case the fallback mirrors a priced,
    dominated order that is absent from the root decision.
- **Planner identity.** The planner's own `PackedPlanRecipe.PhysicalIdentity` differs:
  - fallback `f7cc70a5ebfc419a` (identical in both runs);
  - CONTEXTUAL_FIRST `33692a66262b2e76`;
  - CONTEXTUAL_SECOND `9e0beceb8e1477c7`.

  Neither Join carries `joinAlgorithmHint` or `hashJoinBuildSide`, so the semantic/execution-control half
  (`PackedPlanRecipe.java:326-391`) is equal. The difference therefore lies in `physicalControlIdentity`
  (`:263-276`), which covers implementation form (logical JOIN_IMPLEMENTATION versus dependent-iteration) and the
  access fields (lookup, index, access mode) of the right-hand side.
- **Per-node annotations differ:**
  - right SP rows/cost: 4/4 in the fallback versus 2/10 contextual;
  - Join costEstimate: 19 versus 2;
  - right SP cost scope: inclusive versus local;
  - `optimizer.physicalJoinImplementation`: only on the priced plan.
- **Runtime.** In the core evaluator, this root join would run as the same nested-loop bind join either way. The
  runtime guards read the *left* argument's estimates, and those are equal (2/2): `JoinQueryEvaluationStep.java:516-523`
  and `:614-620`. In deeper trees the differing Join-level `costEstimate`/`plannedCostWorkRows` would be read by a
  parent's guard. LMDB native selection reads annotated row counts (`LmdbNativeCostVectors.algebraRows:199`).
- **Side observation.** The unpriced fallback still carries finite node annotations
  (`costEstimate=19`, `plannedCostWorkRows=19`). These are worth checking for any case where an unpriced fallback is
  actually *selected*.

### 2. What sets UNAVAILABLE_COST here?

Verified with jdb: exactly one call per planning run. The call chain is `compute:1177` →
`buildOptimizationDecision:1402` → `PackedMemo.planQualityDraft:2584-2587`.

- **What triggers it.** It fires for the root decision-trace candidate with non-finite `candidateCost`/`lowerBound`.
  That candidate is the written JOIN fallback. It is unpriced because:
  - `PackedJoinEnumerator.refineWrittenJoinCandidate` returns NaN (`:10496-10507`) when the right side has an
    explicit physical cost and `prefixMayChangeFactorInput`;
  - `PackedIncumbentSearch:913-920` then leaves it unpriced.
- **What does not trigger it.** There are no hits from the winner-table offer (`PackedWinnerTable:203/237`) or from
  the enumerator's unavailable sites.
- **What follows from the mark:**
  - `buildOptimizationDecision:1403` returns the champion only.
  - `compute:1210-1212` applies `withoutCompleteCostComparison()`.
  - `PackedPlanDecisionSummary.from:141-153` produces `UNAVAILABLE_COST`, `BEST_KNOWN_UNBOUNDED`, and lower bound NaN.

So the comparison is marked merely because an unpriced root candidate exists. Nothing checks whether a priced twin
exists at that point. The only identity dedup, `sameExecutablePlan` at `PackedCascadesPlanner:1426-1430`, runs later
and only over ranked alternatives, and the short-circuit at 1403 means it is never reached.

### 3. Downstream consumers when completeness is UNAVAILABLE_COST

Read from code. HEAD has no comparison-completeness concept, so all of these gates are new in the working tree.

- **`CascadesPlanner.fromPackedResult:101-110` (core).** Provenance becomes `approximate=true`, with the reason
  "…; cost comparison unavailable". The cost vector is still built when a price exists.
- **`PackedCascadesPlanner:400-404` (core).** Stale-plan validation and realized-regret are skipped.
- **`PackedCascadesPlanner:457-464` (core).** The result is published durably only if `exactComplete` and either the
  comparison is complete or the request has an unbounded deadline. Otherwise it is published transiently: the query
  template is kept, there is no plan entry, and the next call replans. Root goals have
  `deadlineNanos = Long.MAX_VALUE` (`OptimizationGoal.root:127-137`), so default LMDB calls still publish.
- **`PackedPlanCache.PlanEntry` (core):**
  - `supportsStaleValidation` (585) is false, so there is no structural or stale reuse after data changes;
  - `reusableFor` (588-597) only matches identical limits with an unbounded deadline;
  - `matchesFamily` (621-625) is false, so there is no cross-invocation or parameter-family reuse.
- **`LmdbPipelinePlanCache.publishDecision:307-314`.** Returns false, so no decision-cache entry and no ranked
  portfolio. Concurrent waiters get `null` and each plan for themselves (`:199-206`). Every later execution misses
  the decision cache. At HEAD this method published unconditionally.
- **`LmdbDetachedPlanRefresh:240-244`.** Refresh throws "no complete cost comparison", and the serving champion is
  retained.
- **`LmdbPlanDecisionCache.observeExecution:1870-1875`.** No family exists, so execution observations (regret and
  champion/challenger feedback) are dropped. Portfolio challengers are also never captured, because of the
  short-circuit at 1403.
- **`LmdbCascadesOptimizer:675`.** Telemetry metric `COST_COMPARISON=UNAVAILABLE_COST`.

### 4. How common is it?

Verified with the core harness `RcaCommonJoin`, using a root goal and default limits:

| Shape | Scalar-only provider | Scalar provider + contextual prices | Explicit physical, leaf only | Explicit physical + contextual |
|---|---|---|---|---|
| Two-pattern join, right side bound by left | COMPLETE | COMPLETE | UNAVAILABLE_COST | UNAVAILABLE_COST |
| Three-pattern chain | COMPLETE | COMPLETE | UNAVAILABLE_COST | UNAVAILABLE_COST |
| Three-pattern star | COMPLETE | COMPLETE | UNAVAILABLE_COST | UNAVAILABLE_COST |
| Disconnected pair (control) | COMPLETE | COMPLETE | COMPLETE | COMPLETE |

- Every run is `EXACT_COMPLETE` with a finite selected price.
- For the explicit-physical cases, jdb shows the same single marker every time: `planQualityDraft:2587` on the
  written fallback.
- Scalar providers stay COMPLETE because the NaN branch at `PackedJoinEnumerator:10496` is gated on
  `hasExplicitPhysicalCost()`. This also means the "isolated work cannot price a bound input" rule currently applies
  to JOIN only for explicit providers, while for OPTIONAL it applies to scalar providers too.

`LmdbPackedCostModel` emits explicit physical costs (`setLocalPhysicalCost`/`setInclusivePhysicalCost`, e.g.
`:508`, `:2365`, `:2906`, `:3169`, `:3303`). The inference is therefore that on LMDB essentially every connected
multi-pattern BGP is UNAVAILABLE_COST, and consequently is never decision-cached and gets no portfolio feedback.

This was not run on an LMDB store. The deciding observation: run one ordinary two-pattern bound query through
`LmdbCascadesOptimizer` (for example `ThemePlanQualityAuditCli` with normal limits), then read
`decisionSummary().comparisonCompleteness()` and the pipeline cache's `entryCount()`.

### 5. Judgement on the rule "a physically identical priced twin means the fallback must not degrade completeness"

**Sound under strict identity.** If "physically identical" means the planner's full
`PhysicalIdentity.sameExecutablePlan`, the rule is sound and is already the codebase's dedup contract. It cannot
report COMPLETE while a distinct alternative is unpriced. The smallest correct implementation:

- In `PackedMemo.planQualityDraft` (`:2584-2587`), stop calling `markUnavailableCostComparison()` for an unranked root
  candidate; record it as unranked instead.
- In `buildOptimizationDecision`, materialise the unranked candidates and run them through the existing
  `sameExecutablePlan` dedup (`:1426-1430`). Only then apply the existing NaN check at `:1431-1434`.

This costs one extract-and-materialise per unranked root candidate in normal planning, where that is currently
done only for audits with unbounded limits. It would **not** change this test or the common shapes, because the
fingerprints differ.

**Unsound under loose identity.** Making it fire here requires "same order and operators", ignoring implementation
form, access path and per-node estimates. That is the candidate-equivalence check the ExecPlan withdrew (lines
518-523): "runtime join guards and LMDB native selection can consume per-node estimates, so the two recipes'
different estimates do not prove identical physical execution". It can report COMPLETE while a genuinely different
runtime plan is unpriced, for example:

- a different right-side access mode or index;
- a deeper Join whose 19-versus-2 `costEstimate` flips a parent guard;
- LMDB native selection reading rows 4 versus 2.

**Recommended direction: fix the source rather than declare equivalence.** When `refineWrittenJoinCandidate`
returns NaN, compose the written JOIN with the enumerator's *exact-input-context* winner for the right-hand group
(`memo.findWinner(rhsGroup, any, 0, inputContextId, 0)`). This is the same pattern `contextualizeOptionalRight`
uses for OPTIONAL. The fallback then becomes a genuinely priced dependent-iteration candidate whose recipe matches
the enumerated one, and the existing dedup or ranking applies honestly.

- It is consistent with "unknown stays unknown", because it uses a real bound-input quote, never isolated work.
- It works when enumeration precedes the incumbent pass, which is the single-region order (`build:124` before
  `:155`). When no such winner exists, the fallback stays unpriced and completeness stays UNAVAILABLE_COST, which is
  correct.
- It touches selection only for unpriced candidates, so it cannot flip a priced winner.

Until that product decision is made, the E rewrite should **not** pin `comparisonCompleteness`. Assert only the
surviving oracle invariant: the selected route and price, the typed quotes for the two contextual routes, the bag,
and `selectedCostInterval().available()`.

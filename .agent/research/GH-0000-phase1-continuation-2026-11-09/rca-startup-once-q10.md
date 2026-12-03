# RCA: SOCIAL_MEDIA q10 `startup-once work must be finite and non-negative` (merged tree, LMDB auto mode)

Read-only analysis. Nothing under the repository or `scratchpad/trees/` was edited. All runs used fresh APFS clones
of `stores/pristine`, wrote only under `measure-auto/rca-q10/`, and put shadow classes ahead of `lib-after1` /
`lib`. Line numbers are in the current working tree (identical to the `lib-after1` build: no main source is newer
than the build, and the stack trace line numbers match).

Artifacts (all under `/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/measure-auto/rca-q10/`):
`run.sh` (single-query runner, `-Dprobe.only=THEME:index`), `shadow-src/v1..v9` (instrumented copies of
`PackedJoinEnumerator.java`), `shadow-src/fixA` (candidate fix), `out/*.log|jsonl` (runs),
`out/q10-cascades-input.txt` (the packed input of q10 as given to Cascades), `compare.py`.

## 1. The bad value and where it comes from

**Value (verified).** `startupOnceWork = NaN` passed by `PackedJoinEnumerator.refinePhysicalJoinCandidate`
10860-10866 to `physicalJoinEstimate.setDependentCostComponents(dependentReopenStartupWork, …)` →
`PackedCostEstimate.setDependentCostComponents` 414 → `dependentDimension` 1902-1906 throws.
`dependentReopenPerInvocationWork` is NaN as well; `dependentReopenFixedWork` is 0.

**Candidate (verified, `out/v3-auto.log`).** Join region root 31 needs the written order (`requiresWrittenSequence`),
so `optimizeRegion` 2065 → `emitSelectedOrder(root, factors)` → `emitReservedOrder` with `contextualGreedy=false` and
`expandEquivalentAccessPaths=true`. The region's factors are
`[1: VALUES ?optName (5 rows) | 20: FILTER(?a!=?c && ?b!=?c){VALUES a..e × FILTER(a!=b, FILTER EXISTS…, a follows b) × b follows c} | 22: FILTER c!=d | 25: FILTER d!=e | 27: e follows a | 29: e name optName]`.
The failing candidate is ordinal 1/6, i.e. prefix `[VALUES ?optName]` with appended factor 20, implementation
`DEPENDENT_ITERATION`. Its inputs: leftRows=5, leftWork=11, rightRows=1.61E11, **rightWork=NaN**,
outputRows=8.07E11, executionPartitions=5.

**How NaN becomes `startupOnceWork` (verified).** `dependentReopenWork` 10934-10973. The right-hand estimate has
neither dependent components nor an explicit physical cost, so the code falls to the final branch.
Line 10968 `Math.min(Math.max(0.0d, fallbackWork), 1.0d)` returns NaN for `fallbackWork = NaN`, because
`Math.max` propagates NaN.

**Origin of `rightWork = NaN`: legitimately unknown (verified).** In `emitReservedOrder`, 10327-10328 set
`factorWork` from the default winner of group 20 (#157). That winner is an unpriced executable fallback: its
total cost is NaN. The provider estimate for factor 20 under the prefix, 10342, returned rows=NaN and work=NaN
(cost event 513, objective NaN), so 10350-10352 kept NaN. The correct outcome for this candidate is therefore
*unpriced*.

**Why it was not treated as unpriced: a stale scratch estimate (verified, `out/v3`, `out/v4`, `out/v5`).**
- `contextualizeDependentFactor` (10359) → `contextualizeEquivalentAccessPaths` 11158-11213 saves the caller's
  `costEstimate` into the single per-instance field `contextualDefaultEstimate` (1874, accessor 1984-1989) at
  11177-11178.
- It then calls `offerContextualSafeFilter` (11200 → 11269ff), which costs the filter's input region on the
  **same enumerator instance** (`optimizeDenseWithInheritedPrefix`/`optimizeWideWithInheritedPrefix` 11320/11325
  → costing helpers → `contextualizeDependentFactor` → `contextualizeEquivalentAccessPaths`).
- Each nested frame overwrites the same save slot. The trace shows about 496 nested entries inside the outer frame;
  the last one saved cost event 2295 (rows 35,937, work 754,680, invocations 1).
- No contextual winner for factor 20 was offered, because the work limit expired inside the nested costing
  (`contextualFactorWorkUnits = 503` of the 512-unit auto budget). The outer frame therefore "restores" at
  11207-11208 from the clobbered slot, so `costEstimate` becomes event 2295 instead of event 513.
- That foreign estimate is then passed as `rightEstimate` at 10459-10463, and it drives three wrong decisions:
  - `unavailableFactorWork` (12800-12815) checks the live event first. Event 2295's objective 754,680 is finite,
    so it returns "available" and never looks at `rightWork = NaN`. This defeats the guard at 10809-10814.
  - `dependentReopenMultiplier` (10975-11006) computes 5 / invocations 1, so `executionPartitions = 5`.
  - `dependentReopenWork` falls through to line 10968, which produces the NaN.

Classification: an **uninitialised/stale scratch estimate reused** (re-entrant aliasing of a save slot) carries a
legitimately unknown NaN past the guard into arithmetic that assumes a finite price. It is not a subtraction, not
an overflow, and not a clamp-ordering bug.

**Are the merged absorb / mandatory-completion paths involved? No (verified).** They are not on the stack, and no
`PackedProviderWork.Exhausted` occurs, because the provider-work limit is unbounded. The nested stop is the ordinary
search `tryConsume` refusal. The merge only made the path reachable:
1. Callbacks no longer consume the 512 search units. Before the merge, auto mode stopped at 38 units.
2. Nested work refusals now return to the outer frame, which then takes the restore branch.

**Older defect?** The single save slot (HEAD lines 10944/10974) and the NaN-unsafe fallback (HEAD 10734) already
exist at HEAD 4ab0c09438. The event-first guard and NaN propagation are phase-1 changes made before the merge. With
HEAD's semantics (unknown saturated to MAX_VALUE) the same stale restore would produce a finite but wrong price
instead of an exception; that is inferred, not run. Pre-merge classes (`lib`), mode budgeted, 17 budgets
(`out/before-*`):
- 262,144-278,000: `BUDGET_EXHAUSTED` at 376 search units; the old refusal aborted the whole search and never
  returned to the outer frame.
- 282,000: 12,466 units.
- ≥286,000: `COMPLETE` (12,705 units).
- No exception in any of them.

Merged build, mode budgeted (`out/after1-b*`):
- 256-2,048: throws.
- 4,096 and 8,192: `BUDGET_EXHAUSTED`, no throw.
- 12,000: exhausted but priced.
- 16,384: `COMPLETE`.

## 2. Why exact mode does not fail (verified)

It is the same path with different inputs. In exact mode `emitReservedOrder` costs (prefix `[?optName]`, factor 20)
108 times, but the nested contextualization completes and offers a contextual winner. So `factorWork` =
3,027,781.9 (finite), `winnerIsDefault=false`, and `contextualizeEquivalentAccessPaths` returns through the memo
lookup at 11172-11175, never using the save slot. Exact q10 still re-enters the save path 3,800 times (7,598 nested
saves, 3,799 restores), but every restored estimate carried the same cost-event id it saved. It was benign by
coincidence; the fixed build produces an identical exact result.

## 3. Other queries one step away (verified, `out/v5-all-*`, `out/v7-all-*`, 182 theme queries × auto and exact)

- **Only SOCIAL_MEDIA q10 uses the re-entrant save path at all.**
  - Auto: 128 outer frames with 254 nested saves; 1 clobbered restore with a different event, the one that throws.
  - Exact: 3,800 outer frames; 0 clobbered restores.
- **Structurally exposed callers** that keep using `costEstimate` after `contextualizeDependentFactor` returns the
  default winner: greedy 5950/6477, dense 7484, sparse 8761/8987, and written/greedy `emitReservedOrder` 10375ff.
  Any query whose appended FILTER factor has an input region containing another FILTER factor connected to the
  prefix can hit this.
- **Guard events with no defect:**
  - The reopen fallback branch (10968) ran 496 times in q10 with finite work, which is harmless.
  - 6 events in 4 queries (HIGHLY_CONNECTED q8, EXPLORATION q6, q9, q11): the live event is unknown while
    `rightWork` is finite, and the guard correctly leaves the candidate unpriced. This is intended behaviour.

## 4. Fix

**(A) Origin, required.** Make the saved caller estimate frame-local in
`PackedJoinEnumerator.contextualizeEquivalentAccessPaths`:
- Replace the shared `contextualDefaultEstimate` save at 11177/11207 with a depth-indexed scratch stack: push a
  `PackedCostEstimate` slot on entry to the save path, copy into it, restore from it, and pop in `finally`, so that
  absorbed stops cannot leak depth.
- Give `refineWrittenJoinCandidate` (10625) its own scratch, so nothing else aliases those frames.

Verified with the shadow build `shadow-src/fixA`:
- q10 auto now plans with `BUDGET_EXHAUSTED`, price UNAVAILABLE, comparison `UNAVAILABLE_COST`,
  `cascadesApplied=true`, and no pipeline fallback.
- The other 181 auto queries are unchanged in completeness, path, price, comparison, root cost and `compactSha`.
- All 182 exact queries are unchanged.

Candidate outcome after the fix: the restored estimate is the factor's own event 513 (objective unknown), so
`unavailableFactorWork` returns true. `refinePhysicalJoinCandidate` then returns NaN and marks the comparison
unavailable. The dependent (prefix, F20) candidate stays unpriced; the independent-hash alternative is still
evaluated.

**(B) Consumption-site contract, recommended but not run.** At 10809-10810 change the condition to
`implementation == DEPENDENT_ITERATION && (!finiteNonNegative(rightWork) || unavailableFactorWork(rightEstimate, rightWork))`.
- `rightWork` is the value that gets multiplied and decomposed, so an event objective cannot stand in for it.
- Keep `unavailableFactorWork`'s event-first rule. Its other callers (5858/6384/7387) check a live estimate whose
  objective replaces a pre-estimate default.

**Tests.**
- **Core, not reproduced.** Synthetic scalar and explicit-physical providers, on both the SPARQL query and the
  exact captured Cascades input (`RcaQ10Core*.java`), never reached the region-31 path or the re-entrant save, so I
  could not produce the bad value without LMDB. A core fixture needs:
  - a region that requires the written order;
  - a prefix P with more rows than priced invocations;
  - an appended FILTER F whose default winner is unpriced and whose provider estimate under P is unknown;
  - inside F's input region, another FILTER factor connected to P, with a finite contextual estimate;
  - a work limit that expires inside F's nested contextualization.

  Then assert: no IAE, (P, F) dependent candidate unpriced, comparison `UNAVAILABLE_COST`. Build it white-box in
  package `…cascades.packed` like `PackedJoinOrderedPrefixTest`. The detector to validate the fixture is "restored
  event id ≠ saved event id" (shadow v5).
- **End-to-end.** `LmdbSocialDefaultSourceAccessIT#q10DefaultSourceAccessIncludesClonedExistsProbes` already plans
  q10 in auto mode but only checks result bags, which the pipeline fallback satisfies. For auto, add: root
  `optimizer.cascadesApplied == true` and `optimizer.cascadesFallback` absent. Today the reason is
  `IllegalArgumentException: startup-once work must be finite and non-negative`. Alternatively use
  `run.sh after1 none … SOCIAL_MEDIA:10`.

## 5. Second defects on the path

1. **(B) above.** `unavailableFactorWork` at the consumption site trusts estimate metadata over the work it is
   handed. Verified only together with the stale estimate.
2. **Unreserved nested work (verified).** The written-sequence emission reserves `factors.length − 1` = 5 units but
   `expandEquivalentAccessPaths=true` spent 503 of 512 units in one nested contextualization. The comment at
   10367-10373 says seeds must not do this; in bounded mode one mandatory candidate starves the rest of the search.
   This is a quality issue, not a correctness one.
3. **Clamp in the reopen fallback (inferred, not exercised).** `dependentReopenWork` 10968-10969 also silently
   clamps a negative `fallbackWork` to a zero price. Its precondition (finite, non-negative) should hold at the
   callers ((B) does that for this caller) or fail as an invariant violation rather than produce a number.

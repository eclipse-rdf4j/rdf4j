# Restore full native query execution in the LMDB store while keeping exact row-origin facts

This ExecPlan is a living document. Follow `.agent/PLANS.md`; keep Progress, Surprises & Discoveries, Decision Log
and Outcomes & Retrospective current. Branch `GH-0000-lmdb-predicate-guarantees`; label `GH-0000` (no issue number).

## Purpose / Big Picture

On `main`, the LMDB store's native query engine compiles the whole WHERE body of a query into one native plan. On
this branch many queries with OPTIONAL, UNION, FILTER, BIND, VALUES, GRAPH, subqueries or SERVICE are instead run
by the ordinary (generic) evaluator over single native statement patterns. They return the same rows but run 1.6×
to 6.7× slower, and the tests inherited from `main` that force or expect a native strategy fail. After this work,
every query shape that `main` runs natively runs natively here too, and each returned row still carries exactly the
origin facts the ordinary evaluator would have produced. It is visible as: the tests that are green on `main` are
green here, the origin contract tests stay green, and the executed plan of the affected queries shows
`SealedProjection(...)` instead of an ordinary operator over native leaves.

## Progress

- [x] (2026-11-18) Diagnosed the 104 forced-strategy reds: 77 are the boundary, 27 are not
  (`.agent/research/GH-0000-phase1-continuation-2026-11-09/postmerge-2026-11-17/forced-declines.md`).
- [x] (2026-11-18) COALESCE admitted in a computed BIND (working tree, uncommitted; see
  `.agent/designs/GH-0000-computed-bind-under-sealed-projection-2026-11-18.md`, "COALESCE increment").
- [x] (2026-11-18) Owner decision on the row contract recorded (Decision Log).
- [x] (2026-11-18 23:20) M0 baseline and target list: 128 classes (those holding this branch's red cases and
  existing on main) run on a private copy of `1acc280c48`: 2,472 cases, 2,470 green, 1 red
  (`LmdbNativeIndexedCountParityTest` initialisation), 1 skipped. Target list = 444 cases red here and green on
  main (`main-baseline-2026-11-18/target_list.tsv`). Attribution run with the boundary switched off on the private
  branch copy (`target_list_cause.tsv`): 166 turn green, 278 stay red.
- [ ] M0 remainder: executed plan on main and here for the 278 non-boundary cases (done per family in M5).
- [x] (2026-11-19 06:40) M1 refusal reasons: `NativeSealedProjection.Refusal` (enum) and a first-refusal collector
      threaded through `tryCompile`, `plainBody`, `PhysicalProof.create` and `completeRows`; published as the planned
      explain metric `nativeSealedProjectionRefusal` (`REASON` or `REASON:Class`). Test
      `NativeSealedProjectionRefusalReasonTest` red 5/6 before, green 6/6 after (evidence under
      `.agent/research/GH-0000-phase1-continuation-2026-11-09/native-exact-origin/`). The collect-all mode was
      replaced by the shape matrix below, which measures payoff directly.
- [x] (2026-11-19 06:45) Shape matrix `NativeSealedShapeMatrixTest` (87 shapes): per shape the bag, every row's
      origin facts and the key sequence equal the ordinary evaluator's; the fixture
      `src/test/resources/lmdb-native/sealed-shape-matrix.tsv` pins the route (native / sealed / refused + reason).
      First census: 19 native, 14 sealed, 51 refused (20 of them `NODE_CLASS:Filter`).
- [x] (2026-11-19 07:05) Existing origin-facts bug found by the matrix and fixed: a function-call FILTER over a
      pattern join published rows with no local names (see Surprises).
- [x] (2026-11-19 07:15) M3 FILTER: a `Filter` node passes its argument's rows through (value expression without
      a tuple expression, complete read set, every read name possible in its own argument); physically a
      `FilterPlan` anywhere, `MultiJoinPlan.filters` and a pattern key range are admitted when the body has a
      logical filter.
- [x] (2026-11-19 07:25) M3 keys and constants: with a real dictionary (canonical IRI encoding and canonical
      language tags) an object-only join key, a literal constant and a planner-resolved constant `Var` subclass are
      admitted (both routes compare stored values by id).
- [x] (2026-11-19 08:15) M3 EXISTS / NOT EXISTS in a FILTER: the pattern is proved as its own closed body (group
      scope at its root admitted, correlated with the row's possible names, no assignment inside).
- [x] (2026-11-19 08:45) M2+M3 local rules: `alwaysLocal` replaced by per-target witness rules. A computed BIND
      target (and every VALUES column) is a local name on a row where it is bound or where every slot of one witness
      mask is bound; mask 0 = every row. A rule under an OPTIONAL right arm or one UNION arm is guarded by a variable
      that arm always binds and the other operand never does (refusal `NO_BRANCH_WITNESS` when there is none; a target
      both UNION arms compute needs none). Witness names are added to the demand projection. Computed BIND admits any
      value expression; the physical proof admits the planner's three computed-copy forms (inline id, interned value,
      semantic row evaluator).
- [x] (2026-11-19 09:10) M3 VALUES (`BindingSetAssignment` with plain repeatable rows, physical `ValuesPlan`) and
      `EmptySet`.
- [x] (2026-11-19 09:40) M3 MINUS (`Difference`, physical `MinusPlan` or anti-join filter; right operand proved as
      its own closed body, not correlated).
      Matrix after these: 105 shapes, 61 sealed, 20 native, 23 refused; differential 105/105 green. The route is
      pinned per shape; the reason column is documentation (the planner reaches some refusals by more than one
      rewrite). The fixture waits for `LmdbTestUtil.awaitBackgroundMaintenance` so statistics are published.
- [x] (2026-11-19 09:15) Whole-module run W1 on a frozen snapshot (M1, pinned-function fix, FILTER, keys), 21,291
      cases under heavy load: 25 red-to-green, 36 green-to-red. Reruns at low load against an unmodified worktree
      on the same day show the 36 are load or pre-existing flakiness (the filter-feedback classes vary between 3 and
      18 reds per run on the unmodified tree) except one deterministic case,
      `LmdbNativeFilterAttemptCompletionTest#actualCompiledContradictoryStoredEntryReachesARealEmptyInputEof`: it fed
      a raw untracked pre-bound row to a compiled step and ran natively only because of the origin bug; corrected to
      enter as `BindingSetOrigin.requestInput` (class 196/196). Evidence: `native-exact-origin/W1-whole-module-flips.txt`.
- [x] (2026-11-19 09:50) M5 first batch merged from the agents (all reviewed; run I1 on the integration worktree:
      98 red-to-green in 60 classes, no attributable green-to-red):
      WP-A `LmdbNativeAggregatePatternCompiler.scanEstimate` (a probed pattern's standalone rows come from
      `plannedContextGlobalRows`, not the all-invocations result size: hash joins were priced as large as the join
      output); WP-B `NativeContextSelection` guarded selectors (fused `GRAPH ?g` plans were discarded) and removal
      of the pre-selector serial-dispatch blocks in `LmdbNativeGroupStep` that main's selector rewrite had already
      removed; WP-E `FilterCursor.next` null row; outdated-test corrections from WP-B, WP-D and WP-E.
      NOT merged: the WP-E change to `ScopedUnionFilterStoreTest` (see Surprises: it is a real wrong-rows
      regression, not an outdated test).
- [x] (2026-11-19 10:00) M3 sub-select units (DISTINCT / ORDER / slice over a Projection: own variables, closed
      leaf `NativeSubqueryPlan`, `RowDistinctPlan`), general property paths (closures of sequences and of mixed
      directions; plain default-graph steps only) and GRAPH (constant graph pattern, `Graph` node as closed leaf
      `NativeGraphPlan`, lowered GRAPH patterns with an inherited context binding).
- [x] (2026-11-19 10:00-11:30) Whole-module run W2 on a frozen snapshot: 21,328 cases, 175 red-to-green, 22
      green-to-red. The 22: timing-flaky classes (same-day rerun on an unmodified worktree), plus two real findings,
      both fixed afterwards: `LmdbNativeContextSelectionContractTest` (wrong rows for a zero-length path with variable
      endpoints and for path steps with their own graph scope: both refused again) and
      `LmdbNativePackedAlgebraTest` (a forced packed strategy on a GRAPH union that is now one plan: the query moved to
      an unforced test). Target list after W2: 165 of 444 green. Evidence: `native-exact-origin/W2-whole-module-flips.txt`.
- [x] (2026-11-19 11:40) Aggregate sub-selects (`Group` under the unit's Projection; closed leaf or
      `NativeKeyedSubqueryJoinPlan`): a group key or aggregate result is local exactly where bound.
- [x] (2026-11-19 11:50) Group scope flags are free on the locally checked node classes (pattern, FILTER, UNION,
      Join, OPTIONAL, Extension, VALUES); `SingletonSet`.
- [x] (2026-11-19 12:00) The sealed copy's nodes are bound to their originals (`NativeGraphFusion.linkLogicalOrigins`),
      so an inner operator's executed path, decisions and runtime metrics show on the explained node (keyed sub-query
      join and type-matrix tests went green on this alone).
- [x] (2026-11-19 11:00-12:15) M5 second batch merged: core `PackedPlanMaterializer` marks planner-derived finite
      VALUES as exact values (`optimizer.exactValues`), so the native engine folds them into exact per-value probes
      again; core `BindingSetAssignmentQueryEvaluationStep` treats a caller-supplied value kept as a parameter like a
      mapped binding (a conflicting VALUES row is dropped, an UNDEF cell keeps the supplied value); wave-2 agents:
      aggregate demands rebound onto the `GroupElem`s the planner rebuilt, sub-select snapshot and group-input
      compile (`wpF2-fix.patch`), row-step cancellation order (`wpG-rowstep.patch`), storage (`wpH2-fix.patch`:
      `store.properties` no longer rewritten on open without a witness, context count from metadata, query result
      cache stores native rows again, no large-literal copy in cleanup, two `TxnManager` reader fixes), advisory
      forcing for interior leaves under the boundary (`wpX-forced.patch`).
- [x] (2026-11-19 12:45-14:16) Whole-module run W3: 21,344 cases, 235 red-to-green, 117 green-to-red. 76 of the
      117 were one cluster (domain qualification tests) broken by the merged storage change to
      `RdfTermDomainQualification.withdraw`; reverted (`LmdbBackupMetadataTest` and
      `LmdbLegacyPreparedBulkCompatibilityTest` stay open). After the revert a rerun of all 30 flipped classes left
      18, of which 2 causes were real and fixed: a body with an extension function or query-scope state is no longer
      sealed or part of a BGP proof (`EVALUATION_SCOPED`; `LmdbContextFunctionPlanReuseTest`), and the merged
      result-cache change was backed out because the cache has no guard for non-repeatable functions (its three
      `LmdbQueryResultCacheTest` cases stay open). The VALUES-versus-caller-value change (core and native) was
      reverted as well: main's `LmdbNativeScopedUnionValuesTest` requires VALUES to own a name against a caller value
      after a scope-marked UNION, so the simple conflict rule is wrong; the one case stays open with this analysis.
      Evidence: `native-exact-origin/W3-whole-module-flips.txt`. Target list after W3: 222 of 444 green.
- [x] (2026-11-19 14:30) Third-wave agent fixes merged: native specialists accept the planner's VALUES shapes
      (`wave3-values-fix.patch`: adjacency aggregate over a value domain and through an identity VALUES guard, packed
      algebra and ordered search take a value domain as a filter, a redundant `sameTerm` filter over a substituted
      constant is dropped, exact-values fold for non-string values); `LmdbNativeKernelRangeTest` 9/9 with corrected
      counters. A constant BIND needs no witness.
- [x] (2026-11-19 14:52) Cost census on the current tree (`native-exact-origin/cost-census-2026-11-19.tsv`, medians
      against the saved boundary-on / boundary-off figures of 2026-11-16): 14 of 17 shapes sealed; OPTIONAL with a
      condition 1490 -> 320 ms (off 313), nested sub-select 1320 -> 508 (off 939), nested count 858 -> 649 (off
      1699), BIND computed 436 -> 271 (off 266), NOT EXISTS 329 -> 212 (off 222), MINUS 294 -> 208 (off 222).
      Still above the off figure: ORDER BY + LIMIT above a BIND 88 ms (off 26, before 170): the sort runs above
      the sealed rows instead of as a native top-k.
- [x] (2026-11-19 16:00) Whole-module run W4 on the frozen snapshot: 21,345 cases, 20,584 green, 702 red (post-merge
      baseline 919), 248 red-to-green, 31 green-to-red; target list 237 of 444 green. Evidence:
      `native-exact-origin/W4-whole-module-flips.txt`, `target_list_after_W4.tsv`.
- [x] (2026-11-19 17:10) The 31 green-to-red cases of W4 were rerun on the snapshot and on the unmodified worktree.
      Three causes were real and are fixed:
      (1) two proof checks pinned function calls in the caller's tree (`LmdbNativeAggregateFilterCompiler.isRepeatable`
      is `isRepeatable(pinFunctions(node))`, an in-place rewrite), so a later ORDER BY key lost its volatile comparison
      boundary (`NativeOrderComparatorExceptionBoundaryTest#directPrecompile...`); the sealed proof now classifies a
      pinned copy (`GenericSubplanDescriptor.create(expr).repeatable()`);
      (2) the plain-pattern proof (`NativeBGPOrigin.valueOnlyCondition`) refused volatile and extension functions, which
      sent a FILTER over a pattern join to the semantic route (`LmdbNativeFilterOutcomeCompositionTest` 3,
      `LmdbNativeScalarFilterTelemetryTest` 2, `LmdbNativeAliasJoinEncounterOrderTest` 2); the guard is removed there
      (the native filter evaluates per row in every evaluation; `LmdbContextFunctionPlanReuseTest` stays green) and
      kept for the sealed projection;
      (3) the GRAPH alias guard of wave 1 made a fused variable-GRAPH pattern selectable through a thread-local that
      does not reach a worker's or a LATERAL scope's later compile, and it covered a nested unit that receives the
      selector through its frame, where no guard step exists (`LmdbNativeIrAggregateParallelTest#lateralLexical...`:
      "native lexical boundary has no worker construction recipe"; also 2,400 per-row generic fallbacks on the
      coordinator). Now a nested unit whose frame supplies a guarded selector declines and the fusing level compiles
      its semantic alternative; worker and LATERAL recipes capture the guard (`NativeContextSelection.Guard`).
      Not regressions (red or flaky on the unmodified worktree too, or order-dependent): `LmdbNativeFactorizedRangeParityTest`
      (the planner turns the range into a finite VALUES depending on statistics state),
      `TripleStoreRetirementNativeFailureTest`, `LmdbBlankNodePreCacheReservationTest`, `LmdbNativeParallelAdmissionTest`,
      the estimator-publication and filter-feedback classes.
- [x] (2026-11-19 17:25) Refusal census of the remaining red target classes (print of `recordSealedRefusal` per test
      case; `native-exact-origin/refusal-census-after-W4.txt`): of 154 red cases sampled, 96 have no sealed refusal at
      all (their cause is not the boundary). Refusals: zero-length path with two variable endpoints 9, other path
      shapes 9, `EVALUATION_SCOPED` 8, scope-marked MINUS 7, `PLAN_NODE_CLASS:Carrier` 6, the rest 1-5 each.
- [x] (2026-11-19 17:30) Nested closures sealed (`generalPathDomain` proves its steps under the dictionary rules, so
      a step may itself be a closure; a GRAPH node among the steps is refused): four matrix shapes (red first),
      `LmdbNativeGeneralPathTest` 8 -> 5 red. A group flag on MINUS is scope-free like on the other node classes: two
      matrix shapes (red first: `SCOPE_CHANGE:Difference`); `LmdbNativeInnerJoinSweepTest` now seals and stops at
      its next blocker (forced `batch` declines with `cursor-unavailable`). Matrix 146 shapes: 98 sealed, 22 native,
      26 ordinary.
- [x] (2026-11-19 17:20) `LmdbSailStoreVirtualThreadTest` (6 target cases): the extra native `begin` was the
      post-ready maintenance thread publishing deferred term domains (`TripleStore.publishDeferredRdfTermDomains`)
      after `init()`; the test now waits for background maintenance before it clears its event list. 9/9 green.
- [x] (2026-11-19 17:45) Zero-length paths with two variable endpoints sealed for plain default-graph steps:
      `?s :l* ?o` (single-direction closure) and `?s :l? ?o` (the parser's `Distinct(Projection(Union(ZeroLengthPath,
      step)))`, new node rule `zeroLengthDomain`, plan leaf `ZeroLengthPathPlan` without a context set). The wrong
      rows of the first attempt came from steps with their own graph scope, which stay refused
      (`LmdbNativeContextSelectionContractTest` green). `LmdbNativeZeroLengthNodeIdsReadinessTest` 3,
      `LmdbNativeZeroLengthNodeIdsTest` 2 and `LmdbNativePropertyPathTest` 1 turned green; no flip in 19 path classes.
      Matrix 149 shapes.
- [x] (2026-11-19 18:20) Whole-module run W5 (regression fixes, before the path and MINUS rules): 21,345 cases,
      20,592 green, 694 red, 246 red-to-green and 21 green-to-red against the post-merge table. The green-to-red cases
      are the timing families (filter-feedback admission, estimator publication, ingestion, close, retirement) under
      four concurrent test JVMs; the three plan-cache classes among them (`LmdbBlankNodePreCacheReservationTest`,
      `LmdbBuiltinValueCacheAdmissionTest`, `LmdbCurrentAliasCacheIdentityTest`) were rerun three times on the
      snapshot and on the unmodified worktree: 1-2 and 2-3 failures per run, so they are flaky on both.
      Evidence: `native-exact-origin/W5-whole-module-flips.txt`.
- [x] (2026-11-19 19:05) Whole-module run W6 on a snapshot of the final state: 21,355 cases, 20,623 green, 673 red
      (post-merge 919), 263 red-to-green, 17 green-to-red; target list 250 of 444 green
      (`native-exact-origin/W6-whole-module-flips.txt`, `target_list_after_W6.tsv`). The green-to-red cases and five
      target cases that turned red were rerun twice on the snapshot and on the unmodified worktree
      (`LmdbNativePrefixRangeParityTest`, `LmdbNativeDomainRootHashQuoteTest`, `LmdbNativeParallelHashProbeOpenQuoteTest`,
      `LmdbValueResolutionScopeTest`, `LmdbNativeKernelRowsPrimaryContractTest`, `LmdbNativeParallelQueryScopeTest`,
      `LmdbResourceDatasetCompositionTest`, `LmdbStoreConnectionAdjacencyBatchTest`): the unmodified worktree is as red
      or redder in every class (16-17 failures against 11-12), so none is a regression of this work.
- [x] (2026-11-19 19:15) Cost census on the final state (`native-exact-origin/cost-census-final-2026-11-19.tsv`; median
      ms, boundary before this plan / boundary off / now): all 15 boundary shapes are sealed. OPTIONAL with a condition
      1490 / 313 / 345; nested sub-select 1320 / 939 / 533; nested count 858 / 1699 / 664; BIND computed 436 / 266 /
      259; UNION with BIND 560 / 452 / 486; DISTINCT sub-select 345 / 195 / 236; MINUS 294 / 222 / 217; NOT EXISTS
      329 / 222 / 224; ORDER BY + LIMIT above a BIND 170 / 26 / 103 (the sort still runs above the sealed rows).
- [x] (2026-11-19 night) SERVICE, owner decision B: core rule `BindingSetOrigin.externalRow` / `ExternalInput`
      (per-row and batched route), sealed SERVICE island, plan-catalog constants admitted, resolved-constant path
      predicate. `LmdbNativeServiceQueryCompletenessTest` 40 red -> 2 (`now-shared-across-boundary`). Matrix 180 tests.
      Whole-module run W7 was stopped by the owner at 16 of 40 batches; verification since then is targeted only.
- [x] (2026-11-20) Performance against main with direct adjacency and the native engine on (owner goal: every query as
      fast or faster). Harness and numbers: `native-exact-origin/perf/` (`ZzPerfCensusTest.java.txt`, 46 shapes,
      `perfrun.sh`, `summary-2026-11-20.tsv`; main = the M0 copy `main-1acc280c48`). Without a time limit plain joins,
      scans, UNION and most aggregates are within 5% of main. Fixed: shared row facts in `RowProjection.project`;
      the per-row thread-local attach in `SyntheticValueSource.attachEvaluation` (per-thread cell); tuple facts of a
      fallback descriptor computed on first use; the plan cache's retained-memory accounting once per request instead
      of three times; the sort stage's per-row blank-node label bookkeeping skipped while the allocation scope tracks
      no solution (`BlankNodeAllocationScope.tracksSolutions`). ORDER BY + LIMIT over a BIND 3.2x -> 1.65x, `+` path
      from a constant 4.3x -> 1.25x, nested count 2.0x -> 1.15x, small queries about 2x -> 1.2-1.5x.
- [x] (2026-11-20) ORDER BY over projected variables, and the slice above it, run inside the sealed row step by
      default with the ordinary tie order (Decision Log).
- [ ] Performance still open (best of two branch runs against main): small queries 1.2-1.5x (about +0.1 ms: plan
      compile 3x main, plan-cache key encoding and plan copy); sealed OPTIONAL / MINUS / EXISTS 1.1-1.2x; per-row
      deadline check when a query has a time limit (upstream code, 4 clock reads and two thread-local scopes per
      row); row-heavy shapes (two-pattern join, plain scan, BIND over a join; 120,000 result rows) are 1.03x: the
      connection's per-`hasNext`/`next` read scope (`LmdbStoreConnection.executeObservedRead`, 2,652 vs 49 samples,
      plus its thread-locals) and `ValueStore.publishCanonicalValue`; a range filter measured 6 or 113 ms once, cause
      not found. Per query, this branch spends about 1.4 ms where main spends 0.55 ms on the measured one-pattern
      shape (plan-cache key and context, sealed compile, fallback prepare): `perf/per-row-bind-2026-11-21.txt`.
- [x] 2026-11-21: ORDER BY + LIMIT over a BIND 1.22x -> parity with main (28.3 / 28.6 vs 29.1 / 27.9 ms median,
      best 26.7 vs 27.0). Three behaviour-neutral edits: the cancellation poll is a loop over the ancestors instead
      of a recursive walk (the chain is 5 deep here, 3 on main); integer `+ - *` on operands of at most 18 digits
      runs in 64 bits; the three per-row explain counters of an uncached expression resolve their node once.
      Evidence `per-row-bind-evidence.txt` (pre/post green, 9 mutations caught, two equivalence runs).
- [x] 2026-11-21: ORDER BY + LIMIT over a join no longer depends on which root scan the arbiter picks: lazy top-K
      (`NativeLazyTopK`) plus root scans pinned to the structural preference. 38.0-39.3 ms in 4 of 4 runs, main 37.2.
- [ ] M3 not done, with reason: ORDER BY below the projection (the row step's own sort gave different rows;
      reverted; the cause is now known: the ordinary tie order over the full pre-projection row, see the 2026-11-20
      decision, so this can be retried with that tie order); request bindings / tracked frames (M4: the ordinary evaluator keeps or drops a retained parameter per
      branch; not modelled); SERVICE (open owner decision, see Decision Log).
- [ ] M5 open list: see "Open causes" at the end of Artifacts.
- [x] M2 done as local witness rules (above); the two proofs stay in one class with one rule per node class.
- [ ] M3 shape slices in payoff order.
- [ ] M4 entry gates.
- [ ] M5 native gaps that are not the boundary.
- [ ] M6 exit comparisons and benchmarks.

## Surprises & Discoveries

- Observation: first-refusal counts overstate what one extension fixes.
  Evidence: 10 of the 77 boundary cases refuse first on a BIND expression; admitting COALESCE turned 2 green, the
  other 8 have further blockers (non-variable ORDER BY keys 3, function calls 4, volatile function 1).
- Observation: nothing above the Sail entry point reads origin facts of top-level rows; production readers are in
  `core/queryalgebra/evaluation` (28 files), `core/sail/lmdb` (19) and `SailSourceConnection` (which marks request
  bindings on entry). The owner nevertheless requires exact facts on top-level rows.
- Observation: the boundary protects 357 test cases and breaks 213 (census of 2026-11-17,
  `triage-families/a3-boundary-census`): of the 357, 234 compare origin facts only, 100 pin shape or lifecycle, 18
  are wrong results with the boundary off (request-parameter bindings dropped 5, tie order 12, lateral 1).

- Observation: the boundary explains only 166 of the 444 tests that are green on main and red here; 278 stay red
  with the boundary off. By group (boundary-off green / still red): native route 49/100, forced strategy 72/29,
  boundary admission 19/14, cost quotes 1/32, planner 9/25, storage 2/25, exception 5/13, rows differ 3/11,
  binding-name order 0/12, timing 6/12, feedback 0/3, harness 0/2. M5 is therefore the larger part of the work.
  Evidence: `main-baseline-2026-11-18/target_list_cause.tsv` (one run per state; flaky cases not yet separated).

- Observation (2026-11-19): native compilation rewrites `FunctionCall` nodes in place into a pinned subclass.
  `TupleExprs.conditionBindingDomain` treats any subclass as unknown, so `NativeBGPOrigin.of` answered differently
  before and after compilation. `NativeExactOriginStep` recomputed the proof in its constructor (after compiling)
  and silently became an EMPTY-kind leaf, and `LmdbNativeRowStep` computed its projection frame after planning: rows
  of `?s :n ?n FILTER(STRSTARTS(STR(?n), "name"))` came out untracked with no local names.
  Fix: `NativeBGPOrigin.valueOnlyCondition` uses the model's function-argument read set
  (`FilterBindingScope.conditionBindingReads`), and the exact-origin admission proof is taken once, before the
  compile (`NativeExactOriginStep.Admission`). Evidence: `native-exact-origin/pinned-function-origin-pre-fix-red.txt`
  (3 shapes red), `...-post-fix-green.txt` (87/87).
- Observation (2026-11-19): five agents plus my own runs drove the load average to about 100 on 16 cores; each
  Maven run then takes 3-10 minutes. Keep at most three test JVMs running at once.

- Observation (2026-11-19): correlated `FILTER EXISTS { SELECT ?z WHERE { ... FILTER(?x = 1) } }` returns no row
  on this branch in both the Memory store and LMDB, where main (GH-6189 "Preserve correlated inputs") returns the
  correlated rows. `ScopedUnionFilterStoreTest` (4 cases) pins main's behaviour. This is a wrong-rows regression in
  `core/queryalgebra/evaluation`, to be fixed there; the test is not changed.
- Observation (2026-11-19): `?s p ?v . VALUES ?v { match }` with the request binding `v = wrong` returns a row on
  this branch (expected none): the planner puts VALUES first and nothing checks the request value against it
  (`LmdbNativeScopeAndValuesRegressionTest#externalBindingConflictingWithInlineValuesYieldsNoRows`). Wrong rows; open.
- Observation (2026-11-19): a store closed before its post-ready thread finishes loses `predicate-object-domains-version`
  from `store.properties` (`RdfTermDomainQualification.withdraw` on an interrupted deferred publication); backup
  restore and a quick reopen hit it (`LmdbBackupMetadataTest`, `LmdbLegacyPreparedBulkCompatibilityTest`). Open.
- Observation (2026-11-19): the post-merge baseline table is not stable for about 20 classes (timing, estimator
  publication, parallel `snapshot-unavailable` declines). A green-to-red flip counts only after a same-day rerun on
  an unmodified worktree.

## Decision Log

- Decision: rows of a top-level query must carry exactly the ordinary evaluator's origin facts; the boundary stays
  and native execution is re-admitted underneath it.
  Rationale: owner's choice between "values and order only", "exact origin facts too" and "values now, facts
  later". Date/Author: 2026-11-18, owner (asked by Claude).
- Decision: extend native admission first rather than re-target the boundary-pinned tests.
  Rationale: owner, 2026-11-17 ("Extend native first").
- Decision: the baseline is the newest `main` commit contained in this branch, `1acc280c48` (2026-11-11), not the
  tip of `origin/main`. Rationale: tests on this branch came from that commit. Date/Author: 2026-11-18, Claude.

- Decision (2026-11-19): drive M3 from a generated shape matrix instead of first-refusal counts or a collect-all
  refusal mode. Rationale: the matrix is a differential oracle against the ordinary evaluator (engine switched off),
  so admission can be widened one rule at a time and every origin or value mismatch shows up as a red shape; it found
  an existing bug on its first run. A shape moves from refused to sealed only by editing the fixture first (red),
  then the rule (green).
- Decision (2026-11-19): a FILTER condition is admitted by "value expression without a tuple expression, with a
  complete read set", not by a class whitelist. Rationale: `NativeBGPOrigin` already admits exactly that below a plain
  pattern join, so the same conditions already run natively on the `native` route; a filter binds no name and is no
  producer event. Names it reads must be possible in its own argument (a relocated filter keeps the semantic route).

- OPEN owner decision (2026-11-19): SERVICE. Measured: the ordinary federation join returns rows without any local
  name, including names a local pattern bound before it (`?s :q ?v SERVICE {...}` gives `locals=[]`), while a SERVICE
  that runs first leaves a later pattern's names local (`SERVICE {...} OPTIONAL { ?s :q ?v }` gives `locals=[s, v]` on
  matched rows). The facts therefore depend on the evaluation order and on the join algorithm, and a sealed plan has
  no stable rule to reproduce. Options: (A) keep SERVICE queries on the ordinary route (about 36 target tests that
  require a kernel tier under SERVICE stay red); (B) make the ordinary SERVICE join keep the incoming row's origin and
  mark the names it binds as local, then seal SERVICE as an island (deterministic; changes the facts SERVICE rows carry
  today); (C) mirror today's order-dependent facts natively. Recommended: B.
  Added 2026-11-19 (probe `q_service.txt`): `SELECT DISTINCT ?s ?r { ?s :q ?v SERVICE {...} }` gives `locals=[r, s]`,
  the same body without DISTINCT gives `locals=[]`; a BIND, pattern or OPTIONAL after the SERVICE makes exactly its own
  names local again. So today's facts after a SERVICE are an omission of the federation join (it returns new untracked
  rows), not a rule. For B the scalar route can be exact (`of(input).producing(visible names)`); the vectored route
  (`ServiceJoinIterator` -> `FederatedService.evaluate` over a batch) has no input row per result, so B there means
  "frame facts plus every other bound name local", and a sealed body must refuse a local rule (failed BIND, UNDEF) in
  the left operand of a join whose right operand is a SERVICE. 40 target cases depend on this
  (`LmdbNativeServiceQueryCompletenessTest`: 34 row queries, 6 aggregates with a BIND).

- Decision (2026-11-19, owner): SERVICE option B. Implemented the same day:
  - Rule (core, `BindingSetOrigin.externalRow` / `ExternalInput`): a row a SERVICE returns keeps the origin facts of
    the input row it was computed for, and every name of the SERVICE that the row binds is a local name. A SERVICE
    name the row leaves unbound is not written. An input row without provenance whose mapping the SERVICE did not
    extend stays as it is.
  - The rule is the same on both routes of the ordinary evaluator. Per-row route (`ServiceQueryEvaluationStep`): the
    input row is known. Batched route (`ServiceJoinIterator` -> `FederatedService.evaluate`): the service returns joined
    mappings without saying which input each extends, so the join sends the left rows in consecutive runs of rows
    with equal facts (request names, local names without a value, bound names that are not local, parameter payload);
    a row whose facts differ starts a further invocation. Rows of an ordinary query all have equal facts (bound names
    local), so they still go out in one invocation; only a mix (a BIND that fails on some rows, UNDEF cells, request
    names kept in some branches) costs extra invocations. This replaces the earlier idea of an approximate rule on the
    batched route plus a refusal in the sealed proof.
  - Names a SERVICE can write: the possible outputs of its pattern that occur in the request syntax, computed without
    binding values (`ServiceQueryEvaluationStep.producedNames`), the same set on both routes.
  - Test first: `ServiceRowOriginTest` (core, 6 cases; red before: rows untracked with no local name).

- Decision (2026-11-20): a statement pattern that reads an empty row does not inherit that row's hidden local
  flags; this is the ordinary evaluator's pinned rule (`NativeBGPGuardOriginTest`: "an empty mapping uses a fresh SP
  conversion"). A core change that made the pattern keep them was withdrawn the same day. The facts of a name that is
  local without a value on a row binding nothing (an all-UNDEF VALUES row, a BIND that fails over the empty group)
  therefore follow the join order, and a sealed projection refuses a join with such an operand (`EMPTY_ROW_RULE`);
  five matrix shapes pin it. Kept from that work: an all-UNDEF VALUES row that is the same object as the empty frame
  is no longer mistaken for the input passed through (`ValuesUndefRowOriginTest`).
- Decision (2026-11-20, owner: "Yes, default on"): ORDER BY inside the sealed row step is on by default
  (`rdf4j.lmdb.nativeSealedOrder.enabled`, `false` turns it off). The contract did not have to be relaxed. The
  ordinary sort is not arbitrary among rows that tie on every key: `OrderComparator.compareBindingSets` orders them by
  their visible bindings (more bindings first, then the bound names in name order, then the values in name order,
  where two different terms the value comparator ties are ordered by string form). The row step's comparator now ends
  in the same rule over the projected targets (`RowProjection.compareTied`), and a spilled run keeps every lane as a
  key lane. So the sequence and the rows a LIMIT keeps equal the ordinary evaluator's. Two guards: the ordered
  specialists stay off for a sealed projection, and the row step does not take the order when a witness slot of a
  computed target is not itself projected (`factsFollowVisibleRow`): two rows with the same visible bindings could
  then carry different facts, and their order would be arrival order.
  - Test first: `NativeSealedOrderInRowStepTest` (12 cases; red before: 3 of 4 with the order opt-in). Each rule of
    the tie order is mutated alone (`native-exact-origin/native-order-tie-mutations.txt`; evidence
    `native-order-default-red.txt`, `native-order-default-green.txt`).
  - Route pins: `SealedBoundaryTestSupport.orderStage` accepts the sealed row step as the owner of the root's ORDER
    BY; the absorbed ORDER / slice of the plan copy reports its execution path on the projection body.
  - `NativeProjectionOrderTieBoundaryTest`, `NativeSealedComputedBindProjectionTest`: no green->red (the first keeps
    its 8 reds from before this work).

- Finding and fix (2026-11-20): the "bistable" ORDER BY + LIMIT over a join (41 or 150 ms) is the statement access
  arbiter (`LmdbStatementAccessArbiter.RuntimeEvidence`), not the plan: plan and strategy are identical in both modes.
  For a root scan with only the predicate bound the arbiter chooses between the direct-adjacency scan and the LMDB
  index scan from measured ns/row. The LMDB `posc` scan delivers rows sorted by object, here the first sort key
  ascending under `ORDER BY DESC(?w) ?s LIMIT 50`: the top-K heap then admits nearly every row, and every tie on `?w`
  decodes `?s` from the value store (100k value reads). The same scan order is the best case for
  `ORDER BY ?x LIMIT` over `BIND(?v * 2 AS ?x)` (27 ms with the LMDB scan, 31-38 with adjacency).
  Why it flipped: the preferred candidate's eight samples are the store's first eight scans (cold, 68-75 ns/row), the
  alternative's eight come later (warm, 32-42 ns/row); when the intervals separated the arbiter locked onto LMDB and
  never sampled adjacency again. Warm, both are about 25 ns/row. Logs: `perf/arbiter-root-scan-*.txt` (main shows the
  same numbers; it has the same code). Fix: the candidate sampled first is measured once more after its alternative
  before measurements may overrule the structural preference (`remeasured`); tests
  `LmdbStatementAccessArbiterTest.aPreferredCandidateSampledBeforeTheAlternativeIsMeasuredAgainBeforeItCanLose` and
  `...ThatIsStillSlowerWhenMeasuredAgainLoses` (red before, `arbiter-remeasure-red-green.txt`). After the fix: fast in
  7 of 8 runs; the slow one ran at machine load above 60.
- Decision (2026-11-20, owner: "Yes, do it") and what it showed: periodic re-sampling of a scan that lost. First
  built for both candidates; over 150 executions per query the arbiter then settled on the LMDB scan in 3 of 3 runs,
  because that scan really is cheaper per row. Quiet machine, median ms, main / branch with adjacency scan / branch
  with LMDB scan: ORDER BY ?v LIMIT 10.6 / 11 / 6.5; ORDER BY ?x LIMIT over a BIND 29 / 33-35 / 24; ORDER BY DESC(?w)
  ?s LIMIT over a join 40 / 40-43 / 127-142. Main stayed on adjacency in 3 of 3 such runs (its preferred candidate
  never loses the first comparison there). So re-sampling both ways drives a 3.3x loss on the join shape; it was
  narrowed to the structurally preferred candidate only: after 64 warmed decisions lost in a row it is selected for
  the next 8, distance doubling to 1024, new samples replace the old ones once there are 8, and a candidate measured
  more than 4x slower is left alone. The alternative is not sampled again while the preferred candidate holds. With
  that, the branch settles on LMDB in 2 of 4 runs (it won the first comparison) and on adjacency in 2 of 4.
  Tests: five more cases in `LmdbStatementAccessArbiterTest` (`arbiter-resample-red-green.txt`).
  The arbiter cannot settle this: the scan it prefers is right for two shapes and wrong for the third. The defect is
  the top-K heap. With input sorted ascending on the first key under a descending order, every row is admitted, and
  every tie on that key decodes the next key from the value store (about 0.9 us per row). Owner decision asked:
  (a) make the top-K lazy about ties, or (b) pin root scans to adjacency.
- Decision (2026-11-21, owner: "Fix both"). Both are in, uncommitted.
  (a) `NativeLazyTopK` (new) replaces the heap in the row step's budgeted top-K and in the factorized top-K. It
  orders rows by the leading order keys that are ordered-integer store ids (`NativeRowsStep.cheapOrderKeys`, the
  same test `orderCompare` uses), holds every row that ties with the K-th row on those keys, drops a whole band of
  tied rows once K better rows exist (three-way quickselect on the prefix, no complete comparison), and runs the
  complete comparator only when it must: at the end, when a band outgrows the room (room doubles from K+max(K,64)
  to K+max(3K,4096) first), when the budget refuses room, or when the prefix is empty. After such a cut it keeps
  the K-th row and compares a tied row with it, as the heap does. The prefix shrinks when a later row has a key
  that needs its value. It is the old heap when the first row's first key needs a value, or when every key of the
  first row is an ordered integer and no tie order follows (nothing to save). Rows move between slots on a
  reduction; `TopKPayloadStore.move` lets the factorized branch payload follow. Packed-row and candidate counters
  keep their meaning (first K appends are "packed", later ones "replacements").
  Tests: `NativeLazyTopKTest` (6: comparison counts 86,057 -> under 1,000 for 10,000 rows sorted against the
  order; 400 random inputs against the complete sort incl. slot-side state, prefix shrink, budgets),
  `LmdbNativeLazyTopKQueryTest` (10: sequences equal the ordinary evaluator's over bands larger than the limit,
  factorized join, sealed projection). Eight mutations each caught (`agents/mutate-lazytopk.sh`). Evidence
  `lazy-topk-red-green.txt`.
  (b) `RuntimeEvidence.choose` returns the structural preference for a root scan (`TRAVERSAL_ROOT`: predicate
  bound, subject and object free) and never samples its alternative: the order a root scan delivers is paid for
  above the scan, which a measured scan rate does not see, and the choice differed between runs of one store.
  Scans with a bound end still follow measurements. Four cases in `LmdbStatementAccessArbiterTest` (two red
  before, `arbiter-root-pin-red-green.txt`).
  Measured (`perf/topk-pin-steady-state-2026-11-21.txt`, 150 executions, median ms, main in the same session):
  with (a) alone the join shape on the LMDB scan went 127-142 -> 51 (main 37); with (a)+(b) all four runs are on
  adjacency: join shape 38.0-39.3 (main 37.2), ORDER BY ?v LIMIT 9.9-10.5 (9.7), ORDER BY ?x LIMIT over a BIND
  32.4-35.0 (26.8). The pin gives up what the LMDB scan would give the two single-pattern shapes (6.2 and 23.1).
  Verification: 904 cases in 74 ordered-sort/arbiter/adjacency classes, 1 green->red, the known flake
  `LmdbNativeAliasJoinEncounterOrderTest.correlatedMemoAggregateStrategyDiagnosticIncludesForcedSerialIr` (red
  in 1 of 3 reruns alone).
- Finding (2026-11-21): ORDER BY + LIMIT over a BIND is 1.22x main with the adjacency scan, and every row-heavy
  shape measured is 1.03-1.05x. The profile (same file: 25,685 vs 21,511 samples) puts the difference in per-row
  plumbing that is the same source on both trees but costs more here: `NativeCancellationToken
  .isCancellationRequested` (five calls per row, +1,003 samples), `NativeBatch.copyFromRow` (+608),
  `LmdbNativeProbeDeadline.poll(0)` from `NativeExpressionDomain.checkReader` (+848), and
  `RowState.beginLogicalSolution` / `RowBindingSetView.countBoundSlots`, which main does not run (+565). A global
  "no deadline scope" fast path for the poll was tried and withdrawn: no measurable gain.
- Decision (2026-11-21, owner: "Yes, continue" on the per-row costs). Routine B, three edits, uncommitted.
  (1) `NativeCancellationToken.nothingPending`: reads the `cancellationRequested` bit of every ancestor, the
  evaluation thread's interrupt flag once (all tokens of a chain share it) and, where the caller asked, the polling
  thread's; only if one of them is set does the old recursive, attributing walk run, unchanged. (2)
  `LmdbNativeExpressionOps.longArithmetic`: scale 0 and precision <= 18 on both sides, `Math.multiplyHigh` for the
  product; anything else, and any overflow, takes the `BigInteger` path as before. The result object is
  `BigDecimal.valueOf(long)`, equal in value, scale and plain string to `new BigDecimal(BigInteger)`. (3)
  `LmdbNativeExplain.addRuntimeMetrics`: same three counters, one `logicalOrigin` lookup.
  Tests: new `LmdbNativeIntegerArithmeticTest` (3: 64-bit limits, operands written with a scale, 20,000 random
  pairs of every integer datatype, each against `BigInteger`) and `NativeCancellationTokenChainTest` (5: quiet chain,
  request at each of 7 levels with its origin, no spread to ancestors or siblings, evaluation-thread interrupt seen
  from another thread as the root's, worker interrupt stops only that worker's token). Both pass with each fast
  path switched off. The first mutation pass left two survivors (an operand with a large negative scale; an
  evaluation-thread interrupt polled from a worker), which is why the second test class and the `1E+30` cases
  exist. Selection on the final tree: 903 cases in 33 classes, 0 green->red, 2 reds from the 2026-11-19 baseline
  (`LmdbNativeTermDomainTest.ordinaryFiltersAndComputedProjectionsRetainRowsAcrossAutomaticPhysicalChoices`,
  `LmdbNativeOrderedDistinctTest.orderedUnionCanBeClosedAfterFirstRow`).
  Not done, by choice: the computed-integer id still goes through a `Literal` and the value table (a third of this
  query on both trees); packing it from the `long` needs a second id-minting path next to
  `LmdbStoreFormat.tryInline`, which is a design decision, not a micro-edit.

## Outcomes & Retrospective

State on 2026-11-19 evening, everything uncommitted.

- Definition of done 1 (every main-green test green): not reached. 250 of 444 are green (0 at the start of M0's
  list). Red LMDB cases overall: 673 of 21,355 (919 after the develop merge). What remains is listed under "Open
  causes"; 40 cases wait for the SERVICE decision, and about 60% of the rest are not caused by the boundary.
- Definition of done 2 (origin contract classes): no flip in any of them across W1-W6. Two cases were red before this
  plan and still are (`NativeCompositeOriginBoundaryTest#canonicalEmptyInvocation...` 12 parameter rows,
  `LmdbNativeApiParameterParityTest#failedAndSuccessfulLocalBindsMaskTheFreeParameter`).
- Definition of done 3 (route census): 102 of 149 matrix shapes are sealed and 22 fully native; 25 keep the ordinary
  route, each with a named reason in the explanation.
- Definition of done 4 (cost): 13 of 15 boundary shapes are within about 10% of the boundary-off figure or faster;
  DISTINCT sub-select is 20% above it and ORDER BY + LIMIT above a BIND is 4x above it. Theme queries not measured.

What worked: the shape matrix as a differential oracle (it caught the pinned-function origin bug, the ORDER BY tie
selection and the zero-length node-domain error before any whole-module run), a frozen snapshot per verification
run, and the same-day rerun on an unmodified worktree for every green-to-red case (about 20 classes are timing-flaky
and would otherwise have been counted as regressions three times).

What did not: accepting agent patches on a light review. The GRAPH alias guard and the VALUES fold each passed their
own classes and produced a regression elsewhere that only a whole-module run showed. First-refusal counts overstate
payoff; the per-test refusal census (a print in `recordSealedRefusal`, read per test case) is the cheap way to rank
what is left.

## Context and Orientation

Terms. A *row* is one solution (a `BindingSet`). *Origin facts* are metadata on a row, held in
`core/queryalgebra/evaluation/.../BindingSetOrigin.java`: whether the row is *tracked*, which names are *request*
bindings (values supplied by the caller, treated as query-wide constants), which names are *local* (produced by an
operator of this query; a local event can exist without a value, for example a failed BIND), plus retained
parameters and GRAPH parameters. The *ordinary evaluator* is the generic RDF4J evaluation strategy; the *native
engine* is the LMDB store's own compiler and executors under
`core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/`.

The *projection boundary* is `NativeRootPipeline.projectionBoundary`. `LmdbNativeAggregateCompiler.compilePhysical`
calls it before the native root compilers. When `needsSemanticProjection(projection)` holds (the body is not a
plain lexical pattern join with all projected names guaranteed), the projection's argument is prepared with
`strategy.exactOriginView(source)`, which admits only single native leaves (`NativeExactOriginStep`), so joins,
OPTIONAL and the rest run in the ordinary evaluator. `main` has none of this.

The *sealed projection* is `NativeSealedProjection.tryCompile`, called from the boundary. It proves that a body is
one for which native rows can publish exact facts, and then runs the whole body natively. The proof has a logical
half (`plainBody`: admitted node classes are StatementPattern, restricted ArbitraryLengthPath, restricted
Extension, Join, LeftJoin with a whitelisted condition, Union) and a physical half (`PhysicalProof.create`,
`completeRows`). At run time `Choice` uses the native step only for an empty, untracked request frame and the
semantic step otherwise. `RowProjection.project` publishes `locals = bound names ∪ computed targets`,
`tracked = true`, no requests, no GRAPH parameters.

Merged slices so far: path slice 1 and 2, OPTIONAL with condition (2b), computed BIND, COALESCE increment. Their
tests are the `NativeSealed*Test` classes in
`core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/`.

## Plan of Work

M0. Establish which tests are green on `main` and red here. Build a private copy of `1acc280c48`, run the classes
that hold this branch's red cases and exist on main, in class batches. Target list = green on main ∧ red here,
split by cause with the saved groupings. For cases not caused by the boundary, capture the executed plan on main
and here.

M1. Make the refusal reasons permanent and complete. Give every `return semantic` / `return null` / `return false`
in `NativeSealedProjection` a named reason, add a mode that collects every blocker of a body, and surface it through
the decision trace (`rdf4j.lmdb.nativeDecisions.trace`) and `LmdbNativeExplain`. Rank the M3 slices by the number
of target-list cases whose last blocker a slice removes.

M2. Behaviour-neutral refactor: one handler per node class in the logical and physical proofs, each returning the
domain (`possible`, `assured`, `resource`) and an origin rule per slot; `RowProjection` consumes a per-row local
mask written by the plan (today's `alwaysLocal` is the constant case) and a GRAPH-parameter channel. Move the
duplicated test helpers into `SealedBoundaryTestSupport`.

M3. Shape slices, each by the procedure in Concrete Steps: (1) FILTER nodes with value-only conditions, after
fixing the origin mismatch of a relocated right-arm filter on the non-sealed route; (2) EXISTS / NOT EXISTS;
(3) computed BIND completion (function calls, IF, BIND off the mandatory spine, constant-only BIND, non-variable
ORDER BY keys above an assignment, volatile functions); (4) VALUES in joins; (5) GRAPH; (6) scope-change units
(subselect, DISTINCT/REDUCED/ORDER/LIMIT inside the body, MINUS, LATERAL, scope-marked UNION/OPTIONAL);
(7) remaining paths; (8) object-only join keys and `LmdbValueVar` / non-IRI constants; (9) SERVICE after a facts
study.

M4. Entry gates: non-root projections, active graph, then request bindings with request-origin facts.

M5. Native gaps that are not the boundary: the 27 forced declines and the remaining target-list cases, each
compared with main's executed plan and fixed at the difference.

M6. Exit: batched whole-module comparison against the M0 baseline and the pre-change branch, the 17-shape cost
census, theme queries q10/q11/q12, retrospective.

## Concrete Steps

Per slice: (a) design note in `.agent/designs/`; (b) facts and prototype in a private copy under the session
scratchpad, never the real tree; (c) test first in the real tree: admitted families × variants asserting bag,
origin facts, key order and "is sealed", refused pins, and a mutation list where each mutation is caught alone;
capture the red report; (d) production change; (e) focused class, then related classes; (f) batched whole-module
comparison with the stable-flip rule (a case counts as green→red only if 0 of 8 runs were red before and at least
6 of 8 after); (g) Progress entry here.

Running tests: `python3 .codex/skills/mvnf/scripts/mvnf.py <Class> --module core/sail/lmdb --workspace revertverify
--retain-logs` with `MAVEN_OPTS='-Xmx4G ...'` (a new workspace cannot resolve `maven-dependency-plugin` offline).
Batches: `.agent/research/GH-0000-phase1-continuation-2026-11-09/postmerge-2026-11-17/driver.py <label>
<class-file> <batch-size> <chains>`; it probes free POSIX semaphores, has a 40-minute watchdog and stops Maven
with SIGTERM. Never run the whole LMDB module in one invocation; never use `-am` or `-q` with tests.

## Validation and Acceptance

1. Every LMDB test green on `1acc280c48` is green here, or has a written owner decision.
2. The origin contract classes stay green: `NativeCompositeOriginBoundaryTest`,
   `NativePureUnionVisibilityBoundaryTest`, `NativePathProjectionProvenanceContractTest`,
   `NativeProjectionOrderTieBoundaryTest`, `NativeOrderComparatorExceptionBoundaryTest`,
   `LmdbNativeApiParameterParityTest`, and the `NativeSealed*` classes.
3. Route census: no test or theme query ends on the boundary's ordinary route for a shape main runs natively.
4. Cost census and theme queries within noise of the boundary-off figures.

## Idempotence and Recovery

Private copies live in the session scratchpad and are disposable; a reboot removes them, and they are rebuilt with
`git archive <commit> | tar -x` plus an `rsync` of the plugin repository from
`.mvnf/workspaces/revertverify/repository` (excluding `org/eclipse/rdf4j/`). Results and drivers live under
`.agent/research/` and survive. LMDB "No space left on device" during tests means leaked POSIX semaphores, not
disk; it needs a reboot or a higher `kern.posix.sem.max`. Nothing is committed or pushed without an explicit
request.

## Artifacts and Notes

- `.agent/research/GH-0000-phase1-continuation-2026-11-09/postmerge-2026-11-17/`: post-merge run, red groupings,
  `forced-declines.md`, `boundary_why.json`, drivers.
- `.agent/research/GH-0000-phase1-continuation-2026-11-09/main-baseline-2026-11-18/`: M0 baseline on main.
- `.agent/research/GH-0000-phase1-continuation-2026-11-09/triage-families/`: boundary census, cost census, slice
  prototypes and facts.

- `.agent/research/GH-0000-phase1-continuation-2026-11-09/native-exact-origin/`: this plan's evidence: per-wave
  whole-module flips (`W1`..`W6-whole-module-flips.txt`), `target_list_after_W*.tsv`, the refusal census, the cost
  census, agent reports and patches (`agents/`), the run scripts.

### Open causes (state after W6)

Needs the owner:

- SERVICE (40 target cases, `LmdbNativeServiceQueryCompletenessTest`): see the Decision Log.
- Request bindings / tracked frames (M4): an invocation with `setBinding` values takes the ordinary route under the
  boundary (run-time `Choice`); the ordinary evaluator keeps or drops a retained parameter per branch. Not modelled.
- SPARQL 1.2 context solution for `EXISTS { SELECT }` (`ScopedUnionFilterStoreTest`, 6): deferred by the existing design
  note `.agent/designs/sparql-12-context-solution-followup.md`.

Sealed-projection refusals that remain (reason in the explanation):

- `EVALUATION_SCOPED` (volatile function, NOW, blank-node allocation, extension function in a BIND or in a body that is
  not a plain pattern join): a sealed plan is compiled once; needs a rule for per-evaluation preparation.
- ORDER BY below the projection (`NODE_CLASS:Order`): the row step's own sort selected other rows among ties.
- Paths: a step with its own graph scope, a zero-length general closure with two variable endpoints, zero-or-one from
  a constant (`PATH_SHAPE`); `GRAPH <g> { nested closure }`.
- `PLAN_NODE_CLASS:Carrier`, `PLAN_NOT_ROWS`, `PATTERN_SHAPE:Var` (`LmdbNativeInteriorIslandTest`), `TOO_MANY_SLOTS`
  (`LmdbNativeWideQueryTest`: more than 64 slots; main demotes internal variables), `SCOPE_CHANGE:Lateral`,
  `NO_BRANCH_WITNESS`, `CONDITION_NAME` (relocated filter).

Not the boundary (about 60% of the remaining red target cases have no refusal):

- Forced-strategy declines after sealing or re-planning: `LmdbNativeInnerJoinSweepTest` (forced `batch`:
  `cursor-unavailable`, the plan is a multi-join where the test expects the binary join with a sweep),
  `LmdbNativeSampledCardinalityQuoteBoundTest`, `LmdbNativeGroupedOptionalStabilityTest` (`root-too-small`),
  `LmdbNativeAliasJoinWorkTest`, `LmdbNativeScanBackedHashBuildParityTest`, `LmdbNativeChunkPipelineTest`,
  `LmdbNativePackedSortTest`, `LmdbNativeHashJoinBatchTest`, `LmdbNativeWildcardPredicateBatchTest`.
- Planner-made VALUES: a range filter rewritten to a finite VALUES list depends on statistics state, so
  `LmdbNativeFactorizedRangeParityTest` is order-dependent; a filter over a null-rejected OPTIONAL gets VALUES without
  the `optimizer.exactValues` marker (2 cases); `count-distinct-star-undef` (4).
- VALUES against a caller-supplied value: one wrong-rows case
  (`LmdbNativeScopeAndValuesRegressionTest#externalBindingConflictingWithInlineValuesYieldsNoRows`); the simple rule
  breaks main's `LmdbNativeScopedUnionValuesTest`. Needs an order-independent rule.
- A generic wrong-rows case: `LmdbNativeZeroLengthBindingMembershipTest#compoundBothBoundCases...`.
- Storage: `store.properties` loses `predicate-object-domains-version` when a store closes before its post-ready
  thread finishes (`LmdbBackupMetadataTest` 4, `LmdbLegacyPreparedBulkCompatibilityTest` 4; the in-memory withdraw
  attempt broke 76 tests and was reverted); a `ValueStore` built directly with fresh `StoreProperties` has no
  established reference-count integrity, so `startFreshValueSessionIfEmpty()` returns null
  (`LmdbZeroFractionDateTimeTest` 2); `LmdbStoreConnectionValueMaterializationTest` 2 (`Unknown value type` in
  `ValuePreparer.capture`); the query result cache never stores native rows (`LmdbQueryResultCacheTest` 3: needs the
  backed-out change plus a guard for non-repeatable functions).
- Timing-flaky on the unmodified tree as well (about 20 classes): filter-feedback learning, estimator publication,
  parallel `snapshot-unavailable` declines, child-process lifecycle, `TripleStoreRetirementNativeFailureTest`,
  `LmdbBlankNodePreCacheReservationTest`.

Not measured: theme benchmark queries (no boundary-off reference exists for them).

## Interfaces and Dependencies

No new dependencies and no public API change. Internal types that the work extends: `NativeSealedProjection`
(`BodyProof`, `PhysicalProof`, `RowProjection`, `Choice`), `NativePrimitiveInputSemantics`, `NativeRowsStep`,
`LmdbNativeAggregatePlanner.compileRowRoot`, `LmdbNativeExplain`. The reference for every fact is the ordinary
evaluator's iterators in `core/queryalgebra/evaluation`.

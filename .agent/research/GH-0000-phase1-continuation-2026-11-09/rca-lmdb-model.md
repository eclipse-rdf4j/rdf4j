# RCA: four red LMDB groups in the phase-1/2 working tree (2026-11-09)

Scope: root-cause analysis only. No file under the repository was edited, formatted, staged, committed or reverted.
Repository: `/Users/havardottestad/Documents/Programming/rdf4j-small-things`, branch `GH-0000-lmdb-predicate-guarantees`,
HEAD `4ab0c09438` plus the uncommitted phase-1/2 tree.

## Summary verdicts

| group | tests | cause (one line) | verdict |
|---|---|---|---|
| 1 | 189 NPE (Transport 145, FrameAuthority 37, FullyBound 7) | mock runtime returns `null` for `frontierPlanningReadSelection`; fixtures predate read ownership (commit 4b2a72bc4c) and the admitted-read `factorCost` overload (phase 1) | outdated fixtures. Transport and FrameAuthority are fully explained (verified green after the fixture rewrite). FullyBound has to be split, because four second-layer assertions sit behind the NPE (see 1c) |
| 2 | 3 NPE in `LmdbAccessQuoteEvidenceQualificationTest` | new test fixture stubs the pre-admission `service.openView(epoch)` route, not `openAdmittedView` | outdated fixture (verified 6/6 green after the rewrite) |
| 3 | 11 failures in `LmdbNativeAndUnknownBindingContractTest` (all UNKNOWN lane) | the "unknown producer" spy intercepts only the 2- and 3-argument `factorCost` overloads. The phase-1 mapped session calls the new 4-argument admitted overload, so the UNKNOWN lane is priced as NATIVE | outdated test double (verified 22/22 green after the rewrite) |
| 4 | 1 failure in `LmdbPackedCostModelAnnotatedFilterTest` | the test stubs the 2-argument `patternFilterPass`. Production has called the 4-argument overload since commit 89e3e9c0e7 | outdated stub (verified 5/5 green after the rewrite) |

No production change is required for any group. One sub-case is not settled by the tests (1c-v, the fully-bound clamp
under an opaque prefix). Its deciding observation is stated below.

Cross-cutting root cause for groups 1 (layer 2), 3 and 4: Mockito stubs and spies are keyed to one overload of the final
class `LmdbEstimatorRuntime`. When production moves to a different overload of the same logical call, the stub falls
through silently to Mockito defaults (`null` or `Optional.empty()`), or the spy falls through to the real method. A
shared test helper that stubs every overload of `factorCost`, `patternFilterPass` and the owned-read protocol would
prevent recurrence.

## Verification method (what was run, not only read)

- Mvnf workspace `rca-lmdb-model-20261109`, two runs, sources untouched:
  1. `MAVEN_ARGS='-DskipFrontend=true -Dimpsort.skip=true' python3 .codex/skills/mvnf/scripts/mvnf.py --no-offline --workspace rca-lmdb-model-20261109 core/sail/lmdb --retain-logs -- '-Dtest=LmdbPackedCostModelAnnotatedFilterTest#patternLocalEstimateRefreshesCanonicalFilterTelemetry,LmdbNativeAndUnknownBindingContractTest#joinedSelectedInputCombinesOnlyPhysicalBindingAssurances' -DskipITs -Dimpsort.skip=true -DskipFrontend=true`
     reproduced `expected: <2.75> but was: <5.0>` and 3× `expected: <18.0> but was: <46.0>`.
     Reports: `.mvnf/workspaces/rca-lmdb-model-20261109/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/`.
  2. `--it LmdbThemeQueryRegressionIT#socialMediaFiveCycleKeepsFastestKnownFinitePruningShape`: the test is **skipped**,
     because the class is `@Disabled("Fixed theme-query catalog regression sweep pins single-query plan shapes ...")`.
     There is therefore no active planner-level guard for the fully-bound cycle edge (relevant to 1c-v).
- Out-of-tree probes, which are copies of the red classes with only fixture or stub changes, live in the scratch
  directory `/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/rca/`
  (`src/`, `src2/`, `g3-run.txt`). They were compiled with `javac` against the classpath that run 1 recorded in its
  Surefire XML (`surefire.test.class.path`) and run through the JUnit Platform launcher with the Mockito agent:

| probe | change vs. repo test | result |
|---|---|---|
| RcaG1FrameTest | owned-read fixture + 4-arg `factorCost` stub | 43/43 green |
| RcaG1TransportTest | uses that fixture + 4-arg stub in `declare` | 149/149 green |
| RcaG1FrameNo4Test / RcaG1TransportNo4Test | owned fixture **without** 4-arg stub | 37 + 144 assertion failures; both layers are needed |
| RcaG1FullyBoundTest | owned fixture only | 3/7 green; 4 second-layer assertion failures |
| RcaG1FullyBoundRewriteTest | + assertion rewrites from 1c | 7/7 green |
| RcaG2FixedTest | admitted-view stubs | 6/6 green |
| RcaG3OrigTest | unchanged spy + value dump + a pass-through counter on the 4-arg overload | same 11 failures, same numbers; 4-arg overload invoked on the spy twice per UNKNOWN case |
| RcaG3FixedTest | spy also rewrites the 4-arg overload | 22/22 green |
| RcaG4FixedTest | 4-arg `patternFilterPass` stub | 5/5 green |

Side effects: the `.mvnf/workspaces/rca-lmdb-model-20261109/` tree, plus build-generated untracked
`testsuites/benchmark/dependency-reduced-pom-<n>.xml` files from the two quick installs. The earlier qualification runs
produced the same kind of files; they were left in place.

---

## Group 1: `this.readSelection is null` (189 errors, 3 classes)

**Invariant.** Only a session that owns a current read selection for the same source and snapshot epoch can be
admitted to mapped (Frontier V2) costing. Every other model must fall back to scalar costing without touching the
statistics service.

**Causal chain (verified by reading and running).**
1. All three fixtures build `new LmdbPackedCostModel(mockRuntime, OptionalLong.empty(), true)`:
   `LmdbPhysicalFallbackFrameAuthorityTest.java:494` (the shared `Fixture`, also used by
   `LmdbFallbackQuantityTransportTest`) and `LmdbPackedCostModelFullyBoundLookupTest.java:221, 317, 353`.
2. That constructor chain (`LmdbPackedCostModel.java:141-159`) sets
   `readSelection = runtime.frontierPlanningReadSelection(null)`. On a Mockito mock of the final class this returns
   `null`.
3. `openSession(query)` (`:197`) leads to the private `openSession` (`:211`), which evaluates
   `!frontierPlanningAllowed || !mappedReadCurrent()`. Since `frontierPlanningAllowed` is true, it calls
   `mappedReadCurrent()` (`:775`), which calls `ownedReadCurrent()` (`:779`), which calls
   `readSelection.matchesSource(...)` and throws the NPE.
4. History: `readSelection`/`ownedReadCurrent` and the `mappedReadCurrent()` gate in `openSession` came in commit
   **4b2a72bc4c "fixes" (2026-11-04, committed)**. All three test files were last changed in 89e3e9c0e7 (2026-10-23),
   so they predate it. Before 4b2a these fixtures obtained a mapped session through
   `statistics.openCurrentView()` (`git show 4b2a72bc4c^:...LmdbPackedCostModel.java`, `openSession`). That route no
   longer exists: views are opened only through `readSelection.openAdmittedView(statistics)`, which calls
   `statistics.openView(txnId)` (`LmdbFrontierReadSelection.java:151-171`).
5. Second layer (uncommitted phase 1): the admitted scoped model routes every `factorCost` through the 4-argument
   overload `runtime.factorCost(expr, ctx, readContext, admittedRead)` (`LmdbPackedCostModel.java:441-451`,
   `LmdbEstimatorRuntime.java:494-498`). The fixtures stub only the 2- and 3-argument overloads
   (`FrameAuthority :491-493`, `Transport.declare :573-575`, `FullyBound :277-279`). Verified: with ownership fixed but
   without the 4-argument stub, 37 + 144 assertion failures remain.

**Can a real caller reach the NPE?** No.
- `LmdbEstimatorRuntime` is `final` and has no subclasses.
- `frontierPlanningReadSelection` (`LmdbEstimatorRuntime.java:116-122`) returns either the scope's selection or
  `LmdbFrontierReadSelection.UNAVAILABLE`. Scopes are built only from `LmdbFrontierReadSelection.capture`, which never
  returns null, or from `UNAVAILABLE` (`:85-89`).
- The private constructor otherwise receives `opened.selection()`, which is non-null by construction (`:158-162`).
- All production construction sites use the public constructors: `LmdbCascadesOptimizer.java:405, 422` and
  `LmdbDetachedPlanRefresh.java:222`.
- `UNAVAILABLE` is null-safe: `matchesSource` returns false and `isCurrent` returns false (`authority == null`).

So no null guard is hiding a production path, and only the fixtures are stale. Do **not** add `requireNonNull` or a
null-to-UNAVAILABLE coalesce in production:
- the coalesce would only turn these NPEs into later assertion failures (the sessions would be scalar, with no evidence
  states);
- `requireNonNull` would very likely break currently green tests. Several test classes construct
  `LmdbPackedCostModel` from `mock(LmdbEstimatorRuntime.class)` without stubbing `frontierPlanningReadSelection`, and
  such tests pass today only because their path never reads the field: `LmdbMemoizedPriceClosureTest` (green in
  qualify-05), `LmdbScalarWorkInputCompatibilityTest`, `LmdbMappedStatisticalLineageTest`,
  `LmdbPackedSemiAntiPhysicalCostTest`, `LmdbMappedWholeOperatorSurfaceTest`. (The four green
  `LmdbPackedCostModelAnnotatedFilterTest` methods use a real runtime and would not be affected.)

**Verdict.** (b) outdated fixtures. One cause across the three classes for the NPE. For FullyBound it must be split
(1c).

### Fix spec 1a: `LmdbPhysicalFallbackFrameAuthorityTest.Fixture` (also covers the Transport class)
Mirror the existing `LmdbPackedCostModelV2SessionTest.ownedModel` helper. Ideally extract it into a shared test support
class with parameters (runtime, statistics, view, epoch, planeMask) and reuse it in V2Session, FrameAuthority,
FullyBound and AccessQuoteEvidenceQualification.
- `:458`: change `when(statistics.openCurrentView()).thenReturn(view)` to `when(statistics.openView(EPOCH)).thenReturn(view)`.
- After `:493`, add
  `when(runtime.factorCost(any(), any(), nullable(LmdbFilterReadContext.class), any(LmdbAdmittedFrontierRead.class))).thenAnswer(factorCostAnswer);`
- `:494`: replace the model with an owned model:
  - `source = mock(SailDatasetTripleTermSource.class)`, `selection = mock(LmdbFrontierReadSelection.class)`;
  - `runtime.frontierPlanningReadSelection(source)` returns `selection`;
  - `selection.matchesSource(source)`, `isCurrent()`, `isCurrentForSharedEvidence()` all return `true`;
  - `selection.snapshotEpoch()` returns `EPOCH`; `population()` returns `STORE_DEFAULTS`; `planeMask()` returns
    `FrontierLeafProbe.BOTH_PLANES`;
  - `runtime.physicalTripleStore()` returns `triples = mock(TripleStore.class)`;
  - `selection.matchesStores(runtime.valueStore(), triples)` returns `true`; `selection.ownsAdmittedView(view)`
    returns `true`;
  - `selection.openAdmittedView(statistics)` answers `new LmdbFrontierReadSelection.AdmittedView(statistics.openView(EPOCH), selection)`;
  - `model = new LmdbPackedCostModel(runtime, OptionalLong.of(EPOCH), true, source, null)`.
- `LmdbFallbackQuantityTransportTest.declare` (`:573-575`): add the same 4-argument stub for
  `isA(ArbitraryLengthPath.class)`.
- Verified: FrameAuthority 43/43, Transport 149/149. The six `unsafeOrPossibleOnlyOutputs...` cases, which build
  `LmdbFrontierStatisticsCostSession` directly, stay green.

### Fix spec 1b: `LmdbPackedCostModelFullyBoundLookupTest.Fixture`
Apply the same three changes: `openView(EPOCH)` at `:267`; the 4-argument `factorCost` stub for `BindingSetAssignment`
after `:279`; the owned model at `:221, :317, :353`. Result: 3/7 green (`rawPrefix...` ×2 and
`unboundContextVariableIsNotAFullyBoundLookup`). The other four expose assertions that the NPE was masking.

### 1c: FullyBound second layer (split)
Values measured with the owned fixture (`g3-run.txt`, lines starting `RCA FB`):

| test | measured | failing assertion | cause | verdict and rewrite |
|---|---|---|---|---|
| (iii) `unboundObjectKeepsTheLineageConditionedFanout` | out 870 = 100 × 8.7, contextual; probe boundMask = P only, namedOnly false | `:123` expects the CONTEXT bit set | 4b2a72bc4c changed mapped probes from `PHYSICAL_DEFAULT` (default graph probed as context 0) to `STORE_DEFAULTS` (RDF4J default graph = union of contexts; `LmdbFrontierProbeFactory.java:378-384`). `mappedReadCurrent()` admits only `STORE_DEFAULTS`, so a mapped session can never produce a context-0 probe | **outdated**: assert `boundMask & CONTEXT_BIT == 0`; keep the rest |
| (iv) `defaultDomainWithSyntacticallyUnboundContextStillHasDefaultContextProbe` | probe has no context, contextId 0, namedOnly false; out 100000 isolated; access NaN; describe mask S\|P\|O | `:176-177` (context bit and contextId 0); `:180-181` would also fail | its premise (a default-context probe) is the pre-4b2a semantics; the rows/access part is the same as (v) | **outdated premise**: rename to "...ProbesTheStoreDefaultUnion"; assert CONTEXT bit 0, drop `contextId()==0`, keep namedOnly false and conditional calls 0; rows/access follow (v) |
| (vi) `opaqueFilteredPrefixWithUnboundObjectKeepsIsolatedEstimateWithoutInventingLineage` | out 100000 isolated; work NaN | `:157` expects work == LEAF_ROWS | phase 2 (`LmdbPackedCostModel.java:589-592, 662-665`): an isolated cardinality cannot certify per-invocation work when an input can bind the factor's terms. This is pinned green by `LmdbPackedRepeatedVariableAccessCostTest.isolatedScalarFactorCannotInferBoundOrMixedInputAccess` | **outdated**: `assertTrue(Double.isNaN(estimate.workRows()))` |
| (v) `fullyBoundEdgeBehindLineageAndFiniteDomainYieldsAtMostOneRowPerInvocation` | out 100000 isolated (not contextual), access NaN, describe mask S\|P\|O, conditional calls 0 | `:101` (`out <= 100`); `:105` (`access <= 1`) would also fail | see the paragraph below | **(c) mixed** |

Detail on (v). In HEAD the clamp ran whenever `rows > invocations` and wrote the bound into the *isolated* row slot
(100000 became 100). `ScalarPackedCostSession.appendFactor` (`PackedCostSession.java:189-203`) then reinterpreted the
changed scalar as contextual rows. Phase 2 (`LmdbPackedCostModel.java:563-588`) applies the clamp only to contextual
rows, or to same-input factors. The roadmap (`:486-491`) records the HEAD behaviour as a red: "spuriously marked
contextual by the scalar compatibility adapter". The green
`LmdbPackedRepeatedVariableAccessCostTest.fullyPrefixBoundInputDoesNotClampTheIsolatedFactor` (in the 205 selection)
pins the opposite of this test's assertions.

How to split (v):
- **Factor-level assertions (outdated):** rewrite to the phase-2 contract, which was verified green:
  - lookup mask S|P|O;
  - `!hasContextualOutputRows()` and `outputRows == LEAF_ROWS`;
  - `isNaN(accessRows)` and `isNaN(workRows)`.
- **Underlying planner invariant (still valid, not decided by any test):** "a fully bound cycle edge must stay a direct
  lookup instead of a prefix scan plus residual filter". Phase 2 no longer emits the structural bound for this shape:
  contextual rows ≤ invocations × contexts, and per-invocation access ≤ contexts. So the S,P,O dependent lookup behind
  an opaque prefix is now *unpriced*. The only planner-level guard (`LmdbThemeQueryRegressionIT` five-cycle) is
  `@Disabled`, which was verified by running it.
- **Deciding observation:** a real-planner test in which a fully bound edge follows an opaque FILTER prefix with no
  mapped transition.
  - If the selected plan uses the S,P,O lookup (dependent iteration), the test is simply outdated.
  - If the plan switches to a priced [S,P] prefix scan or an independent scan because the lookup has unknown work, it
    is a real phase-2 regression. Fix it by emitting the structural bound as a separate *bound-qualified* contextual
    quantity, for example a certified upper bound on contextual rows and per-invocation access. Do not restore the
    isolated-row clamp: that would flip the green `fullyPrefixBoundInputDoesNotClampTheIsolatedFactor` and
    `fullyConstantIsolatedFactorUsesThePerInvocationBound`.

---

## Group 2: `estimate is null` in `LmdbAccessQuoteEvidenceQualificationTest` (3 errors)

**Invariant.** A statistical prefix interval keeps statistical quality (it never becomes an exact or certified bound),
and an unavailable prefix keeps the known local open/result while the population and access stay unknown.

**Causal chain (verified).**
1. The test is new and untracked. Its helper `estimate(...)` (`:166-221`) stubs an owned selection (source, current,
   epoch 123, EXPLICIT plane, `STORE_DEFAULTS`) and `service.openView(123)` (`:190`). That is the HEAD-era open route
   (`executionSnapshotEpoch.isPresent() ? statistics.openView(epoch) : openCurrentView()`).
2. Uncommitted phase 1 replaced that route with `readSelection.openAdmittedView(statistics)`
   (`LmdbPackedCostModel.java:232`). On the mock this returns `null`, so the method returns
   `new LmdbFrontierScalarCostSession(PackedCostSession.scalar(this, query), "read_scope_changed")` (`:233-234`).
3. That scalar session wraps the unscoped `this` model (`statisticsView == null`, `unpinnedMappedStatisticsAllowed = true`,
   epoch present).
   - `estimate` (`:523`) calls `mappedLeafEstimate`, which passes its guards because `mappedReadCurrent()` is true on
     the mock.
   - It then calls `statistics.estimateLeaf(123, probe)` (`:868`). On the mock `LmdbStatisticsService` this returns
     `null`, so `estimate.fallbackReason()` at `:870` throws the NPE.
4. Real `LmdbStatisticsService.estimateLeaf` never returns null: it returns `FrontierLeafEstimate.unavailable(...)` or
   lease estimates (`LmdbStatisticsService.java:337-356`). The mock null therefore has no production counterpart.
5. The 3 green methods in the same class (impossible constants, cancellation) return before `mappedLeafEstimate`
   (`:502-511`) or never open a session.

**Verdict.** (b) outdated fixture. It was written against the pre-admission open route and not updated when
`openAdmittedView`/`LmdbAdmittedFrontierRead` landed in the same uncommitted series.

**Fix spec.** In `estimate(...)` after `:192`, add:
- `TripleStore triples = mock(TripleStore.class); when(runtime.physicalTripleStore()).thenReturn(triples);`
- `when(selection.matchesStores(dictionary, triples)).thenReturn(true);`
- `when(selection.isCurrentForSharedEvidence()).thenReturn(true);`
- `when(selection.ownsAdmittedView(view)).thenReturn(true);`
- `when(selection.openAdmittedView(service)).thenAnswer(i -> new LmdbFrontierReadSelection.AdmittedView(service.openView(SNAPSHOT_EPOCH), selection));`

Alternatively, use the shared owned-model helper from 1a with plane `EXPLICIT`. Verified 6/6 green; all expected
metric values hold unchanged (97 / 20 / 130 statistical; 0 with NaN bounds; 1.0 opens and results).

Adjacent observation (unverified, outside the four groups): on the `!allNativeGraphDomains(...)` and view-not-ready
refusal branches (`:211-217`, `:239-246`), the returned scalar session also wraps `this`, with
`unpinnedMappedStatisticsAllowed = true`. While `mappedReadCurrent()` holds, `mappedLeafEstimate` can still read
`statistics.estimateLeaf(epoch, probe)` without an admitted view. This is pre-existing in HEAD, but it sits outside the
phase-1 "admitted read only" claim. Consider using the `conventional` model (unpinned reads disabled) on refusal.

---

## Group 3: `LmdbNativeAndUnknownBindingContractTest` (11 failures, the UNKNOWN lane only)

**Invariant.** When an undeclared/custom statement producer reports `RowScope.UNKNOWN`, a physical binding source may
describe only the lookup key. Every isolated numeric quantity and priced invocation unit must stay unchanged.
Production enforces this at `LmdbPackedCostModel.physicalFallback` `:3363-3366` (return null), then
`LmdbFrontierStatisticsCostSession.describePhysicalBindings` `:560-583` describes the key only.

**Causal chain (verified by running).**
- `unknownStatementProducer` (`:398-416`) is a `spy` of the native runtime. It rewrites `RowScope` to UNKNOWN only for
  `factorCost(expr, ctx)` and `factorCost(expr, ctx, readContext)`.
- In the real-store mapped session the model is admitted. `physicalFallback` calls `factorCost(expression,
  physicalContext)` (`:3357`), which selects the 4-argument admitted overload (`:443-444`). The spy does not stub it, so
  the real method runs and returns the native `FOR_CONTEXT` estimate. The UNKNOWN guard never fires.
  `PhysicalFactorCost.applyTo` then replaces the isolated physical cost with the native contextual quote.
- The probe counter shows the 4-argument overload invoked on the spy twice per UNKNOWN case. In every variant, the
  UNKNOWN "after" values equal the NATIVE "after" values, which pass `assertOwnedNative`.
- HEAD called the 3-argument overload here (`git show HEAD:... physicalFallback`: `.factorCost(expression,
  physicalContext, filterReadContext)`) and HEAD's runtime has no admitted overload. So this red was introduced by
  uncommitted phase 1.
- In production both overloads go through the same `factorCostInScope`, so the declared row scope cannot differ between
  them. This is a test-double drift, not a behaviour change.

**Numbers.** Typed WORK = sequentialRows + randomSeeks + iteratorOpens + resultRows; P = context prefix rows (measured).
- Before: the isolated leaf append (no state, so `describePhysicalBindings` returns early). One posc prefix scan over
  the 8 `CODE` statements: 8 + 1 + 1 + 8 = **18**.
- After: the native FOR_CONTEXT quote with `?kind` bound (posc, P|O). accessBeforeFilter = 8/P, invocations = P,
  out = 8. So WORK = 8 + P + P + 8 = 16 + 2P:
  - plain, nested, component, inclusive (P = 5): **26**
  - duplicate (P = 7): **30**
  - retained-same, physical-same (P = 17, the test's `retainedRows`): **50**
  - joined intermediate, operator, nested (P = 15): **46**
- graph-context: before out 0, WORK 8 + 1 + 1 + 0 = 10. After: the native producer reports a conservative 1 row
  (non-exact; the test itself asserts this). Sequential 0.125 × 8 = 1, so WORK 1 + 8 + 8 + 1 = 18. The first
  difference is at index 0 (0.0 → 1.0).
- Was 18 ever right? Yes. It is the test's own "before" snapshot, the correct isolated single-invocation quote under
  scoped invocations (invocations = 1, accessRows = 8), not a hard-coded constant. The invariant is after == before.
  26/50/30/46 are the correct *NATIVE* prices; the UNKNOWN lane must not receive them.

**Verdict.** (b) outdated test double.

**Fix spec.** In `unknownStatementProducer`, add an interception for
`factorCost(any(TupleExpr.class), any(CostContext.class), nullable(LmdbFilterReadContext.class),
nullable(LmdbAdmittedFrontierRead.class))`. It must run `invocation.callRealMethod()` and then apply the same
`withRowScope(UNKNOWN)` map for `StatementPattern`.
- Do **not** delegate to `nativeRuntime.factorCost(..., admittedRead)`. The admitted read belongs to the spy, and
  `LmdbAdmittedFrontierRead.requireRuntime` (`:63-68`) would throw "cannot cross estimator owners".
- Simpler alternative: route all three overloads through `callRealMethod()`.
- Verified 22/22 green.

---

## Group 4: `patternLocalEstimateRefreshesCanonicalFilterTelemetry` (2.75 expected, 5.0 actual)

**Invariant.** A pattern-local filter pass estimate replaces the operator's rows with
leftInputRows × planningPassRatio and refreshes the canonical filter telemetry (source, raw ratio, evidence count).

**Causal chain (verified).**
1. The test stubs `runtime.patternFilterPass(any(), any())` (`:121`).
2. Production `refinePatternLocalFilter` calls
   `runtime.patternFilterPass(condition, provider, filterReadContext, externalBoundNames)` (`LmdbPackedCostModel.java:2829-2831`).
   That 4-argument call was introduced in commit **89e3e9c0e7** (2026-10-23, committed). Before it, the call was
   `patternFilterPass(condition, provider)` (`git show 89e3e9c0e7^1`).
3. On the mock the 4-argument call returns `Optional.empty()`, so the method returns false (`:2832-2834`).
4. Every later step declines, so the estimate keeps the caller's 5.0. (The path never touches `readSelection`, which is
   why the null selection is harmless here.)
5. The function is byte-identical between HEAD and the working tree, so phase 1/2 is not involved.

**Arithmetic.**
- Expected: `providerContext(11.0)` gives leftInputRows 11. `FilterPassEstimate(0.25, SAMPLED, 256)` has
  planningPassRatio = passRatio = 0.25 (non-zero sampled; `EvaluationStatistics.java:1162-1167`). 11 × 0.25 = 2.75.
- Actual: 5.0 = the untouched input `estimate.setRows(5.0, 17.0)`.

**Verdict.** (b) outdated stub. 2.75 remains correct under the current design.

**Fix spec.** Replace `:121` with
`when(runtime.patternFilterPass(any(), any(), nullable(LmdbFilterReadContext.class), anySet())).thenReturn(...)`.
Verified 5/5. The probe observed `readContext = null` and `externalBoundNames = []`.

---

## Risk to the green LMDB selections
- All recommended fixes are test-only and local to the red classes. The 205-test access/quote selection,
  `LmdbMappedOperatorLearningContextTest` (43) and `LmdbAccessQuantityScopeTest` (9) share no fixture with them.
  Nothing there changes unless the owned-model helper is extracted and `LmdbPackedCostModelV2SessionTest` is migrated to
  it; in that case rerun V2Session (30).
- Do not add a production null-guard for group 1 (see above). `requireNonNull` would flip green mock-based tests,
  for example `LmdbMemoizedPriceClosureTest`.
- If 1c-v is decided as a real regression, any production fix must leave
  `LmdbPackedRepeatedVariableAccessCostTest.fullyPrefixBoundInputDoesNotClampTheIsolatedFactor`,
  `fullyConstantIsolatedFactorUsesThePerInvocationBound` and `isolatedScalarFactorCannotInferBoundOrMixedInputAccess`
  green (all in the 205 selection). Emit a separate bound-qualified contextual quantity; do not clamp the isolated rows.

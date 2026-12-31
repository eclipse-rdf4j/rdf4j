# Inventory: how LMDB's learned execution feedback is written, versioned and read by planning

Date 2026-11-10. Read-only survey of the working tree of `/Users/havardottestad/Documents/Programming/rdf4j-small-things`
(branch GH-0000-lmdb-predicate-guarantees, uncommitted state). No file in the repository was changed, no test was run.
Design under specification: `.agent/designs/GH-0000-cache-validity-under-execution-feedback-2026-11-10.md`.

Conventions
- Paths without a directory are in `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/`. `OFS` = `LmdbOperatorFeedbackStats.java`,
  `FLM` = `FrontierLearningModel.java`, `PLS` = `PlanLifecycleStore.java`, `MFLS` = `LmdbMappedFrontierLearningSession.java`,
  `FSS` = `LmdbFilterSelectivityStats.java`, `LFS` = `LmdbLearnedFilterSelectivity.java`, `ER` = `LmdbEstimatorRuntime.java`,
  `PPC` = `LmdbPipelinePlanCache.java`, `PDC` = `LmdbPlanDecisionCache.java`, `packed/` = `core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/packed/`,
  `DES` = `core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/impl/DefaultEvaluationStrategy.java`.
- **[V]** verified by reading the lines myself. **[V-sub]** lines opened by a delegated read-only reader (sections D and E and
  parts of G); the ones I re-opened myself are marked [V]. **[I]** inferred (from call graphs, grep absence, or arithmetic).
- Line numbers are the current working tree. The design note and the F1 summary cite older numbers: the typed tick is now
  `OFS:717` (note says 703), the exact-fact assignment is `OFS:741-757`.

---

## A. Writers of the observation clock `feedbackEpoch` (`OFS:271`)

### A.0 Mechanics
- `nextFeedbackEpoch()` `OFS:3987-3994` [V]: without a prepared publication it is `return ++feedbackEpoch;`; inside one it bumps
  `++preparedFeedback.nextEpoch` and *queues* `publishPrepared(() -> feedbackEpoch++)`, so the tick is applied only if the
  publication runs.
- `prepareFeedback` `OFS:1102-1133` [V]: `new PreparedFeedback(feedbackEpoch)` (1107); runs the preparation; if any mutation was
  queued, `publication.publish(...)` runs all queued mutations in order with `applyingPreparedFeedback = true` (1115-1126). A
  declined publication (authority false, or `LmdbFeedbackReadAuthority.publish` failing a non-blocking `tryReadLock`,
  `LmdbFeedbackReadAuthority.java:98-120` [V]) applies nothing and does not tick.
- `appliedFeedbackEpoch(captured)` `OFS:3996-3998` [V]: while applying prepared mutations, stamps use the live `feedbackEpoch`,
  not the epoch captured at preparation.
- Typed publication clears any prepared context first: `publish` `OFS:655-674` sets `preparedFeedback = null` (659), so
  `publishInScope` ticks directly [V].
- There are **nine** `nextFeedbackEpoch()` call sites, not eight [V, rg]: 717, 1437, 1765, 2289, 2312, 2336, 2360, 2377, 2476.

### A.1 The nine call sites

| # | Site | Stored state mutated in the same publication | Can it be a no-op? | `changed` flag | Reachable from production? |
|---|---|---|---|---|---|
| 1 | `publishInScope` `OFS:717` | model cells via `observeResolved` (727-728), lifecycle (733-740), exact fact (741-757), filter cells (758-761), typed semi-anti distinct (762-774), `dirty` (775-777) | **Yes.** The tick is unconditional once the rejection guard (678-690) and the filter-outcome early return (713-716) are passed, and it precedes every mutation. Every mutation below can decline: `observeResolved` returns false on released/old-generation cells (`FLM:205-207`), features not admitted (`FLM:222-224`), `unboundPopulationObserved == false` (computed `OFS:724-726`, gates `FLM:226,240,256,289`), contract flags; lifecycle needs `destination.lifecycle != null && unboundPopulationObserved`; exact fact needs `exactLogicalCardinality && opens==1 && !openedWithBoundInput` (741-742); filter needs cells and `semanticallyValid`; distinct feedback needs `available()`. F1: 44-54 % of accepted publications changed nothing. | Computed (`boolean changed` 727). It only drives `dirty` (775-777); it does **not** influence the tick. Truthfulness per component: see A.2. | **Yes** [V]: `LmdbEvaluationStatistics.publishRuntimeFeedbackTargets:478-509` → `OFS.publishRuntimeFeedbackTargets:475` → `target.publish` → `BoundRuntimeFeedbackDestination.publish:893` → `publish:655` → `run:899-905` → `publishInScope`. F1: all 9,807 ticks came from here. |
| 2 | `recordSemiAntiOutcome` `OFS:1437` (prepared path) | `semiAntiBySurface` counts (1425-1435), `frontierOriginSemiAntiSurfaces` (1439-1446, only if #3-style frontier recording succeeded), eviction + `dirty = true` unconditionally (1449-1453) | The counts always change when reached (`SemiAntiCounts.add`), but the state is **planner-invisible in production** (C.2). | None; `dirty = true` unconditional (1452). | **Effectively no.** The production caller `MaterializedExistsFilterIteration.java:537` builds the observation with `rootCompleted = false` (last record component, `EvaluationStatistics.java:171`), so `OFS:1414` (`!observation.rootCompleted()`) returns before any write [V]. The only other caller is the legacy completed-tree pass `OFS:1253-1257`, reachable only on the legacy path (see "legacy path" below). |
| 3 | `recordFrontierOutcome` `OFS:1765` | legacy logical/physical model writes, legacy exact fact (1832-1838), legacy lifecycle (1857) | – | none | **No (dead in production)** [V]: returns at 1760-1763 when `optimizer.frontierStateDigest` is absent; the constant (205) is read at 1471 and 1753 and written nowhere in `core/**/src/main` (rg). The re-review finding holds. The same guard makes `recordFrontierSemiAntiOutcome` (1471-1476) return false, so everything it writes (frontier semi-anti origin set, `observeLogicalDimension`, `observePhysicalOrLegacy`, `recordPlanLifecycleOutcome` at 1527) is also unreachable. |
| 4 | `recordDirectOperatorOutcome` `OFS:2289` | `learnedByOperator` (2291-2292), rule-steering counters (2297, 4252-4281), eviction, `dirty` | Counts always change when reached. | none (`dirty` unconditional 2300) | Legacy path only (see below). `learnedByOperator` **is** planner-visible (C.3). |
| 5 | `recordMultiplierOutcome` `OFS:2312` | `learnedMultipliers` (2313-2318) | always changes when reached | none | Legacy path only; state planner-invisible (C.3). |
| 6 | `recordPlanShadow` `OFS:2336` | `shadowByOperator`, `planCandidates` (2337-2344, 4093-4107) | always changes | none | Legacy completed-tree pass only; state planner-invisible (C.3). |
| 7 | `observePlanCandidate(TupleExpr, …)` `OFS:2360` | `planCandidates` | – | none | **No production caller** [V, rg over core main incl. queryalgebra]. Tests only. |
| 8 | `observePlanCandidate(LeoPlanCandidate, …)` `OFS:2377` | `planCandidates` | – | none | **No production caller** [V, rg]. Tests only. |
| 9 | `recordShadowOutcome` `OFS:2476` | `shadowByOperator` (2477-2482) | always changes | none | Legacy path only; state planner-invisible. |

**The legacy (untyped) observe path** — sites 2, 4, 5, 6, 9 — is entered through
`LmdbEvaluationStatistics.recordOperatorOutcome:545-569` → `OFS.observe(…, publication):1079-1082` → `observe:1151-1160`. Its only
production trigger is `NodeTelemetryAccumulator.java:205` (`if (publishOperatorOutcome && …) recordOperatorOutcome(node)`) [V].
`publishOperatorOutcome` is `true` at `DES:637-638` (non-precompiled path, only when `trackResultSize`), `DES:1121-1122`
(`timeDecorator`, only when `trackTime`), `DES:3436` (legacy `ResultSizeCountingIterator` ctor), and `!runtimeFeedbackTarget.active()`
at `DES:1045-1046` [V]. The decorator is installed only when `trackResultSize || target.active() || expr.isRuntimeTelemetryEnabled()`
or `trackTime` (`DES:1000-1007`) [V]. So the legacy path runs only under explain/timing/runtime-telemetry evaluation, for nodes
without an active typed target [I from those lines]. In the public-API workload of F1 every tick was a typed publication (910 of
910 evaluations) [measurement, not re-verified].

### A.2 Truthfulness of `changed` in `publishInScope` (where it is set true without a planner-visible change)
- **Exact fact `OFS:741-757`**: `destination.exactFact.rows = observation.actualRowsSum(); … statementMutationStamp = appliedStatementMutationStamp; … changed = true;` — unconditional; no comparison with the previous rows/stamp [V]. F1: 485 identical rewrites vs 2 real changes.
- **Lifecycle `OFS:738-739`**: `changed |= destination.lifecycleStore.observeResolved(...)` → `PLS.observe:241-297` returns `true` for every valid observation (259, 268, 275, 296), including the case where `verifiedChanged` is false and no transition happened [V]. Stored side effects that always occur: `entry.lastEpoch = Math.max(...)` (247) and `group.history.append(...)` (271). `lastEpoch` is never read by any decision (only written 247 and persisted 546) [V]; `history` is read only by `observe` itself (`periodTwo`, 272). The truthful signal already exists: `PLS.revision` is bumped only on `verifiedChanged` (293-295), a transition that changes state or reason (443-449), a last-good marker change (435-440), admission (388) or eviction (411).
- **Typed semi-anti distinct `OFS:762-774`**: `typedSemiAntiDistinct.computeIfAbsent(...).add(distinctFeedback); evictOldestIfNeeded(...); changed = true;` [V]. `add` (`OFS:4689-4701`) always increments stored counts, so a stored value does change, but **no production code reads it**: `typedSemiAntiDistinctEstimate` (`OFS:1648-1656`) has no caller outside the class [V, rg].
- **Model `OFS:727-728`**: `FLM.observeResolved:203-336` returns `changed = censoredChanged | posteriorChanged` [V]. `mergeCensored` (`FLM:840-856`) is truthful (`if (merged.equals(previous)) return false;`). `posteriorChanged` is true iff `observeAbsolute`/`observeResidual` added a finite observation (`FLM:480-504`), which always changes the stored sufficient statistics (count, weight, sum). It does not mean the point estimate the planner applies moved: e.g. a log-value of 0 observed into a cell whose mean is 0 keeps the posterior mean at 0 (F1's 69 "zero change" keys), while count, precision and variance still change [I from `Posterior.update`, `FLM:1770-1778`]. Whether a model change is "planner-visible" also depends on inputs the writer cannot see (the planner's `predicted` raw estimate, its feature envelope, the gate; see H.6).
- **Filter `OFS:758-761`**: `changed |= filterStatistics.recordRuntimeFeedback(...)`, true only after a non-zero count was added (`FSS:416-427`) [V-sub]. Stored change is real; the ratio may be unchanged and the generalized cell is hidden when the exact one hits [V-sub].
- **LFS** is recorded *before* the tick at `OFS:706-712` (`destination.learnedOutcome.record(...)`) and does not contribute to `changed`; LFS bumps its own revision on every accepted record (D.2) [V for 706-712].

### A.3 Direct increments of `feedbackEpoch`

| Site | What it does | No-op possible? | Planner-visible? | Reachability |
|---|---|---|---|---|
| `reset()` failure branch `OFS:926-931` | `learnedStateUnavailable = true; runtimeTargetGeneration++; feedbackEpoch++;` | No stored value changes. | Yes: every read is withheld (`adaptiveEvidenceAllowed()` returns false when `learnedStateUnavailable`, `OFS:4382-4384`; `exactCardinalityFact` 2169; `typedSemiAntiDistinctEstimate` 1650). | Only if `clearLearnedState` throws; the throwing hook in tests is the `LearnedStateObserver` ("Only tests install it", 555-562) [V]; in production only on an unexpected RuntimeException [I]. |
| `clearLearnedState` `OFS:967` | clears every map, `frontierLearning.clear()` (`FLM:989-1000`: generation++, revision++), `planLifecycle.clear()`, `leoSurfaceStats.clear()`, steering state; `runtimeTargetGeneration++` (940, always) | Ticks only when `hadOperatorEvidence || hadSurfaceEvidence` (941-948). That test counts **zero-evidence** objects: empty model cells created by `lease` at precompile (`FLM:1187-1209`, counted by `keyCount()` 981-983), empty exact-fact cells created at resolve (`OFS:459-462`, 2203-2210), lifecycle entries admitted by planning (`PLS:132-138`, 382-390). So it can tick when nothing a planner reads existed [V for the code, I for frequency]. | Yes when evidence existed. | `reset()` ← `recordStoreMutation` (1021-1029: policy `reset` or more than 512 predicates), `LmdbSailStore:14590` (post-commit failure), `14634-14639` (`degradeLearnedServices`), `8184` (initial load discard) [V]. |
| `recordStoreMutation` `OFS:1054, 1070` | `feedbackEpoch = feedbackEpoch + mutationDecayEpochs(extent)`; `mutationDecayEpochs` = `max(1, round(min(1, 2·fraction)·2048))`, 2048 when the extent is unknown (1372-1380). Same call: `runtimeTargetGeneration++` (1019), `planLifecycle.markAllStale()` (1031), `typedSemiAntiDistinct.clear()` (1043), LEO-surface decay (1056-1060), `frontierLearning.decay(decayFactor)` (1061-1066) | Guarded by 1038-1040 and 1067-1069: ticks when `hasLegacyEvidence || surfaceChanged || lifecycleChanged`. `hasLegacyEvidence` (1033-1036) counts empty model cells and does **not** include `exactCardinalityFacts`. `decay(1.0)` returns without change (`FLM:1014-1016`), yet the clock still moves ≥ 1. | Yes: decay scales every model cell's weight (`FLM:1018-1039`), lifecycle entries become STALE. Exact facts become invisible through the live stamp check (`OFS:2181-2182`), without this method. | Production post-commit: `LmdbSailStore:14584-14593` [V]. |
| `loadIfPresent` `OFS:3155` | `feedbackEpoch = Math.max(feedbackEpoch, loadedEpoch);` inside `synchronized (this)` (3134-3166) together with wholesale replacement of all maps, the model and the lifecycle store | Runs only from the constructor (`OFS:349-351`), when `feedbackEpoch == 0`, so it simply restores the persisted value. | n/a (before publication of the provider). | Construction of a provider: `LmdbSailStore:8147-8149` [V]. |

### A.4 The model's own revision (`FLM:102`) follows the clock
`revision = Math.max(revision + 1L, Math.max(0L, epoch));` on every posterior change (`FLM:333`, `413`, `437`, `467`) [V];
`revision++` on `clear` (999) and `decay` (1039); restored from the sidecar (`FLM:1170`). Because `epoch` is the feedback
epoch of the publication, the model revision jumps over every no-op tick since the previous model write. This matters for B.1.

---

## B. Uses of the epoch as a value (not as a version)

| # | Reader | Formula | Planner-visible? | Can a planner-visible value change only because the clock ticked? |
|---|---|---|---|---|
| B.1 | **Frontier model epoch decay**, every `exactPosterior` (`FLM:754-767`) and legacy `posterior(FrontierLearningKey)` (`FLM:534-568`) | `statistics(counts, dimension, revision)` → `MutableStatistics.snapshot(currentEpoch)` (`FLM:1686-1691`): `scale = 0.5^((currentEpoch - lastEpoch)/4096)` applied to weight, sum, sumSquares (not count, `FLM:1749-1754`). `currentEpoch` is the **model revision**, `lastEpoch` is the publication epoch stamped at write (1662, 1699). Half-life `EPOCH_DECAY_HALF_LIFE = 4096` (72); switch `rdf4j.optimizer.lmdb.frontierEpochDecay`, default on (84-86). | Yes: this is the posterior every `logicalDecision`/`physicalDecision` uses (C.1). Weight drives the posterior mean (`BASE_PRECISION 0.05`, 42; `Posterior.update` 1770-1778), the correction cap `ln(4)·weight` (54, 763), the variances and therefore the corrected value and its bounds (`FLM:858-889`, `890-920`). The gate uses `count`, which is not scaled, so gate outcomes do not decay. | **Not at the tick itself**: reads use the model revision, which does not move on a no-op tick [V]. **At the next posterior change of any cell**, the model revision catches up with the clock (A.4), and the read value of *every other* cell changes by the factor accumulated over all intervening ticks, no-op ones included [V for code, I for consequence]. So "advance only on change" (step 1) remains exact for this reader, because every move of the model revision is caused by a counted write, clear or decay. Per-cell versions (step 2) are **not** exact for it: cell X's read value changes when cell Y is written. Magnitude [I]: about 1,100 ticks per F1 round give scale ≈ 0.83 per round for an unrefreshed cell; a commit adds up to 2,048 ticks (A.3) ≈ 0.71. Where the cap binds (low weight, large mean), the corrected value moves proportionally to the cap, e.g. ×4 → ×2 after 4,096 ticks for a one-observation cell. |
| B.2 | **Legacy learned operator confidence**, `OFS.estimate:2529-2530` → `LearnedOperatorCounts.estimate(..., feedbackEpoch)` (4861-4909) | `confidenceModel.decayedConfidence(currentEpoch, 4096)` (4884-4886); `LeoConfidenceModel.decayedConfidence` (`core/queryalgebra/.../leo/LeoConfidenceModel.java:217-227`) decays whenever `currentEpoch != lastEpoch` | Yes when the store holds `learnedByOperator` entries for the key: `LmdbPackedCostModel:2502-2521` applies the blended rows (`output.setRows(...)`), gated by `shouldExposePlanningEvidence` (`OFS:3346-3350`; default rollout `SAFE_CARDINALITY_CORRECTION` has cardinality correction on, `LeoRolloutProfile.java:38,110`). Returns null for `StatementPattern` (4880-4881), so `LmdbStorageEstimatorEvidence:352` gets nothing from it. | **Yes, directly**: `currentEpoch` is `feedbackEpoch` itself, so every tick, including a no-op one, moves the confidence and the blended rows. Population [I]: only the legacy observe path (A.1 #4, explain/telemetry evaluation) or a loaded sidecar writes `learnedByOperator`; empty in the F1 configuration. If such cells exist, decoupling the planning revision from the clock leaves this reader stale. |
| B.3 | `multiplierEstimate` `OFS:2596-2597` | `decayedConfidence(feedbackEpoch, 4096)` | No: only caller `ER.operatorMultiplierFeedback:619-628` has no caller [V, rg]. | n/a |
| B.4 | `rankPlanCandidates` `OFS:2438` → `PlanCandidateCounts.confidence(feedbackEpoch)` (5366-5380) | half-life decay of age | No: `rankPlanCandidates` is reached only through `LmdbEvaluationStatistics:572-575`, and nothing in production calls that [V, rg]. | n/a |
| B.5 | Rule-steering cooldown `ruleSteeringActive` `OFS:4248-4250` (`feedbackEpoch >= ruleSteeringCooldownUntilEpoch`, set at 4275-4276) | comparison | No: used by `ruleHints`/`planRankingHints`, reached only from `memoFeedback` (2671), which has no production caller [V, rg]; the property defaults to false (`Boolean.getBoolean`). | n/a |
| B.6 | Eviction order | `OFS.evictOldestIfNeeded:3608-3617` (insertion order); `FLM.evictOne:1223-1233` (insertion order, unleased); `FLM.evictOldestExactKey:1235-1250`; `PLS.evictOneOrdinary:392-416` (insertion order, ordinary states); exact facts `OFS:2217-2236` (no fact or stale stamp first, then insertion order); FSS surface cap (insertion order, D.1) | – | **No epoch involved** [V]. (Evictions are themselves silent planner-visible changes; see H.3.) |
| B.7 | `PlanLifecycleStore` decisions | `entry.lastEpoch` is written (247) and persisted (546) only | No | No [V]. |
| B.8 | Exact facts | `fact.statementMutationStamp == currentStatementMutationStamp` against the **live** stamp supplier (`OFS:2181-2182`) | Yes | Not epoch-dependent; they disappear on a commit without any write here [V]. |
| B.9 | LEO surface stats (`LmdbLeoSurfaceStats`) | epoch-stamped records, decay on mutation | No: `recordFanout` and the readers (`evidence`, `estimateFanout`) have no production caller [V, rg]; only a loaded sidecar populates it. | n/a |
| B.10 | Filter stats / learned filters | not epoch-based. FSS live sampling uses randomness and the wall clock (`FSS:1930, 2024`; deadlines), LFS gates hits on the live data revision (`LFS:160-161`) [V-sub] | Yes | Not via `feedbackEpoch`; see D. |

---

## C. The planner-visible read surface

### C.1 Learned model, exact facts, lifecycle: a small set of choke points
In the default configuration (`FrontierEstimatorMode.AUTHORITATIVE`, `config/LmdbStoreConfig.java:329`), a planning that obtains a
mapped Frontier session (`LmdbPackedCostModel.openSession:213-289` → `LmdbFrontierStatisticsCostSession` constructor, which creates
one `MFLS` per cost session at `LmdbFrontierStatisticsCostSession.java:114`) reads the learned model **only** through four
`MFLS` call sites [V]:

| Call site | OFS method (synchronized on OFS) | Model method (synchronized on FLM) | Cell(s) actually read | Miss distinguishable? | Pinned per planning? |
|---|---|---|---|---|---|
| `MFLS.logicalEstimate:573-583` | `logicalDimensionDecision` `OFS:2140-2149` | `logicalDecision` `FLM:579-598` | (a) `logicalExact[LogicalPosteriorKey(logicalKey, applicability)]` dimension stats, decayed (585); (b) `logicalExact.containsKey(...)` (587-588); (c) **scan** of all `logicalExact` keys for the same logical key with another applicability (`hasDifferentLogicalApplicability` 795-806); (d) `featureCalibrations[applicability]` count, distance, threshold (775-792); (e) `logicalCensored[(logicalKey, applicability, dimension)]` (595). Inputs: `features`, `predicted`. | Partly: no cell → gate `INSUFFICIENT_SUPPORT` with `exactCellObservations = 0`, or `INAPPLICABLE` when another applicability is known; estimate null. "Absent" vs "present with 0 observations" differs only in the INAPPLICABLE branch. Adaptive evidence off → `INAPPLICABLE` (2145-2148). | Yes: `pinnedPosteriors.computeIfAbsent(key, …)` (`MFLS:578-580`), key `"logical|" + logicalKey + applicability + dimension + featureMemoSuffix(features, predicted)` (575-577). The same cell can be read under several `predicted` values. |
| `MFLS.physicalEstimate:600-602` (logical population) | `physicalDimensionDecision` `OFS:2151-2161` | `physicalDecision` `FLM:608-632` | `physicalExact[PhysicalPosteriorKey(logicalKey, physicalKey or sourceRowsPredictor for SOURCE_ROWS, applicability)]`, `containsKey`, scan for other applicability (808-821), calibration, `physicalCensored` (628-629) | as above | Yes, `pinnedPosteriors` (597-602) |
| `MFLS.physicalEstimate:588-594` (independent event population) | `physicalDimensionDecision(PhysicalEventKey, …)` `OFS:2243-2253` | `physicalDecision(PhysicalEventKey, …)` `FLM:634-658` | `physicalExact[PhysicalPosteriorKey(EventPopulation(eventKey), physicalKey, applicability)]`, `containsKey`, **full scan** of `physicalExact` (646-653), calibration | as above | Yes, `independentPosteriors` (92, 590) |
| `MFLS.apply:303-306` | `exactCardinalityFact(logicalKey, applicability)` `OFS:2185-2188` → 2168-2183 | – | `exactCardinalityFacts["efk1|" + enc(logicalKey) + "|" + enc(applicability)]` (2190-2197); visible only if the stamp equals the live statement-mutation stamp | **No**: NaN for no cell, empty cell, stale stamp, facts disabled, state unavailable | **No**, re-read at every `apply` |
| `MFLS.applyLifecycle:759-761` | `planLifecycleDecision` `OFS:2647-2665` | `PLS.decision:132-204` | `entries[LifecycleKey(logicalKey, physicalKey, applicability)]`, group cell `groups[GroupKey(logicalKey, applicability)]`, and a **scan** of all sibling entries' `planned.upper` (`bestEligibleAlternativeUpper` 206-219) | **No miss**: a miss *admits* a new entry (137, 382-390); capacity refusal returns reason `monitoring-capacity-protected` (139-144) | No |

Notes:
- The lifecycle "read" mutates (H.4). In the default rollout (`planLifecycleEnforced = false`, `LeoRolloutProfile.java:38`) the
  decision returns `MONITORING`, eligible, `comparisonCost = envelope.point()` (`PLS:165-171`), so it cannot change plan choice;
  `PackedMemo.java:1097-1103` uses last-good and comparison only when `lifecycleEnforced` is set [V]. It still changes the
  plan artifact: annotations (`MFLS:762-772`) and the runtime contract's `regressionLimit` (`MFLS:791-795`), which governs the
  execution-time BLOCKED/QUARANTINED transitions (`PLS:250-269` via `OFS:739`) [V].
- Every value read in this table is a function of the cell **and** of the model revision (B.1), the shared calibration of the
  applicability, the existence of sibling keys, and planner inputs (`features`, `predicted`).
- Learning keys carry the data and Frontier revisions: `LearningApplicability(..., dataRevision, frontierRevision, 2)`
  (`MFLS:373-375`, `496-498`) [V]. After a commit or a Frontier rebuild every lookup uses new keys.
- `MFLS` captures `runtime.capturePlanningRevisions()` once (127-130) and stamps `revisions.leoRevision()` into annotations
  (557) and into the contract's `modelEpoch` (452, 823) [V].

### C.2 Semi/anti feedback reads: present, but never satisfied in production
- `LmdbMappedSemiAntiCosting.java:294` → `LmdbPackedCostModel.frontierSemiAntiFeedback:900-902` → `ER.frontierSemiAntiFeedback:413-418`
  → `OFS.frontierSemiAntiEstimate:1604-1607` → `semiAntiEstimate(..., requireFrontierOrigin = true)` (1609-1646). Every hit requires
  `frontierOriginSemiAntiSurfaces.contains(key)` (1644-1646). That set is filled only at 1439/1444 when `recordFrontierSemiAntiOutcome`
  returns true, which needs the never-written frontier state digest (A.1 #3), and it is cleared on load (3147-3148). **Always null in
  production** [V]. Key: `SemiAntiSurfaceKey(filter, semanticKind, algorithm)` exact-constants tier, then generalized.
- `semiAntiEstimate(..., false)` via `ER.semiAntiFeedback:406-411`: no caller [V, rg].
- `typedSemiAntiDistinctEstimate` `OFS:1648-1656`: no caller [V, rg].
- So the "semi-anti counts" the design lists as planner-visible are not read by any production planning.

### C.3 Legacy operator reads
- `LmdbPackedCostModel:2502` → `ER.operatorFeedback:608-617` → `OFS.estimate:2497-2541`, and `LmdbStorageEstimatorEvidence:352`
  → `OFS.estimate:2487-2490` [V]. Two reads per call:
  1. `frontierOperatorEstimate` (2543-2568): legacy `FrontierLearningKey` parsed from the node's planned metric
     `optimizer.frontierLearningKey` (written by `MFLS:545` on the *output estimate*, so present on a node only if a previously
     materialized plan's annotations are on the expression [I]). It reads `FLM.posterior` over `exact`, `families` and
     `legacyFamilyPriors` (534-568), decayed by the model revision. In production these maps are filled only from a loaded sidecar
     (`readLegacySections` 1169-1185) or by `importLegacyFrontierPriors` (`OFS:3122`, 3892), because every live writer is dead (A.1 #3) [V].
  2. `learnedByOperator` with `feedbackEpoch` decay (B.2).
  Miss: null. Not pinned per planning; `synchronized` on OFS.
- Not read by planning in production: `multiplierEstimate`, `planRankingAdvice`, `rankPlanCandidates`, `memoFeedback`,
  `logicalPosterior`, `physicalPosterior` (both overloads), `logicalDimensionEstimate`, `frontierCorrection`, `evidence(LeoSurfaceKey)`,
  `estimateFanout` [V, rg: no caller outside OFS/FLM, or only the dead chains above].
- `learningModelRevision()` (2639) and `planLifecycleRevision()` (2643) have no main caller; one test reads them (E) [V-sub].

### C.4 Filter-selectivity reads: scattered
(Detail in D.) Planner-side callers [V-sub; `LmdbFilterPassSelection:30-62` re-read by me]:
- `LmdbFilterPassSelection.bestAvailable` (snapshot, learned surface, learned filter/template/pattern, cached sample, and a **live sample**
  when confidence < 0.6) ← `LmdbEvaluationFilterServices.estimateFilterPassInScope:233` ← `LmdbEvaluationStatistics.estimateFilterPass:347`
  ← `LmdbFilterSimplifierOptimizer.annotateFilter:1746`, `LmdbJoinPlanSupport:353/362`.
- `mappedOrBestAvailable` ← `ER.patternFilterPassInScope:958-960` ← `LmdbPackedCostModel:2832-2834`. In AUTHORITATIVE mode with
  mapped statistics it returns the mapped fallback without reading FSS (`LmdbFilterPassSelection:53-59`).
- `LmdbStorageEstimatorEvidence:548, 558, 563-566, 595` (zero proof, snapshot, cached/live sample, distinct values).
- `ER.exactStoredTermFilterAnchor:420-435` ← `LmdbPlannerServices:45` ← `LmdbFilterSimplifierOptimizer:410/496`.
- LFS: `estimateQualified` from `ER:938-939`, `LmdbStorageEstimatorEvidence:433-438`, `LmdbEvaluationFilterServices:241-244`.
About seven FSS methods and two LFS methods, reached from about six planner sites.

### C.5 Revision reads during planning (not cell reads)
`ER.rootContext:977-983` calls `leoRevision()` for every estimate root (each takes three monitors in turn); `LmdbCascadesOptimizer:500-501`
reads `leoRevision()` and `frontierPlanningRevision()` for the packed key; `MFLS:127`; the pipeline's `revision()`
(`LmdbQueryOptimizerPipeline:517-519`, captured at 498 before planning and re-read at `PPC:301` after) [V].

### C.6 Planning scope objects that could carry a per-planning recorder [V for existence, I for suitability]
- `ER.PlanningReadScope` (85-88, created in `beginFrontierReadScope` 95-126): a thread-local, request-level scope opened once per
  pipeline run (`LmdbQueryOptimizerPipeline:198-200`) and closed after the lookup/plan/publish. It spans the cache lookup, every
  cost session and the publication check, so it is the natural aggregation point for a whole cache entry.
- `LmdbEstimatorOptimizationScope` (`ER.beginScope:682-715`): thread-local, holds the per-planning estimate caches whose keys
  include `learnedRevision` (E.5).
- `MFLS`: one per mapped cost session, already pins decisions per key. It is the choke point for model reads, but a pipeline run can
  open more than one cost session, and scalar sessions (`LmdbFrontierScalarCostSession`, `LmdbPackedCostModel:216-218, 237, 248, 255, 288`)
  never create one.
- `LmdbFrontierStatisticsCostSession`, `LmdbFrontierScalarCostSession`, `LmdbPackedCostModel`: no separate learned-state reads beyond
  those listed (the scalar session file contains no feedback access) [V for the scalar file, I for the others].
- Detached refresh plans on another thread (`LmdbDetachedPlanRefresh`, E.3), so a thread-local recorder must also be opened there.
- **Summary**: the learned model, exact facts and lifecycle have **few choke points** (5 synchronized OFS methods, all called from
  `MFLS`, plus the legacy `estimate`). The filter evidence is **scattered** across about six planner sites and nine provider methods,
  and some of those reads also write (H.5).

### C.7 Reads at execution time only (exclude from read sets)
- `OFS.resolveRuntimeFeedbackTarget:358-473` at query precompilation (`LmdbEvaluationFilterServices:339`). It leases or creates model
  cells (`FLM.resolve:147-173`, `lease` 1203-1209, may **evict** 1187-1201), resolves lifecycle entries (`PLS.resolve:97-111`: may
  admit or evict, overwrites `entry.planned` at 107), and creates exact-fact cells (`OFS:2199-2215`, may evict 2217-2236). These are
  writes without any revision (H.3).
- `OFS.lifecycleBlocked:585-597` during publication: calls the mutating `planLifecycleDecision`.
- `shouldTrackRuntimeFeedback`, `shouldRecordDirectEvidence` (3335-3344): configuration only.
- `persistIfDirty` (2837), `physicalInventory` (354), `independentPhysicalKeyBytes` (2262), `debugEvidence` (4288).
- FSS `resolveRuntimeFeedbackTarget` (390), LFS `bindOutcome` (121-128) [V-sub].
- Decision-cache `observeExecution` (`PDC:2269-2321`) via `OFS:531-543` [V-sub].

---

## D. The two filter revision components (delegated reader [V-sub]; spot checks marked [V])

### D.1 `LmdbFilterSelectivityStats.planningRevision()` (`FSS:673-675`, field 149; not persisted, 0 after restart)

| Site | Guard | Bump with no planner-visible change? | Reached from |
|---|---|---|---|
| `reset()` failure, FSS:345 | reset threw | no stored change; reads withheld | tests (observer) |
| `clearLearnedState`, FSS:386 | `hasPersistedStats || hasColdSynopsis` (361-364) | yes: zero-total resolve cells count as stats but read as misses | every commit: `recordStoreMutation` resets unconditionally (FSS:448-455) ← `LmdbSailStore:14577`; also 14581, 14634, 8183 |
| `recordRuntimeFeedback`, FSS:427 | non-zero counts (416-418) | partly (ratio may stay; generalized cell hidden on exact hit) | production, `OFS:758-761` |
| `recordPreparedFilterOutcome`, FSS:589 | `if (changed)` | ratio may stay | production native and statistics filter paths |
| `recordFilterOutcome(PatternKey, …)`, FSS:603 | legacy add | – | no production caller |
| `cacheSampleIfCurrent`, FSS:828 [V] | `if (!sampled.equals(previous)) planningRevision++;` | value really changed, but the change comes from **planning-time live sampling** (random, wall clock) | `LmdbFilterPassSelection.bestAvailable:46-47` [V] when confidence < 0.6; `LmdbStorageEstimatorEvidence:565`; background sampling |
| `ColdSynopsisRebuildObservation.complete`, FSS:2680 | stamp unchanged | yes: no content comparison | sketch rebuild |

Silent planner-visible changes without a bump: eviction of a populated `learnedBySurface` cell at the 4,096 cap during
`resolveRuntimeFeedbackTarget` (FSS:399, 2186-2190, 2207-2219); one edge case in `recordPreparedFilterOutcome`; probe answers keyed
on the native transaction id (FSS:1097-1099) change after a commit. Cells: `learnedByFilter`, `learnedByTemplate`, `learnedByPattern`
(rebuilt on load), `learnedBySurface` (`LinkedHashMap<FilterSurfaceKey, LearnedCounts>`, cap 4,096), `sampledByFilter`
(`SampledPassRatio` passRatio/sampleSize/truncated/cacheable), cold synopsis, probe caches. Misses: null/-1 sentinels, mostly
distinguishable; `isExactBoundedFilterZero` false is ambiguous. All revision bumps happen in the same FSS critical section as the
cell change. Persistence: `<estimator>.filters`, `PERSIST_VERSION = 8` (FSS:96); the revision is not persisted. Tests pinning the
revision: `LmdbForegroundFilterSamplingEpochTest#repeatedEquivalentLiveSamplesKeepThePublishedEvidenceRevision` (184-213),
`#changedCompleteLiveSampleAdvancesThePublishedEvidenceRevision` (230-255), `LmdbFilterSamplingSafetyTest` (307-337),
`LmdbPostCommitLearnedStateRecoveryTest:335-354`.

### D.2 `LmdbLearnedFilterSelectivity.planningRevision()` (`LFS:226-228`, field 200; in memory only)
- Only present when `experimentalQueryOptimizations` is on (`LmdbSailStore:7417-7418`); otherwise `leoRevision` mixes 0
  (`ER:638-639`). It is not part of `PublishedProviders`.
- `recordBoundInScope` `planningRevision++` LFS:154. It runs on every accepted record (guard 136-141), including when: the tier is full and
  the key is new (351-353, no stored change); totals are below `MIN_EVIDENCE = 16` (74, 382, invisible); the exact tier hides the
  generalized tier; the exact key is null; the key carries read identity and prepared bindings that no planner reproduces. Production:
  `OFS:706-712`, `LmdbEarlyFilterFeedbackTarget:60-66`, `LmdbPreparedFilterOutcome.record:52`.
- `recordQualifiedInScope` LFS:256: same caveats. Production via `LmdbEvaluationFilterServices.recordFilterOutcomeInScope:281-292`.
- `clear()` LFS:400: unconditional, test-only.
- Silent: the legacy tiers (334-375) write without lock or revision (no production caller). `enabled()` reads a system property per
  call (300-302). Hits become null after a commit through the data-revision check (LFS:160-161) without any write.
- Cells: `qualifiedExact`, `qualifiedGeneralized`, `qualifiedPatterns` (`ConcurrentHashMap`, cap 4,096 per tier, no eviction), keys
  `ReadFilterKey(ReadIdentity, FilterSurfaceKey, preparedBindings)`. Reads: `estimateQualified` (157-188, 282-298); null cannot be
  told apart between miss, below 16, stale epoch or disabled.
- Tests pinning it: `LmdbGenericActualSourceFilterAdmissionTest:136-138`, `LmdbGenericPreboundLearnedFilterCompositionTest:139-141`,
  `LmdbDeferredFilterBoundaryControlTest` (131-133, 213-221, 442-444, 605-672, 822-860, 1408-1410, 1459-1461).

---

## E. Consumers of the revisions (delegated reader [V-sub]; my spot checks [V])

### E.0 Nature of the values
- `leoRevision()` (`ER:630-641`) [V] and `frontierPlanningRevision()` (647-662) [V] are **hashes** (`mixRevision … & Long.MAX_VALUE`):
  non-negative, not monotonic. `learnedEvidenceRevision` (`LmdbEstimatorRevisionSupport.java:22-26`) is a hash of data, LEO and
  Frontier. `capturePlanningRevisions()` (664-673) pins the provider objects, not their values.

### E.1 Pipeline plan cache
- Capture before planning: `LmdbQueryOptimizerPipeline:498, 517-519` [V]. Gate re-read `PPC:188-189` (equality). Key equality and
  routing hash `PPC:208-209, 1221-1232` (hash input). Waiter re-read `PPC:276` (equality).
- **Post-planning check `PPC:291-304`** [V]: `stable = context.revision().equals(currentRevision.get()); … template = stable && retainable ? detachedTemplate(computed) : null;`.
  A null template is a refusal (`Refusal.THIS_PLANNING`). Equality only. Any move of `leoRevision`, including the planner's own live
  filter sample, refuses publication.
- `PPC.evidence(PlanningRevisions)` `675-689` [V]: `EvidenceSnapshot(learnedEvidenceRevision, data, frontier, leo, learnedEvidenceRevision, 0L, {GLOBAL_DATA/"global", FRONTIER/"global", LEO/"global"})`.
- `BuildPublication(..., evidence, evidence, ...)` `PPC:478, 502`: build and current evidence are the same object, so the decision
  cache's STALE check (`PDC:1617-1620`) is a no-op for pipeline builds; line 301 is the real guard.

### E.2 Decision cache `PDC`
- `EvidenceSnapshot` (446-458) [V]: `sameQualityEvidence` is full record equality. `EvidenceDependency(kind, identity, generation)`
  (426-431) [V] and the routing key `(kind, identity)`; `EvidenceKind` already lists `LEAF, JOIN, CORRELATION, LEO, FRONTIER, LIFECYCLE…` (116-128) [V].
- `lookupVersion` `2441-2455` [V]: `evidenceStable = publicationEvidenceEpoch == globalEvidenceEpoch && stabilityEnvelope.covers(...)`;
  replay-only requires exact alias, CONFIDENT and `evidenceStable`, else `replan("replay-only-not-identical")`. Pipeline envelopes are
  `exact(buildEvidence)` (1656), so "covers" means identical snapshot.
- Ranked: CONFIDENT and stable → `Use`; otherwise stale-serve `UseAndRefresh("outside-stability-envelope")` with detached refresh
  (2482-2492), or `replan("detached-refresh-unavailable")`. Equality.
- `Use`/`UseAndRefresh` (148, 175) reject a negative evidence epoch: relies on non-negativity.
- "Newer" rule: `newerThan` (1733-1735) `candidate.dataGeneration() >= retired.dataGeneration() && !candidate.equals(retired)`. Only the
  data generation is ordered; for LEO and Frontier "newer" means "different". `mayReplace` (1689-1724) orders data only.
- Tombstones (`MissDoorkeeper` 2773-2805): data compared by order, LEO through a digest (equality); a non-matching lookup clears the
  tombstone.
- `markEvidenceChanged` (2324-2352) [V] routes a fine-grained change through `reverseEvidence` by `(kind, identity)` and marks families
  SUSPECT or hard-invalid; production callers: none (tests only); reverse-index overflow above `MAX_REVERSE_FAMILIES_PER_KEY = 256`
  (1216) bumps `globalEvidenceEpoch` (2998-3001) [V for lines].
- Refresh and variant publication: CONFIDENT iff build evidence equals current evidence (1905-1907, 2039-2041); epoch equality drops
  stale refresh work (2158, 1295-1296).

### E.3 Detached refresh (`LmdbDetachedPlanRefresh`)
Captures at 184, 203, 247 (via `cacheContext`) and 269; only a data-revision change throws (203-208, 269-276); a LEO change makes the
result PROVISIONAL (`PDC:1905-1907`).

### E.4 Packed plan cache
- `LmdbCascadesOptimizer:500-501` [V] reads `leoRevision()` independently of the pipeline's captured value.
- `PackedPlanCache.Context` equality for exact hits (608-612, 628-635, 780-791); `planHash`/`queryHash` use LEO as hash input.
- **`newerGeneration` `packed/PackedPlanCache.java:1118-1133`** [V]: `Long.compareUnsigned(candidate.context.leoRevision(), incumbent.context.leoRevision()) > 0`
  — treats the LEO *hash* as ordered ("greater means newer"). The only such use; already arbitrary today.
- No post-planning re-read: a packed plan is keyed under the pre-planning LEO even when LEO moved during planning (`PackedCascadesPlanner:1337-1342`).
- `LmdbPackedCostModel.validateStalePlan` (359-367) always replans.

### E.5 Per-scope estimate caches
`EstimateContext.learnedRevision` (`EstimateContext.java:36`, set from `rootContext`) is part of `SemanticEstimateCacheKey`,
`PrefixEstimateCacheKey` and `ScopedFactorCostCacheKey` (`LmdbEstimatorCacheKeys.java:38-154`): equality only, per planning scope.

### E.6 Other consumers
- `LmdbHeuristicFilterPassCache` (store-wide): gate (87-88), hash (93-94), post-compute re-read (139) of `PlanningRevisions`. Equality.
- `RuntimeFeedbackContract.modelEpoch = max(0, leoRevision)` (`MFLS:452, 823`), required ≥ 0 (`RuntimeFeedbackContract.java:190`), only copied.
- `LearningApplicability` embeds data and Frontier revisions and is **persisted** inside lifecycle keys (`PLS:480-488`).
- Diagnostics: `optimizer.frontierLeoRevision` (`MFLS:557`), `optimizer.planCacheEvidenceEpoch` (`PPC:595`), `optimizer.planCacheLeoRevision`
  and siblings (`PackedPlanMaterializer:177-179`) as doubles (precision lost).
- Persistence: no plan cache persists any revision. Only `feedbackEpoch` (and through it the cell stamps) persists.

### E.7 Tests that assert on these values (selection; full list in the delegated report)
- Advance/unchanged on `feedbackEpoch`: `LmdbOperatorFeedbackStatsTest` (401/405 `>`, 442/447 `==`, 466/472 `==`, 1133/1144 `>`);
  `LmdbActualSourceFeedbackReentrantCommitTest` (113 `==`, 121 `>`, 183 `>`, `nestedObservationsEachAdvanceThePlanningRevision`
  208-221 `>`) [V for 100-125, 170-225] — these drive the **legacy** observe path and assert that each nested observation advances
  the revision.
- Persistence through `planningRevision()`: `LmdbScalarWorkInputCompatibilityTest:139` ("the captured sidecar must actually load",
  `> 0L`) [V] and 471; `LmdbOperatorFeedbackStatsTest` 2790, 2837-2840; `LmdbSemanticKindPersistenceTest:169`.
- `leoRevision()` equality: `LmdbPackedPlanCacheTest` 475, 505; `LmdbProviderPublicationCacheTest:83`; `LmdbRolledBackFeedbackTest`
  (109, 144, 180, 215 `==`; 249 `!=`); `LmdbExactFactExecutionContextTest:565-570` (record incl. `learningModelRevision`, `planLifecycleRevision`).
- Pipeline/decision semantics: `LmdbPipelinePlanCacheTest#revisionChangeDuringPlanningPreventsPublication` (1202),
  `#replayOnlyEntryNeverRefreshesOrServesStaleUnderChangedLearnedEvidence` (142),
  `#retiredDecisionIsRepublishedWhenEvidenceMovesAtTheSameDataGeneration` (544) and others; their `context(data, frontier, leo)` fixture
  (1751-1755) fixes `learnedEvidenceRevision = 4L`, so they rely on `leoGeneration` inequality, not on the production hash.
  `LmdbPlanDecisionCacheTest#evidenceRaceRejectsStalePublicationAndKeepsCacheEmpty` (338); `LmdbHeuristicFilterPassCacheTest:78`.
- Packed: `PackedPlanCacheTest#strictAndStructuralKeysSeparateDataAndLeoRevisions` (1194-1214).

---

## F. Persistence

- Operator sidecar `<estimator>.operators` (`OFS:129`), or the alternate `EstimatorSidecar` OPERATOR channel (333-336) [V].
- Writer `writeOperatorPayload` `OFS:2892-2949` [V]: `int schema` = 25 (`PHYSICAL_EVENT_PERSIST_SCHEMA`, 140) if the model holds
  event-population keys, else 24 (`PERSIST_VERSION`, 138); then the `SketchSnapshotIdentity`, `appliedStatementMutationStamp`,
  **`feedbackEpoch`** (2901), `ruleSteeringCooldownUntilEpoch` (2902), `ruleSteeringBadMisses`, the legacy maps, `semiAntiBySurface`,
  `frontierLearning.writeTo` (`FLM:1050-1099`: **model `revision` first (1054)**, then every `DimensionCounts`, each `MutableStatistics`
  with its `lastEpoch` (1713-1719), calibrations, censored bounds), exact facts (rows + stamp), `planLifecycle.writeTo` (`PLS:337-355`:
  **lifecycle `revision` first (338)**, entries with `lastEpoch` (546)), typed semi-anti distinct.
- Loader `loadIfPresent` `OFS:2986-3167` [V]: accepts **only** version 24 or 25 (3024-3027; also in `verifyCurrentOperatorEnvelope`
  3176); identity must match (3028-3031); the stamp must match unless disabled (3032-3036). `loadedEpoch = Math.max(0L, in.readLong())`
  (3038); `FLM.readFrom` restores the model revision with `Math.max(0L, …)` (1170); `PLS.readFrom` likewise (359). Applied with
  `feedbackEpoch = Math.max(feedbackEpoch, loadedEpoch)` (3155) at construction, so effectively "restore". `frontierOriginSemiAntiSurfaces`
  is cleared (3147-3148). Older version constants (13, 14, 17-21) survive only as `version >=` branches that are unreachable behind the
  24/25 check.
- Filter sidecar `<estimator>.filters`, `PERSIST_VERSION = 8`, no revision persisted (D.1). LFS: nothing persisted (D.2).
- **Consistency invariant after restart** [V]: persisted cell stamps (`lastEpoch`) are comparable with the restored `feedbackEpoch` and
  model revision, so epoch decay (B.1) continues across a restart. A second counter persisted separately would not change that.
- **What a second counter or per-cell versions would touch** [I]:
  - Any new header field changes the byte layout of both 24 and 25, so it needs new version constants and loader acceptance. Today the
    loader rejects anything except 24/25, so a version bump without extending that check discards all learned state on upgrade.
  - Per-cell versions would have to go into `DimensionCounts`/`MutableStatistics.writeTo` (`FLM:1307-1341, 1515, 1610, 1713`), the
    exact-fact record (`OFS:2938-2940`), `PLS.Entry.writeTo` (536-547), the FSS/LFS cells (not persisted now).
  - Persistence is **not needed for plan-cache validity**: no plan cache persists entries or revisions (E.6), so caches start empty after
    a restart [V-sub]. Only monotonicity within one process lifetime matters, plus the tests that use `planningRevision()` as a
    persistence proof.
- Tests that pin the format [V for the lines listed]: `LmdbOperatorFeedbackStatsTest:147-148, 251-253, 410-411` (`assertEquals(24, …getInt())`);
  `LmdbPhysicalEventPublicationTest:183` (25), `315` (24), `339` (25), `219-220` (byte-identical before close vs after reopen), 618;
  `LmdbLearnedSidecarJournalStampTest:170` (24); `LmdbPhysicalEventIdentityTest:350, 362` (24);
  `LmdbScalarWorkInputCompatibilityTest:129-139, 462-471` (captured binary fixtures `src/test/resources/legacy-untyped-source.operators`
  and `legacy-memoized-resource.operators`, SHA-256 pinned at 132-134, and `planningRevision() > 0L` as the "it loaded" proof);
  `LmdbSemanticKindPersistenceTest:165-169`; `LmdbLegacyPersistedOperatorFreshnessTest:86, 165`; `LmdbProviderClosePersistenceRegressionTest:100`;
  `LmdbLegacyFileLifecycleTest:110`; `LmdbPhysicalSidecarTestSupport:29-42` (reads the schema int).

---

## G. Concurrency

### G.1 Write side [V]
- One query's typed feedback is published as a **batch under the OFS monitor**: `synchronized publishRuntimeFeedbackTargets` (475, 482)
  loops over all targets (500-530), each going through `synchronized publish` (655, reentrant) → `publishInScope`. Nested monitors inside
  the batch: FLM (`synchronized observeResolved` 203), PLS (`synchronized observeResolved` 113), FSS (`synchronized recordRuntimeFeedback`,
  FSS:415 [V-sub]), LFS (`synchronized recordBound`, LFS:130 [V-sub]). Lock order: OFS → {FLM, PLS, FSS, LFS}.
- The decision-cache observer runs at the end of the batch, still under the OFS monitor (531-543).
- Native publication authority: `LmdbFeedbackReadAuthority.publish` takes non-blocking read locks on the triple and value lock managers
  (98-120); on contention the observation is dropped silently, with no tick.
- Legacy path: `synchronized observe` (1079) and `synchronized recordSemiAntiOutcome` (1405) prepare and apply the mutations under the
  OFS monitor (1102-1133).
- `recordStoreMutation` (1009), `reset` (918) and the load replacement (3134) are under the OFS monitor.
- Early filter targets publish outside the OFS monitor (`LmdbEvaluationStatistics:491-492`) [V].

### G.2 Read side [V]
- Every planning read listed in C.1-C.3 is a `synchronized` OFS method that delegates to a `synchronized` FLM/PLS method. Each single
  read is atomic with respect to a whole publication batch.
- `planningRevision()` (2635) is under the same OFS monitor. Within a typed publication the tick (717) precedes the mutations (727-774),
  but both happen in one critical section, so no reader of OFS can see the epoch advanced without the cells, or the reverse.
- **Across reads a planning is not atomic.** It acquires the OFS monitor once per read, so a publication batch can land between two
  reads of one planning. `MFLS` pins each *decision key* for the session (92, 105), so the same key read twice is consistent, but two
  different keys can straddle a publication. `exactCardinalityFact` and `planLifecycleDecision` are not pinned. Today this is caught by
  the pipeline's before/after equality check (`LmdbQueryOptimizerPipeline:498` → `PPC:301`), which refuses publication. The packed cache
  does not re-check (E.4), and detached refresh only downgrades to PROVISIONAL (E.3).
- **Torn composite**: `leoRevision()` reads the OFS, FSS and LFS revisions under three separate monitors in sequence (`ER:630-641`).
  During a batch FSS and LFS cells are updated (under their own monitors, nested in OFS) and are readable by a planning before the batch
  ends, while the OFS revision is blocked until the batch completes. So a planning can observe FSS/LFS state of a half-applied batch,
  and `leoRevision()` can return a composite that never existed as a whole.
- **Partial application on failure** [I]: the typed tick precedes the mutations and nothing is rolled back if a mutation throws, so
  "epoch advanced, some cells unchanged" can persist. The prepared path applies its queued list in order (1119-1121) without rollback.
- **Self-mutation during planning**: `planLifecycleDecision` mutates the lifecycle store under the OFS monitor during planning (H.4).
  FSS live sampling bumps the FSS revision during planning (D.1); this is one cause of the "LEO moved during planning" refusals
  measured in F2.
- Provider swap: `pinProviderView` (`ER:285-306`) fixes which provider objects a thread uses; a provider publication changes the
  generation that `leoRevision` mixes in, so a swap between the capture and the post-planning check is detected by equality.

---

## H. Contradictions with the design note, and scenarios where a step would be unsound

H.1 **Epoch decay couples every model cell to the clock (step 2 unsound as specified; step 1 fine)**. Facts in B.1.
Scenario: query A's planning reads logical cell X (one observation, weight 1, a large mean, so the cap `ln 4 · weight` binds) while the
model revision is R. Over the next 4,096 accepted publications nothing touches X. Most are no-ops; one writes cell Y, which no plan of
A reads. That write sets the model revision to R + 4,096, X's snapshot weight halves, its cap halves, and the corrected value A would
now compute for X moves by a factor of 2. X's own stored statistics and per-cell version are unchanged, so a step-2 read-set check
serves A's plan. Under step 1 the global planning revision does advance on Y's write, so step 1 alone stays exact. A "cell version
advances when its planner-visible value changes" cannot be maintained without touching every cell on every model write, unless the
decay is made part of the version or of the tolerance.

H.2 **The gate depends on state outside the read cell (step 2 needs more than point reads)**. `logicalDecision`/`physicalDecision`
also read the existence of the key (`containsKey`), a scan for other applicabilities of the same key (`FLM:795-821, 646-653`), the shared
`featureCalibrations[applicability]` (775-792), and censored bounds. Scenario: plans A and B share an applicability (same binding
shape, correlation, bucket, data and Frontier revision). B's execution adds observations to its own cells and, through
`featureCalibration(applicability).observe(features)` (`FLM:331, 436, 466`), moves the calibration's distance threshold. A's gate for its
untouched cell X flips from APPLICABLE to OUT_OF_DISTRIBUTION (estimate becomes null). X's version did not change.

H.3 **Silent changes without any publication or revision**.
(a) `featureCalibration()` is called at the start of `observeResolved` (`FLM:222`), *before* admission. For an unseen applicability it
creates a calibration and, at 4,096 entries, evicts the oldest one (`FLM:823-838`). If the observation is then refused, `observeResolved`
returns false. With step 1, nothing advances, yet every cell of the evicted applicability now gates INSUFFICIENT_SUPPORT.
(b) Precompilation `lease` (`FLM:1187-1209`), lifecycle `resolve`/`admit` (`PLS:97-111, 382-416`) and exact-fact cell creation
(`OFS:2199-2236`) can evict unleased cells, including an exact fact that is still current (the second loop at 2228-2234). This is a
planner-visible change with no tick and no revision; today's global clock does not catch it either.
(c) FSS evicts populated `learnedBySurface` cells at resolve (D.1).
(d) A commit makes exact facts invisible through the live stamp (`OFS:2181-2182`) and makes LFS hits null (`LFS:160-161`) without a revision
bump. This is harmless only because cache keys carry the data revision and learning keys embed it (`MFLS:373-375, 496-498`).

H.4 **The lifecycle "read" writes, and other plannings change its result**. `PLS.decision` (132-204) is called during planning
(`MFLS:759`). It admits entries (`revision++`), overwrites `entry.planned = envelope` (145; precompile does the same at 107), turns STALE
into MONITORING (146-148), and creates group cells. The returned `regressionLimit` comes from `bestEligibleAlternativeUpper`
(206-219), a scan over *sibling* entries' `planned.upper`, which other plannings and precompilations overwrite. Scenario: planning P2 for
a sibling physical alternative overwrites `planned`. A re-planning of P1 now gets a different `regressionLimit` in its contract
(`MFLS:771-772, 791-795`), with no publication and no `feedbackEpoch` change (by design: `OFS:2629-2634` "Lifecycle registry admissions
are deliberately excluded"). So "a lifecycle decision input" is written by planning and precompile, not only by feedback publications;
step 1, scoped to publications, cannot cover it. In the default rollout this changes the plan artifact (contract, annotations), not plan
choice (C.1 notes).

H.5 **Planning mutates the filter evidence it reads**. `bestAvailable` runs a random, deadline-bound live sample when confidence is
below 0.6 and bumps the FSS revision when the sample differs (D.1, H.10). A planning can therefore move the global revision it is keyed
on, and the pipeline refuses to publish. With step 2, a re-planning of an unchanged query can read a different sample. The read set must
treat a sample as a cell that planning itself writes.

H.6 **"Planner-visible change" is not decidable at write time for model cells**. The applied value is
`f(cell statistics, model revision decay, calibration, features, predicted)`; `estimateLogical` clamps to
`[log1p(predicted) - cap, log1p(predicted) + cap]` (`FLM:903-912`), and `predicted` is a planner input. The writer can only report
"sufficient statistics changed" (always true for an admitted observation, A.2). For step 3, gate flips are discontinuous:
`MIN_EXACT_GATE_OBSERVATIONS = 3` and `MIN_CALIBRATION_OBSERVATIONS = 32` (`FLM:35-36`) switch a null estimate to a value. A log-space
tolerance on "the value read" must treat a change of gate outcome, or of null vs non-null, as a change. And because the same cell is
read under several `predicted` values in one planning (`MFLS:575-577`), "the value read at build time" is per (cell, input), not per cell.

H.7 **Design items that the code does not support as stated**.
(a) "semi-anti counts" are not read by any production planning (C.2), so counting them as planner-visible is conservative but buys
nothing.
(b) The legacy `learnedByOperator` reader decays with `feedbackEpoch` directly (B.2). If a store has such cells (explain/telemetry
evaluation, or a loaded sidecar), every no-op tick changes a planner-visible value. A planning revision that stops tracking the clock is
then not exact for that reader.
(c) "nextFeedbackEpoch runs once per accepted publication … and seven more call sites": there are eight more (A.0). Five are on the
legacy path, two have no production caller, one (#3) is dead.
(d) `changed` in `publishInScope` drives only `dirty`; the tick precedes it (717 vs 727). Step 1 has to move the revision advance after
the mutations and derive it from per-component truthful signals (A.2).

H.8 **Absent-then-present must mean "has evidence", not "has a map entry"**. The plan's own precompilation creates empty cells for
every key it misses (`FLM:1203-1209`, `OFS:2203-2210`, `PLS:101-103`) before any observation. If presence is `containsKey`, a step-2 entry
is invalidated by its own first execution even when that execution publishes nothing. Note that the gate itself uses `containsKey`
(`FLM:587-588`): an empty cell turns INAPPLICABLE into INSUFFICIENT_SUPPORT. Both mean "no learning", so the estimate is unchanged, but
the gate annotation in the plan differs (`MFLS:1281-1293`).

H.9 **Ordering and monotonicity assumptions in consumers**. `PackedPlanCache.newerGeneration` (1127-1132) orders LEO hashes. The
decision cache orders only data (`PDC:1733-1735`) and treats LEO "different" as "newer". A planning revision that can repeat a value
would re-block or unblock tombstoned decisions through the digest check (`PDC:2791-2805`). Non-negativity is required (`PDC:148/175`,
`RuntimeFeedbackContract:190`).

H.10 **The pipeline's validity check is where step 2 would have to live**. The decision cache's STALE check is a no-op for pipeline
builds (E.1), and the only post-planning check is `PPC:301`. The decision cache already has a per-dependency structure
(`EvidenceDependency(kind, identity, generation)`, reverse routing by `(kind, identity)`, `markEvidenceChanged`) that is unused in
production. Its reverse index caps at 256 families per routing key and falls back to a global epoch bump on overflow
(`PDC:1216, 2998-3001`).

H.11 **Restart and tests**. Plan caches are not persisted, so a non-persisted step-1 counter is safe for validity. But
`LmdbScalarWorkInputCompatibilityTest:139/471` and `LmdbOperatorFeedbackStatsTest:2790/2837-2840` use `planningRevision()` as evidence
that the sidecar loaded, or that the persisted epoch survived. `LmdbActualSourceFeedbackReentrantCommitTest:208-221` asserts that each
legacy observation advances the revision, even though most legacy writes are planner-invisible (A.1).

H.12 **Instrumentation drift**. `make_shadow_f1.py` wraps the **4-argument** `FrontierLearningModel.observeResolved` (anchor at
script lines 32-34; `FLM:192-195`). The current `publishInScope` calls the **5-argument** overload directly (`OFS:727-728` →
`FLM:203`). Re-running the script on this tree would still find its anchor once and succeed, but would record no production model write
[V for both signatures; I for the measured tree having used the 4-argument call, since F1 recorded 4,278 model writes]. The
exact-fact and `release` anchors still match (`OFS:743`, `781`).

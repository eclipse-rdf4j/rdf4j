# Gap audit: optimizer, estimation, costing, planning, native physical plan

Branch `GH-0000-lmdb-predicate-guarantees`, working tree of 2026-11-22. Read-only: no query was run and no test executed, so every item is a statement about the code, not a measurement.

## Method and limits

- 26 finders (18 by subsystem, then 8 for areas a coverage critic named) reported 194 candidates; 161 were distinct.
- Each was checked by two independent reviewers, one trying to refute the wording, one tracing reachability from the entry point with default flags; a third decided disagreements. 157 survived, 4 were refuted.
- Most survivors were narrowed by a reviewer ("partly"): the text below is the narrowed claim, not the finder's.
- I checked 8 of them against the code myself (marked **checked**). The rest rest on the two reviews.
- Severity is the lower of the reviewers' ratings: 27 medium, 130 low, none high. No surviving finding claims wrong results. One can fail a query with an exception in a race between compile and open (`G97`), one leaves an interpreted path closure deaf to cancellation in places (`H25`), and five describe operators with no memory bound (`G83`, `G84`, `G85`, `G105`, `H23`).
- Not covered: finders capped at 9 findings each left 75 candidates unreported and named 175 files or topics they did not read; both lists are in `findings.json` (`left_out`, `not_covered`).
- Direct adjacency is off in a default store (`G99`), so items about adjacency apply to stores that enable it.

## The gaps, by theme

### 1. The planner and the native engine plan separately

The packed planner picks a join tree, algorithms and build sides; the native compiler flattens that tree and decides again with its own cost model. Neither side sees the other's choice.

- **G6** **checked** (low; reached by ordinary queries with defaults; deliberate, not written down) Native compile flattens the planner's physical join tree and never reads its hash/build-side/memoized decisions. `PackedPhysicalJoinCosting.java:124`
  - The native compiler ignores the packed planner's hash-join decision. Nothing reads joinAlgorithmHint, optimizer.hashJoinBuildSide or leftJoinAlgorithmHint=memoized. Hash-hinted joins are flattened into a reorderable MultiJoinPlan, which the native cost model re-plans, with a native hash join only for exactly two PatternPlan children. The hash hint's only native effect is turning off the NativeBGPOrigin and NativeProjectionAuthorityProof proofs. The planned bushy shape and build side are lost. The "orders of magnitude" cost gap is not shown by the code.

- **G8** (low; reached by ordinary queries with defaults; stated design limit) Native re-orders joins in at least five places with different criteria, none of which compares against the packed planner's chosen order. `LmdbNativeJoinPlans.java:235`
  - Native has several local reorderers (costedLoweringOrder using SEEK+rows work, safeOrderedPromotion using 1+rows, factorized structural reorder, sinkUnconsumedPatterns, neutral-range order). Each uses its own metric. Each starts from the compiler-provided child order, which is the planner's order, and deviates only on a strict gain by its own metric. So each does compare against that order, just not in a shared unit. The narrow true gap: LmdbNativePlanExecutionProfile.multiJoin prices derivedPlan(mask), the unswapped order, while lowering can execute derivedPlanForLowering when extra guaranteed bindings exist.

- **H1** (low; reached by ordinary queries with defaults; deliberate, not written down) Native join-order pricing prices constant-bound probes at a predicate-wide average and never reads the planner's per-invocation rows; every native reorder adopts any strict gain under that model. `LmdbNativePatternPlan.java:649`
  - The native probe price for `?x p :C` with ?x bound is the predicate-wide edge probability, the same for rare and common C. The planner's per-invocation rows (plannedRowsPerInvocation) are never read in the native evaluation package. costedLoweringOrder takes any strict gain, but only starts from the compiler (planner) order, and only for nested lowering or a neutral-range bag. Two such probes tie and are not swapped. Mispricing matters when a probe is compared with another pattern.

- **G7** (low; needs a non-default setting or a rarer state; stated design limit) Native strategies that are executed by default have no counterpart in the planner (WCOJ/leapfrog, native hash and merge join, factorized tails). `OptimizerRuleCatalog.java:311`
  - The packed planner has no WCOJ, merge-join or factorized-tail alternative (wcoj-multiway is catalogued PROPOSED). It orders and prices a cyclic core as a pairwise plan, so join order and prefix-row estimates ignore the leapfrog the engine later substitutes. The claim that no cost is ever compared is wrong: the native arbiter prices leapfrog against the other native strategies when the plan is opened. The planner does have an independent-hash join, so hash join is not entirely absent.

- **G25** (low; reached by ordinary queries with defaults; deliberate, not written down) Merge join is never proposed, costed or flagged by the packed planner, yet the native LMDB engine runs a default-on merge join at execution. `PackedPhysicalJoinCosting.java:15`
  - The packed planner has no merge-join cost or alternative; MERGE_LATENCY_NS is a registered but unused dimension. The native LMDB engine opportunistically upgrades an already-ordered, uncorrelated two-pattern join (both estimates >= 4096 rows, matching index order) to a leapfrog merge join. It does this at run time through its own arbiter with its own batchCost, and it never reorders joins. So the planner's price is an upper bound and the planner never weighs merge; the claimed wrong join order and hash-vs-dependent choices are plausible but not shown.

- **G72** (low; reached by ordinary queries with defaults; deliberate, not written down) Hash join and merge join exist only for exactly two PatternPlans (interpreter and kernel lowering); 3+ pattern BGPs never get either, and refusal reasons are silent declines. `LmdbNativeHashJoin.java:263`
  - Whole-MultiJoinPlan hash join (interpreter and kernel HashBuild/HashProbe lowering) and the standalone two-sided merge join are admitted only for exactly two PatternPlan children; 3+ pattern BGPs get no hash join, and rejections are only recorded as strategy declines. Merge-style probing for 3+ patterns does exist per stage in LmdbNativeChunkPipeline (tryPlanMerge, default on) when keys align with the root scan order. Hash with an intermediate side is bushy-only (tryOpenBushy).

- **G104** (low; reached by ordinary queries with defaults; deliberate, not written down) Planner-chosen memoized OPTIONAL is not what the native engine runs (right pattern declined, different caps). `PackedPlanMaterializer.java:920`
  - Quotes are real and 'leftJoinAlgorithmHint' is never read in the LMDB native code. But the native engine does not drop caching for a single-pattern OPTIONAL RHS. It uses PatternPayloadProbe (a keyed hash, 1M-row cap, built after 1024 probes) in place of RightMemoProbe. The cost model is only approximated for patterns with at most one varying slot (a bare seek, nothing to cache) and for the warm-up lag. For fragment RHS shapes, the native per-key cap (16,384 rows) differs from the planner's total-row cap (1M rows, 65,536 keys). That is a narrow pricing mismatch.

- **G103** (low; needs a non-default setting or a rarer state; not deliberate) Planner semi/anti algorithm (streaming / memoized / materialized-hash) is ignored by the native ExistsFilter. `PackedPlanMaterializer.java:314`
  - Native ExistsFilter never reads the packed planner's semi/anti algorithm, kind or cache-capacity metrics. Native filters always use the compiled sub-plan with its own runtime-adaptive memo and membership probes. Only the ordinary FilterIterator and MaterializedExistsFilterIteration honor the hints. The planned algorithm and cache capacity (and any feedback keyed on them) can therefore differ from the kernel the native engine actually runs.

- **H36** (low; reached by ordinary queries with defaults; not deliberate) Packed runtimeJoinImplementation mirror misses executor hash-join triggers (Difference in scope, result-set modifiers, injected-binding subqueries). `PackedJoinEnumerator.java:12177`
  - The packed runtimeJoinImplementation mirror omits the executor's containsDifferenceInCurrentScope trigger. An unflagged MINUS Difference (e.g. `?s :p ?o MINUS {..} ?s :r ?z`, parsed as Join(Difference, SP)) that is reordered to the right of a join is priced DEPENDENT_ITERATION, while JoinQueryEvaluationStep builds a HashJoinIteration. The planner still offers a hash alternative, gated by 256 rows and hashJoinSafeFactor, so the cost is mispriced, not forbidden. The result-set-modifier and injected-binding-subquery parts were not shown to be gaps; sub-selects are normally scope-flagged and the flag check recurses into children.

- **H37** (low; reached by ordinary queries with defaults; deliberate, not written down) Independent-hash OPTIONAL alternative is offered for right arms containing a nested OPTIONAL, but the executor refuses to hash them. `PackedIncumbentSearch.java:1373`
  - The claim holds as written. The planner offers, costs and stamps a hash OPTIONAL for right arms with a condition-free nested OPTIONAL. The executor's stricter isIndependentEvaluationSafe silently ignores the hash hint and runs the standard dependent LeftJoin. Results stay correct. Only the plan, cost and feedback metadata are wrong.

- **G28** (low; needs a non-default setting or a rarer state; stated design limit) Planner prices only the LMDB B-tree access; the runtime arbiter and native engine choose adjacency vs LMDB with a separate cost model the planner never consults. `LmdbPackedCostModel.java:3870`
  - The packed planner's statement-access pricing (LmdbPackedCostModel.statementAccessQuantities -> LmdbAccessQuantityQuote.packed) is source-agnostic. It prices candidate rows, seeks and opens against an index name, and never consults the adjacency-vs-LMDB arbiter or LmdbNativeAccessFacts' dual-source quote. Adjacency enters planning only as key-domain fan-out (adjacencyKeyDomain). The native engine and arbiter pick sources with their own model. Divergence is real only where adjacency work differs from rows (unbound-predicate directory work, ordering sorts, ranges). No wrong plan is shown.

- **G94** (low; needs a non-default setting or a rarer state; not deliberate) Native cost model prices adjacency node-predicate access at the store-wide directory size, while the store prices and runs it per node. `LmdbNativeAccessFacts.java:276`
  - For a predicate-unbound pattern with a bound subject or object, the native quote adds the plane-wide node-predicate incidence count times 2 x sources to the adjacency interval. That value comes from the profile, which is built once per source with no node identity (LmdbSailStore:18243 and :19992). The store's per-access estimate and its iterator use only the bound node's directory row. The quote's adjacency interval is therefore inflated compared with what the arbiter prices, and it can report LMDB where the arbiter opens adjacency. Needs the opt-in direct adjacency to be active.

- **H7** (low; needs a non-default setting or a rarer state; deliberate, not written down) Actual executed join order and chosen strategy are captured only as an explain string; planned-vs-actual divergence is not detected or fed back. `LmdbNativeRuntimePlan.java:441`
  - The executed join order and strategy are recorded only as a rendered string metric (RUNTIME_PHYSICAL_PLAN), and only when runtime telemetry is enabled. Only explain/tree rendering reads it. Nothing compares it to the planned order or plan hash, and nothing feeds it into the plan cache or feedback.

### 2. The cost model does not see what the query asks for

LIMIT, ORDER BY, DISTINCT, ASK and required orderings reach the planner only as cache-key material.

- **G2** **checked** (medium; reached by ordinary queries with defaults; not deliberate) RowGoal (LIMIT/OFFSET/existence-only) is computed and keyed into plan caches but no cost term ever reads it; Slice/Distinct/Order rows = child rows. `OptimizationGoal.java:124`
  - RowGoal (LIMIT/OFFSET/existence-only) is computed and mixed into the plan-cache hash, but no packed cost term or join choice reads it. Plans under a root Slice or existence check are priced for all rows, so first-row-cheap pipelined plans get no preference. Inaccuracy in the claim: LmdbEstimationEngine.java:245 does estimate Slice, capping its output rows at the limit, but that figure does not change how the join below it is costed.

- **G3** **checked** (medium; reached by ordinary queries with defaults; not deliberate) Physical-property lattice (ordering, distinct, access path, bound masks) is never populated: every memo winner and every join alternative is created and looked up with ANY, so interesting orders cannot influence enumeration. `PackedMemo.java:422`
  - Ordering, distinct, access-path and bound-mask properties are interned only in tests. All memo winners and join alternatives use ANY, and the planner reads only observationOrder from the goal's required properties. ORDER and DISTINCT are priced as fixed wrapper operators (e.g. rows times width for ORDER) on top of the winning join order. No alternative that delivers the required order is kept or compared. The planner's view of the store also reports no supported statement orders.

- **G19** (medium; reached by ordinary queries with defaults; deliberate, not written down) No row/work formula for Distinct, Reduced, Slice, Order, Group; defaults are child rows, a sqrt heuristic and linear sort work, while the n log n sort pricing is unreachable. `PackedIncumbentSearch.java:1932`
  - In the packed planner, LmdbPackedCostModel.estimate gives NaN rows for Distinct, Reduced, Slice, Order and Group. The fallback in PackedIncumbentSearch.outputRows then uses child rows for Distinct, Reduced, Slice and Order, and a sqrt(input)*keyCount guess for Group. ORDER work is linear rows times width. LmdbAccessCostModel's Order/Group/Distinct branch (n log n sort work, memory) is unreachable, because the assembler routes unary operators to assembleComposite. The engine's Distinct/Group/Slice formulas, including NDV-based ones, are not used for these nodes in the packed route.

- **H15** (low; reached by ordinary queries with defaults; not deliberate) OptimizationGoal root requirements are cache-key-only: root ORDER BY ordering, costPolicy, costBound, excludedProperties, semanticScope (ASK existence) never reach the packed memo or cost. `OptimizationGoal.java:125`
  - The root goal's ordering requirement, semanticScope (ASK existence), costPolicy, costBound and excludedProperties never reach the packed memo or cost. They only split plan-cache keys and appear in CascadesPlanner provenance. Only observationOrder (set by the caller, not by ORDER BY) and the search limits are read. ORDER BY still plans as an ORDER operator in the tree, so correctness is unaffected, but the goal cannot steer enumeration.

- **G44** (low; reached by ordinary queries with defaults; not deliberate) Frontier interval, confidence and guarantee never enter plan selection; the objective projection is point workRows only. `LmdbFrontierStatisticsCostSession.java:457`
  - Frontier plannedFrontierLower/Upper/Confidence never enter cross-plan comparison: objectiveScore is workRows, and Pareto dominance uses only the scalar and the quantity vector. They do pick among competing estimates of the same subplan (LmdbPackedCostModel calibratedIntervalUncertainty and moreReliableEstimate). A separate interval, from LEO posterior variance, enters winner selection through lifecycleComparisonCost, but only when lifecycle is enforced.

- **G30** (low; reached by ordinary queries with defaults; not deliberate) OptimizationGoal.estimationTier (CHEAP/EXACT/DECISION_EXACT) is never applied by the packed cost model; all factor costing is hard-wired STANDARD. `JoinFactorCostModel.java:279`
  - Packed factor costing is hard-wired to STANDARD. OptimizationGoal.estimationTier() only feeds the cache hash and goal copies, so an EXACT or DECISION_EXACT goal tier changes only the cache key and never reaches EstimateEvidenceResolver:67 through factor costing. This is narrower than "exact probes never happen": LmdbEstimatorRuntime.exactCorrelatedSurface (:466) hard-wires DECISION_EXACT for finite-surface probes.

- **H13** (low; reached by ordinary queries with defaults; deliberate, not written down) ORDER BY on an expression of projected vars: OrderLimitOptimizer lifts Order above Projection, native row-root then declines it (supportedOrder), so packed sort/top-K/spill tiers are never reached. `OrderLimitOptimizer.java:65`
  - For SELECT ?s ?name ... ORDER BY LCASE(?name) [LIMIT n], where the key's variables are projected by identity, OrderLimitOptimizer lifts Order above Projection. compileRowRoot then declines at the above-projection peel (supportedOrder rejects non-Var keys). The query falls to NativeRootPipeline's BindingSet ArrayList full sort or PriorityQueue top-K. The M-F5 hidden #orderKey slot path and its slot-level sort tiers are not reached. Results are correct; only speed and memory behaviour are lost.

- **G86** (low; reached by ordinary queries with defaults; deliberate, not written down) ORDER BY specialist arbitration quotes the ordered kernel without any sort cost and never prices the general top-K/spill sort against specialists. `LmdbNativeRowStep.java:1937`
  - The ordered-kernel candidates are quoted on input scan work alone, with no sort or heap term, while the ordered-factorized candidate's quote includes SORT_N_LOG2_N. That biases a cost-based choice toward the kernel when both are admissible. The general top-K and spill sort is never a priced competitor, but it is the fallback when no specialist is admitted. The DISTINCT and sealed-projection exclusion is a documented correctness gate, not a cost gap.

### 3. Estimation holes

Shapes where the estimate is a constant or a store-wide figure.

- **G16** (medium; reached by ordinary queries with defaults; deliberate, not written down) AUTHORITATIVE (default) filter estimation only understands finite equality/IN/sameTerm anchors; range, regex, !=, lang/datatype, BOUND and AND filters get a flat 0.5, and any sampled/histogram/learned evidence is deliberately bypassed. `LmdbStorageEstimatorEvidence.java:405`
  - Under the default AUTHORITATIVE frontier mode with a statistics service, filters outside finite equality/IN/sameTerm anchors, and any filter whose input is not a bare StatementPattern, are priced at a flat 0.5 with confidence 0. The sampled, snapshot and learned filter evidence is not consulted, though the legacy estimateFilterPass still reads it. Top-level AND is usually split into separate filters first, so the AND case is narrower than reported.

- **G47** (low; reached by ordinary queries with defaults; not deliberate) Engine join evidence is pairwise only: Frontier join estimates apply to Join(StatementPattern, StatementPattern) while the packed model uses multi-pattern join programs. `LmdbStorageEstimatorEvidence.java:321`
  - The engine applies Frontier join evidence only when both join arguments are bare StatementPatterns with unbound context and invocation count <= 1. For Join(Join(a,b),c), only the innermost pair gets evidence; higher joins and LeftJoin (which never calls applyJoinEvidence) use EstimateMath independence. The packed model uses multi-pattern estimateSubgraph. EvaluationStatistics.getCardinality for LMDB goes through this engine (LmdbEstimatorRuntime.semanticEstimate), so it gets the weaker estimate. The bound-context exclusion is by design.

- **G4** **checked** (low; reached by ordinary queries with defaults; deliberate, not written down) Hash-join candidate estimation never receives Frontier correlation domains, so joint-NDV and exact-joint-key branches are dead and any partial-key hash join is priced as a Cartesian product. `LmdbFrontierStatisticsCostSession.java:416`
  - For an INDEPENDENT_HASH join whose assured lookup mask is non-empty but a strict subset of the possible-binding compatibility mask, candidateRows is the L*R*partitions product, clamped from below by matchedRows. The joint-NDV and exact-frontier-joint-key branches in LmdbHashJoinCosting cannot run in production because no production code builds a FrontierCorrelationDomain. When the masks are equal, the code uses matchedRows and avoids the product.

- **G14** **checked** (medium; reached by ordinary queries with defaults; not deliberate) Composite and negated arbitrary-length property paths get a 1-row, confidence-0 heuristic. `LmdbPropertyPathEstimator.java:53`
  - Any ArbitraryLengthPath whose path expression is not a single StatementPattern (sequence, alternative, negated set, i.e. Join/Union/Filter), or with no direct candidates, is estimated as 1 row, lower 0, upper Double.MAX_VALUE, confidence 0, Kind.HEURISTIC. The estimate resolver passes it through unchanged. No handler for composite paths exists on the packed or mapped cost path. Single-predicate p+ and p* get the fan-out model. The "scheduled early" consequence is plausible but was not traced through plan comparison.

- **H26** (medium; reached by ordinary queries with defaults; not deliberate) Scalar path estimator models only depth 4 (MAX_MODELLED_DEPTH=8 is dead for * and +), caps fan-out at 8 and clamps the both-free closure to 4x edges; native PathPlan.estimate uses another horizon. `LmdbPropertyPathEstimator.java:249`
  - For both-endpoints-free p+ / p*, the new LmdbPropertyPathEstimator models only depth 4 (MAX_MODELLED_DEPTH=8 is reached only when minLength >= 6, which the parser never emits). It caps fan-out at 8 and clamps rows and work to 4x max(direct, domain), so all-pairs closure on long chains is badly under-estimated. The one-endpoint-bound (or constant) branch (:205-222) also uses depth 4 and fan-out 8. It is not bypassed, but it is capped by invocations*targetDomain rather than 4x edges. The native path estimate (unchanged from main) uses a different horizon, with no fan-out cap and 1 row when both ends are known, so the two orderings can disagree.

- **H27** (medium; reached by ordinary queries with defaults; not deliberate) Constant, VALUES and setBinding endpoints of a path are never looked up: first-step fan-out is the predicate-wide average degree. `LmdbStorageEstimatorEvidence.java:183`
  - For an ArbitraryLengthPath with a constant endpoint (including a setBinding-substituted one), the first-step fan-out is the predicate-wide average, direct/sourceDomain. unboundPathEndpoints drops the constant, conditionedFirstStep and the packed mapped-path estimate decline on constants, and the native PathPlan.estimate uses meanFanOut unless a runtime observation exists. I did not verify that a VALUES prefix lacks sketch conditioning.

- **H28** (medium; reached by ordinary queries with defaults; not deliberate) Path execution strategies that the planner cannot see: repeated-start memo, target-set cutoff, bidirectional existence and adjacency seeds, while the planner prices full per-invocation reachability. `LmdbNativePathPlan.java:409`
  - The planner (LmdbPropertyPathEstimator.pathWork, LmdbPackedCostModel:3528) prices path work per prefix row (invocations = prefix rows), with no discount for the repeated-start memo, no target-cutoff pricing, and no ordering alternative that exploits it. Native ordering returns cost 1 for both-bound paths (PathPlan.estimate :177). Both-bound existence has no memo, but tryBidirectionalExistence cuts the per-row BFS cost, which the finding omits and the planner does not model. The planner's single-bound mapped path may track lineage more precisely than the finding implies.

- **G5** (medium; reached by ordinary queries with defaults; deliberate, not written down) Any statement pattern under GRAPH (ACTIVE graph domain) gets no LMDB estimate; one such relation also blanks every later factor and forces the scalar session for the whole query. `LmdbPackedCostModel.java:486`
  - The quoted code is real, but the trigger is too broad. Constant GRAPH <g> over a plain positive BGP is lowered before planning by GraphScopeOptimizer (pipeline line 633) to NAMED_CONTEXTS patterns that regain the DEFAULT domain, so they are priced. Statement patterns stay ACTIVE for GRAPH ?g (an unbound variable name is not a Resource), for GRAPH bodies with OPTIONAL, FILTER, UNION or a subquery, and for datasets with an empty named-graph set. Those patterns get NaN rows. Any ACTIVE relation also forces the scalar session for the whole query (:214) and NaN-prices every factor after it (:336-340). The planner then marks the cost comparison unavailable (unavailableFactorWork, PackedJoinEnumerator ~5969). offerUnpricedExecutableFallback runs only after a provider-work refusal, not on NaN estimates.

- **G45** (medium; reached by ordinary queries with defaults; stated design limit) GRAPH ?g / GRAPH <g> with any non-BGP body: statement patterns and paths inside get no native cardinality evidence (1-row, confidence-0 default); the Graph node also drops its graph-name variable estimate. `GraphScopeOptimizer.java:54`
  - Statement patterns and paths under any Graph node that GraphScopeOptimizer does not lower (variable graph name, or a body that is not a plain StatementPattern/Join tree) get an ACTIVE planning-graph domain. Native evidence is refused for that domain, so the estimate is the 1-row, confidence-0 default. Packed cost model gates also return false. This is a deliberate conservative gate, not an accident, and the Graph pass-through omits ?g NDV.

- **H18** (low; reached by ordinary queries with defaults; not deliberate) Packed domain-fact derivation has no GRAPH case: predicate-range facts seeded inside GRAPH never reach filters or joins above it. `PackedQueryCodec.java:602`
  - Packed domain facts are never propagated through a GRAPH relation: deriveGroupFacts has no GRAPH case, so the Graph group has zero facts. Facts seeded on patterns inside a Graph body never reach a FILTER or JOIN above it. This is real for variable-name GRAPH ?g and for constant-name GRAPH whose body is not a plain positive BGP. A constant-name single-BGP GRAPH is pre-lowered to NAMED_CONTEXTS patterns by GraphScopeOptimizer (before Cascades) and is not affected. INTERSECTION and MULTI_PROJECTION are also missing, but those are rare. The effect is lost precision, not unsoundness.

- **H19** (low; reached by ordinary queries with defaults; not deliberate) Native GRAPH ?g fusion creates unannotated StatementPatterns, so fused patterns compile with an infinite estimate and skip the graph-aware staticEstimate. `GraphScopeOptimizer.java:140`
  - Fused GRAPH ?g BGP statement patterns lose the planner's resultSizeEstimate during lowering. They therefore compile with staticEstimate=+inf, never calling the graph-aware staticEstimate. Native cost and ordering for them fall back to structuralEstimate heuristics. Unannotated patterns outside GRAPH get the same +inf by design (algebraEstimate), so this is not unique to fusion.

- **H20** (low; needs a non-default setting or a rarer state; not deliberate) NativeGraphPlan row estimate is graph-blind: it falls through to store-wide pattern counts. `NativeGraphPlan.java:107`
  - The quoted code is real: algebraRows ignores Graph.getGraphName() and falls back to store-wide pattern counts, and a Join body is taken as max of its children. This only runs when the Graph node has no finite resultSizeEstimate. PackedPlanMaterializer does annotate Graph nodes from recipe.outputRows, and I did not confirm that value is NaN for non-fusible bodies. Leaf estimates under an ACTIVE graph domain are NaN (LmdbPackedCostModel:394).

- **G15** (medium; reached by ordinary queries with defaults; stated design limit) FROM / FROM NAMED (explicit dataset) queries get no mapped Frontier leaf, join or learning evidence at all. `LmdbPackedCostModel.java:850`
  - Queries with an explicit read dataset (FROM, FROM NAMED, or Dataset API) get no mapped Frontier leaf estimate, mapped join estimate, mapped filter refinement, native-prefix population or physical event origins. This is a deliberate refusal, and the code comments say legacy operator keys carry no dataset identity. Leaves fall back to legacyEstimateRows (conventionalStatementPatternRows). The mapped paths run only in AUTHORITATIVE frontier mode.

- **G46** (medium; reached by ordinary queries with defaults; deliberate, not written down) Queries reading an uncommitted changeset overlay are planned with upstream default EvaluationStatistics and no plan cache. `LmdbQueryOptimizerPipeline.java:146`
  - Confirmed as a deliberate, documented limit. When a query's dataset is wrapped in an uncommitted changeset overlay (SailDatasetImpl, for example a read after a write in the same transaction), the pipeline plans with a stock `new EvaluationStatistics()` and no plan cache, and feedback publication is suppressed. The "plans like an empty store" wording overstates it: the planner uses constant heuristics, not empty-store estimates.

- **H32** (medium; reached by ordinary queries with defaults; deliberate, not written down) Between a statement commit and its delta publication (hard-coded 1 s delay) the packed planner never opens its mapped session; the mutation-tail overlay built for this window is bypassed by scoped planning and declines every join. `LmdbPackedCostModel.java:230`
  - After any statement commit on a store with a non-empty Frontier base, and until the delta publishes (scheduled 1 s later, LmdbSailStore:11869), the packed planner opens no mapped session (status is CONFIDENCE_TOO_WIDE) and plans on the scalar session with no mapped evidence. The tail overlay is reachable only via unscoped estimate*Current. The effect is plan quality only; the "hard-coded selectivities" wording is not verified.

- **H31** (medium; reached by ordinary queries with defaults; deliberate, not written down) Frontier delta publication cannot take a transaction above 16,384 journal mutations: such a commit forces a full base rebuild and leaves the in-memory tail empty. `LmdbSailStore.java:11967`
  - A single committed transaction with more than 16,384 journal mutations cannot be published as a delta or held in the in-memory tail. The tail is cleared, the delta path returns BASE_REBUILD_REQUIRED, and a debounced base rebuild is scheduled. Until it publishes, status is CONFIDENCE_TOO_WIDE, then GENERATION_TOO_STALE once the lag passes the limit.

- **G13** (medium; reached by ordinary queries with defaults; not deliberate) Frontier base built on an empty store stays trusted and is never rebuilt after an unjournaled initial run import (stale-empty-base is still open). `LmdbStatisticsService.java:291`
  - As claimed, with one correction on recovery. A READY Frontier base built while the store was empty (covered sequence 0) is never rebuilt after an unjournaled NONE initial run import. The import advances the epoch but not the journal sequence, so acquire() and the delta refresh both treat the base as current. A later journaled write publishes a delta on top of the empty base. That delta carries only the new mutations, not the imported rows. So the trigger is not a "journaled write" as claimed. I did not trace the restart path to its end.

- **G27** (low; reached by ordinary queries with defaults; deliberate, not written down) Join cardinality falls back to hard-coded selectivities (0.10 connected, 0.01 finite-lookup, full product when disconnected) whenever the provider does not refine the join, and for the whole scalar (costSession == null) search. `PackedJoinEnumerator.java:4173`
  - The 0.10/0.01/full-product join selectivities are real. They are only seeds, because provider contextual rows from appendFactor override them. They survive when the provider gives no contextual rows. That happens in LMDB's ScalarPackedCostSession (refineIntermediateJoin is a no-op), and in the Frontier session when its mapped refinement declines. costSession == null occurs only with no cost model.

- **G113** (low; reached by ordinary queries with defaults; stated design limit) Finite-filter / IN anchors are never generated for non-integer numeric stored objects (decimal, double, float) or non-canonical numeric domains. `PackedLogicalRuleProgram.java:3298`
  - The predicate-range anchor rule returns -1, so no anchor is generated, when a filtered literal constant meets a stored range that is not finite and has no matching canonical-form proof. This covers stored decimal, double and float objects, because no canonical flag exists for them. It also covers integer domains without UNIVERSAL_CANONICAL_INTEGER. The effect is a missed plan optimisation, not a wrong result.

### 4. Feedback and learning loops that are half open

Evidence that is recorded and not read, or thrown away sooner than its sibling.

- **G50** **checked** (medium; reached by ordinary queries with defaults; deliberate, not written down) Learned filter selectivity is wiped on every committed statement mutation, while operator feedback decays proportionally per predicate. `LmdbSailStore.java:14652`
  - Every committed write with at least one statement mutation, to any predicate, makes LmdbFilterSelectivityStats.reset() discard all learned filter evidence (by-filter, template, pattern, surface), sampled pass ratios, exact-probe caches, cold synopsis and its sidecar. The operator side decays, resets only on policy "reset" or above 512 touched predicates. The only filter-side switch is sketchEstimatorEvidenceMode "snapshot-only", which disables learning altogether.

- **G32** (medium; reached by ordinary queries with defaults; not deliberate) LmdbPlanDecisionCache runtime-feedback loop is half open: expectedRegret, resource guard, peak memory, lifecycle-block request flag and refresh priority are constants. `LmdbOperatorFeedbackStats.java:672`
  - As claimed, with one qualification. The lifecycle-blocked replan still works through the posterior: observation.lifecycleBlocked is computed from lifecycleBlocked(target) at :613 and ORed into the posterior at :2568. Only the LookupRequest lifecycle and resource flags are constant false. resourceGuardBreached is always false, expectedRegret is always 0.0, and refresh priority is always 0.

- **G33** (low; reached by ordinary queries with defaults; deliberate, not written down) Plan-decision-cache variant machinery is never fed: invocation features, applicability guards, canaries, challengers, cardinality stability envelopes and 8 of 11 evidence kinds are unused. `LmdbPipelinePlanCache.java:896`
  - Initial publication always makes one robust variant with an exact (zero-dimension) envelope. Lookups always use InvocationFeatures.empty(), only 3 of 11 evidence kinds are built, and canaryEligible is never set in production, so canary selection and the canary-fraction config are inert. The claim "no challengers" is wrong: detached refresh adds non-dominating candidates as challengers (:2189). Cheap revalidation by read-log replay exists, but only for LEO-only drift (:2808, onlyLearnedStateDiffers). Data or Frontier revision bumps still invalidate globally.

- **G51** (low; needs a non-default setting or a rarer state; deliberate, not written down) Learned operator multipliers (Filter, Projection, Extension, Distinct, Reduced, Order) are recorded and persisted but never read; legacy Filter feedback branch in the packed cost model is inert. `LmdbEstimatorRuntime.java:626`
  - Learned multipliers for Filter, Projection, MultiProjection, Extension, Distinct, Reduced, Order and QueryRoot are recorded, decayed and persisted. Nothing in production code reads them: operatorMultiplierFeedback has no caller. The packed cost model's Filter clamp at LmdbPackedCostModel:2509 is reachable only when rdf4j.optimizer.lmdb.operatorFeedbackApply=true, which is off by default.

- **G17** (low; needs a non-default setting or a rarer state; deliberate, not written down) LEO plan-level layer is unreachable: plan-candidate store, plan ranking, rule-steering hints and memoFeedback have no production caller; flags default off; reranking hardwired shadowOnly. `LmdbOperatorFeedbackStats.java:2535`
  - The plan-level LEO layer (observePlanCandidate, rankPlanCandidates, memoFeedback, planRankingAdvice/Hints) has no production caller, so the planCandidates store is never populated and rule hints and rankings never reach the planner. Advice is hardwired shadowOnly=true, so even with both flags set the delta is 0. The plan shadow store (shadowByOperator, via recordPlanShadow at :1328) is populated and persisted.

- **G66** (medium; needs a non-default setting or a rarer state; not deliberate) Native-compiled subtrees give the optimizer's operator feedback nothing but filter outcomes. `PackedPlanMaterializer.java:849`
  - When the native compiler claims a whole root, the interior Join, LeftJoin, Union, pattern and group nodes folded into the native step get no per-operator actual-vs-planned feedback. Only the expression passed to precompile (the QueryRoot) is decorated, so at most root-level row counts and filter outcomes reach LmdbOperatorFeedbackStats. Native strategy timing goes to a separate LmdbNativeAdvisoryLearner.

- **H8** (low; needs a non-default setting or a rarer state; not deliberate) Kernel filter-placement feedback (FILTER_FEEDBACK) is recorded by every kernel close but its only reader has no caller; elapsed is always 0. `LmdbFusedKernelRuntime.java:199`
  - Confirmed as stated. Filter feedback is written on every kernel close with elapsed=0 and read only by preferredFilterStage, which is reachable only through chooseFactorizedStage, and that has no caller. Placement is therefore always static, and the 4-observation learned-stage and 12.5% hysteresis logic is dead. If it were wired up, the score would be an absolute reject count, not a rate.

- **G65** (low; reached by ordinary queries with defaults; stated design limit) Advisory learner (the only measured, per-store feedback into strategy selection) is switched off by default; selection runs on hardcoded FOAF-fitted constants. `LmdbNativeAdvisoryLearner.java:117`
  - The advisory learner is off by default (rdf4j.lmdb.advisoryLearner.enabled is false unless set), so ROW and GROUP dispatch choices use the static prior, whose per-feature coefficients were fitted on FOAF stores. This is a documented design choice, kept so decisions match a golden fixture. With only JFR decision events on, scope() returns a throwaway in-memory learner. The TYPE_MATRIX_MORSEL dispatch never takes advice, and the GroupStep:322 GROUP_PHYSICAL quote selection takes none either. The executed GROUP_PHYSICAL decision in NativeGroupResultCursor:296 does take advice when the learner is enabled.

- **G39** (low; reached by ordinary queries with defaults; not deliberate) Mapped Frontier evidence guarantee and confidence are mislabelled: exact leaves become SCALAR_FALLBACK with confidence 0, and every mapped join is MEASURE_UNBIASED. `LmdbPackedCostModel.java:671`
  - As claimed, with two narrowings. The leaf's PackedCostEstimate still carries plannedFrontierConfidence = mappedLeaf.confidence() (1.0 for an exact leaf); the 0 confidence appears only in the stored evidence summary, so restored and intermediate states and restricted intermediate joins inherit it. The native-prefix path at LmdbPackedCostModel.java:4572-4579 does honour the guarantee, so this affects only the leaf and join annotations. Also, CERTIFIED_BOUNDS leaves are downgraded to SCALAR_FALLBACK rather than CERTIFIED_BOUND_ONLY.

- **G41** (low; reached by ordinary queries with defaults; deliberate, not written down) Audit lanes are built, stored and persisted in every Omni shard but never read, and audit Q-error is always NaN. `FrontierStatisticsBuildConfig.java:81`
  - Confirmed as stated. The Omni layout is 6 lanes: 4 design lanes plus 2 audit lanes. The audit lanes are built (FrontierOmniBuilder, FrontierOmniDeltaBuilder over layout.lanes()) and persisted. Only manifest and layout validation reads auditLanes(). Estimators and the center index use designLanes only. auditLeafQError and auditJoinQError are always NaN, because nothing computes them. Their only readers are status and persistence plumbing.

- **G43** (low; reached by ordinary queries with defaults; not deliberate) FrontierStateArena payload and derivation machinery is test-only; production states are summary-only, BOUND_ONLY, and COORDINATED_STAR and most FrontierStateOperation values are never produced. `FrontierStateOperation.java:18`
  - In production the FrontierStateArena is used only as a summary-only interning and export container (intern then exportEvidence) in detachEvidence. Payload composition, derivation, calibration, lease, snapshot and import methods, and the composing FrontierStateOperation values, are never invoked outside tests. Production states carry only the BOUND_ONLY disposition. ProductDistributionSketch is not test-only: EvidenceProfile uses it.

- **G55** (low; reached by ordinary queries with defaults; deliberate, not written down) Zero pass-ratio guard exists only for SAMPLED evidence; LEARNED_* zeros price as exactly zero rows in the packed pattern-local filter route, and the enumerator prefers the raw ratio. `EvaluationStatistics.java:1166`
  - The zero-widening guard in EstimateQuality.from applies only to SAMPLED. In the packed pattern-local filter route (refinePatternLocalFilter), a LEARNED_* zero is priced as exactly 0 output rows. Reachable only when Frontier mode is not AUTHORITATIVE, or AUTHORITATIVE without a statistics service. It takes at least 16 observations, not a few: the qualified tier has MIN_EVIDENCE=16, and a legacy learned zero beats the 0.25-confidence heuristic only above about 22 observations. The BagEstimate transform does widen incomplete zeros.

- **G96** (low; needs a non-default setting or a rarer state; deliberate, not written down) Arbiter learning is wiped on every adjacency publication (regime = state epoch), so measured choice only works on a quiescent store. `LmdbSailStore.java:17626`
  - Every adjacency state publication, including no-change ones such as an EMPTY-record apply, bumps the epoch used as the arbiter evidence regime. This discards the learned per-key samples, and in-flight readers on an older epoch are ignored. Measured choice therefore needs MIN_COMPLETIONS=8 per key within one epoch. Under frequent commits, decisions fall back to the structural choose() rule, which picks adjacency unless LMDB strictly beats it. Root scans never use measurement anyway.

### 5. Native physical plan

Shapes that leave the native route, native operators with no memory bound, and native alternatives that can never open.

- **G9** (medium; reached by ordinary queries with defaults; stated design limit) Sealed projection runs only for an empty, untracked request frame; every setBinding / tracked / active-graph / nested invocation stays on the ordinary evaluator (plan M4 open). `NativeSealedProjection.java:2081`
  - The sealed native projection (OPTIONAL/UNION/BIND/VALUES/path bodies where needsSemanticProjection is true) is only used for an empty, untracked request frame at the root with no active graph or substitution bindings. With setBinding values, a tracked/nested frame, an active graph, or a non-root projection, Choice runs the semantic step: the ordinary evaluator over native single-pattern leaves (exactOriginView). This is documented as open M4 and is slower, not incorrect. Plain pattern-join bodies are not affected, so "never get the native plan" overstates.

- **G75** (low; reached by ordinary queries with defaults; deliberate, not written down) Sealed physical proof accepts one fixed set of plan nodes, planner is called once, and any other alternative it picks (MultiValuePatternPlan, NativeAliasJoinPlan, lexical LeftJoin, NativeValuesFoldPlan, Carrier, ...) sends the whole query to the ordinary evaluator. `NativeSealedProjection.java:1625`
  - The sealed-projection physical proof is a fixed whitelist (Pattern, Path, Values, a few closed leaves). The planner is called once, and a MultiValuePatternPlan, NativeAliasJoinPlan, NativeValuesFoldPlan or lexical LeftJoin makes the proof refuse. Only the sealed row-fusion fast path is lost. NativeRootPipeline then runs the ordinary native evaluator on the same planner output. Nothing re-plans with the alternative suppressed.

- **G76** (low; reached by ordinary queries with defaults; stated design limit) ORDER BY below the projection (non-projected key or expression key) is refused by the sealed proof (plan: reverted, still open). `NativeSealedProjection.java:1369`
  - Only the sealed-projection fast path refuses an ORDER BY below the projection (non-projected variable or expression key) with NODE_CLASS:Order. These queries are not left to the ordinary evaluator. The row-root compiler (LmdbNativeAggregatePlanner.compileRowRoot, reached from LmdbNativeAggregateCompiler.java:396) sorts them natively on slot rows, with hidden sort-key slots for expression keys. Any residual loss is only the sealed row step's id-level sort/top-K.

- **G89** (low; reached by ordinary queries with defaults; stated design limit) ORDER BY / top-K output-mods kernel sink is lowered, quoted and offered but can never open (non-resumable => 'blocking-semantic-row'). `LmdbNativeKernelIr.java:3365`
  - Any ordered kernel whose OutputMods has orderKeys (keyCount>0) is non-resumable by construction, so tryOpenRows always declines it at line 1599 after full lowering. The serial and parallel top-K sinks are therefore unreachable. orderedRowsMayStream only filters out pure-pattern joins, so FILTER/OPTIONAL/UNION/BIND shapes still get irKernel and irKernelInterpreted ORDER candidates with the ordered quote, and these always decline on open. Rows are still sorted by the engine, so results are unaffected.

- **G12** (low; reached by ordinary queries with defaults; stated design limit) Plan-bridge total-coverage producer is switched off: every row-lowering refusal leaves the whole query without a kernel. `LmdbNativeKernelLowering.java:154`
  - The plan-bridge flag (rdf4j.lmdb.janinoCodegen.planBridge) is off by default, and the Javadoc at :145-150 says it stays off until a Docker corpus shows no slowdown. Many shapes (paths, MINUS, subqueries, lateral, non-replay-safe operators, lexical OPTIONAL) already lower as nested PlanRows islands via lowerNativeOperator. The remaining real gap is narrow. Replay-safe OrderedUnionPlan and DrainGuardPlan have no case in lowerJoinOperand and reach the `unsupported:` reason (:2766). So do the other leftover reasons (pattern-guards and similar). Each such refusal declines the Janino row kernel for that query, and the ordinary native cursor runs it. Even with the flag on, the bridge wraps the whole plan as one PlanRows. It does not keep the lowerable parts.

- **G106** (medium; reached by ordinary queries with defaults; deliberate, not written down) Native IF compiles only when its condition is built from BOUND/EXISTS, and EXISTS is not compilable in the truth channel, so in practice only IF(BOUND(..)) is native. `LmdbNativeExpressionCompiler.java:392`
  - Native IF (expression compiler, truth and value channels) compiles only when its condition is BOUND, or And/Or/Not built from BOUND. Exists passes the guard but compileTruth has no Exists case, so it still returns null. Any other condition (Compare, REGEX, isNumeric, IN, sameTerm) declines to the generic evaluator. The guard looks stricter than needed: the truth channel is tri-state and propagates ERROR, and the IF closure maps ERROR to ERROR. A test pins the decline as deliberate, with no comment saying why. The code is unchanged versus origin/main. LmdbNativeCensusAggregate has its own If handling that accepts any condition.

- **G107** (low; reached by ordinary queries with defaults; deliberate, not written down) BIND results of MathExpr/STR/COALESCE/IF/casts are never inline-packable, so every such BIND yields a synthetic variable and downstream filters on it go to the generic bridge. `LmdbNativeExpressionCompiler.java:344`
  - In the native aggregate planner's row path, a BIND whose expression is not a guaranteed-inline FunctionCall (MathExpr, STR, COALESCE, IF, xsd casts) is interned at runtime and flagged synthetic. Later filters on it go to the generic NativeValueOutcomeBooleanFilter. The code has no inline-when-packable hybrid.

- **G109** (low; reached by ordinary queries with defaults; deliberate, not written down) Truth channel has no ListMemberOperator, Exists, In or CompareAll/Any case, yet the census marks them NATIVE; var-vs-var and date/boolean-constant compares are also declined by the anchor rule. `LmdbNativeExpressionCompiler.java:353`
  - The truth/value channel of LmdbNativeExpressionCompiler has no IN, EXISTS or CompareAll/Any case. It also declines var-var compares and compares against date or boolean constants (anchor rule). In value position (BIND, computed copies) this falls to per-row generic semanticValue evaluation, or makes the Extension a generic island when interning is off. Under a Not wrapper that can error, it falls to fragment-backed semantic boolean. Bare filter-position IN, EXISTS and var-var Compare ARE native via LmdbNativeAggregateFilterCompiler.compileBoolean.

- **G110** **checked** (low; reached by ordinary queries with defaults; not deliberate) Decimal inline-id scale limits are computed with Java XOR, so only scales -7..4 inline; xsd:decimal with 5+ fractional digits and all computed decimal quotients are not inlined. `Decimals.java:26`
  - Confirmed as stated. The inline decimal scale range is -7..4 instead of the documented 8-bit signed -128..127. Decimals with 5 or more fractional digits, such as 3.14159, and non-terminating quotients (about 24 digits of scale) are never inlined. packInline returns UNKNOWN because packLiteral returns 0. This costs performance and inline-id handling only, not correctness. Fixing the constants would change the id encoding for existing stores, so it needs a format gate.

- **G83** (low; reached by ordinary queries with defaults; not deliberate) Aggregate-root ORDER BY / DISTINCT / TopK always run in NativeRootPipeline on BindingSets: in-memory, no ledger, no spill, none of the packed/lazy top-K tiers. `LmdbNativeAggregateCompiler.java:389`
  - Aggregate-rooted ORDER BY / DISTINCT / Slice over a Group (including ORDER BY under the Projection via compileAggregateRoot -> NativeRootPipeline.order) is executed on boxed BindingSets in NativeRootPipeline. DISTINCT uses a plain HashSet and the full sort uses ArrayList.sort, with no memory ledger and no spill. NativeSpillSort, NativeLazyTopK and packed tiers are not used. A bounded PriorityQueue top-K exists, for OFFSET+LIMIT up to 1<<20 rows, so the 'no top-K' part is overstated.

- **G84** (medium; needs a non-default setting or a rarer state; not deliberate) Row DISTINCT hash state (NativeDistinctTracker / RowDistinctPlan / GLOBAL_HASH) has no memory ledger and no spill, unlike aggregate DISTINCT. `LmdbNativePrimitiveTupleTable.java:445`
  - Row DISTINCT trackers (NativeDistinctTracker, used by RowDistinctPlan, the GLOBAL_HASH and PARTITIONED residual, top-K DISTINCT and projectSortedRows) grow without any LmdbQueryMemoryManager ledger and have no spill. NativeBoundedDistinct is ledger-bound and spills. Aggregate DISTINCT with a row key (LmdbNativeAggregateState:808-810) also falls back to the unbounded tracker when bounded or external membership is not selected.

- **G85** (low; reached by ordinary queries with defaults; deliberate, not written down) Row-based parallel aggregation builds unbounded, un-ledgered per-worker group tables and has no group-cardinality or memory gate. `LmdbNativeParallelAggregation.java:922`
  - Parallel native aggregation (offered via arbiter at LmdbNativeGroupStep:1710) builds per-worker unbounded heap group tables and hash-distinct sets that are not charged to the query memory ledger. Its only gates are shape, a work floor and a task budget, and its cost model prices time only. The serial typed/count stores are ledger-bound and spillable. The CUSTOM-aggregate remark does not apply to the parallel path: CUSTOM, SAMPLE and GROUP_CONCAT are rejected there as serial-only.

- **G105** (low; reached by ordinary queries with defaults; not deliberate) Semi/anti 'materialized-hash' is admitted by an estimate-only cap borrowed from MINUS; the executor materializes without any bound. `LmdbSemiAntiPhysicalCost.java:45`
  - The materialized-hash EXISTS/NOT EXISTS path is admitted only by an estimate-time check against the MINUS row cap. MaterializedExistsFilterIteration then builds an unbounded in-memory ArrayList, and ADAPTIVE mode materializes after 32 probes without a cap. An under-estimated right side has no runtime bound. For inner hash joins, the planner's admissibility test reads the MINUS property while HashJoinIteration spills on its own property. The join side therefore only has a cost-model mismatch, not unbounded memory.

- **G73** (low; reached by ordinary queries with defaults; deliberate, not written down) Hash join memory/row-cap refusal falls back to the nested-loop chain after discarding the partial build; there is no spill or partitioned (grace) hash. `LmdbNativeHashJoin.java:818`
  - Quote and trigger are real. On a row-cap hit (1<<20 default), late ledger refusal, or bushy sweep abort, build() drops the partial table and the cursor reruns via the untouched nested-loop fallbackPlan. No spill or grace partitioning exists. Admission uses only cost estimates and never rejects a buildRows estimate above the cap, so an optimistic admission wastes the sweep. The fallback is a deliberate, counted (CAP_FALLBACKS) correctness-preserving bound, not a wrong result.

- **H25** (low; reached by ordinary queries with defaults; not deliberate) Interpreter PathCursor / PathParallelExpansion never poll the query cancellation token; the kernel Path and pattern cursors do. `LmdbNativePathPlan.java:2378`
  - The interpreter PathCursor has no explicit token poll of its own. Its scan-based expansions (probe cursors, PathFrontierSweep, start enumeration) are still cancellable at record-iterator granularity (entry, every 1024 candidates, exhaustion) through the thread-local NativeCancellationToken. The adjacency/CSR expansion, adjacency-seed start enumeration and in-memory BFS bookkeeping poll nothing. The parallel expand() wait loop (50 ms await) never checks the token. Whether workers have the token set is unverified.

- **G97** (low; needs a non-default setting or a rarer state; not deliberate) Ordered scans that only adjacency can honour have no LMDB fallback; they throw UnsupportedOperationException when adjacency stops serving after planning. `LmdbDirectAdjacencyStore.java:2875`
  - Confirmed in a narrower form. Native planning can pick an ordered scan that only adjacency can serve (index name "direct-X" while LMDB has none). If adjacency stops being offered before open (store-global writeTransactionBlocksAdjacency flips, or txn.version() != pinnedTxnVersion), the fallback throws UnsupportedOperationException. If the branch is entered but tryOpenUniversal returns null, it throws IllegalStateException instead. Reachable only by a race or state change between compile and open.

- **H23** (medium; needs a non-default setting or a rarer state; deliberate, not written down) GeneralPathPlan (sequence / negated / GRAPH ?g / fallback closures) is eager, unbounded and priced from the whole store, but its work is labelled exact. `LmdbNativeGeneralPath.java:141`
  - GeneralPathPlan (served from compileGeneralPath, LmdbNativeAggregatePlanner:2998) is eager and unbounded, with no cancellation, ledger or memo inside the class. Its row and work estimates are crude whole-store figures (1 / N / N^2 by bound endpoints) wrapped in LmdbNativeWork.exact, not a closure-size estimate. An unbound GRAPH ?g scans the whole store on each open when ctxIds is null. Eagerness is documented ("no early-LIMIT laziness in v1"). The "exact" label and the class doc's "Graph-variable scoping is declined" are stale or wrong.

- **H24** (low; reached by ordinary queries with defaults; stated design limit) Optimised streaming PathPlan declines for GRAPH ?g and for any union alternative whose predicate is unresolvable; those closures drop to the eager general plan. `LmdbNativeAggregatePlanner.java:1683`
  - Streaming PathPlan declines `GRAPH ?g { ?s :p+ ?o }` (inner pattern has a context slot) and any union path with an alternative whose predicate id is UNKNOWN or provably empty. These fall to GeneralPathPlan, which is correct but eager per open. Perf gap only. Absent alternatives could be dropped, and GRAPH ?g could be handled per graph.

- **G70** (low; reached by ordinary queries with defaults; not deliberate) Parallel WCOJ and every other parallel strategy decline for any FILTER evaluated by the hosted semantic evaluator or by a compiled-expression carrier (leapfrog uses the context-free fork). `LmdbNativeLeapfrogJoin.java:1885`
  - WCOJ ParallelLeapfrog.tryStart forks every filter with the context-free forkForParallelWorker(). That returns null for LmdbNativeCompiledBoolean (every compiled scalar FILTER) and for ExistsFilter, whose only fork is the context overload. So any such pushed filter silently serializes a large WCOJ run. NativeValueOutcomeBooleanFilter (the semantic fallback) is unforkable on every path. Other strategies, including ParallelPipelines, use the context overload and do fork compiled and EXISTS filters.

- **G90** (medium; reached by ordinary queries with defaults; deliberate, not written down) Parallel hash-join kernels are admitted and priced assuming per-worker build replays, but the open gate compares the WHOLE-STORE quad count to the per-build row cap. `LmdbNativeKernelExecution.java:2193`
  - As stated. Nuance: the parallel hash-kernel decline is the only effect on routing, because the sequential kernel still serves the query, so results stay correct. The store-wide bound is deliberate and commented as a conservative guard (Rows:147-150). The pricing is not guarded: parallelQuote never checks the store size, and tryPlanKernel always charges the replay factor.

- **G91** (low; reached by ordinary queries with defaults; not deliberate) Parallel arms are priced from a plan-level shape and a 1/workers work interval, while the executor's structural gates are never consulted at proposal time. `LmdbNativeStaticPrior.java:189`
  - The kernel parallel row and aggregate proposals are priced from plan-level shape (partitionable() inspects only the root kind; speedup is min(0.44*workers, rootRows/5000)) without lowering. Lowering-dependent gates (non-bindable PlanRows over a failed path, non-forkable filter, root-not-partitionable, rootKeys<2*workers) are only checked at open, so a doomed parallel proposal can win ranking and decline at open. This is a deliberate cost-only design ("Lowering... remain behind the opener"). Open returns null and the reservation is released. The MultiJoin-specific parallel-pipelines proposal does gate structurally (parallelChildSupported, root-is-PatternPlan, forkable filters). The "only the first model" aggregate claim is unverified.

### 6. Plan caches

Work done on every request, and keys that are too wide or too narrow.

- **G37** **checked** (low; reached by ordinary queries with defaults; not deliberate) Every request builds a plan-cache context before the cache can decide, including a scan of all JVM system properties and a full query copy and encode, even for hits and for requests that then bypass. `LmdbQueryOptimizerPipeline.java:532`
  - Every cache-enabled request (runtime non-null, committed snapshot epoch) rescans and sorts all JVM system properties in planningConfiguration() to build the key string. The query copy and structural encode are required for the hit lookup and are reused (context.inputIdentity().source()), so they are not duplicated. They are wasted only on bypasses decided afterwards, such as non-reusable inputs or a moved revision.

- **H14** (low; reached by ordinary queries with defaults; not deliberate) LIMIT/OFFSET constants are part of the packed query identity and the parameterized family identity although the planner never reads them. `PackedQueryCodec.java:1223`
  - Exact LIMIT/OFFSET values are hashed into the packed query identity, the family identity and the pipeline structural key. Packed enumeration and costing never read them. Each distinct page or limit therefore misses the plan cache and replans. Two caveats: LIMIT 1 with no offset is planner-relevant (ASK/existence semantics), and the cached plan embeds the Slice values, so sharing would need parameter substitution.

- **H38** (medium; reached by ordinary queries with defaults; stated design limit) INCOMPLETE_WORK_LIMIT plans are cached and replayed forever; the retained search checkpoint is only resumed after the cache context changes. `PackedPlanCache.java:606`
  - As claimed. Narrower point: the Context (dataRevision, leoRevision, frontierRevision) is part of the plan key, so a LEO or frontier revision bump (not only a commit) also forces a miss. That miss reaches the structural path and resumes the checkpoint with a fresh 512 budget. With no revision change, the work-limited best-so-far plan is replayed indefinitely.

- **G34** (low; needs a non-default setting or a rarer state; not deliberate) Pipeline plan-cache configuration signature misses plan-affecting properties, and the inner packed plan cache has no configuration component at all. `LmdbQueryOptimizerPipeline.java:542`
  - The claim holds as stated. The pipeline cache key covers only rdf4j.optimizer.* and org.eclipse.rdf4j.query.algebra.* properties. The inner PackedPlanCache.Context has no configuration component at all. Plan-time properties outside the pipeline key (rdf4j.evaluation.semiAntiMemoCapacity, rdf4j.lmdb.learnedFilterSelectivity.enabled, rdf4j.lmdb.directAdjacency.plannerStats.enabled) are missed by both caches. Flipping an rdf4j.optimizer.* flag misses only the outer cache, so the inner packed lookup can still serve the old plan. Only runtime flag flips (tests, benchmarks) trigger it.

- **G35** (low; reached by ordinary queries with defaults; stated design limit) Queries with SERVICE, NOW()-style query-stable functions, uncommitted writes or unretainable identities re-run complete planning on every execution with no plan cache and no packed cache. `LmdbPipelinePlanCache.java:1536`
  - Quotes are real. SERVICE, NOW()-style (QUERY_STABLE) queries, readPlanes==0 and non-flat dataset or binding identities bypass the LmdbPipelinePlanCache and replan the request-bound chain. Uncommitted overlays (no qualified epoch) additionally lose the packed cache, range proofs and cursor-skip. SERVICE and NOW() queries on a committed snapshot can still hit the packed Cascades cache, because the packed plan identity keeps exact names for SERVICE. The bypass is a documented soundness choice (NOW() is folded into a constant), not an oversight.

- **G1** (medium; reached by ordinary queries with defaults; deliberate, not written down) Packed codec refuses the whole query for Window/WindowFunctionCall, for non-repeatable VALUES, and when PackedInputFrameNormalizer cannot prove a parameterized filter's placement. The query then runs on the pipeline fallback with no packed ordering or costing. `PackedQueryCodec.java:883`
  - Packed codec has no Window/WindowFunctionCall case and refuses non-repeatable VALUES. requireSupported then throws on any UNSUPPORTED relation, so the whole tree is refused, not just the Window subtree. PackedInputFrameNormalizer throws when a parameterized filter's placement can't be proved. LmdbCascadesOptimizer catches this, logs a warning and runs the pipeline-normalized plan, without packed ordering or costing. The fallback is deliberate and commented as such.

## Everything else that survived

By area. `r` = reached by ordinary queries with defaults (y/n); intent: NO = not deliberate, und = deliberate but not written down, doc = stated design limit.

### access-paths

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G95 | low | n | und | Statement-access arbiter has no costs for readers whose snapshot lags the applied adjacency revision; it silently picks adjacency | `LmdbDirectAdjacencyStore.java:2596` |
| G98 | low | n | und | Composite (explicit + inferred) probe drops every adjacency capability except key-domain and node-domain intersection | `CompositeNativeLmdbQuerySource.java:1575` |
| G99 | low | n | doc | Direct adjacency (the whole area) is off by default: directAdjacencyEnabled defaults to false although the mode defaults to PREFER | `LmdbStoreConfig.java:400` |
| G100 | low | n | NO | Fully bound (s,p,o) probe is priced at the (s,p) run degree for adjacency but at 1 row for LMDB, and at about 1 row by the planner | `LmdbDirectAdjacencyStore.java:2646` |
| G101 | low | n | NO | Root-scan row and work estimates ignore a bound graph, while the count path models graph-bound access; the arbiter keeps its structural preference for adjacency | `LmdbDirectAdjacencyStore.java:2626` |
| G102 | low | n | und | Arbiter evidence has dead pieces: TRAVERSAL_NODE_PREDICATES is never produced, and censored counts are never read | `LmdbStatementAccessArbiter.java:25` |

### adjacency-vs-lmdb-access-path-cost-seam

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| H43 | low | n | NO | Statement-access arbiter: has()/existence evidence is calibrated in different work units than choose() prices it, and the two arms are calibrated asymmetrically | `LmdbSailStore.java:18758` |
| H44 | low | n | NO | Adjacency estimateResultRows for node-bound (s,?,o) counts the node's whole degree and ignores the bound neighbor that the opened iterator filters on; this number is also used as the LMDB arm's row estimate | `LmdbDirectAdjacencyStore.java:2610` |
| H45 | low | n | und | IndexAccessProfile has no per-predicate coverage or exactness: native access quote prices adjacency for shapes the store will decline (SELECTED coverage, lagging snapshot, row path disabled) | `LmdbDirectAdjacencyStore.java:2437` |
| H46 | low | n | NO | Wildcard-predicate batch PAIR demands fall back to 1 predicate per node when node-predicate stats are unavailable, while the predicate domain is still reported (inconsistent kill-switch gating) | `LmdbWildcardPredicateBatch.java:145` |

### cardinality-estimation

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G48 | low | y | und | Planning-mode fallback cardinality ignores repeated-variable equality (?x :p ?x) | `LmdbStatementPatternCardinalitySource.java:318` |
| G49 | low | y | doc | TripleRef is estimated through a StatementPattern proxy (asserted statements) although it executes against the triple-term source | `LmdbEstimationEngine.java:357` |

### docs-status

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G114 | low | y | doc | Correlated EXISTS pricing falls back to the context-free subquery winner when no contextual winner exists | `PackedDependentSubqueryCosting.java:114` |

### estimator-vs-transactions-uncommitted-data

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| H33 | low | y | doc | Base-rebuild trigger ignores the evidence capabilities that signed deltas switch off, and its delete-debt ratio is store-wide | `LmdbSailStore.java:12023` |
| H34 | low | y | doc | Learned-evidence mutation decay is scaled by the store-wide mutated fraction, not by the changed predicate; the predicate set only reaches a layer with no planner consumer | `LmdbOperatorFeedbackStats.java:1119` |
| H35 | low | n | und | Default policy switches off the legacy quad-synopsis stack and the only producer of the cold filter synopsis, while their consumers stay wired | `LmdbStoreConfig.java:323` |

### expression-coverage

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G108 | low | n | und | Generic-fallback (semanticValue) BIND copies are priced at 0 expected work in the native cost model | `NativeScalarCosts.java:66` |
| G111 | low | n | und | REGEX with a non-constant pattern or flags declines natively | `LmdbNativeExpressionCompiler.java:619` |
| G112 | low | y | und | IN-list filter compiles natively only if every list constant already resolves to a store id; one absent member turns the whole IN into the generic filter | `LmdbNativeAggregateFilterCompiler.java:1030` |

### filter-selectivity-feedback

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G52 | low | y | doc | Filter outcome learning is skipped for any FILTER on the right side of a non-Union binary operator (syntactic test, ignores physical algorithm), unlike operator feedback which defers to the completed root | `LmdbReinvocablePositions.java:40` |
| G53 | low | n | und | LEO fanout surface layer (LmdbLeoSurfaceStats heavy hitters, quantile buckets, LmdbLeoFeedbackStore sidecar) has neither a recorder nor a planner consumer | `LmdbOperatorFeedbackStats.java:2973` |

### frontier-estimator

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G40 | low | y | doc | Per-session mapped lineage work budget (2 units per pattern) silently drops joint estimates to the scalar path in exploration order | `LmdbPackedCostModel.java:113` |
| G42 | low | y | doc | Conditional-join and centre estimates are declined once any signed delta or deletion exists; the source says it is not yet implemented | `FrontierMappedStatistics.java:578` |

### limit-order-rowgoal-end-to-end

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| H16 | low | y | und | DISTINCT cursor-skip requirement propagation has no case for Extension (BIND), LeftJoin (OPTIONAL), Slice, Group or Graph with a non-pattern body | `LmdbCascadesOptimizer.java:956` |
| H17 | low | y | doc | DISTINCT + ORDER BY (+LIMIT) is excluded from the ordered kernel and ordered-factorized specialists; the factorized quote falls back to the plain input price | `LmdbNativeRowStep.java:1122` |

### markers-and-tests

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G115 | low | y | und | Native kernel lowering refuses DISTINCT over OPTIONAL (v1 boundary) | `LmdbNativeKernelLowering.java:595` |

### named-graphs-datasets-end-to-end

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| H21 | low | y | NO | GraphScopeOptimizer lowers GRAPH <g> only when dataset is null or has named graphs; a non-null store-default Dataset stays opaque | `GraphScopeOptimizer.java:56` |
| H22 | low | n | und | PlanningGraphDomains labels SERVICE bodies as DEFAULT-domain, so local-store evidence applies to remote patterns | `PlanningGraphDomains.java:207` |

### native-aggregate-sort

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G87 | low | y | NO | HAVING switches off four specialised aggregate tiers and prunes only COUNT >= / > constant | `LmdbNativeAggregatePlanner.java:397` |
| G88 | low | n | und | Ordered-DISTINCT/aggregate-DISTINCT order search tries a single key signature once there are more than 4 slots | `LmdbNativeSlotOrder.java:1036` |

### native-joins-patterns

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G11 | low | n | doc | OPTIONAL and correlated-INNER right-fragment build-once sweep is off by default; the INNER JoinCursor then gets no memo at all | `LmdbNativeLeftJoinMemo.java:166` |
| G20 | low | n | doc | No estimateWork for PathPlan, NativeGraphPlan, NativeSubqueryPlan, GenericEvalPlan, TupleFunctionPlan, TripleTermScanPlan: cost model prices them as one scanned row per estimated output row | `LmdbNativeSlotPlan.java:165` |
| G68 | low | n | doc | Build-once mark join for EXISTS / NOT EXISTS / MINUS multi-operator bodies, and the batch accumulate-semijoin provider, are both default off | `LmdbNativeMarkJoin.java:82` |
| G69 | low | y | NO | Packed f-tree prices the same edge fan-out two ways: tree-order choice falls back to the pattern's total row estimate, plan costing falls back to 8; plus dead structuralScore | `LmdbNativePackedFtree.java:2377` |
| G71 | low | y | doc | SIP masks and merge walks are not built for the parallel morsel (external-root) chunk pipeline | `LmdbNativeChunkPipeline.java:196` |
| G74 | low | n | doc | Leapfrog streaming (seek-in-run) frontiers are opt-in and default off; the quote prices a materialized frontier, so the larger-member seek optimisation is never used | `LmdbNativeLeapfrogJoin.java:101` |

### native-kernel-codegen

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G92 | low | n | und | Hash-join kernel cost quote covers only a top-level unfiltered, unbound MultiJoin, but hash lowering fires for any two-pattern MultiJoin at any depth, with filters or entry bindings | `LmdbNativeKernelHashCostQuote.java:24` |

### native-kernel-parity-emitter-interpreter

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| H9 | low | n | und | Witness (EXISTS / NOT EXISTS / MINUS) lowering supports a strict subset of the row lowerer; unsupported bodies fall to per-row hook probes or residual filters | `LmdbNativeKernelLowering.java:5876` |
| H10 | low | y | und | DISTINCT sink refuses UNION, property paths and every LeftGroup, plus any residual filter or plan producer; not only OPTIONAL | `LmdbNativeKernelLowering.java:764` |
| H11 | low | y | NO | Kernel column budget of 64 counts every scratch column (witness locals, hash build, BIND, union shared); overflow silently returns null with a generic or mislabelled reason | `LmdbNativeKernelLowering.java:6644` |
| H12 | low | y | doc | PathExpand lowering has no both-endpoints-bound mode and drops silently to the PlanRows producer | `LmdbNativeKernelLowering.java:3538` |

### native-planner-dispatch

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G63 | low | n | doc | FilterPlan and MultiJoin row estimates ignore filter selectivity, although the native engine records it | `LmdbNativeRowPlans.java:242` |
| G64 | low | y | NO | Adaptive filter placement: preflight shouldDeferKernel has no callers and the proposal is priced identically to nestedLoop | `LmdbNativeAdaptiveFilterPlacement.java:78` |
| G67 | low | y | und | A planner-annotated zero estimate on a statement pattern is converted to 'unknown' (+infinity) | `LmdbNativeAggregatePatternCompiler.java:792` |

### native-sealed-boundary

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G81 | medium | y | und | The ordinary fallback route is itself degraded: the exact-origin view switches off uniform-VALUES join hints, the accumulate join and stable-order DISTINCT planning | `LmdbNativeEvaluationStrategy.java:563` |
| G77 | low | n | doc | Any volatile or query-scoped expression (NOW, RAND, UUID, BNODE, extension function) in the body disables sealing; the sealed plan is compiled once and has no per-evaluation preparation | `NativeSealedProjection.java:322` |
| G78 | low | n | doc | Right-arm OPTIONAL FILTER versus LeftJoin condition: physical proof counts every LeftJoinPlan(right=FilterPlan) as a condition, logical proof counts only LeftJoin.hasCondition(), so the relocated form mismatches | `NativeSealedProjection.java:1679` |
| G79 | low | y | doc | Expression admission differs per construct: OPTIONAL condition uses a 16-class whitelist (no FunctionCall, IF, COALESCE, IN, LangMatches, EXISTS), FILTER admits any value expression, BIND refuses EXISTS | `NativeSealedProjection.java:690` |
| G80 | low | y | doc | Node classes with a native plan or evaluator but no sealed rule: LATERAL, tuple functions, RDF-star triple terms (TripleRef, triple-term constants) | `NativeSealedProjection.java:1027` |
| G82 | low | n | doc | Remaining narrow refusals still send shapes to the ordinary route: 60-slot cap, UNION arm BIND/VALUES without witness, empty-row VALUES/BIND order, SERVICE in MINUS/EXISTS/path, FROM NAMED with GRAPH ?g, zero-or-one from a constant | `LmdbNativeAggregateCompiler.java:65` |

### packed-costing

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G29 | low | y | und | Mapped property-path estimate silently truncates at depth 8, sums walk counts with no dedup, and ZeroLengthPath gets no physical cost vector | `LmdbPackedCostModel.java:3600` |
| G31 | low | y | und | FILTER cost is one expression evaluation per input row regardless of expression, weighted equal to a sequential row; remote calls, memory and opens also have unit weight | `LmdbPackedCostModel.java:2902` |

### packed-enumeration

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G26 | low | y | und | Filter-placement lattice is only built for FILTER+join regions with at most 16 nodes in total, and the correlated variant only for pure EXISTS / NOT EXISTS predicates; larger or composite cases get no placement search | `PackedJoinEnumerator.java:3240` |

### packed-enumerator-core-and-memo

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| H39 | low | y | und | Hash-join alternatives for single-factor extension are gated by a hard 256-row estimate threshold, not by cost; bushy hash has no such gate | `PackedJoinEnumerator.java:12151` |
| H40 | low | y | und | Dependent join factors outside a small whitelist are priced context-free (standalone work x left rows); connectivity test disagrees with prefixMayChangeFactorInput | `PackedJoinEnumerator.java:2591` |
| H41 | low | y | doc | UNION distribution/factoring rules apply only to pure BGP/VALUES/JOIN/UNION fragments of original rows | `PackedUnionAlternatives.java:96` |
| H42 | low | y | doc | Rule rewrites that land in a different memo group are rejected, so equivalences between groups are lost | `PackedMemo.java:293` |

### packed-logical

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G21 | medium | y | und | Replay-safety proof (AlgebraEvaluationSafety.tupleIsRepeatable) is false for GRAPH, GROUP, ORDER, LATERAL, TupleFunction, TripleRef, Window and any LEFT JOIN with a condition. That disables every packed FILTER rule above them and freezes factor order | `AlgebraEvaluationSafety.java:177` |
| G18 | low | y | doc | Physical-region and strategy-request framework is bound on every planning run but no LMDB cost session consumes it. Status UNSUPPORTED_SEMANTICS is unreachable | `PackedCostSession.java:50` |
| G22 | low | n | und | GRAPH ?g { positive BGP } is priced and ordered by the packed planner as an opaque hash-only factor, but the native engine later lowers it to named-context statement patterns and fuses it | `GraphScopeOptimizer.java:54` |
| G23 | low | y | und | EXISTS subquery bodies get a planned (dependent) join order only when the host operator is FILTER/SEMI/ANTI. EXISTS in BIND, OPTIONAL conditions, ORDER BY or SELECT expressions is materialized from the original unplanned relation | `PackedIncumbentSearch.java:1532` |
| G24 | low | y | doc | OPTIONAL logical alternatives (branch reorder, BGP injection) apply only to condition-free OPTIONALs over pure BGP/VALUES/JOIN/UNION branches. A branch containing FILTER, BIND, GRAPH or a subselect is declared UNSAFE | `PackedOptionalAlternatives.java:212` |

### plan-materialize-cache

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G36 | low | y | und | LmdbValueLookupOptimizer resolves every statement-pattern constant against the dictionary but the result (knownValue / resolved) has no consumer | `LmdbValueLookupOptimizer.java:182` |

### planner-engine-join-order-seam

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| H2 | low | y | doc | Hash-join admission uses two different cost models in the interpreter (tryPlan) and the kernel lowering (tryPlanKernel), though the kernel doc says the gate is shared verbatim | `LmdbNativeHashJoin.java:312` |
| H3 | low | y | und | Parallel-pipeline admission and cost use the join's output-row product as 'work' | `LmdbNativeParallelPipelines.java:459` |
| H4 | low | y | und | Merge join has no cost gate; it is admitted structurally, passes the min-rows gate when the pattern estimate is +infinity, and pre-empts hash by rule | `LmdbNativeMergeJoin.java:164` |
| H5 | low | y | doc | Kernel WCOJ lowering covers only pure simple cycles, silently declines everything else, and fixes the root edge from compiler order; the interpreted leapfrog supports more shapes and picks its variable order greedily | `LmdbNativeKernelLowering.java:4816` |
| H6 | low | y | und | Leapfrog shape fuses the core at the first core member and demotes ears or probes the planner put between core members to after the cycle; no alternative placement is offered | `LmdbNativeLeapfrogJoin.java:189` |

### property-paths-end-to-end

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| H29 | low | y | und | SlotPlan.encounterOrderReplaySafe and discardable omit GeneralPathPlan and ZeroLengthPathPlan, so they default to unsafe | `LmdbNativeSlotPlan.java:435` |
| H30 | low | y | doc | Kernel lowering of paths accepts only a single-step, graph-less PathPlan; alternative-predicate and constant-GRAPH closures never get the kernel PathExpand | `LmdbNativeKernelLowering.java:3539` |

### rewrite-optimizers

| id | sev | r | intent | gap | at |
|---|---|---|---|---|---|
| G10 | low | y | und | Null-rejecting OPTIONAL->JOIN rewrite is a narrow whitelist that disagrees with the native planner's own null-rejection analysis | `LmdbNullRejectingOptionalSupport.java:182` |
| G56 | low | y | und | Null-rejecting OPTIONAL rewrite declines conditioned LeftJoins and scope-change filters it could carry across | `LmdbNullRejectingOptionalSupport.java:75` |
| G57 | low | y | NO | LmdbOptionalNormalFormOptimizer does one bubble pass (not a canonical order for 3+ OPTIONALs) and its cardinality input never decides anything | `LmdbOptionalNormalFormOptimizer.java:54` |
| G58 | low | y | und | No identity sub-select flattening in the LMDB pipeline and no packed rule that replaces it | `LmdbQueryOptimizerPipeline.java:630` |
| G59 | low | y | und | BOUND folding only runs on FILTER conditions | `LmdbBoundSimplifierOptimizer.java:69` |
| G60 | low | y | und | Inconsistent finite-domain clamps across filter->VALUES rewrites (32 / 64 / 256) | `LmdbJoinPlanSupport.java:63` |
| G62 | low | y | und | MINUS-with-required-pattern rewrite is limited to CONTAINS(STR(?v), const) | `LmdbFilterSimplifierOptimizer.java:315` |

## Refuted

- **G38** Plan-assumption stamping covers only two rewrite sites (exact stored-term anchor, predicate-guarantee anchor); other committed-data-dependent rewrites rely on cost-only dependencies and are not tied to a data revision
  - refuted: LmdbPlanAssumptions.java:30-40 documents that every rewrite consuming committed-store facts stamps. LmdbFilterSimplifierOptimizer:495-504 stamps exact stored-term anchors. :1156-1160 stamps guarantee use, and the other guarantee reads (:1278, :1298) feed the same anchor path. LmdbPipelinePl
- **G54** Legacy filter template tier cannot be formed for non-EQ comparisons, REGEX, NOT, BOUND, type tests and any AND/OR containing them, contradicting the documented `?x > 5` informs `?x > 7` behaviour
  - refuted: FilterSelectivityKeys.java:263 returns null for non-EQ Compare (quote real). But LmdbFilterPassSelection.bestAvailable (l.44) always calls learnedSurfaceFilterPass -> estimateLearnedSurface, using FilterSurfaceKey.generalized (PREDICATE_AND_CONTEXT_EXACT; LeoOperatorKey.java:704,834 abstrac
- **G61** JoinOrderPlanner SPI has no production implementer or caller (only its filter-cost constants are used)
  - confirmed: JoinOrderPlanner.java:468 declares planJoinOrder. A repo-wide rg of *.java finds no implementer or caller in src/main. The only main references are FilterConditionCostModel.java:31 and :36, which use FILTER_COST_EXPENSIVE and FILTER_COST_CHEAP. All other references are in tests, including
- **G93** AggregateStateMode.PARTITIONED_GROUPS is declared and refused by the interpreter, but nothing ever produces it
  - partly: LmdbNativeKernelIr.java:3452-3455 enum {HASHED, STREAMING_GROUPS, PARTITIONED_GROUPS}; Interpreter:135 `if (... == PARTITIONED_GROUPS) { // Never reaches the emitter either...; return null; }`. Only `new AggregateProperties` calls (Ir:3692 STREAMING_GROUPS, Ir:3736 HASHED) feed Ir:3545. Same

## Files

- `findings.json`: every surviving finding with files, narrowed claim, trigger, consequence and both reviewers' evidence; refuted items; `left_out`; `not_covered`.
- `audit-workflow.js`: the workflow script (finder briefs, gap definition, reviewer prompts).

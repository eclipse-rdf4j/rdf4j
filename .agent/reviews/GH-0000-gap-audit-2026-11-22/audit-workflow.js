export const meta = {
  name: 'lmdb-optimizer-gap-audit',
  description: 'Find and adversarially verify real gaps in the optimizer, estimator, cost model, planner and native physical plan (read-only)',
  phases: [
    { title: 'Find', detail: '18 subsystem finders, read-only', model: 'sonnet' },
    { title: 'Merge', detail: 'cluster duplicates across finders', model: 'sonnet' },
    { title: 'Verify', detail: 'two skeptics per finding, tie-break on disagreement', model: 'sonnet' },
    { title: 'Coverage critic', detail: 'name what was not covered', model: 'sonnet' },
    { title: 'Find round 2', detail: 'finders for the uncovered areas', model: 'sonnet' },
    { title: 'Verify round 2', detail: 'same verification for new findings', model: 'sonnet' },
  ],
}

const ROOT = '/Users/havardottestad/Documents/Programming/rdf4j-small-things'
const EV = 'core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation'
const LM = 'core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb'
const MEM = '/Users/havardottestad/.claude/projects/-Users-havardottestad-Documents-Programming-rdf4j-small-things/memory'

const RULES = `
Repository: ${ROOT} (branch GH-0000-lmdb-predicate-guarantees, large uncommitted working tree; the working tree IS the state to audit).
Path shorthands: EV = ${EV} ; LM = ${LM}.
This is an investigation only (the repo's "Routine C"): READ ONLY. Do not edit, create or delete any file. Do not run mvn, java, tests, builds, benchmarks or python scripts. Allowed commands: rg, grep, sed -n, head, wc, find, cat, and read-only git (git log, git show, git diff, git blame). The machine is shared and loaded: keep searches targeted (rg -l first, then rg -n -m on narrowed paths), never dump whole large files.
"New" code means code on this branch that is not on origin/main (merge base 1acc280c48); you may check with: git diff --stat origin/main -- <path>.
`

const GAP_DEFINITION = `
What counts as a GAP (report only these):
 1. UNIMPLEMENTED: a live code path that returns a default / guess / UNKNOWN / null, throws UnsupportedOperationException, declines, or silently falls back for a case its own class or design says it handles (including "v1 scope", "not yet", TODO tied to live code, switch defaults that drop node types).
 2. DISCONNECTED: something computed, collected or stored that no production code reads; a planner decision the executor does not honour; an alternative that is costed but cannot be materialized, or can be executed but is never costed or offered.
 3. INCONSISTENT: two components that must agree and do not (cost model prices an operator differently from how it executes; estimator returns rows where the consumer expects work or the reverse; planned operator that the runtime replaces; two planners ordering the same joins independently; units, clamps or sentinels that differ across a boundary).
 4. COVERAGE HOLE: a SPARQL algebra node, expression, datatype, access path or query shape that drops to an opaque region, a default selectivity/cardinality, the generic evaluator, or a refusal.
 5. SWITCHED OFF: a feature that is present but disabled, bypassed or hardcoded by a flag default, a constant, or an early return.
 6. HALF A LOOP: feedback or learning that is recorded but not applied, applied without the guard its sibling has, or invalidated by one path and not another.
NOT gaps: style, naming, duplication, missing tests, micro-performance, hypothetical concurrency races you cannot demonstrate from the code, "could be improved". Do not report anything you cannot point at with a file and line.
Every finding needs: the exact file and line(s), a short quote of the code that shows it (at most 3 lines), the concrete query shape or condition that reaches it, the default value of any flag it depends on, and the consequence (wrong estimate, worse plan, fallback route, lost optimisation, wrong result). Prefer few findings you have actually traced over many you have skimmed. Return at most 9, strongest first; if you had to leave candidates out, list them in "left_out".
`

const FINDINGS_SCHEMA = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          title: { type: 'string', description: 'one line, names the component and what is missing' },
          category: { type: 'string', enum: ['unimplemented', 'disconnected', 'inconsistent', 'coverage-hole', 'switched-off', 'half-loop'] },
          files: { type: 'array', items: { type: 'object', properties: { path: { type: 'string' }, line: { type: 'integer' } }, required: ['path', 'line'] } },
          evidence: { type: 'string', description: 'code quote(s) with file:line, at most 80 words' },
          trigger: { type: 'string', description: 'query shape / condition / flag default that reaches it, at most 50 words' },
          consequence: { type: 'string', description: 'at most 40 words' },
          severity: { type: 'string', enum: ['high', 'medium', 'low'] },
          confidence: { type: 'string', enum: ['traced', 'read', 'inferred'] },
          known_doc: { type: 'string', description: 'path of a repo/memory doc that already records it, or empty' },
          confirm: { type: 'string', description: 'how someone could confirm it (test name, explain metric, query), at most 30 words' },
        },
        required: ['title', 'category', 'files', 'evidence', 'trigger', 'consequence', 'severity', 'confidence'],
      },
    },
    files_read: { type: 'array', items: { type: 'string' } },
    not_covered: { type: 'array', items: { type: 'string' }, description: 'files or topics in your area you did not get to' },
    left_out: { type: 'array', items: { type: 'string' }, description: 'candidate gaps you did not have room to report, one line each' },
  },
  required: ['findings', 'files_read', 'not_covered'],
}

const AREAS = [
  { key: 'packed-logical', brief: `The packed cascades planner's LOGICAL side: which algebra reaches it and what becomes opaque. Start at EV/optimizer/cascades/packed: PackedQueryCodec, PackedQueryView, PackedQuery, PackedLogicalRuleProgram (4,987 lines), PackedPhysicalRegion, PackedOptionalAlternatives, PackedExpressionInterner, and EV/optimizer/PackedInputFrameNormalizer. Questions: which TupleExpr / ValueExpr classes are encoded as real relations and which as opaque regions or refusals; which logical rules exist and which obvious ones are absent or guarded off; what happens to OPTIONAL, MINUS, UNION, EXISTS, subselects, GRAPH, SERVICE, property paths, VALUES, BIND, aggregates, LATERAL.` },
  { key: 'packed-enumeration', brief: `The packed planner's SEARCH: EV/optimizer/cascades/packed/PackedJoinEnumerator.java (13,093 lines), PackedDphypEnumerator, PackedJoinHypergraph, PackedIncumbentSearch, PackedSearchBudget, PackedMemo, PackedWinnerTable, PackedParetoFrontierArena, PackedLongSubsetTable, PackedCascadesPlanner. Questions: where the enumeration is cut (budgets, relation-count limits, masks limited to 64), what it falls back to and whether the fallback is costed; which join algorithms / physical alternatives are enumerated and which exist in the engine but are never proposed; interesting orders and properties (sortedness, distinctness) tracked or not; bushy vs left-deep; cross products; hyperedges for OPTIONAL/filters.` },
  { key: 'packed-costing', brief: `The COST MODEL: LM/LmdbPackedCostModel.java (5,165 lines), LM/LmdbHashJoinCosting, LmdbSemiAntiPhysicalCost, LmdbMappedSemiAntiCosting, LmdbFactorCostAssembler, FactorCostCacheKey, LM/factor/*, EV/optimizer/JoinFactorCostModel, and EV/optimizer/cascades/packed: PackedCostEstimate, PackedCostSession, PackedCostVectorArena, PackedCostCompletionArena, PackedStrategyRequestImpl, PackedBindingFacts, PackedDomainFacts. Questions: which operators have a real cost formula and which a constant or a copy of another operator's; whether correlated/repeated probes are charged per invocation; saturation and clamps (Double.MAX_VALUE, +1 floors, min/max) that erase differences; cost terms that ignore LIMIT, ORDER BY, DISTINCT, memory, or the access path the engine will really use (adjacency vs LMDB index); cost units mixed (rows vs work vs time).` },
  { key: 'plan-materialize-cache', brief: `From chosen plan to executable tree, and the plan caches: EV/optimizer/cascades/packed: PackedPlanRecipe, PackedPlanMaterializer, PackedPlanCache, PackedDetachedDecisionState, PackedDecisionCertificate, PackedQueryCacheIdentity; LM/LmdbCascadesOptimizer, LmdbQueryOptimizerPipeline, LmdbStandardQueryOptimizerPipeline, LmdbPlanDecisionCache (3,797 lines), LmdbPipelinePlanCache, LmdbPlanCacheRevalidation, LmdbDetachedPlanRefresh, LmdbPlanningReadLog, PlanLifecycleStore, LmdbPlanAssumptions. Questions: physical decisions in the recipe that the materializer drops or cannot express; cache keys that omit an input the plan depends on, or include one that makes hits impossible; invalidation / revalidation paths that are missing for a kind of change; conditions under which the pipeline bypasses the packed planner entirely; per-query work done even on a cache hit.` },
  { key: 'frontier-estimator', brief: `The FRONTIER estimator: EV/optimizer/cost/* (FrontierStateArena 2,863 lines, EvidenceProfile, FiniteRelationEstimate, BagEstimate, FrontierEvidenceBundle, FrontierStateKey, FrontierMaskStrata, ProductDistributionSketch, EstimateMath), LM/frontier/* (61 files), LM/FrontierLearningModel, FrontierLearningKey, FrontierCorrelationDomain, LmdbMappedFrontierLearningSession, LmdbFrontierStatisticsCostSession, LmdbFrontierProbeFactory, LmdbFrontierSnapshotSource, LmdbFrontierReadSelection, LmdbAdmittedFrontierRead. Known open items to re-check against the code (say whether each is still true): "coordinatedStar and resampling unimplemented", "probes double-executed", "lanes / O2S unread", "degraded-frontier fusion treated as authoritative", "stale-empty-base". Also look for new ones: evidence kinds produced but never fused, shapes with no frontier estimate (cycles, long chains, range filters, GRAPH, paths), degraded modes that look like exact answers.` },
  { key: 'cardinality-estimation', brief: `Base CARDINALITY estimation: LM/estimation/* (26 files), LM/estimate/* (12), LM/sketch/*, LM/LmdbEstimatorRuntime, LmdbEstimationEngine, LmdbStorageEstimatorEvidence, LmdbEstimatorStorageAccess, LmdbFiniteJoinSurfaceEstimator, LmdbStatementPatternCardinalitySource, LmdbEvaluationStatistics, LmdbStoreEvaluationStatistics, LmdbPropertyPathEstimator, LmdbAdjacencyPlaneStatistics, LmdbFanOutStats, EstimateContext, EstimateEvidenceResolver, DictionaryByteEstimate, and EV/impl/EvaluationStatistics. Questions: which pattern shapes get a real estimate and which a constant; NDV / distinct estimates for wildcards and named graphs; range and datatype predicates (decimal-typed stores were reported unsupported); property paths; named graph / context handling; uncommitted data and transactions; what happens when sketches or statistics are missing, stale or still building.` },
  { key: 'filter-selectivity-feedback', brief: `FILTER selectivity and execution FEEDBACK (LEO): LM/LmdbFilterSelectivityStats (3,158 lines), LmdbLearnedFilterSelectivity, LmdbOperatorFeedbackStats (5,761 lines), LmdbLeoSurfaceStats, LmdbLeoFeedbackStore, LmdbFilterOutcomeFeedbackDescriptor, LmdbFeedbackReadAuthority, LmdbDelegatingFeedbackTarget, LmdbFilterPassSelection, EV/optimizer/leo/* and EV/optimizer/FilterSelectivityKeys, FilterPlacementAnalyzer, FilterPlacementRules. Questions: which filter expression classes have a selectivity model and which default; feedback that is recorded but not read, read without the clamp/guard another path has, or keyed so that it can never match again; operators that never report feedback; kill-switch flags and their defaults; asymmetry between the executed alternative and the ones not executed.` },
  { key: 'rewrite-optimizers', brief: `The logical REWRITE optimizers and their ordering: EV/optimizer/*.java (QueryJoinOptimizer 2,755 lines, FilterOptimizer, QueryModelNormalizerOptimizer, JoinOrderPlanner, ConstantOptimizer, FilterConditionSimplifier, SameTermFilterOptimizer, UnionScopeChangeOptimizer, FilterInValuesOptimizer, BindingAssignerOptimizer, ConjunctiveConstraintSplitterOptimizer, GraphScopeOptimizer, AlgebraEvaluationSafety, PlanningGraphDomains) and LM/LmdbFilterSimplifierOptimizer (1,950), LmdbSetSemanticsOptimizer, LmdbSubqueryGroupPushdownOptimizer, LmdbOptionalNormalFormOptimizer, LmdbNullRejectingOptionalSupport, LmdbBoundSimplifierOptimizer, LmdbFilterHoistOptimizer, LmdbValueLookupOptimizer, LmdbStableOrderPlanner, plus the pipeline classes that order them (LmdbQueryOptimizerPipeline, LmdbStandardQueryOptimizerPipeline). Questions: rewrites that stop at scope boundaries they could cross; rewrites present on one pipeline and absent on the other; old optimizers still in the pipeline that fight the packed planner (e.g. QueryJoinOptimizer reordering after or before it); metadata/flags that one rewrite sets and a later one loses.` },
  { key: 'native-planner-dispatch', brief: `How the NATIVE engine decides what to run: LM/evaluation/LmdbNativeEvaluationStrategy, LmdbNativeAggregateCompiler, LmdbNativeAggregatePlanner (3,116) and LmdbNativeAggregatePlannerBase, LmdbNativeAggregatePatternCompiler / FilterCompiler / ValuesCompiler, NativeRootPipeline, LmdbNativeDispatchLoop, LmdbNativeOffers, LmdbNativeCandidateOffers, LmdbNativeSlotOrder (1,245), LmdbNativeAdaptiveFilterPlacement (1,509), LmdbNativeExplain, LmdbNativeRuntimePlan, LmdbNativeAlgebraCensus. Questions: every reason the native compiler returns null / declines and what runs instead; whether the native planner keeps the join order and algorithms chosen by the packed planner or re-derives its own (two planners); strategy selection by measurement vs by cost and the cases neither covers; shapes where native is chosen but is known slower.` },
  { key: 'native-joins-patterns', brief: `Native PHYSICAL operators for joins and patterns: LM/evaluation/LmdbNativeJoinPlans (1,833), LmdbNativeLeapfrogJoin (2,287), LmdbNativeLeftJoinPlans, LmdbNativePatternPlan, LmdbNativeRowPlans, LmdbNativeFactorizedRows, LmdbNativePackedFtree (7,789), LmdbNativePackedMorsels, LmdbNativeFilters (2,172), LmdbNativePathPlan (2,711), LmdbNativeChunkPipeline, and files starting with Sip, Keyed, Bounded, Probe, Graph in LM/evaluation. Questions: join algorithms implemented (nested index, hash, merge, leapfrog/WCOJ, semi/anti, left) and for each the conditions under which it refuses or degrades; operators with no parallel or no batch variant; OPTIONAL / MINUS / EXISTS / path / GRAPH / VALUES handling that falls to the generic evaluator; memory budget refusals without spill; sideways information passing that is built but not used.` },
  { key: 'native-sealed-boundary', brief: `The projection boundary and sealed projection: LM/evaluation/NativeSealedProjection (2,181), NativeRootPipeline.projectionBoundary / needsSemanticProjection / EvaluationScopedSubtree, NativeBGPOrigin, NativeProjectionAuthorityProof, NativeExactOriginStep, NativePrimitiveInputSemantics, and the living plan ${ROOT}/.agent/execplans/GH-0000-native-engine-exact-origin.md (Progress + Decision Log) with evidence under ${ROOT}/.agent/research/GH-0000-phase1-continuation-2026-11-09/native-exact-origin/ (forced-declines.md, refusal census files). Questions: list every refusal reason in the code and say which query shapes still end on the ordinary evaluator because of it; entry gates (root projection only, empty request frame, no active graph, no substitution bindings) still in force; items the plan marks open and whether the code confirms that; anything the plan marks done that the code does not do.` },
  { key: 'native-aggregate-sort', brief: `Native aggregation, grouping, sort, distinct, slice: LM/evaluation/LmdbNativeGroupStep (3,290), LmdbNativeAggregateState, LmdbNativeCensusAggregate, LmdbAdjacencyAggregatePlan, LmdbNativeTypeMatrix (4,483), LmdbNativeDatatypeHistogram, LmdbNativeRunCountHistogram, LmdbNativePredicatePlaneGroups, LmdbNativeSort, NativeLazyTopK, LmdbNativeRowStep (4,612), NativeSortLayout, ordered-distinct classes. Questions: aggregate functions and argument shapes that decline (DISTINCT aggregates, GROUP_CONCAT, SAMPLE, expressions as arguments, HAVING); group keys that force the generic path; sort keys that cannot be compared natively; spill support present or absent per operator; LIMIT / OFFSET pushed into which operators and not into which; whether the planner knows about any of these specialised strategies when it costs the plan.` },
  { key: 'native-kernel-codegen', brief: `The kernel IR, interpreter, code generator and parallel execution: LM/evaluation/LmdbNativeKernelIr (4,441), LmdbNativeKernelLowering (6,699), LmdbNativeKernelEmitter (10,487), LmdbNativeKernelInterpreter (5,223), LmdbNativeKernelExecution, LmdbNativeKernelPartitions, LmdbNativeKernelHooks, LmdbNativeKernelBindings, LM/evaluation/codegen/*, LmdbNativeParallelKernelAggregate, LmdbNativeParallelKernelRows, LmdbNativeParallelPipelines, LmdbNativeMorselExecutor. Questions: IR node kinds the interpreter supports and the emitter does not (or the reverse) and what happens then; lowering refusals by plan shape; when parallel execution is refused (thresholds, shapes, ordering requirements) and whether the planner's cost assumes parallelism anyway; tiering (interpreted first, compiled later) and whether results/telemetry of the two tiers are treated as the same.` },
  { key: 'access-paths', brief: `ACCESS PATH choice and storage-side statistics: LM/LmdbStatementAccessArbiter, LmdbSailStore (only the parts about adjacencyTraversal, index choice, record iterators), LM/LmdbDirectNativeAdjacency, LmdbDirectWildcardAdjacency, LmdbDirectAdjacencyRootIterator, AdjacencyState, LmdbAdjacencyPublishedState, LmdbPrefixRunPlan, LmdbStatementIterator, LM/csf/*, LM/evaluation/LmdbWildcardPredicateBatch (8,346), NativeLmdbQuerySource, CompositeNativeLmdbQuerySource, LmdbSyntheticValueSource. Questions: pattern shapes (which of S,P,O,C bound) with no adjacency path or no suitable index and what is scanned then; named graphs / contexts and adjacency; uncommitted transaction data and overlays; whether the cost model knows which source (adjacency or LMDB index) will be used and its real cost; the arbiter's sampled choice vs the structural preference; states where adjacency is unavailable (building, stale) and how planning reacts.` },
  { key: 'plan-vs-execution-contract', brief: `CROSS-CUTTING: does the executed physical plan match the planned one? Trace one inner-join BGP query, one OPTIONAL, one FILTER EXISTS, one GROUP BY, and one ORDER BY + LIMIT from LM/LmdbCascadesOptimizer / EV/optimizer/cascades/packed/PackedPlanMaterializer output (which TupleExpr tree and which annotations: join algorithm, order, metadata keys) into LM/evaluation (LmdbNativeAggregateCompiler, LmdbNativeAggregatePlanner, LmdbNativeSlotOrder, LmdbNativeJoinPlans, LmdbNativeDispatchLoop) and the ordinary evaluator steps in EV/impl. Report every place where the executor ignores, re-derives or overrides a planner decision (join order, join algorithm, filter position, semi/anti choice, hash-join build side, merge-join order), every annotation written by the planner that nothing reads, and every runtime decision the planner has no cost for. Use rg for "declined:", "setAlgorithm", "getAlgorithmName", "MergeJoin", "HashJoin", "INNER_JOIN_ALGORITHM", metadata key constants.` },
  { key: 'expression-coverage', brief: `EXPRESSION and function coverage in the native engine and in estimation: LM/evaluation/LmdbNativeExpressionCompiler, LmdbNativeScalarExpressionCompiler, LmdbNativeExpressionRuntime, NativeExpressionDomain, NativeScalarPlan, LmdbNativeExpressionCensus, LmdbNativeValueCodec, function-library classes (rg -l "FunctionRegistry\\|FunctionCall" LM/evaluation), LM/inlined/*, LM/ValueIds. Questions: SPARQL 1.1/1.2 operators and built-in functions that the native compiler does not compile (list them against the algebra classes in core/queryalgebra/model: Regex, Like, Str, Lang, LangMatches, Datatype, IsIRI.., IRIFunction, BNodeGenerator, Coalesce, If, In, ListMemberOperator, Exists, MathExpr, Compare, FunctionCall of each built-in, aggregates) and what the fallback costs; datatypes without inline ids or ordered comparison (decimal, dateTime with zone, language strings, big integers) and the effect on range anchors, sort keys, joins on computed values; value-equality vs term-equality handling.` },
  { key: 'docs-status', brief: `STATUS OF KNOWN OPEN ITEMS. Read the memory index ${MEM}/MEMORY.md and the memory files it lists that concern planning (frontier-full-potential-roadmap, packed-cascades-cutover-status, lmdb-planning-bottlenecks, lmdb-predicate-guarantees-review, lmdb-dphyp-hypergraph-planner, lmdb-benchmark-regressions-2026-07-23, frontier-benchmark-regressions-2026-07-27, lmdb-medical-q9-sidecar-poisoning-2026-08-04, lmdb-q9-fix-implementation-status, unified-phase1-continuation-2026-11-09, frontier-ack-redundant-rebuild-fix, native-exact-origin-plan, native-vs-main-perf-harness), and in ${ROOT}/.agent/execplans: GH-0000-frontier-estimator-cost-model-roadmap.md, GH-0000-lmdb-plan-decision-cache.md, GH-0000-paper-join-order-enumeration-2026-10-19.md, branch-main-optimizer-integration-20261030.md, GH-0000-native-engine-exact-origin.md. For every item those documents call open, unimplemented, deferred, "v1 scope", "not done" or "do not retry", check the CURRENT code and report it as a finding only if the code confirms it is still a gap (cite the code line, and put the document path in known_doc). Also report items the documents call done that the code contradicts. Prioritise items about estimation, costing, planning and native execution.` },
  { key: 'markers-and-tests', brief: `SWEEP BY CONTENT instead of by component. (a) In EV/optimizer, EV/impl and LM (main sources only) search for markers of unfinished work tied to live code: "TODO", "FIXME", "not yet", "not supported", "unsupported", "v1", "for now", "temporary", "placeholder", "fallback", "UnsupportedOperationException", "declined:", "return null; //", "kill switch", Boolean.getBoolean / Boolean.parseBoolean(System.getProperty(...)) with their defaults. (b) In core/sail/lmdb/src/test and core/queryalgebra/evaluation/src/test find @Disabled / @Ignore / assumeTrue / "expected to fail" tests about planning, estimation, costing or native execution, and tests whose names or assertions pin a fallback or a decline ("FallsBack", "Declines", "Refuses", "NotNative"). Report the ones that reveal a real functional gap in optimizer / estimator / cost / planner / native physical plan, with the production line that implements the limitation. Skip markers in dead code, in comments describing history, and in bulk-load, backup, value-store or transaction code.` },
]

const finderPrompt = a => `You are auditing one area of a large RDF4J branch for REAL functional gaps in query optimization, estimation, costing, planning and native physical execution.
${RULES}
YOUR AREA (${a.key}): ${a.brief}
The file names are starting points; list the directory, follow references, and read the code that decides. Spend most of your effort reading the decision points (switch statements over node types, "return null"/decline branches, default branches, flag checks, clamps), not skimming everything.
${GAP_DEFINITION}`

const VERDICT_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['confirmed', 'partly', 'refuted'] },
    corrected_claim: { type: 'string', description: 'the claim as the code actually supports it, at most 60 words; empty if refuted' },
    evidence: { type: 'string', description: 'file:line and a short quote that decided your verdict, at most 80 words' },
    reachable_by_default: { type: 'string', enum: ['yes', 'no', 'unknown'] },
    intentional: { type: 'string', enum: ['yes-documented', 'yes-undocumented', 'no', 'unknown'], description: 'is this a deliberate, stated design limit?' },
    severity: { type: 'string', enum: ['high', 'medium', 'low'] },
    notes: { type: 'string', description: 'at most 40 words' },
  },
  required: ['verdict', 'evidence', 'reachable_by_default', 'intentional', 'severity'],
}

const describe = f => `ID ${f.id}: ${f.title}
Category: ${f.category}
Files: ${f.files.map(x => x.path + ':' + x.line).join(', ')}
Evidence given: ${f.evidence}
Trigger given: ${f.trigger}
Consequence given: ${f.consequence}`

const truthPrompt = f => `Try to REFUTE this claimed gap by reading the code. A finder (who may have skimmed) reported it.
${RULES}
${describe(f)}

Your job, in order: (1) open the cited lines and check the quote is real and means what is claimed; (2) search for a handler elsewhere that covers the case (another class, a caller that pre-filters, a later stage, an overload, a subclass); (3) check the claimed trigger really reaches that line. Verdict "refuted" if the code handles the case, the quote is wrong, or the line is dead; "partly" if a narrower version is true (write it in corrected_claim); "confirmed" only if you read the code path yourself. When you cannot decide after a real attempt, say "refuted" and explain what is missing.`

const reachPrompt = f => `Check whether this claimed gap is LIVE in production under default settings, by tracing from the entry point. Another reviewer checks the claim's wording; you check reachability and intent.
${RULES}
${describe(f)}

Your job: (1) find who calls the cited code, up to a production entry point (LmdbStore / LmdbStoreConnection evaluation, LmdbEvaluationStrategy / LmdbNativeEvaluationStrategy, LmdbQueryOptimizerPipeline); name the flags on the way and their DEFAULT values (rg the property name, read the default); (2) decide whether an ordinary SPARQL query reaches it with defaults, and give that query shape; (3) look for a statement that this is a deliberate limit (comment at the site, ${ROOT}/.agent/execplans/*.md, ${ROOT}/.agent/designs/*.md, ${MEM}/*.md). Verdict "refuted" if the code is unreachable by default and no supported configuration reaches it, or if it does not exist as described; "partly" if reachable only under a non-default flag or a rarer shape than claimed; "confirmed" if an ordinary query reaches it with defaults. Rate severity by effect on real queries (wrong result or large slowdown = high; a missed optimisation on a common shape = medium; rare shape or small effect = low).`

const tiePrompt = (f, a, b) => `Two reviewers disagree about a claimed gap. Decide by reading the code yourself; do not average their opinions.
${RULES}
${describe(f)}

Reviewer 1 (${a ? a.verdict : 'no answer'}): ${a ? (a.evidence + ' ' + (a.notes || '')) : ''}
Reviewer 2 (${b ? b.verdict : 'no answer'}): ${b ? (b.evidence + ' ' + (b.notes || '')) : ''}

Open the cited lines and the lines each reviewer cites, then give your own verdict with the same rules: "refuted" unless you can read the gap in the code and a default-configuration query can reach it or a supported configuration can.`

const sev = { high: 3, medium: 2, low: 1 }

async function verifyOne(f, phaseName) {
  const opts = (label) => ({ label: label + ':' + f.id, phase: phaseName, schema: VERDICT_SCHEMA, model: 'sonnet', effort: 'high' })
  const [a, b] = await parallel([
    () => agent(truthPrompt(f), opts('truth')),
    () => agent(reachPrompt(f), opts('reach')),
  ])
  const votes = [a, b].filter(Boolean)
  const refutes = votes.filter(v => v.verdict === 'refuted').length
  if (votes.length < 2 || refutes === 1) {
    const t = await agent(tiePrompt(f, a, b), opts('tie'))
    if (t) votes.push(t)
  }
  const refuted = votes.filter(v => v.verdict === 'refuted').length
  const survives = votes.length > 0 && refuted * 2 < votes.length
  const kept = votes.filter(v => v.verdict !== 'refuted')
  const severity = kept.length ? kept.map(v => v.severity).sort((x, y) => sev[x] - sev[y])[0] : f.severity
  return {
    id: f.id, title: f.title, area: f.area, category: f.category, files: f.files,
    claim: (kept.find(v => v.corrected_claim) || {}).corrected_claim || f.evidence,
    trigger: f.trigger, consequence: f.consequence, known_doc: f.known_doc || '', confirm: f.confirm || '',
    finder_severity: f.severity, severity,
    verdicts: votes.map(v => v.verdict),
    reachable_by_default: (b && b.verdict !== 'refuted' ? b : (kept[0] || {})).reachable_by_default || 'unknown',
    intentional: (b && b.verdict !== 'refuted' ? b : (kept[0] || {})).intentional || 'unknown',
    verifier_evidence: votes.map(v => v.verdict + ': ' + v.evidence + (v.notes ? ' | ' + v.notes : '')),
    survives,
  }
}

const MERGE_SCHEMA = {
  type: 'object',
  properties: {
    groups: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          members: { type: 'array', items: { type: 'integer' }, description: 'input numbers that describe the same gap' },
          keep: { type: 'integer', description: 'the member with the best evidence' },
          title: { type: 'string' },
        },
        required: ['members', 'keep', 'title'],
      },
    },
  },
  required: ['groups'],
}

async function merge(raw, already, phaseName) {
  if (raw.length === 0) return []
  const listing = raw.map((f, i) => `#${i} [${f.area}] ${f.title} | ${f.files.map(x => x.path.split('/').pop() + ':' + x.line).join(',')} | ${f.consequence}`).join('\n')
  const prior = already.length ? `\nALREADY RECORDED in an earlier round (put an input that repeats one of these in a group whose title starts with "DUPLICATE-OF-PRIOR:"):\n` + already.map(f => `- ${f.title} | ${f.files.map(x => x.path.split('/').pop() + ':' + x.line).join(',')}`).join('\n') : ''
  const res = await agent(`Below are ${raw.length} claimed gaps from independent reviewers of one code base, numbered #0..#${raw.length - 1}. Group the ones that describe THE SAME gap (same mechanism at the same code site, or the same missing capability seen from two sides). Different gaps in the same file are NOT duplicates. Every input number must appear in exactly one group; a gap nobody else reported is a group of one. Do not drop, judge or rewrite the claims.\n${listing}${prior}`, { label: 'merge', phase: phaseName, schema: MERGE_SCHEMA, model: 'sonnet', effort: 'high' })
  const out = []
  const seen = new Set()
  if (res) {
    for (const g of res.groups) {
      const members = g.members.filter(i => Number.isInteger(i) && i >= 0 && i < raw.length && !seen.has(i))
      if (!members.length) continue
      members.forEach(i => seen.add(i))
      if (g.title.startsWith('DUPLICATE-OF-PRIOR:')) { log(`dropped as repeat of an earlier finding: ${members.map(i => raw[i].title).join(' / ')}`); continue }
      const keep = members.includes(g.keep) ? g.keep : members[0]
      const base = raw[keep]
      const files = []
      const fk = new Set()
      for (const i of members) for (const x of raw[i].files) { const k = x.path + ':' + x.line; if (!fk.has(k)) { fk.add(k); files.push(x) } }
      out.push({ ...base, files: files.slice(0, 8), reported_by: [...new Set(members.map(i => raw[i].area))] })
    }
  }
  raw.forEach((f, i) => { if (!seen.has(i)) out.push({ ...f, reported_by: [f.area] }) })
  return out
}

// ---------------- round 1 ----------------
phase('Find')
const found = await parallel(AREAS.map(a => () => agent(finderPrompt(a), { label: 'find:' + a.key, phase: 'Find', schema: FINDINGS_SCHEMA, model: 'sonnet', effort: 'high' }).then(r => r ? { ...r, area: a.key } : null)))
const reports = found.filter(Boolean)
const missingAreas = AREAS.filter((a, i) => !found[i]).map(a => a.key)
if (missingAreas.length) log(`finders that returned nothing: ${missingAreas.join(', ')}`)
const raw1 = reports.flatMap(r => r.findings.map(f => ({ ...f, area: r.area })))
const leftOut1 = reports.flatMap(r => (r.left_out || []).map(x => `[${r.area}] ${x}`))
log(`round 1: ${raw1.length} raw findings from ${reports.length} finders; ${leftOut1.length} candidates left out by the 9-per-finder cap`)

phase('Merge')
const merged1 = (await merge(raw1, [], 'Merge')).map((f, i) => ({ ...f, id: 'G' + (i + 1) }))
log(`round 1: ${merged1.length} distinct findings after merging`)

phase('Verify')
const verified1 = (await parallel(merged1.map(f => () => verifyOne(f, 'Verify')))).filter(Boolean)

// ---------------- coverage critic ----------------
phase('Coverage critic')
const CRITIC_SCHEMA = {
  type: 'object',
  properties: {
    areas: {
      type: 'array',
      items: { type: 'object', properties: { key: { type: 'string' }, brief: { type: 'string', description: 'what to audit, which files, which questions; 60-150 words' } }, required: ['key', 'brief'] },
    },
  },
  required: ['areas'],
}
const coverage = reports.map(r => `[${r.area}] read ${r.files_read.length} files; not covered: ${(r.not_covered || []).join('; ') || 'nothing stated'}`).join('\n')
const critic = await agent(`An audit for functional gaps in query optimization, estimation, costing, planning and native physical execution just finished its first round over these areas:\n${AREAS.map(a => '- ' + a.key).join('\n')}\n\nWhat each finder said about its own coverage:\n${coverage}\n\nCandidates the finders had no room to report:\n${leftOut1.join('\n') || 'none'}\n\nTitles found so far:\n${merged1.map(f => '- ' + f.title).join('\n')}\n${RULES}\nList the directories EV/optimizer, EV/optimizer/cascades/packed, EV/optimizer/cost, EV/impl, LM, LM/evaluation, LM/frontier, LM/estimation, LM/estimate with file sizes (wc -l) and compare with what was read. Name up to 8 follow-up audit areas that are most likely to hold REAL gaps not yet found: large decision-heavy files nobody read, the "not covered" items, the left-out candidates worth tracing, and cross-component seams nobody owned (for example: cost model vs adjacency access path, plan cache vs feedback, estimator vs transactions/uncommitted data, LIMIT/ORDER awareness across planner and engine, named graphs / datasets (FROM, FROM NAMED) across estimator, planner and native engine, property paths end to end, bind-join / parameterised queries with setBinding). Give each a short key and a brief that names files and questions precisely.`, { label: 'critic', phase: 'Coverage critic', schema: CRITIC_SCHEMA, model: 'sonnet', effort: 'high' })
const areas2 = critic ? critic.areas.slice(0, 8) : []
if (critic && critic.areas.length > 8) log(`coverage critic named ${critic.areas.length} areas; only the first 8 are audited`)

// ---------------- round 2 ----------------
phase('Find round 2')
const found2 = await parallel(areas2.map(a => () => agent(finderPrompt(a) + `\nAlready found by the first round (do not repeat these; look for different gaps):\n${merged1.map(f => '- ' + f.title).join('\n')}`, { label: 'find2:' + a.key, phase: 'Find round 2', schema: FINDINGS_SCHEMA, model: 'sonnet', effort: 'high' }).then(r => r ? { ...r, area: 'r2-' + a.key } : null)))
const reports2 = found2.filter(Boolean)
const raw2 = reports2.flatMap(r => r.findings.map(f => ({ ...f, area: r.area })))
const leftOut2 = reports2.flatMap(r => (r.left_out || []).map(x => `[${r.area}] ${x}`))
log(`round 2: ${raw2.length} raw findings from ${reports2.length} finders`)
const merged2 = (await merge(raw2, merged1, 'Find round 2')).map((f, i) => ({ ...f, id: 'H' + (i + 1) }))

phase('Verify round 2')
const verified2 = (await parallel(merged2.map(f => () => verifyOne(f, 'Verify round 2')))).filter(Boolean)

const all = [...verified1, ...verified2]
const confirmed = all.filter(v => v.survives).sort((x, y) => sev[y.severity] - sev[x.severity])
const refuted = all.filter(v => !v.survives).map(v => ({ id: v.id, title: v.title, area: v.area, why: v.verifier_evidence.join(' || ').slice(0, 400) }))
log(`${confirmed.length} findings survived verification, ${refuted.length} were refuted`)
return {
  stats: { raw_round1: raw1.length, merged_round1: merged1.length, raw_round2: raw2.length, merged_round2: merged2.length, confirmed: confirmed.length, refuted: refuted.length, finders_without_result: missingAreas },
  confirmed,
  refuted,
  round2_areas: areas2.map(a => a.key),
  left_out: [...leftOut1, ...leftOut2],
  not_covered: [...reports, ...reports2].flatMap(r => (r.not_covered || []).map(x => `[${r.area}] ${x}`)),
}

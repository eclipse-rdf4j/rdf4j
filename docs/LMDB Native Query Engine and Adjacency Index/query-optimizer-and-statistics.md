# LMDB query optimization and statistics

LMDB uses Frontier cardinality estimates, monitored predicate domains and ranges, and physical access costs when planning a query. Counts, degree distributions, and observed selectivities help compare candidates. A rewrite that removes solutions requires evidence valid for the query's snapshot and graph population.

The optional V8 quad synopsis has been retired. LMDB accepts older repository
configurations that mention it and uses Frontier and the storage evidence available on
the query's reader. Runtime-observed filters and bounded store sampling still supply
independent estimates.

## Which optimizer pipeline is active

The generic and native LMDB strategy factories select the automatic pipeline from the evaluation's statistics. [Generic strategy factory](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDefaultEvaluationStrategyFactory.java) and [native strategy factory](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeEvaluationStrategyFactory.java)

- When `supportsJoinEstimation()` is true, the pipeline applies logical rewrites and calls Cascades with the LMDB cost model. LMDB's own statistics support join estimation whenever the runtime has a storage cardinality source. Frontier readiness determines which evidence the model can use. [LMDB query pipeline](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbQueryOptimizerPipeline.java) and [storage access](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbEstimatorStorageAccess.java)
- Statistics that report no join-estimation support take the standard fallback. This includes a caller that supplies RDF4J's generic `EvaluationStatistics`. The generic evaluator can use a leading index order for partitioned DISTINCT. With experimental optimizations enabled, the fallback can also consider that order while choosing the leading join input. [Standard LMDB pipeline](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStandardQueryOptimizerPipeline.java)
- An application can supply its own `QueryOptimizerPipeline`. An automatic serializable connection installs the LMDB pipeline with serializable observation-order requirements. [LMDB store connection](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStoreConnection.java)

The query explanation and optimizer decision trace identify the pipeline and the evidence available to its reader.

## Statistics available to query planning

| Input | What it estimates | Availability and consumer |
|---|---|---|
| Statement-pattern cardinality source | Candidate rows for a specific subject/predicate/object/context pattern, from LMDB page/index statistics where possible. | `LmdbEvaluationStatistics` uses storage cardinality when the reader has no qualifying Frontier evidence. The on-disk page-estimate lifecycle is covered by the storage guides. |
| Frontier statistics and sketches | Statement and join populations, degree and correlation evidence, and filter selectivity where available. | The cost session checks whether the evidence covers the reader, graph and requested pattern. Storage owns its publication and refresh. [Storage overview](storage-overview.md) |
| Monitored predicate object range | Possible RDF term kinds, datatypes, language-tag presence, canonical forms, integer bounds and, when complete, a finite set of terms. | The packed planner can use a proof to simplify a filter or expose indexable values within its graph and read scope. [Predicate range provider](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbPackedPredicateRangeProvider.java) |
| Predicate subject domain | Possible subject kinds or a complete finite set of subjects, optionally conditioned on the object. A certified zero upper bound can exclude a fixed subject. | Planning combines the participating adjacency planes on the pinned reader. Decoding a finite set must fit the proof budget. Frontier can independently prove emptiness for the bound lookup. [Subject-domain proof](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbPredicateSubjectProof.java) and [Frontier reader](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbFrontierReadSelection.java) |
| Predicate fan-out stats | Per-predicate statement count, estimated distinct subjects/objects, conditional mean fan-out, and estimated distinct probe keys. | A bounded advisory summary of the rows this process has written. Each tracked predicate uses two 64-register HLL sketches; admission uses a four-row, width-8,192 frequency sketch and a tracked-predicate cap of 4,096. Add/remove mutations update it; an aborted write clears advisory state. A summary answers only when it has counted at least as many rows as the store held before counting began. Otherwise, as after a restart, the published Frontier statistics supply rows and distinct keys when the estimator is authoritative. |
| Filter selectivity sidecar | Persisted observations and bounded samples for filter-on-pattern and filter-template pass ratios. | `LmdbFilterSelectivityStats` qualifies observations against the store's snapshot and mutation receipt. Its sample reservoir has 256 entries. The storage guides describe sidecar persistence and sampling. |
| Learned filter selectivity | Volatile pass/reject counts keyed by exact filter, template, then unqualified pattern. | `LmdbLearnedFilterSelectivity` is per store, not per query. It caps each tier at 4,096 entries and requires 16 rows of evidence for one tier; evidence is reported with counts so the optimizer's Wilson interval can widen appropriately. It is not persisted. |
| Node-domain synopsis/presence | Exact union of root nodes over a fixed-predicate SOC/OSC plane; one form preserves bag multiplicity, one is membership-only. | Query consumers use it to price or execute node-domain intersections, existence grouping, and selected aggregate routes. The synopsis may be refused by the shared adjacency-memory account; storage documents that budget and generation lifetime in [storage adjacency lifecycle](storage-adjacency-lifecycle.md). |

The predicate fan-out estimate divides the tracked predicate's triple count by the HLL estimate of distinct subject or object keys. The paired `distinctKeys` estimate is kept separate: expected rows per candidate key depends on both the chance that the key matches and its conditional fan-out. This distinction prevents a rare, high-fanout predicate from being priced as though every key matches. The HLL values are estimates, not exact counts; a predicate that neither the summary nor the published Frontier statistics know returns “unknown.” The fixed arrays and HLL registers bound retained sketch memory, while per-writer updates and synchronized reads avoid query-row hot-loop synchronization.

`LmdbNodeDomainSynopsis` is exact for the immutable plane it was built from: it unions roots across fixed-predicate domains, storing dense ID ordinal spans as bitmaps and sparse ID classes as unsigned sorted arrays. `LmdbNodeDomainPresence` retains membership without multiplicities. Dense/sparse intersections are performed with word operations or unsigned merges, and the resulting `LmdbNodeDomainIntersection` exposes a partitioned cursor rather than materializing all common values. The build itself scans/merges each relevant root domain twice and requests a modeled shared-memory charge before allocating; a refusal yields the caller's ordinary physical fallback. The synopsis is attached to a source generation, so it must not be retained across generation/source replacement.

## Join order and cost planning

Cascades enumerates legal physical implementations of the packed algebra. Its LMDB cost session
uses the current binding context, selected child implementation, available index prefixes, Frontier
cardinality evidence and any snapshot-qualified predicate proofs. An estimate describes both output
and the work needed to produce it. Two plans returning the same rows can require different numbers
of range scans, point probes or hash-table insertions. [LMDB packed cost model](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbPackedCostModel.java)

A parent can favor a child that costs more on its own. For example, an ordered index scan can
enable a streaming reducer, and a particular join order can expose a cyclic leapfrog program.
A provider that observes the child's physical shape requests those alternatives from the memo.
Provider visits, retained alternatives and their memory count against the planning budget.
Exhausting the budget preserves an executable incumbent and limits what the planner can
certify about the comparison. [Packed join enumerator](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/packed/PackedJoinEnumerator.java)

### Semantic rewrites before/around enumeration

The LMDB optimizer includes guarded rewrites for null-rejecting filters over OPTIONAL, overlapping/mutually exclusive optional shapes, no-new-binding OPTIONAL/EXISTS probes, vacuous/redundant pattern MINUS forms, and safe correlated MINUS-to-NOT-EXISTS conversions. It can factor conjunctions, defer filters until their inputs are available, use finite VALUES anchors, and attach correlated condition/subquery invocation estimates to the appropriate scope. It does not treat algebra as freely reorderable because two nodes have the same variable names: assured bindings, shared-bound MINUS semantics, incoming bindings, scope visibility, encounter order, repeatability, and error/effect behavior participate in the guards.

`LmdbFilterSimplifierOptimizer`, `LmdbDeferredFilterPlacer`, `LmdbUnionFilterDistributor`, and `LmdbOrderByOptimizer` are separate planner stages/helpers. Filter simplification uses `EvaluationStatistics`; deferred-filter and UNION distribution are scope-aware; order optimization can replace a selected index-order wrapper only where source order and expressions permit. Consult the named classes before expanding an existing rewrite: the central optimizer is not the only code that creates or moves LMDB query structure.

## Filter-selectivity feedback

The optimizer checks filter evidence in order of specificity: exact filter key, constant-abstracted filter template, then pattern-level evidence (only for unqualified local-bound shape). `LmdbLearnedFilterSelectivity` returns a tier after 16 observations; downstream `FilterPassEstimate` derives a Wilson 95% interval rather than treating a small sample as a precise probability. When no tier is usable, normal heuristic/statistics fallback applies.

The filter service reads heuristics, persisted observations and eligible learned outcomes under
the current provider view. It checks the graph, read identity and estimation mode before using
adaptive evidence. Training uses the evidence authority attached to the filter that actually ran.
[Filter estimate selection and training](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbEvaluationFilterServices.java)

`LmdbFilterSelectivityStats` also owns bounded persisted observations and sampling. Sampling may scan candidate pattern rows, uses a reservoir (256 rows), and stops at configured row/time budgets; it schedules background raw-sample work through a bounded set of requests. A zero-hit sampled filter is not treated as evidence of impossibility before its minimum evidence threshold. Mutations invalidate or clear relevant filter summaries. This sampling can do work during optimizer planning, so its row/time configuration and background behavior should be considered when diagnosing planning latency; no latency measurements are made in this guide.

## Physical source selection

The query planner and executor obtain physical access information through `NativeLmdbQuerySource`.
When an index or adjacency producer can be priced on the planning reader, the selected plan carries
its requirements to execution. A binding supplied by an outer row, a changed index generation or
the availability of a worker can resolve a choice at open time. The execution trace identifies the
source that actually served the query. [LMDB statement access arbitration](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStatementAccessArbiter.java)
and the [adjacency lifecycle](storage-adjacency-lifecycle.md) describe the reader checks.

### Physical choices in a Cascades plan

Cascades requests costs for the actual physical child under consideration. The LMDB provider can compare
named B-tree permutations, an adjacency or predicate-directory producer, native row pipelines, sorting,
grouping, DISTINCT, and the direction of a property-path traversal. A reduction or sort can replace its
entire input or add work to a selected child. Those scopes determine whether the child contributes to the
total. For example, grouping three UNION branches must include a repeated statement scan twice. An ordered
GROUP can stream only when the chosen cursor delivers every required group key and the reducer supports it.

The provider requests alternative input trees when an implementation can use their physical
differences. For example, a stored aggregate over a join may exploit a factorized input,
while an ordinary reducer above a mandatory `NOT EXISTS` consumes the rows that pass that
filter. The planner checks the equivalent expressions for the child before deciding which
orders to retain. This leaves more of the query's search budget available for decisions that
can change execution. [Stored input shapes](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbStoredInputShapes.java)

A selected program carries the physical guards required by execution. These can include the configured
permutation, bound fields, read planes, graph scope and consumer order. The native engine checks the guard
on the reader that opens the cursor. Runtime bindings, current adjacency availability, generated kernel
admission and worker reservations can change which alternatives can actually run. A cache validation
reprices the stored physical occurrences using current evidence.

Several native algorithms can serve the same join on an adjacency-backed store. For a cyclic
basic graph pattern these include ordinary row production, compiled or interpreted row kernels,
a leapfrog join and, where the factorization can be priced within budget, a packed factor tree.
Each quote describes the physical input it will read. At open, the native selector can use a
retained quote only after the source and slot checks for that particular producer succeed.
[Stored join alternatives](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbStoredJoinSerialProgram.java)

For a join to an independent subquery that returns at most one row per key, the alternatives
include replaying the subquery, building a keyed index once for this evaluation, or looking up
the count directly in the adjacency index. The expected number of probe keys affects the choice.
When the adjacency lookup supplies the aggregate, its quote replaces the work of evaluating
the subquery. An unchanged adjacency run can supply its distinct count from a header. A
committed update can require the reader to rebuild the changed-key directory and decode
neighbors. Its estimate uses the retained directory size and the mean degree for the
requested direction. The reader checks the estimate again at open. Planning the choice
opens neither the index builder nor the adjacency cursor.
[Keyed subquery planning](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbKeyedSubqueryProgram.java)

For the generic evaluator, a projected DISTINCT can make a hidden join factor an existence
test. For example, in `SELECT DISTINCT ?s WHERE { ?s :p ?x . ?x :q ?y }`, one matching
`?y` is sufficient for a given `?x`. Cascades compares the ordinary join with streaming,
memoized and hash-based existence tests when the variable roles establish equivalence.
The outer row count and the number of distinct probe keys affect this decision. The
native evaluator's batch filter has its own binding and cost requirements, so the generic
existence-test prices apply only when the generic evaluator will execute them.

For a native DISTINCT over a projection of statement joins, the `projectedDistinctJoin`
program can also compare the full join with a native first-match producer. It records the
projected slots, physical statement sources, index and directory capabilities, and who
owns duplicate elimination. A separate outer DISTINCT consumes each row from the producer
and owns its membership set. At execution the reader rechecks the quoted inputs, and the
trace identifies the winning strategy even if a newly available compiled kernel wins.
A residual equality can require traversing many B-tree entries before the first matching
quad. The cost uses the reader's prefix coverage to distinguish those visits from the
number of records delivered. [Native projected join witness](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbProjectedJoinWitness.java)

For a fully bound subject, predicate and object, a qualified finite graph selection
also bounds the lookup's result size. Across two selected graphs there can be at most
two matching quads. Aliases can designate the same graph and an absent graph can still
require a lookup. This upper bound can price a scan without proving that a match exists.

Predicate proofs also depend on how a statement is used. In `?x :parent+ :alice`, an exact
list of Alice's direct predecessors describes the first lookup. Later steps look up the
predecessors of each node reached. The planner keeps that endpoint-specific fact on an
ordinary `?x :parent :alice` scan and excludes it from the reusable traversal step.
Nested paths apply the same rule to the endpoints of each enclosing expansion.

| Decision | Evidence the planner can use | What execution checks |
|---|---|---|
| Statement or path | Configured index prefix, Frontier population and degree, maintained adjacency direction, and reachable endpoint | Read planes, graph, bound fields, named cursor, and the serving index generation |
| Basic graph pattern | Independent binary join inputs, ordered frontiers for a cyclic leapfrog join, duplicate multiplicity, and the selected consumer | Actual driver order, available sorted frontiers, lowering, and memory or worker capacity |
| UNION | Every selected branch occurrence, including repeated scans. A worker quote includes preparation of distinct root IDs, each partition's chunk opens, and the number of feasible workers | The actual split on every branch, its root producer, the granted worker count and the configured morsel size |
| GROUP | Predicate count or census, ordered versus table reduction, factorized-tail and cyclic weighted producers, and each aggregate's projected inputs. Counts that read the same projection still own separate accumulators | Matching keys, nullable inputs, DISTINCT membership, weighted multiplicity, and partial-table ownership and merge |
| ORDER and DISTINCT | Input ordering, qualifying factorized tails, delivered rows, key width, comparison work and consumer demand | Comparator semantics, ties, stable order where required, duplicate handling, generated code, and spill capacity |

The planner and native executor share recognition rules for specialized GROUP implementations. For a
nested degree histogram, the planner can price a scan of the relevant direction's CSR root
headers. It resolves each outer COUNT through the subquery projection, including aliases and
unbound keys. For predicate namespaces, it can price a scan of the predicate directory plus
the cost of decoding each predicate and updating the requested COUNTs. For datatypes, it can
price a scan of incoming roots, or a scan of the datatype summary when the reader has already
materialized one. Planning reads the retained entry count in constant time. A query grouping
by subject still requires subject groups, even when its input filters out nonliteral objects.
[GROUP program](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbStructuralGroupProgram.java)

A GROUP that counts edges by predicate and endpoint type can also use a type matrix.
Its scan cost comes from the edge population and the type rows its implementation reads.
An unfiltered subject-ordered B-tree scan can get the subject type from the same rows.
For a COUNT(DISTINCT) over two unrestricted subject or object domains joined by EXISTS,
a reader with both domains already retained can price their intersection. Planning
leaves the adjacency data untouched. The reader checks the domains again when binding the
chosen plan. With missing evidence or a transaction overlay, the ordinary GROUP remains
available. [Type matrix](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbTypeMatrixGroupArm.java) · [Node-domain intersection](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNodeDomainGroupArm.java)

A scalar BIND can have many fewer distinct input tuples than rows. A qualifying GROUP can
evaluate the expression per distinct tuple and carry its multiplicity into the reducer.
The decision depends on the scalar implementation, the reducer's merge rules, the chosen input
and its estimated number of distinct dependency tuples. A small input can make ordinary
evaluation cheaper. [Term-domain GROUP](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbTermDomainGroupArm.java)

For `COUNT(*)` in a constant named graph, the reader may have an authoritative context count
even when Frontier has no published generation. Such a count can price the complete GROUP
independently of the ordinary scan. In that case an explanation can show two candidates
and one quote. The graph, selected dataset and read planes determine whether the metadata
can serve this invocation. [Context census](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeCensusAggregate.java)

The ORDER kernel can stream when its sort keys are constant throughout an invocation.
For example, ordering by a variable absent from every result produces one tie group.
The native interpreter and compiler may qualify on that input. A variable that takes
different values requires an ordering implementation that actually compares them.

A restriction on the stored ID of a statement field follows that occurrence through planning,
query cloning and execution. For example, counting distinct object IDs under a literal-only
restriction requires checking each candidate object's kind before counting it. A bulk count
or prefix cursor can serve that query when it enforces the same restriction. An ordered scan
can preserve both the restriction and the requested order. A type-matrix scan also checks
where a filter reads the edge predicate, because a filter on a sibling input may see that
variable unbound. [Stored ID restrictions](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbValueIdFilter.java)

Building an adjacency row requires neighbors in unsigned ID order and their contexts in
unsigned ID order within each neighbor. For outgoing rows the storage scanner can use
`psoc` or `spoc`. For incoming rows it can use `posc` or `opsc`. A predicate-leading
index can seek directly to selected predicates. A compatible endpoint-leading index can
stream the plane once and filter on the selected predicate IDs. Boundaries for parallel
ranges use the encoding of the actual index. [Adjacency storage scanner](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbAdjacencyTripleStoreScanner.java)

The planner records the work of a specific admissible implementation. Where a price depends on a
correlated binding, the contents of a morsel, or an unavailable statistic, the native catalog can
retain the alternative for a later comparison on the bound reader. A certified cardinality applies
to the snapshot and population it describes. The time or memory forecast of a physical algorithm
can remain uncertain even when the input count is exact.

Newly available indexes can add feasible plans to an existing comparison. If a completed
background refresh selects and reprices the same incumbent but lacks a price for another
alternative, the next foreground request rebuilds the cache entry under its exact invocation
key. A subsequent identical request can report `optimizer.planCacheAuthority=REPLAY_ONLY`.
That entry is valid for the matching request and evidence. A change of either requires a new
decision. [Detached refresh](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbDetachedPlanRefresh.java)
and [decision cache](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbPlanDecisionCache.java)

A detached refresh starts from the logically prepared query. A learned filter value used
while preparing that query is therefore a dependency of refresh as well as the initial
choice. The cache records those reads separately and checks their values before retaining
the prepared plan across an evidence change. When the recorded selectivity changes, the
request prepares the query again and incorporates the new value. Unrelated learning can
leave the prepared plan eligible. [Pipeline preparation](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbQueryOptimizerPipeline.java)

A function URI names a registry slot. Native scalar kernels, source-level GROUPs and
filter rewrites check the implementation resolved for the query before using a built-in
contract. For example, replacing REPLACE with an application function that returns a
constant makes a namespace query produce a single group. A replacement for CONTAINS
that can raise an error also changes whether a filter can move across MINUS. A prepared
function call carries its implementation through materialization. [Native function library](../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeFunctionLibrary.java)

On an explanation with telemetry, compare `optimizer.selectedPhysicalRecipe` and
`optimizer.selectedPhysicalVariant` with `optimizer.executedPhysicalRecipe` and
`optimizer.executedPhysicalVariant` on the same operator. `optimizer.physicalCandidateCount` counts
considered alternatives and `optimizer.physicalQuoteCount` counts those priced. For repeated
invocations a node can report multiple executed variants. `optimizer.physicalFallbackReason` describes
why some or all invocations used the fallback.

To evaluate a planning decision, read the following root metrics together.
`optimizer.cascadesCompleteness` and `optimizer.cascadesLimitCauses` describe how far the
search ran under the configured work, time and resource limits. The deterministic work
counter is `optimizer.cascadesWorkUnits`. `optimizer.cascadesCostComparisonCompleteness`
reports whether there were prices for the alternatives in the comparison. A search can
finish exploring its space while some alternatives still lack prices. Even when both
checks are complete, the winning cost is a prediction for the recorded evidence and
consumer. Use the execution receipt and measured query time to test that prediction.
[Plan decision summary](../../core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/packed/PackedPlanDecisionSummary.java)

### How much time AUTO spends planning

Once a complete executable plan has a physical price, LMDB converts its objective into expected
execution nanoseconds using the native cost model. For an estimated 100 ms execution, the default
foreground search allowance is 10 ms, including time already spent planning. An open legal
alternative such as using an assured `VALUES` binding for an indexed lookup can receive one
additional allowance per search, limited by the execution time the query could still save
above its cheap-execution floor. An unknown execution price leaves the maximum and work
ceiling in force. Limits apply when the search admits work, including cooperative provider
calls. Materializing the chosen plan and completing a call already in progress take additional time.

The JVM property prefix for the following settings is `rdf4j.optimizer.lmdb.cascades.auto.`

| Property suffix | Default | Meaning |
| --- | ---: | --- |
| `minPlanningMillis` | 2 | Minimum allowance before the economic rule stops optional search |
| `maxPlanningMillis` | 2,000 | Maximum elapsed allowance for AUTO search |
| `planningFraction` | 0.1 | Fraction of predicted execution time available for foreground search |
| `cheapExecutionMillis` | 1 | Predicted execution time below which the minimum allowance applies |
| `opportunityMillis` | 5 | Shared extension for promising pending moves, within the maximum |
| `maxWorkUnits` | 65,536 | Independent search-work ceiling for a store-backed invocation |

`optimizer.cascadesBudgetedWorkUnits` counts admissions against the work ceiling.
`optimizer.cascadesWorkUnits` also records mandatory work to produce an executable result.

Exact search can still be requested explicitly. An economic cutoff is reported as incomplete.
On the original planning invocation, `optimizer.cascadesAutoStop` records `cheap-execution`,
`execution-ratio` or `maximum`. The elapsed time, allowance and available execution estimate
are reported in nanoseconds. A stable cached plan with a ranked comparison and detached search
state can be served immediately while a repeat requests a deeper search.

If only the selected plan has a usable price, an identical query under identical evidence
can reuse it with `optimizer.planCacheAuthority=EXACT_INPUT_INCUMBENT`. This authority
preserves the incomplete comparison and requires fresh planning when evidence changes.

## Illustrative optimizer walkthrough (source-only)

For a query such as:

```sparql
SELECT ?person ?email
WHERE {
  ?person <urn:works-for> <urn:team> .
  ?person <urn:email> ?email .
  FILTER(STRSTARTS(?email, "ops-"))
  ?person <urn:active> true
}
```

The planner can start with a team lookup or an active-person lookup. It can evaluate the
email filter once `?email` is bound. Index populations and Frontier evidence help price the
probes for each order. Observed pass ratios can refine the estimate of surviving rows.
An unavailable Frontier estimate leaves the planner with the storage and scalar evidence
its current reader can supply.

## Extension and source test map

New estimates should define whether they are exact or sampled, their update/invalidation boundary, memory bound, unknown sentinel, and consumer scope. New optimizer transforms need positive and negative semantic guards around OPTIONAL/MINUS/EXISTS/LATERAL/VALUES, prebound inputs, nested groups, and effectful/erroring expressions. Add source tests for both a selected rewrite and a declined-near-miss, then test its interaction with the relevant pipeline and execution explanation.

The public LMDB integration tests compare query results, selected physical programs and the
cursors that ran. The differential suite checks property paths and mixed algebra against another
execution path. The pipeline suite covers rewrites and their scope.
[Unified physical planning tests](../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbUnifiedPhysicalPlanningTest.java),
[differential tests](../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbNativeDifferentialFuzzTest.java),
and [optimizer pipeline tests](../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbOptimizerPipelineTest.java).

# Parallelize composed roots in the LMDB IR kernels

Maintain this ExecPlan according to [.agent/PLANS.md](../PLANS.md). Update Progress, Surprises & Discoveries, Decision Log, and Outcomes & Retrospective as each milestone lands.

## Purpose / Big Picture

Let LMDB row and aggregate IR kernels use multiple workers when a query starts with a local UNION, a named-graph selection, or a subquery that contains independently executable work. A root is the first physical operator that supplies input to a kernel. A partition assigns a disjoint portion of that input to one work item. Each logical row occurrence must have exactly one owner. Readers should be able to force an eligible route, confirm that two or more workers actually did work, and compare its results and automatic selection with the serial route.

The feature should also expose the next practical opportunities without making every large query parallel. A candidate needs both a semantic proof that it can partition and evidence that the parallel route can pay for its startup, exchange, and final result work.

## Progress

- [x] (2026-12-11 22:53Z) Trace current root admission, lexical worker binding, and the existing packed UNION scheduler at `a469737045`.
- [x] (2026-12-11 23:01Z) Reproduce the forced interpreted UNION decline in Surefire. The generic reference returns 2,400 rows with repeated mappings.
- [x] (2026-12-11 23:02Z) Verify forced UNION row and aggregate schedules with generated and interpreted kernels.
- [x] (2026-12-11 23:04Z) Verify lexical named-graph partitions in both forced aggregate IR tiers.
- [x] (2026-12-11 23:05Z) Verify bounded subquery results and global slicing in both forced aggregate IR tiers.
- [x] (2026-12-11 23:09Z) Benchmark the row and aggregate workloads and compare their results with generic evaluation.
- [x] (2026-12-11 23:12Z) Pass 127 focused tests across query algebra evaluation and LMDB.
- [x] (2026-12-11 23:13Z) Confirm the final built JARs serve each forced route and match the reference fingerprints.
- [x] (2026-12-12 07:34Z) Profile the three composed roots and identify repeated work and contention.
- [ ] [in_progress] Calibrate costs for automatic selection.

## Surprises & Discoveries

`LmdbNativePackedMorsels.split` already distributes leading UNION arms and retains the continuation of each arm. It deliberately splits only the left side of OPTIONAL. Its metadata counterpart is `partitionWork`. This is an existing coverage and performance control. The ordinary row dispatcher currently offers automatic packed rows for a direct `MultiJoinPlan`, so the packed implementation alone does not establish automatic root UNION coverage.

`LmdbNativeIrAggregateParallelTest.lexicalRootProducersRetainTheirNaturalPartitionGuard` already checks a subquery root, a graph with a lexical subquery, and an OPTIONAL with a subquery. It expects `root-not-partitionable`. Its nearby tests establish worker binding of subqueries, GRAPH, and LATERAL inside partitioned parents. A plain variable GRAPH over a statement pattern can already fuse into a named-context scan. The new GRAPH regression must retain the lexical graph boundary.

`NativeSubqueryPlan` already has two distinct execution contracts. `openSolutions` replays one independent evaluation, and `openSinglePass` transfers an exclusive result to a selected consumer. `NativeLazyResultReplay` stores a bounded prefix and can spill. Giving every worker a replay cursor would reread the same occurrences and still leave the original production serialized.

The preceding OPTIONAL quote change moved the automatic choice to parallel IR on the procurement report. The forced serial and parallel medians were 348.6 and 351.2 ms, respectively. That result motivates explicit pricing of physical scans, repeated setup, page exchange, and coordinator work before enabling automatic admission for the new roots.

The UNION regression reached a physical UNION and failed with `root-not-partitionable` before implementation. The first grouped fixture's common statement pattern was factored out and already provided an adjacency root. The final grouped fixture has distinct physical root sites and overlapping group keys. Both UNION fixtures passed in the two forced parallel IR tiers. The new lexical GRAPH and sliced subquery fixtures reproduced `root-not-partitionable`.

The first GRAPH implementation dispatches catalog members through the ordinary graph evaluator. A bounded prefix establishes a nonempty partition per selected worker. Workers enumerate the catalog on their pinned siblings and open bodies only for their assigned graph names. This preserves enumerated selector provenance and avoids retaining an unbounded catalog. The repeated catalog work must be counted before automatic selection.

The first subquery implementation opens the original independent lexical boundary once and partitions its completed visible rows by occurrence ordinal. It uses the algebra's output ceiling and charges the shared query memory ledger before retaining projected identifiers. The coordinator keeps ownership of the subquery modifiers. Worker continuation and group merge can run in parallel. Splitting the work inside that lexical boundary is a separate follow-up.

## Decision Log

2026-12-11. Start with unordered UNION because the existing packed split and the IR UNION lowering provide separate references for legal scope and coverage. Give each arm and its local ranges work under one query-wide worker budget. GRAPH and subqueries will extend this same producer contract with frame and boundary ownership.

2026-12-11. Preserve the original physical plan by default when a split lacks a proof or has only one useful unit. Keep metadata quotation separate from binding and execution. Use existing snapshot, cancellation, memory, and completion owners. The starter feature requires no storage format changes.

2026-12-11. Split below global modifiers where possible, then finalize those modifiers once at their owning boundary. Add ordered, Boolean, and group-completion merges only where their proofs and costs are available. The full-bag proof must be paired with a separate order, demand, and observable-effect proof.

2026-12-11. Keep all three new roots force-only. The measured UNION aggregate gain depends on input size. GRAPH pays for repeated catalog access and worker-local body preparation. The sliced subquery still spends most of its time completing the inner result and its ordering.

## Outcomes & Retrospective

The first implementation supports leading IR UNION, GRAPH over at least two enumerable members, and independent subqueries with a proved row ceiling. UNION distributes arms and eligible key or scan windows under one worker budget. GRAPH uses the original selector and exports the graph binding after evaluating the body. Subquery windows contain projected rows after the global slice has completed. Both IR terminals share this work preparation.

The procurement measurements used Linux Java 26 with eight CPUs, four warmups and six measured runs per route. Every measured result fingerprint matched its generic reference. At 50,000 awards, the grouped UNION median was 23.86 ms with forced compiled parallel IR and 32.47 ms on the automatic route. At 10,000 awards the same routes took 17.04 ms and 13.97 ms. The larger row UNION report declined the forced route during timed runs. For the 16-archive GRAPH report, forced compiled parallel rows took 576.32 ms and the fastest serial route took 336.61 ms. The sliced subquery returned 20,000 rows in 954.85 ms with forced compiled parallel IR and 903.55 ms with serial interpreted IR. The grouped sliced-subquery workload declined at root admission.

The final Maven-built JARs matched the reference fingerprints and recorded a parallel run in every forced sample. This shorter run used three warmups and four samples. The best existing and compiled parallel medians were 47.07 and 42.55 ms for grouped UNION, 506.98 and 764.54 ms for GRAPH rows, and 1043.65 and 1064.98 ms for sliced-subquery rows.

The follow-up work covers splitting inside a single selected graph or subquery body, scan-range intersection, skew-aware scheduling, additional root producers, and an automatic cost quote tied to the prepared work.

## Profile-guided improvements

The follow-up profiles use the verified JARs from `19a9879cf0` on Linux Java 26 with eight CPUs and matched forced compiled routes. The harness records six unprofiled query timings after warmup and then starts a separate six-second recording for that route. It checks each result fingerprint and whether the parallel kernel ran. CPU-time stacks and contended monitor entries distinguish work done by a thread from time spent waiting. Report contention summed over participating threads separately from query latency.

### GRAPH

Enumerate the catalog once and make a single-consumer root single pass. The ordinary serial source has a context iterator. The worker triple source inherits the generic enumeration, which visits every statement and constructs its RDF values. The parallel selection filter then assigns each discovered context to a worker. Implicit enumeration took 344.0 ms serial and 580.0 ms parallel. Listing the same 16 names with `FROM NAMED` took 333.4 ms serial and 182.5 ms parallel, with identical results. The generic catalog iterator accounted for 830 of 1,134 worker CPU samples on the implicit query and disappeared from sampled stacks with the explicit list.

Schedule graph jobs from one snapshot-bound context iterator. Carry each selection's original enumerated origin and both graph identities across the exchange so that aliases and active graph semantics remain intact. Expose an exact catalog iterator on the worker source for other nested GRAPH consumers. Assign graph frames to available workers and split a dominant graph only when its body has an independent range producer. Prove exclusive ownership of a root before using the existing single-pass lexical cursor and avoiding replay retention. The serial GRAPH recording attributed 104 of 517 evaluation-thread CPU samples to writing replay rows. Repeat-reader and correlated-frame paths still need their replay contract.

The shared value snapshot remains a separate limit. The implicit parallel run accumulated 27.6 worker-thread seconds entering the snapshot transaction monitor across ten profiled queries. The explicit run accumulated 16.7 worker-thread seconds across 25 queries. The residual comes chiefly from lazy value lookup and lookup-scope access. Keep identifiers through the graph body and handoff where possible. Where RDF terms are needed, evaluate a worker-owned value reader with the same pinned dictionary epoch and keep its validity proof. The existing worker dictionary reader supports some aggregate reads, while the snapshot-based lazy value path still enters the transaction monitor.

### Subquery

Prepare calendar ordering keys before comparison, and split input before ranking. The recent-awards query took 944.4 ms serial and 1045.1 ms parallel. The parallel route spent 633 of 641 sampled CPU ticks in the coordinator's `prepareSubquery`. Ordering appeared on 627 stacks and `ValueComparator` appeared on 516. The hot paths include calendar cache lookup and XML calendar normalization. The current comparator checks a 32-entry weak identity cache, while the fixture can present 2,192 distinct date terms. Prepare immutable calendar ordering keys once during ranking, keyed by native term ID where the snapshot proves it. Reuse the current strict or standard comparator rules for calendar validity, timezones and ties. Charge key retention to the query memory ledger.

Once the inner input is independently splittable, build worker-local ordered runs and merge them once at the subquery boundary. Choose bounded local top-K heaps when the bound is small relative to each worker's input. The benchmark requests 20,100 ranks including OFFSET from 50,000 candidates, so balanced eight-way partitioning offers little local pruning. Sorted runs with a bounded merge are a better candidate for that ratio. Apply the global slice after the merge and stream its output to the outer plan. Global DISTINCT or grouping before the slice needs its own exact merge.

### Grouped UNION

The grouped `COUNT(DISTINCT ...)` query was tied at 9.84 ms serial and 9.85 ms parallel on 10,000 input entities. At 50,000 entities it took 41.17 ms serial and 14.86 ms parallel, with substantial serial timing variation. At 50,000, distinct-ID hashing appeared on 218 of 440 worker CPU samples. The coordinator's group merger appeared on 58 of 147 query-thread evaluation samples. The worker copies exact DISTINCT state from kernel sidecars into its partial groups, and the coordinator inserts the same IDs into its own sets. The exchange waits for the coordinator to acknowledge each batch. Workers accumulated 6.70 seconds waiting for those acknowledgements over 217 profiled queries. This was the dominant recorded wait in the aggregate exchange.

Extend the existing complete-group proof across UNION arms when each arm preserves a compatible group key and the same worker can own that key in every arm. Assign by the canonical group key and hand off completed groups. This makes each exact DISTINCT set local. For other shapes, coalesce partials within the memory budget and transfer compatible set ownership or merge compact exact states once at the ownership boundary. Keep the bounded exchange and cancellation contract. Price group skew, partial-state volume and exchange work before choosing a worker count or making the route automatic.

## Context and Orientation

LMDB implementation files below are under `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/` unless a different directory is named. `LmdbNativeKernelLowering` turns a slot plan, which stores bindings as indexed columns, into IR instructions. `LmdbNativeKernelExecution` lowers and binds those instructions. `LmdbNativeParallelKernelRows` streams bounded output pages, and `LmdbNativeParallelKernelAggregate` merges aggregate state before producing final groups. `LmdbNativeKernelPartitions` checks which IR root can split and rejects a split when it would restrict another reader of the same view. `NativeWorkerPlanBinder` makes independent evaluator state for workers. It supplies a way to execute an operator inside a worker, while partitioning decides which rows each worker may produce.

Keep the same committed source snapshot for all workers and preserve RDF term identity when crossing worker boundaries. A private slot is a variable used only inside an operator. A lexical frame is the set of entry bindings and active graph information that the operator is allowed to see. An output page or retained group state must preserve the difference between absent bindings and any explicit-null state that an enclosing operator observes.

UNION adds row multiplicities, including identical mappings from different arms. GRAPH evaluates its body under the selected active graph before merging the public selector. Subqueries expose only projected variables and own the modifiers that determine their result. MINUS drops a left row only on a compatible right row with a nonempty shared domain. These rules govern partition placement even when a query contains several of these operators. [SPARQL 1.1 query language](https://www.w3.org/TR/2013/REC-sparql11-query-20130321/) · [SPARQL 1.2 working draft, 11 December 2026](https://www.w3.org/TR/2026/WD-sparql12-query-20261211/)

## Plan of Work

### 1. Share the partition contract and implement leading UNION

Start with a read-only forced-strategy test whose optimized physical IR still has a leading UNION. Use two large arms with overlapping solutions, different nullable columns, and different costs. Prove the result with an independent expected bag. The first red must fail on root admission or observed worker participation. Keep the existing single-root and packed routes as controls.

Extend the partition description in `LmdbNativeKernelPartitions` to identify the logical producer occurrence and the worker's bounded input, including arm order when the parent can observe encounter order. Have a single analysis describe the scheduled work for `LmdbNativeKernelExecution`, both IR openers, and their quotes. Keep fast single-root descriptors and reuse the existing key, domain, wildcard, and scan windows. Bind a worker-local continuation for each arm. Preserve the UNION column resets in `LmdbNativeKernelLowering.lowerUnionOperand`, including slots that only a sibling arm binds. Reuse the packed split's continuation rule or extract a common rule where IR and packed plans agree on the same boundary. Keep the executor-specific window and row binding logic in their existing owners.

Schedule windows for each splittable arm. A useful unsplittable arm contributes one whole job when its scope and effects are safe. Preserve distinct arm occurrences even when they share the same predicate or the same result. Partition the root enumeration itself when a separate branch or nested operator needs the full view. An arm with no work contributes zero rows. Keep one coordinator for all branches. Outer DISTINCT and LIMIT apply once to the combined stream, and grouped rows from different arms merge before HAVING or ranking. Preserve ordered concatenation only where the serial encounter order of every arm and window can be reproduced. Keep the serial route available for other order-sensitive consumers.

Cover nested UNION below filters and joins, and leading UNION followed by OPTIONAL, MINUS, and EXISTS. Keep a UNION on an OPTIONAL right side inside that one optional invocation. An unmatched right-side window cannot produce its own null-extended row. Update the old lexical-root guard only for cases the new route admits and retain negative controls for genuinely single-producer inputs.

Cache worker IR by structural shape. Pass arm selection, exact bounds, and graph identity as execution bindings. Generating a separate compiled class for each range or graph would make setup grow with the number of jobs.

### 2. Partition lexical GRAPH by selected frame, then by exact range

Use `NativeGraphPlan.open` and `GraphQueryEvaluationStep` under `core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/impl/evaluationsteps/` as the authority for selector membership, public graph bindings, and the selected physical context. Expose an internal bounded way for the native operator to consume selections prepared by the same logic. A graph job carries the semantic selection, including its origin and logical and physical identity, plus its allowed input bindings. Each job prepares its body against a snapshot sibling via `NativeGraphPlan.forWorker`. Keep one prepared frame per selected graph and reuse the body's root schedule to split a dominant graph when its body supports that split. A graph-local subquery modifier still runs once per selected frame after its inputs are merged.

Include fixed and bound selectors, `FROM NAMED`, nested GRAPH, private frame bindings, default graph aliases, blank graph names supported by the engine, absent graphs, and empty-body membership. Never infer outer graph membership from an inner GRAPH match. Keep selector binding compatibility in the existing graph evaluator, including when the selector also appears in its body. Test uneven graph sizes and multiple selections sharing a public alias with different physical meaning.

A separate early extension handles already range-bounded scans. Carry the semantic range and physical index identity into the partition description. Intersect it with storage ranges from that same index, preserve endpoint inclusivity, skip empty intersections, and retain residual checks. Prove complete disjoint coverage for ordinary and composite sources. Ordered root scans need a separate proof that the requested order survives partitioning, plus an ordered merge at the consumer. An unordered scan quote must earn no ordered-merge credit.

### 3. Parallelize inside subqueries and across independent outer rows

For a local independent subquery, give its body the same analysis and worker budget before reaching its projection or modifiers. Build on `NativeSubqueryPlan` and the native result-step interfaces. Rebind the same body on worker snapshots using the subquery's entry frame. Complete its DISTINCT, GROUP BY, ORDER BY, OFFSET, and LIMIT at the subquery boundary exactly once as applicable. Then send its visible result through the existing single-pass or replay route. Start with an unmodified independent native body, then add modifiers one at a time. If a finished result is itself a useful driving input, add bounded ordinal batches from one shared producer. Price serial production, spill and transfer separately from concurrent consumption. Preserve evaluation count and replay ownership for multiple consumers and failed attempts.

For LATERAL, split the left driving rows or proven independent frame keys. Keep each right invocation with the owning worker, with the matching frame and its own complete modifier pipeline. Use `LateralPlan` and `NativeWorkerPlanBinder` and keep the existing subquery cache contract about repeat evaluation per allowed frame. Prove frame reuse and term portability before sharing it between workers. Give nested work the existing parent reservation or run it serially on that worker. Test repeated and nullable keys, missing private variables, GRAPH-provided frame bindings, and a per-left-row top one query. Test a non-LATERAL subquery with a private variable that shares a name with an outer variable.

### 4. Extend the contract to the remaining proven roots

Use ordinal slices of immutable `ValuesPlan` rows for large multi-column VALUES, including rows with UNDEF. The existing one-column domain path stays useful. Give duplicates separate ordinals and keep its compatibility checks when input variables are already bound. Drive OPTIONAL and MINUS from a split on their left. Keep a complete right-side decision per left occurrence or reuse a proven same-snapshot immutable index. A singleton left side has just one occurrence. A large right side can still run as its own stage, with one decision to emit the unmatched row. Drive independent FILTER and BIND continuations from the same input partition and evaluate entry-only guards once when evaluation count and early failure are preserved.

Reuse the source's exact context, page, or key range facilities to split a hot adjacency key only when downstream multiplicity and group ownership survive the split. Keep weighted producer coverage equivalent to row-by-row expansion. The aggregate page partition implementation and `LmdbNativeKernelPartitionsPageTest` provide an existing comparison. For a wildcard witness over predicate planes, combine partition matches through one owning Boolean or keyed existence reducer. A global witness contributes at most one output even when several planes match. Use bounded cancellation when a result is decided and preserve the engine's failure rules.

Bring row execution up to the existing aggregate node-domain intersection support when a row plan can use that producer. For both-free property paths, test an exact, active-graph term-domain split for zero-length paths and `p*`. A worker owns each assigned starting term and follows all of its edges in that active graph. Chunking arbitrary quads cannot replace deduplication of the start domain. Retain the existing `PathParallelExpansion` for single-start frontier work and avoid nesting worker groups. These extensions should each pass their own parity and cost comparison before automatic admission.

Consider RDF 1.2 triple-term scans once the ordinary range contract is stable. `TripleTermScanPlan.open` reads a distinct triple-term index through `NativeLmdbQuerySource.tripleTerms`. Add disjoint ranges on that index under the pinned snapshot. Preserve canonical triple-term IDs, component restrictions and repeated-slot checks through the existing cursor. Compare against a selective point lookup and the serial scan before enabling automatic selection. Separately, measure single-scan queries with expensive worker-safe FILTER or BIND expressions before revisiting the row fusion gate. A plain large statement scan needs its own evidence because its output exchange may dominate.

Keep remote SERVICE, observable callbacks, volatile expressions, and opaque reducers on their existing execution routes whenever splitting changes invocation or encounter semantics. A dedicated ordered exchange can enable more local work later. Full-row DISTINCT aggregation is also a separate reducer problem and would require exact visible-mapping identity across partitions.

### 5. Qualify selection and resource ownership

Use `FilteringIteration`, `NativeGroupStep`, and the existing arbiter to price the same schedule both kernels will bind. Track runnable units, dominant arm or graph, split preparation, repeated builds, materialized rows, queue pages, term conversion, and the serial merge. Preserve bounds when cardinalities are estimates. Reuse the selector's worker benefit cut and avoid crediting coordinator work with worker speedup. Before opening workers, reserve query memory and one task budget. Fall back before publishing rows if partition binding or preflight fails. After publication, propagate execution failures and drain and close owned resources. Route telemetry and functional execution through the same eligibility rules.

Exercise at least two independent workloads per family, including skew and an early-stop query. Compare automatic selection, forced compiled and interpreted IR, the best serial route, and packed or other parallel candidates where eligible. Use matched JVMs and input snapshots, run the timed cases clear of builds, verify row bags and order as appropriate, and record actual worker overlap and maximum buffered pages. A runtime win on the intended high-work cases is the acceptance evidence for automatic selection. Keep a forced or diagnostically admitted prototype when its correct execution is demonstrated and the cost evidence is still insufficient for automatic selection.

## Concrete Steps

The regressions share the row and aggregate IR fixtures under `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/`. The methods can be run separately when investigating a root.

    python3 .codex/skills/mvnf/scripts/mvnf.py --workspace composed-roots --retain-logs 'LmdbNativeIrKernelParallelTest#unionRootPreservesMultiplicity'
    python3 .codex/skills/mvnf/scripts/mvnf.py --workspace composed-roots --retain-logs 'LmdbNativeIrAggregateParallelTest#lexicalGraphRootPreservesNamedFrames'
    python3 .codex/skills/mvnf/scripts/mvnf.py --workspace composed-roots --retain-logs 'LmdbNativeIrAggregateParallelTest#subqueryRootCompletesSliceOnce'

Add regression runs for `LmdbNativeIrKernelParallelTest`, `LmdbNativeIrAggregateParallelTest`, `LmdbNativePackedParallelAdmissionTest`, `LmdbNativeGraphBoundaryTest`, `NativeSubqueryWorkerScopeTest`, and `LmdbNativeKernelScanPartitionTest`. Keep the test runs focused. In `LmdbNativeParallelKernelParityLedgerTest`, add coverage for the new root and genuine semantic refusals. Expand its corpus to crossing compositions such as GRAPH containing a UNION of subqueries, UNION before a nullable LATERAL, and a grouped outer query over both.

## Validation and Acceptance

For UNION, put the same `:s :p :o` solution in two named input graphs and include one extra solution in only one arm. Query both constant graphs in separate UNION arms, project away the graph identity, and assert that the common mapping occurs twice and the extra mapping once. Repeat with outer DISTINCT and grouped COUNT. For GRAPH, write the same triple into two allowed graphs and the default graph, add a disallowed named graph, and run a graph body containing a lexical subquery. Assert the public graph names and the exact number of matches, including with a bound selector. For the subquery slice, feed numeric keys from two partitions with independently interleaved values. With an inner `ORDER BY ?key OFFSET 1 LIMIT 2` over keys 1 to 4, the outer query must see only keys 2 and 3. Use a complete tie-breaking key for ordered equivalence tests.

For each positive root, use a fixture large enough to exercise at least two nonempty workers, assert work on both, and compare full RDF results with parallel disabled and the generic evaluator. Include an eligible one-worker or no-snapshot control. Test read-your-writes, first-row demand, early close with full queues, memory refusal before publication, genuine I/O failure, and worker-start failure. Verify analysis and explain neither open scans nor start workers. A comparison of legal results does not establish that a root split or a preferred strategy actually ran.

Add explicit counterexamples for per-partition OPTIONAL null-extension, local subquery slices and graph membership inferred from a nested graph. If a transformation needs a broader algebra proof, place it in the sibling `sparql-lean` checkout and link it with its premises. The Java tests must independently establish endpoint behavior, work ownership and effect preservation.

## Idempotence and Recovery

Use isolated Maven workspaces and separate scratch stores for experiments. Each milestone can be applied and verified independently with existing dispatch as the fallback. Preserve the red and green Surefire summaries before later runs overwrite them. A returned pre-publication decline releases all opening resources and permits the existing next strategy. Injected errors after publication must reach the caller exactly once and release all workers. No migration is needed.

## Artifacts and Notes

Retain the lowered root descriptor, selected and served tags, worker count and work distribution, benchmark query, result fingerprint and sample log for each milestone. The initial lexical guard in `LmdbNativeIrAggregateParallelTest` and the existing packed UNION schedule in `LmdbNativePackedMorsels` are the baseline evidence for the first three milestones. Link the measured artifacts here when implementing them.

## Interfaces and Dependencies

Keep partition and quote descriptors internal to the LMDB evaluation package. A descriptor identifies the occurrence being split, its optional lexical frame and ordinal, its input bounds, and the merger or continuation that owns completion. Quotation uses metadata only. Execution binds it on a pinned snapshot and returns independently owned work items. An item exposes one entry frame, one bounded producer and one completion owner. The internal `GraphQueryEvaluationStep.openEnumerationCatalog` and `catalogPartition` methods let LMDB's `NativeGraphPlan` schedule catalog members while query evaluation retains responsibility for selector origin and body preparation. The implementation reuses native result cursors, existing IR terminals, the task pool and the query memory ledger.

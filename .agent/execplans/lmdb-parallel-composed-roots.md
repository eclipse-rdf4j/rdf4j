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
- [x] Reproduce repeated native graph catalog work.
- [x] Serve cached context IDs to workers.
- [x] Reproduce serial input for subquery ranking.
- [x] Verify indexed catalog access on workers.
- [x] Verify subquery input and group ownership.
- [x] Benchmark each candidate against automatic execution.
- [x] Recheck selection on merged PR head.
- [x] Reproduce uneven work across disjoint arms.
- [x] Balance intervals across all driving domains.
- [x] Measure serial and parallel crossover points.
- [x] Cover reverse keys and automatic admission.
- [x] Verify automatic decisions under varied loads.
- [x] Guard marginal wins and skewed groups.
- [x] Recheck decisions across independent JVM runs.
- [x] Prepare verified changes for draft PR.
- [x] Profile GRAPH and subquery execution.
- [x] Verify candidate algorithms and selection.
- [x] Repeat matched benchmarks across forks.
- [x] Prepare qualified schedules for publication.
- [x] Reproduce uncovered execution and planning cases.
- [x] Fix demonstrated gaps in shared paths.
- [x] Verify results and repeat affected benchmarks.
- [x] Prepare verified edge cases for publication.
- [x] Compare automatic execution against current main.
- [x] Reproduce avoidable replay writes under budget.
- [x] Align replay storage and cost estimates.
- [x] Reproduce duplicate OPTIONAL and oversized outputs.
- [x] Reduce memory for repeated and wide results.
- [x] Prevent speculative allocations from triggering spills.
- [x] Verify memory pressure and result parity.
- [x] Reproduce duplicate storage under GRAPH.
- [x] Share independent GRAPH rows with OPTIONAL.
- [x] Check restriction replay with configured overflow.
- [x] Reproduce numeric conversions on compressed rows.
- [x] Preserve decimal and integer term behavior.
- [x] Keep generic restriction replay in memory.
- [x] Benchmark replay and verify affected operators.
- [x] Reproduce language tag changes across readers.
- [x] Preserve exact terms with borrowed IDs.
- [x] Rerun selected regression and benchmark checks.
- [ ] [in_progress] Publish the verified replay changes.

## Surprises & Discoveries

Both the lazy subquery replay and the materialized replay used the group reducer's memory threshold. An independent pair of readers with 1 MiB available opened a temporary file at a 16 KiB group limit. The materialized version did the same at an 8 KiB group limit. The cost model predicted disk reads and writes at the same threshold.

The catalog cache also runs for a single reader with bounded demand. On 8,192 named graphs, returning just the first nested GRAPH match made one context iterator call per query on main and 8,193 on the PR. Neither version started workers. See [the comparison against main](#automatic-execution-compared-with-main) for timings and the query.

One award with 256 annexes and 256 reviewers produced 65,536 of 98,303 solutions and fell between the sampled keys. A separate three-row kernel returned one row after projection admission failed. Its scalar fallback lost the downstream loop's position when the output page filled. Both defects were reproducible with deterministic inputs.

An API-bound aggregate argument can share a variable name with an unbound OPTIONAL slot or a different, assured subquery result. Reading that slot changed both DISTINCT counts and extrema. A private constant copy preserved the bound term and restored the adjacency reducer for constant BIND aliases.

On the current UNION-qualified build, the 50,000-award ranked query recorded two worker rounds, but only 17 of 563 CPU samples landed on workers. The coordinator had 448 samples in NativeOrderedRows and 211 in NativeTopK. The agency archive GRAPH rows showed a different distribution. Of 816 worker CPU samples, 743 included NativeLazyResultReplay and 453 included the packed join. These are inclusive stack counts. Executing a worker round alone does not show that the expensive operator ran in parallel.

The widest-domain schedule put all buyer groups in one worker window. Pooling ordinal samples from every arm split both buyers and suppliers. The forced party report at 200,000 awards improved from 93.29 ms to 48.74 ms, against 253.45 ms serial. A second fork took 40.40 ms against 239.92 ms. A count without DISTINCT over the same input improved only slightly at that size and lost at 50,000. The direct party query originally enumerated awards, losing whole-group ownership despite an available reverse index.

Testing the full pipeline exposed two false positives with the original work floor. At 100,000 awards the direct party report used eight workers for 200,000 aggregate updates, with 27.89 ms automatic against 26.40 ms serial. With four workers the 10,000-award join took 12.94 ms automatic versus 11.36 ms serial. Require the estimated work per window to clear the same safety margin as the overall parallel price. Verify the budget again against matching run sizes before opening workers.

`LmdbNativePackedMorsels.split` already distributes leading UNION arms and retains the continuation of each arm. It deliberately splits only the left side of OPTIONAL. Its metadata counterpart is `partitionWork`. This is an existing coverage and performance control. The ordinary row dispatcher currently offers automatic packed rows for a direct `MultiJoinPlan`, so the packed implementation alone does not establish automatic root UNION coverage.

`LmdbNativeIrAggregateParallelTest.lexicalRootProducersRetainTheirNaturalPartitionGuard` already checks a subquery root, a graph with a lexical subquery, and an OPTIONAL with a subquery. It expects `root-not-partitionable`. Its nearby tests establish worker binding of subqueries, GRAPH, and LATERAL inside partitioned parents. A plain variable GRAPH over a statement pattern can already fuse into a named-context scan. The new GRAPH regression must retain the lexical graph boundary.

`NativeSubqueryPlan` has two distinct execution contracts. `openSolutions` replays one independent evaluation, and `openSinglePass` transfers an exclusive result to a selected consumer. `NativeLazyResultReplay` retains its prefix in query memory. Giving every worker a replay cursor would reread the same occurrences and still leave the original production serialized.

The preceding OPTIONAL quote change moved the automatic choice to parallel IR on the procurement report. The forced serial and parallel medians were 348.6 and 351.2 ms, respectively. That result motivates explicit pricing of physical scans, repeated setup, page exchange, and coordinator work before enabling automatic admission for the new roots.

The UNION regression reached a physical UNION and failed with `root-not-partitionable` before implementation. The first grouped fixture's common statement pattern was factored out and already provided an adjacency root. The final grouped fixture has distinct physical root sites and overlapping group keys. Both UNION fixtures passed in the two forced parallel IR tiers. The new lexical GRAPH and sliced subquery fixtures reproduced `root-not-partitionable`.

The first GRAPH implementation dispatches catalog members through the ordinary graph evaluator. A bounded prefix establishes a nonempty partition per selected worker. Workers enumerate the catalog on their pinned siblings and open bodies only for their assigned graph names. This preserves enumerated selector provenance and avoids retaining an unbounded catalog. The repeated catalog work must be counted before automatic selection.

The first subquery implementation opens the original independent lexical boundary once and partitions its completed visible rows by occurrence ordinal. It uses the algebra's output ceiling and charges the shared query memory ledger before retaining projected identifiers. The coordinator keeps ownership of the subquery modifiers. Worker continuation and group merge can run in parallel. Splitting the work inside that lexical boundary is a separate follow-up.

On the follow-up, the graph regression observed the worker constructing full statements from three term IDs solely to enumerate graph names. A separate regression showed the order-blind optimizer wrapper calling `getStatements` where it could have delegated the catalog. The bounded-subquery regression ran both outer parallel tiers with identical results and observed zero parallel inner row rounds. Verify the new admission and the original results together, since either observation by itself would miss a correctness or coverage failure.

## Decision Log

2026-12-12. Sample graph balance only when the immutable index proves singleton runs and every OPTIONAL starts from a mandatory binding. Otherwise verify the smallest mandatory domain before admitting workers. Stop at the first unpriced fan-out or missing dependency. Keep stable encounter order when worker ranking declines. Let live readers resume their own pinned context index by ordinal if the query ledger reclaims the shared list. A replay reader can transfer its share of a spilled prefix's reservation without briefly exceeding the budget.

2026-12-12. Give a GRAPH root with one consumer a direct path for importing child solutions. The graph evaluator still checks membership, selector compatibility and the identity of the active graph. Only copy native IDs between compatible term domains. Use the same improvement on the eligible serial root so the parallel comparison includes its benefit.

2026-12-12. Rank rows on the workers reading the bounded subquery. A row outside a worker's first OFFSET + LIMIT positions cannot enter the global prefix. Keep stable order within each consecutive root range and break ties between ranges by their ordinal. Merge the range heads with the existing RDF term ordering and apply the global slice once. Keep memory for all runs charged until the merge closes. Check the work surviving joins and the size of the retained runs before automatic execution.

2026-12-12. Qualify GRAPH and subqueries independently. Benchmark the original agency archive and ranked award reports, related queries, and small or skewed controls. Compare automatic execution against the best measured serial plan and verify worker participation. Restrict each automatic offer to work for which the scheduling boundary, downstream semantics and cost are established.

2026-12-12. Offer automatic parallel execution for complete groups with one group key, COUNT outputs and a common DISTINCT input. Require canonical IDs, a preserved group key across all arms, exact size metadata and a known way to measure the matching runs. A simple arm can enumerate the grouping end of a fixed predicate using its reverse index. Keep the existing orientation choices inside joins. A nested SIP reader that enumerates a worker's driving adjacency invalidates ownership. A point lookup can still use the complete adjacency.

2026-12-12. Charge the parallel quote for checking the runs and publishing completed groups. Use the existing worker floor for membership volume, counting repeated predicates once, and require enough total visits to amortize four windows per worker with the selector's margin. At eight workers this means at least 40,000 estimated memberships and 320,000 visits. At four it means 20,000 and 114,286. The price still competes with the other available plans. At execution, count matching visits again on the bound views, including fan-out from independent required and optional probes. Decline before starting workers when the largest window alone prevents the predicted speedup, when work is too small or when a needed lookup lacks coverage. This guards against both a dominant buyer and a single contact with 1,024 offices. The work estimate cannot guarantee a speedup under arbitrary cache pressure or scheduling.

2026-12-12. Qualify automatic grouped UNION on the same procurement fixture. Interleave warmed serial, parallel and automatic queries in alternating order, compare each with generic evaluation, and count actual parallel rounds. Change the scheduler first. Use evidence from those forced runs to determine when a complete-group plan merits an automatic offer. Keep querying the exact same committed store for each measurement, and repeat the test across fresh JVMs. Test high output volume, low work and skew separately.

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

The catalog reader is anchored to the statement revision and store. Explicit and inferred sources refer to the same context index when pinned to that revision. The native query context publishes an immutable list of detached names once and charges its storage to the query ledger. A memory refusal still uses an indexed cursor. A caller's explicit named dataset uses its supplied list, and a mutable or observing view retains Sail's catalog logic so approved, removed and observed contexts remain visible correctly. The worker path requires an indexed snapshot catalog.

Two follow-up runs used the same 16 implicit graphs, 50,000 results, eight workers and matching fingerprints. Parallel medians went from 1,059.5 to 310.7 ms and from 851.4 to 458.7 ms. The second run's serial medians were 388.1 and 475.9 ms. These short timings varied, and they do not establish a serial improvement. In the second recording the generic catalog scan appeared on 629 of 925 baseline worker CPU stacks and on zero of 413 candidate stacks. Wait on the shared dictionary transaction persisted after the scan disappeared.

### Subquery

Prepare calendar ordering keys before comparison, and split input before ranking. The recent-awards query took 944.4 ms serial and 1045.1 ms parallel. The parallel route spent 633 of 641 sampled CPU ticks in the coordinator's `prepareSubquery`. Ordering appeared on 627 stacks and `ValueComparator` appeared on 516. The hot paths include calendar cache lookup and XML calendar normalization. The current comparator checks a 32-entry weak identity cache, while the fixture can present 2,192 distinct date terms. Prepare immutable calendar ordering keys once during ranking, keyed by native term ID where the snapshot proves it. Reuse the current strict or standard comparator rules for calendar validity, timezones and ties. Charge key retention to the query memory ledger.

Once the inner input is independently splittable, build worker-local ordered runs and merge them once at the subquery boundary. Choose bounded local top-K heaps when the bound is small relative to each worker's input. The benchmark requests 20,100 ranks including OFFSET from 50,000 candidates, so balanced eight-way partitioning offers little local pruning. Sorted runs with a bounded merge are a better candidate for that ratio. Apply the global slice after the merge and stream its output to the outer plan. Global DISTINCT or grouping before the slice needs its own exact merge.

### Grouped UNION

The grouped `COUNT(DISTINCT ...)` query was tied at 9.84 ms serial and 9.85 ms parallel on 10,000 input entities. At 50,000 entities it took 41.17 ms serial and 14.86 ms parallel, with substantial serial timing variation. At 50,000, distinct-ID hashing appeared on 218 of 440 worker CPU samples. The coordinator's group merger appeared on 58 of 147 query-thread evaluation samples. The worker copies exact DISTINCT state from kernel sidecars into its partial groups, and the coordinator inserts the same IDs into its own sets. The exchange waits for the coordinator to acknowledge each batch. Workers accumulated 6.70 seconds waiting for those acknowledgements over 217 profiled queries. This was the dominant recorded wait in the aggregate exchange.

Extend the existing complete-group proof across UNION arms when each arm preserves a compatible group key and the same worker can own that key in every arm. Assign by the canonical group key and hand off completed groups. This makes each exact DISTINCT set local. For other shapes, coalesce partials within the memory budget and transfer compatible set ownership or merge compact exact states once at the ownership boundary. Keep the bounded exchange and cancellation contract. Price group skew, partial-state volume and exchange work before choosing a worker count or making the route automatic.

### Parallel database designs relevant to the merge

PostgreSQL distinguishes unordered Gather from Gather Merge. Gather Merge takes one ordered stream per worker, buffers a small batch from each and replaces the winner in a binary heap. Its leader-side Finalize Aggregate is costed less favorably as the number of partial groups approaches the number of input rows. PostgreSQL 18 declines partial aggregation for aggregate calls with DISTINCT or their own ORDER BY. RDF4J can support exact DISTINCT here because the exchange carries the distinct terms or transfers their owned state. Counts alone cannot combine overlapping DISTINCT sets. [Parallel plans](https://www.postgresql.org/docs/18/parallel-plans.html) · [Gather Merge implementation](https://github.com/postgres/postgres/blob/master/src/backend/executor/nodeGatherMerge.c)

DuckDB has each worker pre-aggregate locally and exchange hash partitions for independent final aggregation. An identical canonical group key always lands in the same partition. Its spill design bounds how many partitions build a hash table at once. This is useful for RDF4J when already independent scan windows do not own complete groups. When both UNION arms naturally split on the same canonical group key, grouping that key on one worker upstream can skip the exchange entirely. HyPer's morsel-driven execution also keeps workers on whole pipeline fragments until a blocking operator, which motivates sending bounded groups of work instead of coordinating per row. [DuckDB partition-wise aggregation](https://duckdb.org/2024/03/29/external-aggregation) · [Morsel-driven parallelism](https://db.in.tum.de/~leis/papers/morsels.pdf)

DataFusion's order-preserving merge receives sorted columnar batches with the exact sort specification. It uses a specialized cursor for a single primitive sort column and a composite row key for general ordering. It selects the next stream with a loser tree, which remembers the loser at each match so replacement of the winning head needs one comparison per ancestor. RDF4J already has packed rows and a heap merge for spill runs. Compare heap replacement with a loser tree at representative fan-in, including cheap primitive keys and expensive RDF key comparisons. First reuse ordered runs where they already exist. A merge can concatenate disjoint ordered ranges, take a contiguous span from one run when its last key precedes all competing heads, or merge individual heads for interleaved ranges. It can stop after the requested prefix once global DISTINCT and other result-sensitive operators have run. [DataFusion streaming merge builder](https://github.com/apache/datafusion/blob/main/datafusion/physical-plan/src/sorts/streaming_merge.rs) · [DataFusion merge implementation](https://github.com/apache/datafusion/blob/main/datafusion/physical-plan/src/sorts/merge.rs)

When selecting an RDF4J merge, carry the output column layout, canonical term identity or exact-ID authority, and per-channel reducer state. To preserve ordering, also carry the exact comparator and direction, treatment of unbound values and comparator ties, the sorted key prefix and any guaranteed range boundaries. Grouping equality and ORDER BY comparison equality differ for some RDF terms. Require a separate proof that equal grouping keys are contiguous before finalizing groups by sorted runs. Order by a final aggregate value requires ranking after aggregation. For a query with no order consumer, keep the cheaper unordered route if neither range ownership nor radix partitioning already yields independently completed groups.

A scratch Java comparison merged 262,144 primitive keys and verified the full output after every run. At eight interleaved inputs, a replacement heap used 3.98 comparisons per row and a loser tree used 3.00. The corresponding warm medians were 6.00 and 5.79 ms. On disjoint runs, the heap used 2.00 comparisons per row and the tree used 3.00, with medians of 1.30 and 1.61 ms. This isolates merge mechanics from RDF comparison and exchange. It supports prioritizing range metadata and contiguous spans before changing the selector, particularly at the current eight-worker fan-in.

### Ranked input and complete UNION groups

The bounded subquery now gives its child the worker pool before opening the outer kernel. The child can split a replay-safe native scan or join. It still applies ORDER BY, DISTINCT, OFFSET and LIMIT at the lexical boundary. The outer stage reacquires its quoted width after the child closes. A four-task regression proves the handoff works when one stage uses the entire pool. Existing ordered specialists retain their admission rules.

Ranking memoizes immutable calendar keys under the owning sort's memory budget. Keys carry the normalized bounds and term details already used by the RDF comparator. A full cache, incompatible datatype or direction on a cached label, and unavailable memory all use the existing comparator. The sort releases its reservations on completion and failure. The internal comparator constructor allows the LMDB sorter, in a separate module, to supply the reservation callback. The internal GRAPH supplier and native context catalog contract likewise cross the query-evaluation and LMDB store package boundaries.

Grouped UNION can execute the full union within disjoint stored-key intervals. Each arm must preserve the same canonical key into a common GROUP BY column, and no continuation may enumerate a windowed adjacency independently. Each worker seeks the same absolute boundaries in its own adjacency views. The outer intervals extend beyond the first and last sampled keys, including keys found in only one arm. A worker publishes a packed batch of completed groups, preserving full DISTINCT membership locally. The existing completion stage ranks final aggregate values and applies HAVING and slicing. A query whose group key cannot be proven keeps its ordinary partial-state merge. Physical ID order alone does not establish SPARQL term order.

The following Linux Java 26 measurements used eight CPUs, six timed evaluations per route after warmup, and the procurement fixture from `LmdbNestedOptionalDistinctBenchmark.loadProcurement`. The generic evaluator and every tested route returned the same fingerprints. The inner rank selected the newest 20,000 of 50,000 awards after offset 100, sorting by award date and then award IRI. The award-group query counted evidence and distinct parties across contracting-authority and award-recipient arms. The party-group query counted awards across the buyer-contact/optional-office and supplier-certificate/issuer arms.

| Input and report | Previous forced parallel | New forced parallel | New forced serial | Automatic |
| --- | ---: | ---: | ---: | ---: |
| 50,000 awards, ranked subquery | 1,127.76 ms | 217.99 ms | 247.85 ms | 206.66 ms |
| 50,000 awards, UNION by award | 278.12 ms | 72.54 ms | 77.42 ms | 72.56 ms |
| 50,000 awards, UNION by party | 61.94 ms | 53.30 ms | 43.66 ms | 48.84 ms |
| 10,000 awards, UNION by award | 64.81 ms | 28.37 ms | 24.62 ms | 20.95 ms |
| 10,000 awards, UNION by party | 42.58 ms | 31.52 ms | 20.79 ms | 23.42 ms |

The ranked recording had 493 coordinator CPU samples in the value comparator before the change and 89 afterward. Each candidate ranked query recorded two worker rounds, one inside the lexical child and one outside. The baseline recorded one. For the award UNION, the coordinator partial-group merger appeared on 101 baseline CPU samples and on zero candidate samples. For the party UNION, the same counts were 57 and zero. Existing packed exchange and final output rendering still cost time. The ordinary automatic route recorded zero parallel IR rounds throughout this run. The results support shipping the shared ranking and catalog improvements with normal execution and retaining explicit selection for the two composed parallel roots.

After the PR merged changes from main at `43361f9219`, the comparisons were repeated with that revision's planner costs, seven warmups and eight timed evaluations per route. These are medians on Linux Java 26 with eight CPUs. Maven verification shared the host during this run. Each of the 192 timed results matched the generic evaluator's row count and fingerprint.

| Awards | Report | Previous forced parallel | New forced parallel | New forced serial | Automatic |
| ---: | --- | ---: | ---: | ---: | ---: |
| 50,000 | Ranked subquery | 1,141.82 ms | 204.22 ms | 222.44 ms | 206.28 ms |
| 50,000 | UNION by award | 296.60 ms | 75.80 ms | 69.56 ms | 75.22 ms |
| 50,000 | UNION by party | 42.69 ms | 46.64 ms | 43.94 ms | 52.03 ms |
| 10,000 | Ranked subquery | 311.36 ms | 81.66 ms | 74.46 ms | 67.06 ms |
| 10,000 | UNION by award | 86.65 ms | 26.75 ms | 27.22 ms | 23.17 ms |
| 10,000 | UNION by party | 21.18 ms | 24.53 ms | 23.17 ms | 23.72 ms |

Every timed ranked query used two parallel IR rounds when forced. Both grouped queries used one. The planner used zero parallel IR rounds in every automatic sample. The crossover varied between runs for the larger party report, and automatic execution won all three comparisons at 10,000 awards. Automatic selection stayed unchanged at this stage. The merged-head verification passed 127 query-evaluation tests and 177 LMDB tests, including the ordered UNION sequence, distinct membership across arms and child worker participation at the query's full task limit.

<details>
<summary>Benchmark queries and execution settings</summary>

Load one procurement fixture in a transaction and reopen the committed store for each route. Configure indexes spoc, ospc, psoc and posc with direct adjacency in PREFER mode. Set the parallel thread and task limits to eight, enable the parallel row kernel, and enable synchronous Janino compilation with a zero-row threshold. Drain every result through the repository API. Compare row counts plus a duplicate-sensitive sum and XOR of row hashes with native evaluation disabled. The focused ordered UNION test also compares the complete ordered sequence.

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT ?buyer ?award ?supplier
WHERE {
  { SELECT ?award ?buyer ?supplier WHERE {
      ?award pc:contractingAuthority ?buyer ; pc:awardedTo ?supplier ; pc:awardDate ?date .
    } ORDER BY DESC(?date) ?award OFFSET 100 LIMIT 20000 }
}
```

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT ?award (COUNT(*) AS ?evidence) (COUNT(DISTINCT ?party) AS ?parties)
WHERE {
  { ?award pc:contractingAuthority ?party }
  UNION
  { ?award pc:awardedTo ?party }
}
GROUP BY ?award
```

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT ?party (COUNT(*) AS ?evidence) (COUNT(DISTINCT ?award) AS ?awards)
WHERE {
  {
    ?award pc:contractingAuthority ?party .
    ?party pc:procurementContact ?contact .
    OPTIONAL { ?contact pc:email ?office }
  } UNION {
    ?award pc:awardedTo ?party .
    ?party pc:holdsCertificate ?credential .
    ?credential pc:issuedBy ?issuer .
  }
}
GROUP BY ?party
```

</details>

### Automatic grouped UNION selection

The schedule takes bounded samples from every driving index, pools them in unsigned key order and chooses up to four intervals per worker. Repeated samples give overlapping keys their proper weight. The first and last intervals have open outer ends. A worker evaluates every arm for the same interval and owns all distinct terms in each group. These intervals establish no SPARQL sort order. The coordinator still applies global modifiers.

For the 2026-12-12 qualification, use the procurement setup and queries above with Java 26 on Linux ARM64 in an eight-CPU container, a 1–5 GiB heap and the indicated worker and task limit. Alternate `irAggregate`, `irAggregateParallel` and automatic in a single JVM, reversing that order after each triple. Prepare each query afresh, consume all rows and hash the bindings. Use 12 warmups and 15 timed executions per route per JVM. Record the change in the parallel aggregate run counter around each invocation. Compare every measured row count, sum and XOR to the generic evaluator on the same committed store. The eight-worker reports in the first table each ran in two fresh JVMs, with the report order reversed on the second pass. Times are medians in milliseconds. The host was shared.

The party report joins contacts and certificates as above. The direct report groups the two award predicates by party and counts distinct awards. The plain count omits COUNT(DISTINCT ?award) from the party report. The site report uses this query.

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT ?party (COUNT(*) AS ?evidence) (COUNT(DISTINCT ?award) AS ?contracts)
WHERE {
  { ?party pc:operatesSite ?site .
    OPTIONAL { ?site pc:postalAddress ?address }
    ?award pc:awardedTo ?party }
  UNION
  { ?party pc:procurementContact ?contact .
    ?contact pc:email ?mail .
    ?award pc:contractingAuthority ?party }
}
GROUP BY ?party
```

| Report | Awards | Serial | Parallel | Automatic | Automatic worker runs | Automatic faster than serial |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Party | 50,000 | 34.41 | 20.09 | 19.31 | 30/30 | 29/30 |
| Site | 50,000 | 33.84 | 16.60 | 17.49 | 30/30 | 30/30 |
| Party | 200,000 | 239.16 | 37.97 | 39.63 | 30/30 | 30/30 |
| Direct | 200,000 | 179.35 | 29.01 | 26.96 | 30/30 | 30/30 |

The forced parallel route beat serial in 117 of 120 paired evaluations. Automatic beat serial in 119 of 120. Each of the four reports showed a lower median for both parallel and automatic in each JVM. On the 50,000-award party report the automatic speedup was 2.05× in one JVM and 1.55× in the other.

Each additional control ran in one JVM with the same warmup and measurement counts.

| Workers | Report | Awards | Serial | Parallel | Automatic | Automatic worker runs |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 4 | Party | 10,000 | 11.33 | 12.58 | 10.96 | 0/15 |
| 4 | Party | 50,000 | 39.42 | 25.74 | 24.34 | 15/15 |
| 8 | Party | 10,000 | 13.47 | 14.28 | 13.48 | 0/15 |
| 8 | Party | 25,000 | 22.29 | 16.03 | 18.29 | 0/15 |
| 8 | Direct | 50,000 | 15.23 | 14.75 | 16.07 | 0/15 |
| 8 | Direct | 100,000 | 24.73 | 14.40 | 24.94 | 0/15 |
| 8 | Plain count | 50,000 | 11.74 | 10.87 | 9.44 | 0/15 |
| 8 | By award | 50,000 | 50.84 | 54.37 | 52.59 | 0/15 |

The 200,000-award report grouped by award exceeded the default 64 MiB group budget when forced parallel. Automatic execution completed all 15 default-budget samples without a parallel round, at a median of 736.52 ms. Changing the overall query allowance alone also left the forced route unavailable. A separate comparison with only `rdf4j.lmdb.nativeGroup.maxBytes=536870912` raised the group budget to 512 MiB for all three routes. Serial, forced parallel and automatic took 241.81, 208.85 and 236.53 ms respectively. The planner stayed serial. This test changes no production defaults.

The selected Maven verification passed 375 tests in 14 classes, covering lowering, scheduling, selector costs, skew, memory, cancellation and group correctness. All 780 measured results on the final JAR matched the generic reference. The rule favors avoiding regressions near the crossover. For example, forced execution won on the 100,000-award direct report in the final run, but automatic parallel execution had lost in earlier testing. It is possible to miss a win or encounter a slower run on a different data distribution or host.

### Automatic execution across named graphs

The native GRAPH root can pass each compatible child solution directly to its sole consumer. The earlier path wrote bindings to a replay cache and resolved stored IDs back to RDF terms before importing the same terms into the outer row. The direct cursor imports compatible stored IDs and uses RDF values when the term domains differ. This also speeds up the serial root. The original six-second parallel profile recorded 15.93 cumulative worker-seconds entering the shared lazy-value lookup monitor. A recording with the direct cursor showed zero worker entries there. The packed join and correlated OPTIONAL body accounted for most remaining worker CPU.

The planner prices mandatory patterns sharing a subject and correlated OPTIONAL lookups under a repeatable, unbound, enumerated GRAPH. At the revision measured here a stratified sample of the smallest indexed subject domain checked that mandatory patterns matched the same graph. It followed each OPTIONAL dependency and refused uncovered lookups or observed fan-out outside the priced case. It estimated work by selected graph and assigned each graph to the currently lightest worker. Bounded demand, sparse or skewed matches and missing indexed evidence can all retain serial execution. The sample affects strategy selection only. The evaluator still visits every selected graph under the chosen plan. The later edge-case checks below address rare fan-out between sampled keys.

For the archive benchmark, load 50,000 awards across 16 named agency graphs. The detail report joins contracting authority, recipient and award value, with an optional certificate. The review report makes award value optional as well. The grouped versions return one aggregate row per archive. Use the example below for details and switch the query file and route names to `irAggregate` and its variants for the grouped reports.

```sh
bash scripts/lmdb-composed/run.sh --fixture archives --awards 50000 --graphs 16 \
  --data /tmp/lmdb-agency-50000 --query scripts/lmdb-composed/agency-graph.rq \
  --workers 8 --warmups 6 --samples 8 --forks 2 \
  --routes serial,irKernel,irKernelInterpreted,irKernelParallel,irKernelParallelInterpreted,auto
```

These medians come from the repeat after the diagnostic Maven job exited. The host was shared. Each fresh JVM alternated serial automatic, compiled and interpreted serial IR, compiled and interpreted parallel IR, and automatic with workers available. The simple detail report returned 50,000 rows. Its grouped version returned 16. Each automatic evaluation started eight worker tasks and beat every paired serial route across all four reports and both JVMs.

| GRAPH report | Fork | Fastest serial | Forced compiled parallel | Automatic | Serial / automatic |
| --- | ---: | ---: | ---: | ---: | ---: |
| Archive details | 1 | 232.49 ms | 112.61 ms | 117.37 ms | 1.98× |
| Archive details | 2 | 224.81 ms | 114.65 ms | 115.82 ms | 1.94× |
| Archive counts | 1 | 153.42 ms | 60.68 ms | 51.11 ms | 3.00× |
| Archive counts | 2 | 167.07 ms | 62.67 ms | 73.69 ms | 2.27× |
| Review details | 1 | 194.68 ms | 74.26 ms | 73.45 ms | 2.65× |
| Review details | 2 | 204.13 ms | 89.97 ms | 84.83 ms | 2.41× |
| Review counts | 1 | 160.98 ms | 61.38 ms | 57.52 ms | 2.80× |
| Review counts | 2 | 152.57 ms | 66.85 ms | 74.69 ms | 2.04× |

An earlier pass overlapped diagnostic trace output and also recorded 64 of 64 automatic wins. Per-fork speedups in that pass ranged from 1.64× to 3.22×.

The clean GRAPH pass checked 512 timed result fingerprints against the generic evaluator. All 64 automatic runs over the eight controls launched zero workers. Median time with workers disabled versus available was 29.74 versus 31.13 ms for 5,000 detail rows, 207.32 versus 215.54 ms for the skewed detail report, 11.48 versus 13.66 ms for sparse matches, and 8.33 versus 9.81 ms for the disconnected control. Availability can carry a planning cost even when the execution stays serial.

### Parallel ranking inside independent subqueries

On Linux ARM64 with Java 26 and eight workers, the original procurement report ranked 50,000 awards by descending date and ascending award IRI, skipped 100 and returned 20,000. A second report ranked 100,000 awards by ascending date and descending award IRI, skipped 25 and returned 10,000 with their buyer and commodity category. The checked-in harness reopens the same committed store in each JVM. Each fork alternates automatic, forced serial and forced parallel routes and validates the fully consumed row count and term fingerprints against generic evaluation. The serial controls disable all workers. Each program ran 12 warmups and 15 timed evaluations per route in each of two fresh JVMs. The fastest median of the three serial routes in each fork supplies the comparison.

| Ranked child | Fork | Fastest serial | Forced parallel outer IR | Automatic | Serial / automatic |
| --- | ---: | ---: | ---: | ---: | ---: |
| Recent awards | 1 | 192.70 ms | 89.44 ms | 93.81 ms | 2.05× |
| Recent awards | 2 | 178.36 ms | 75.38 ms | 87.90 ms | 2.03× |
| Awards by date and category | 1 | 163.62 ms | 93.56 ms | 94.57 ms | 1.73× |
| Awards by date and category | 2 | 169.08 ms | 113.43 ms | 112.71 ms | 1.50× |

Every automatic evaluation beat its paired serial route in both reports. Automatic used one child round with eight nonempty ranked runs and performed the outer projection serially. Explicitly forcing the outer kernel used a second worker round for output. Before and after JFR recordings showed the coordinator's NativeOrderedRows samples falling from 448 to 135. Worker samples rose from 17 to 880, including 856 rank samples. At least two workers were sampled in the same 10 ms interval 206 times. These inclusive stack counts describe where the work ran.

All 540 measured results in this ranking comparison matched the generic evaluator. Automatic started zero worker tasks in each of three control cases across two forks. A 90-row limit and a date filter returning only 32 awards produced little retained sort work. The 10,000-award input also stayed serial. Forced parallel won there in both forks, at 37.37 and 52.24 ms against 48.82 and 59.82 ms serial. The work floor deliberately leaves this smaller opportunity unclaimed.

On the final Maven-built candidate, one additional fresh JVM per ranked report ran nine warmups and ten timed evaluations per route. Automatic took 103.17 ms against 206.02 ms serial for recent awards and 98.71 ms against 192.78 ms serial for awards by date and category. It won all 20 pairs with eight child workers and zero outer workers. All 120 timed results matched generic evaluation.

The second report used this query.

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT ?buyer ?award ?category WHERE {
  { SELECT ?award ?buyer ?category WHERE {
      ?award pc:contractingAuthority ?buyer ; pc:commodityCategory ?category ; pc:awardDate ?date .
    } ORDER BY ?date DESC(?award) OFFSET 25 LIMIT 10000 }
}
```

To repeat the original report after building the LMDB benchmark JAR, use a fresh store directory for the first run.

```sh
bash scripts/lmdb-composed/run.sh --fixture procurement --awards 50000 \
  --data /tmp/lmdb-rank-50000 --query scripts/lmdb-composed/recent-awards-subquery.rq \
  --routes serial,irKernel,irKernelInterpreted,irKernelParallel,irKernelParallelInterpreted,auto
```

The final verification ran 309 query-evaluation tests and 237 LMDB tests. All passed. The LMDB suite ran 22 focused classes in two forks. Its automatic-selection fixtures explicitly publish the direct adjacency index after bulk writes so a background rebuild cannot decide which route the test exercises. The final runtime matched the measured candidate byte for byte for all 2,935 LMDB and 1,061 query-evaluation class files. Across both qualifying suites and the ranked repeat, 1,172 timed result fingerprints matched generic evaluation.

### GRAPH and subquery edge cases

The follow-up ran 640 selected tests across 39 LMDB classes. All passed. The checks include a missing link in a dependent OPTIONAL, a single award with two independent multi-valued properties, cancellation while skipping excluded graphs, uncorrelated EXISTS and NOT EXISTS over default-graph aliases, API bindings shadowed by subqueries, tied slices and DISTINCT with hidden order keys. They compare compiled and interpreted continuations when memory refusal prevents a scheduled projection. The serial slice also completed at exactly 12 KiB, enough for the replay workspace and one reader after spilling. The tests verify reader positions across eviction, failed spills and reservation cleanup.

The following run used the Maven test classpath on a shared macOS ARM64 host with Java 27, eight workers, 50,000 awards and 16 graphs for the archive data. Run `scripts/lmdb-composed/run.sh` with six warmups, eight measured rounds and two forks. Use `serial,irAggregate,irAggregateParallel,auto` for the grouped reports and `serial,irKernel,irKernelParallel,auto` for the others. The table gives per-fork medians and compares automatic with the faster serial median in that fork.

| Report | Fork | Fastest serial | Forced compiled parallel | Automatic | Serial / automatic |
| --- | ---: | ---: | ---: | ---: | ---: |
| Archive counts | 1 | 138.54 ms | 43.01 ms | 43.12 ms | 3.21× |
| Archive counts | 2 | 185.07 ms | 76.80 ms | 84.37 ms | 2.19× |
| Archive details | 1 | 271.26 ms | 89.66 ms | 112.14 ms | 2.42× |
| Archive details | 2 | 251.82 ms | 94.39 ms | 99.15 ms | 2.54× |
| Dependent OPTIONAL counts | 1 | 382.11 ms | 132.62 ms | 131.54 ms | 2.90× |
| Dependent OPTIONAL counts | 2 | 325.94 ms | 113.38 ms | 108.38 ms | 3.01× |
| Recent awards | 1 | 269.49 ms | 113.05 ms | 132.19 ms | 2.04× |
| Recent awards | 2 | 267.59 ms | 105.59 ms | 109.76 ms | 2.44× |

All 256 fully consumed results matched the generic evaluator's row counts and fingerprints. Automatic used eight tasks in every timed run and beat both serial routes in all 64 paired rounds. For recent awards, forcing the outer parallel kernel used 16 tasks over two rounds. Automatic used one round for the child.

The extra grouped report uses a supplier found by the first OPTIONAL as the subject of the second. All awards have a supplier on the measured fixture, so the full driver check can admit the query. In the missing-link regression, the second OPTIONAL instead enumerates all the amounts in one archive. Automatic execution stays serial in both that regression and the multi-valued award case. Checking uncertain multiplicity can cost a full pass over the smallest mandatory subject domain. For proven singleton lookups, distribution across graphs is still estimated, so admission cannot guarantee a speedup on every dataset.

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT ?archive (COUNT(*) AS ?awards) (COUNT(?certificate) AS ?certified)
WHERE {
  GRAPH ?archive {
    { SELECT ?buyer ?award ?supplier ?value ?certificate WHERE {
       ?award pc:contractingAuthority ?buyer ; pc:awardValue ?value .
       OPTIONAL { ?award pc:awardedTo ?supplier }
       OPTIONAL { ?supplier pc:holdsCertificate ?certificate }
    } }
  }
}
GROUP BY ?archive
```

### Automatic execution compared with main

The previous speedups compare strategies on the same revision. This run compares automatic execution at `f0fcf897cf` on main and `68998bea7d` on the PR. Compile LMDB and query-algebra evaluation separately at each commit. Use the same dependencies, Java 27 on macOS ARM64, a 512 MiB to 3 GiB heap, direct adjacency in PREFER mode and eight available tasks. The first comparison uses the synchronous compilation settings in `scripts/lmdb-composed/run.sh`. Each process opens its own copy of the same store. Build the direct index before measurement, alternate executions, reverse the starting side in the second JVM pair and include preparation and full binding consumption. Validate row counts, sums and XORs against generic evaluation. The host was shared.

For the short GRAPH queries, use the archives fixture with 50,000 awards and 8,192 graphs. Each JVM ran ten warmups and sixteen timed rounds per query. The table reports medians over both pairs of JVMs. All these plans stayed serial.

| Query | Main | PR | PR slower |
| --- | ---: | ---: | ---: |
| One match from a nested GRAPH | 2.94 ms | 4.44 ms | 32/32 |
| Twenty matches from a nested GRAPH | 5.55 ms | 7.69 ms | 31/32 |
| Enumerate all names with an empty graph pattern | 140.91 ms | 149.71 ms | 30/32 |
| One match from a flat GRAPH | 2.00 ms | 2.05 ms | 17/32 |

The constant projection keeps the comparison independent of which graph the engine encounters first. Change the outer LIMIT to 20 for the second row. For the flat control, remove the inner SELECT and keep its triple pattern. For all graph names, use `SELECT ?archive WHERE { GRAPH ?archive {} }`.

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT (1 AS ?found) WHERE {
  GRAPH ?g {
    { SELECT ?award WHERE { ?award pc:awardedTo ?supplier } LIMIT 1 }
  }
} LIMIT 1
```

Separate Java Flight Recorder runs counted calls to `LmdbContextIterator.getNextElement` for 50 evaluations of the nested LIMIT 1 query. Main made 50 calls. The PR made 409,650, including one end-of-input check per query. `NativeExecutionContext.readContextCatalog` eagerly detaches the whole catalog before returning the first graph. A single reader with bounded demand could stream the pinned index. A shared or repeated enumeration still benefits from cached names.

With default compiler settings and the same eight-task budget, two more JVM pairs each ran 16 warmups and 24 timed rounds. The simpler `SELECT ?archive WHERE { GRAPH ?archive {} } LIMIT 1` took 3.31 ms on main and 6.07 ms on the PR, with the PR slower in 39 of 48 pairs. Returning the graph variable in the nested query took 3.18 ms and 5.92 ms respectively, with the PR slower in 46 of 48 pairs. Across 16 graphs the first comparison with a constant projection showed little difference.

The original procurement report exercises a different change. Load 100,000 awards and 1,022,088 triples using the procurement fixture. Every evaluation below produced the same fingerprint for 600,000 solutions. Main submitted no tasks. The PR automatically started eight tasks in one parallel row round.

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT ?award ?supplier ?buyer ?value ?date ?certificate ?standard ?issuer ?accreditation WHERE {
  ?award pc:awardedTo ?supplier ; pc:contractingAuthority ?buyer ;
         pc:awardValue ?value ; pc:awardDate ?date .
  OPTIONAL {
    ?supplier pc:holdsCertificate ?certificate .
    ?certificate pc:certifiesStandard ?standard .
    OPTIONAL {
      ?certificate pc:issuedBy ?issuer .
      OPTIONAL { ?issuer pc:accreditedBy ?accreditation }
    }
  }
}
```

The first two JVM pairs ran six warmups and eight timed rounds per route. The next three rotated main automatic, PR automatic and PR with workers disabled. Both PR routes used the same process. Each ran seven warmups and twelve timed rounds per route. The final pair used the default compiler settings. Each time is a median.

| JVM pair | Main automatic | PR automatic | PR workers disabled | PR automatic slower than main |
| --- | ---: | ---: | ---: | ---: |
| 1 | 330.19 ms | 347.84 ms | — | 7/8 |
| 2 | 314.41 ms | 358.61 ms | — | 8/8 |
| 3 | 359.24 ms | 349.88 ms | 329.88 ms | 8/12 |
| 4 | 370.78 ms | 511.02 ms | 360.81 ms | 10/12 |
| 5 | 351.41 ms | 441.50 ms | 373.50 ms | 12/12 |

The automatic PR route was slower than its worker-disabled control in 32 of 36 rounds. The size of the slowdown varied across JVMs. The cost of transporting and consuming the expanded output remains relevant when deciding whether to parallelize an OPTIONAL.

Across 32 query and fixture combinations, all 2,164 timed results matched generic fingerprints. This includes repeated controls and the worker-disabled comparisons. For full GRAPH detail and count comparisons, the timed suite used 5,000 awards in 16 archives. The 50,000-award detail run stopped during warmup after main took 16 to 25 seconds per evaluation. A thread sample caught a spill write. The sample alone cannot attribute that entire delay to file I/O.

Separate recordings of that large query showed 50,000 calls to `NativeLazyResultReplay.write` with just one reader on main. The estimated retained result occupied 89,088,200 bytes. Replay inherited a 64 MiB group limit even though the per-query memory budget was 1,691,143,372 bytes. Increasing only the group limit to 128 MiB eliminated the file on main. The PR's exclusive reader skipped replay entirely in both serial and automatic execution.

### Query replay stays in memory

The December 12 replay change supersedes the earlier spill implementation and its reader admission rules. The native engine streams exclusive subquery results when the parent consumes the input once. Readers of a shared evaluation use independent positions on the same immutable prefix. A lexical OPTIONAL drains an independent subquery or GRAPH before opening the left input and can reuse its physical columns. Binding conflicts, repeated output positions, correlated frames and exclusive GRAPH partitions keep their own compatibility checks.

`NativeReplayRows` stores dictionary IDs from the matching source and generation, integer values and lexical lengths in pages. Other values retain their original RDF representation. Large generated labels can use a lossless in-memory block when the scratch space fits. Optional page growth and compression may only use spare regular memory. They cannot evict another operator or consume the completed-result allowance. The planner charges for publishing and revisiting rows. It no longer prices a file based on a group count limit.

An unpublished candidate can decline on memory pressure. A required replay that cannot fit reports a query memory error. It cannot restart a volatile input after publishing a prefix. The terminal result allowance remains subject to the global limit. Sorting and reduction retain their existing external algorithms for oversized inputs.

Generic GRAPH and path restrictions also retain their prefix in memory. The producer is opened lazily, and a probe that stops early leaves later rows unconsumed. The generic evaluator uses its own heap pages and has no LMDB ledger. The configured iteration cache overflow threshold still applies to spillable collections in other operators.

In the 6.1.0 release tree the three replay classes are absent. Maven Central sources for `rdf4j-sail-lmdb` in 6.2.0-M2 through M4 include temp file creation in `NativeLazyResultReplay`. Both it and `NativeResultReplay` use temp files in the corresponding Git tags. The `rdf4j-queryalgebra-evaluation` sources and tags for the M3 and M4 previews also created the restriction replay map through the configured collection factory. The compiler entry points and telemetry key remain available. A replay has a known disk footprint of zero. These files were temporary per invocation, so there is no persisted store migration. No deployment or nightly inventory was examined.

For the repeated reports use the archive store with 50,000 awards in 16 named graphs. The following query returns 100,000 mappings. In the second variant add `?archive` to the outer projection and wrap the inner SELECT in `GRAPH ?archive { ... }` inside OPTIONAL.

```sparql
PREFIX pc: <urn:rdf4j:lmdb:procurement:>
SELECT ?report ?buyer ?award ?supplier ?value ?certificate
WHERE {
  VALUES ?report { pc:audit pc:procurement }
  OPTIONAL {
    { SELECT ?buyer ?award ?supplier ?value ?certificate WHERE {
        ?award pc:contractingAuthority ?buyer ; pc:awardedTo ?supplier ; pc:awardValue ?value .
        OPTIONAL { ?supplier pc:holdsCertificate ?certificate }
    } }
  }
}
```

The pre-change PR at `68998bea7d` called the lazy replay writer 50,000 times on each report. Flight Recorder on the new build counted 50,000 appends into a single replay per query and no replay file writes. The peak replay reservations were 4,022,720 bytes for the first query and 4,823,424 bytes for the GRAPH variant. The exclusive GRAPH control opened no replay in either serial or automatic execution.

Each pass alternated the old and new implementations in two fresh pairs of JVMs. Each process ran four warmups and six timed evaluations per report. The second pair reversed the order. Use the same store and synchronous compilation settings as the comparison with main. All timed results matched generic evaluation by row count, sum and XOR. The first pass preceded the language-tag check. The final pass used the complete change and overlapped part of the selected test run. Both ran on a shared host. The old version's timings varied considerably, so the magnitude of the speedup depends on the environment.

| Report | Pass | Previous PR median | In-memory median | In-memory faster | Tasks on both |
| --- | --- | ---: | ---: | ---: | ---: |
| OPTIONAL over subquery | First | 912.04 ms | 251.28 ms | 12/12 | 8 |
| OPTIONAL over GRAPH | First | 842.50 ms | 433.26 ms | 12/12 | 0 |
| OPTIONAL over subquery | Final | 3,624.20 ms | 224.76 ms | 12/12 | 8 |
| OPTIONAL over GRAPH | Final | 4,491.90 ms | 435.24 ms | 12/12 | 0 |

The final selected checks passed 959 tests in 61 LMDB classes and 169 tests in nine query-algebra classes, with no skips. These include hard memory refusal, cancellation, overlapping readers, nested OPTIONAL, aggregate ranking, GRAPH restrictions with MapDB enabled and external sort controls.

The final build also repeated four of the main-branch comparisons above with the same warmup and sample counts. All 224 timed results matched generic evaluation. The short GRAPH controls still paid for catalog enumeration without using workers. The 600,000-row OPTIONAL still selected eight tasks on the branch and none on main.

| Control | Main | Final build | Final slower |
| --- | ---: | ---: | ---: |
| Nested GRAPH, LIMIT 1 | 3.07 ms | 5.06 ms | 31/32 |
| Nested GRAPH, LIMIT 20 | 5.49 ms | 8.27 ms | 31/32 |
| Enumerate all graph names | 158.67 ms | 168.25 ms | 23/32 |
| Procurement OPTIONAL | 347.10 ms | 376.35 ms | 13/16 |

Keep the native term's ID and revision together. Equality can transfer a dictionary ID from a language tag spelled `en` to an equal term spelled `EN`. An initialized literal or triple without dictionary decode provenance must retain the supplied spelling. Generated decimals and integers also retain their numeric conversions when unpacked. The tests check both the advancing reader and a subsequent reader.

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

The two new `@InternalUseOnly` methods are public for calls across LMDB packages. `NativeReplayRows` in evaluation asks `KernelRuntime.AggregateMemory.tryGrowIfAvailable` in codegen to grow its existing owner. That method calls `LmdbQueryMemoryManager.Reservation.tryGrowIfAvailable` in the store package, where checking both limits and growing the claim must be atomic. Other public cursor and resource methods implement their existing interfaces.

The internal `GraphQueryEvaluationStep.evaluateCatalogPartition` overload crosses from LMDB into query-algebra evaluation so the native row consumer can receive the selected public graph name alongside a compatible child solution. The evaluator owns membership, active graph semantics, filtering and iteration cleanup. The LMDB caller imports the row immediately under its own term authority. The new rank and graph cost types are package-private. Their public iteration and close methods implement the existing row and resource interfaces. The benchmark's public WorkerSnapshot type and its accessors provide package access to counters for the harness. It lives under scripts and is outside the shipped libraries.

Keep partition and quote descriptors internal to the LMDB evaluation package. A descriptor identifies the occurrence being split, its optional lexical frame and ordinal, its input bounds, and the merger or continuation that owns completion. Quotation uses metadata only. Execution binds it on a pinned snapshot and returns independently owned work items. An item exposes one entry frame, one bounded producer and one completion owner. The internal `GraphQueryEvaluationStep.openEnumerationCatalog` and `catalogPartition` methods let LMDB's `NativeGraphPlan` schedule catalog members while query evaluation retains responsibility for selector origin and body preparation. The implementation reuses native result cursors, existing IR terminals, the task pool and the query memory ledger.

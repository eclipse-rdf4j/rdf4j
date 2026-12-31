# Match foreground planning effort to achievable execution savings


## Purpose


A caller running a cheap SPARQL query should receive a correct executable plan promptly. Expensive or often reused queries can justify deeper search. An optimizer explanation should show why exploration stopped and what quality claim the search actually supports. This living plan follows `.agent/PLANS.md`.

## Progress


- [x] (2026-11-29) Profile original query and audit budgets.
- [x] (2026-11-29) Read optimizer research and identify integration.
- [x] (2026-11-29) Reproduce stopping and reuse contracts.
- [x] (2026-11-29) Connect effort checks and calibrated pricing.
- [x] (2026-11-29) Protect pending moves and implement promotion.
- [x] (2026-11-29) Verify results, latency, and boundedness.

## Context and orientation


The packed Cascades search in `core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation/optimizer/cascades/packed/` builds alternative legal plans and stores the cheapest it has seen for each logical expression and required set of physical properties. Its incumbent is a complete executable plan for the query root. Individual operator winners or subplans do not establish a whole-query price. `PackedSearchBudget` controls admission of candidate and provider work. `PackedIncumbentSearch` builds the first root and enumerates improvements. LMDB supplies the initial limits through `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbCascadesOptimizer.java`. Its native cost prior already converts interpreted-row equivalents to estimated nanoseconds. The general packed planner can also be used with providers that have no comparable units.

The LMDB plan cache owns detached query state, tracks search completeness and supports deferred refresh in `LmdbPipelinePlanCache`, `LmdbPlanDecisionCache` and `LmdbDetachedPlanRefresh` in the same LMDB package. Each query must retain its semantics and normal result multiplicity across fresh planning, reuse and refresh.

## Research and decisions


Graefe's 1995 Cascades paper, PDF pages 8–9 in the local collection, distinguishes rule applicability, promise and remembered exploration. Ding, Narasayya and Chaudhuri's 2024 *Extensible Query Optimizers in Practice*, local PDF pages 27 and 49–50, describes prioritizing eligible moves and staged effort. Use the actual enumeration state to recognize an untried or partially explored legal alternative. A keyword in the SPARQL string cannot establish applicability. Reserve bounded effort for work capable of changing the incumbent. A transformation across a SPARQL variable scope still requires the optimizer's existing semantic proof. [Cascades](../../papers2/papers/library/papers/01-optimizer-architecture-and-search/graefe-1995-cascades-framework--43c3a97a615d.pdf) · [Extensible query optimizers](../../papers2/papers/library/papers/01-optimizer-architecture-and-search/ding-narasayya-chaudhuri-2024-extensible-query-optimizers-in-practice--9946f3402d43.pdf)

*Adaptive Optimization of Very Large Join Queries*, local PDF pages 3–6, shows why the structure of the join graph affects enumeration cost. Retain a high independent work ceiling for large searches. Charge actual elapsed time, including estimator callbacks, because different probes that charge a single unit can differ greatly in duration.

Three other papers in the local collection clarify what makes an unexplored alternative promising. Mhedhbi and Salihoglu cost adjacency-list intersections alongside binary joins, so a join order can only be judged against the access method it enables. Letelier et al. analyze the validity of SPARQL OPTIONAL rewrites, which is why a pending scope rewrite must already have a suitable semantic proof. Kossmann et al. focus discovery of data dependencies on those the workload can actually use. In RDF4J, observed cardinalities can price an alternative, while the store's validated predicate restriction and its snapshot determine whether a rewrite is legal. These distinctions also apply when a cached query receives more planning time. [Hybrid joins](../../papers2/papers/library/papers/10-graph-rdf-and-sparql/mhedhbi-salihoglu-optimizing-subgraph-queries-binary-and-wcoj--d28a8d4e6968.pdf) · [SPARQL static analysis](../../papers2/papers/library/papers/10-graph-rdf-and-sparql/static-analysis-and-optimization-of-semantic-web-queries--cad95737a86c.pdf) · [Workload-driven dependencies](../../papers2/papers/library/papers/04-semantics-rewrites-and-egraphs/workload-driven-lazy-discovery-of-data-dependenciesfor-query-optimization--a3215d1d9319.pdf)

The VLDB 1988 paper *A Formal Model of Trade-Off Between Optimization and Execution Costs in Semantic Query Optimization*, sections 5 and 6, studies both a relative planning budget and the benefit of another exploration step. Liu et al.'s *Enabling Incremental Query Re-Optimization*, SIGMOD 2016, shows how to revisit affected choices using retained search state. Apply these ideas separately to foreground planning and repeated queries. The first caller buys bounded exploration. Repeat use can justify more work if a legal alternative remains and the existing cached decision is still admissible. A time-based early stop is never an optimality certificate. No paper determines machine-specific timings for this store.

Gretscher et al. compared the total latency of split, holistic and top-k physical planning in VLDB 2025. Section 4 specifically proposes using the ratio of estimated physical execution cost to planning time to choose how many additional alternatives to try. Their experiments use fixed k and injected cardinalities. Measure the adaptive rule on RDF4J with its real estimators and count the time spent obtaining those estimates. [VLDB paper](https://www.vldb.org/pvldb/vol18/p3910-gretscher.pdf)

Yu, Marcus and Kraska's August 2026 preprint found that planning alone could take minutes across seven engines, including for queries with nested or repeated subexpressions. Measure foreground planning separately from execution, install a usable incumbent early and enforce the hard planning limit even when the execution estimate is unavailable. Medical Q3's estimator samples independently motivate checking budgets inside provider work. [2026 preprint](https://arxiv.org/abs/2608.23402) · [Original optimization-cost model](https://vldb.org/conf/1988/P457.PDF) · [Incremental re-optimization paper](https://netdb.cis.upenn.edu/papers/liu-sigmod16.pdf)

## Plan of work and milestones


First establish failing automated examples with a controllable clock and a cost provider reporting the incumbent's execution price. Require a cheap root to stop well before a high work ceiling, a more expensive plan to receive proportionally more search, and ambiguous or unfinished promising alternatives to receive a bounded chance. Include an already-cheap root, unknown prices, exact and explicitly budgeted modes, nested scopes and finite VALUES. Verify configuration, reuse and an end-to-end aggregate separately in LMDB.

Then introduce a query-local AUTO policy in the packed engine with minimum planning time, maximum time, a planning-to-execution-time factor, an execution floor and a bounded allowance for pending opportunities. The useful savings per execution cannot exceed the incumbent's remaining reducible execution time. Start measuring from entry into planning. Keep the first usable root, cancellation, memory and deterministic work limits valid. Surface an economic stop as incomplete and preserve compatible continuation state. Use existing detached refresh or equivalent authenticated repeat admission to carry additional investment across executions without an unbounded table of queries.

LMDB supplies the calibrated price only for comparable query-local root work and uses its existing native prior. Honor explicit optimizer modes and validate limits and policy inputs. Check economic policy in cache identity, regression coverage for preparation, repeats, invalidation and retention of RDF values. Re-evaluate whether the first priced incumbent itself is too expensive to obtain before considering the medical-query regression resolved.

## Validation and acceptance


From the checkout root run the named workspace runner for each modified module, beginning with the narrow reproduction. For example, run `python3 .codex/skills/mvnf/scripts/mvnf.py --workspace effort-policy LmdbCascadesModeContractTest --retain-logs`. Use isolated build output and preserve the first Surefire failure before editing the implementing production path. Broaden to planner, cache, scope and estimator suites and recheck the current Medical Records query 3. For that benchmark use equivalent stores, identical JVM settings and the original two-hop path, check the scalar 8,309 and record both first-run and repeated planning time. Use other query shapes to evaluate plan quality and the additional cost of the policy. Scratch stores, recordings and logs belong outside the tracked source tree.

## Surprises and discoveries


Medical Q3's original path measured 1,657.425 ms/op. The final attached telemetry showed 1,565.1 ms in search. A separate profiling fork recorded Frontier estimator frames in 1,742 of 1,906 timed-query execution samples including warmup. A scratch substitution of the same two edge patterns allowed cache hits and reduced the benchmark to 66.840 ms/op. Both forms returned 8,309. The parser attaches an OriginalPathDescriptor that the cache source owner refuses. This is independent of the foreground stopping policy.

Upstream main d645d1d841 ran the original path in 9.008 ms/op on the aligned fixture and returned the same scalar. The explicit-hop control establishes that removing repeated optimization alone still leaves a substantial execution-plan difference.

The upstream native plan starts with 8,335 patients, tests 10,692 observation values and checks 8,309 names. Its distinct-count input is ordered by patient. The selected native aggregate was `irAggregate`. Its input shape supports the kernel's first-witness rewrite, which can stop after a qualifying observation for each patient. The plan does not record that rewrite directly. In a separate scalar verification on the changed branch, the native plan starts with an exact domain of 39 observation values, follows matches back to patients, and uses a hash-based distinct count. Its runtime filter tested 38,762 candidates. The two plans therefore do different work even when plan reuse succeeds. The final native aggregate decision table does not show whether the packed planner ever priced the upstream patient-first tree. The IR aggregate candidate takes the selected input. An alternative ordered input goes to a different aggregate strategy. Charging search against execution cost cannot by itself supply an alternative that the search never generated.

After the adaptive search and descriptor-copy changes, Q3 measured 115.042 ms/op and 78,916,220 bytes/op. Medical Q1 (`VALUES`, `UNION`, `OPTIONAL`) measured 149.306 ms/op and returned the expected scalar 49,835. The JMH method checks the scalar and includes preparation and execution. Diagnostic queries in setup and teardown run outside the timed samples. Later Q3 diagnostics showed a 68.6 ms execution estimate, 6.9 ms planning allowance and 59.6–60.6 ms search. An execution estimate only becomes available after a complete root has been priced. Both query shapes had a priced winner and an incomplete comparison against their alternatives. This exposed a second reuse question beyond the original property-path copy refusal.

Instrumenting ordinary Q3 evaluations after adding exact-input incumbent reuse showed identical source keys across parses. Both decisions were admitted under the new authority. Between the two runs, the feedback revision advanced from 57 to 58. The second request therefore planned against updated evidence. Separate explanatory invocations have their own result-tracking flags and a different exact key. A pair of equal structural hashes alone cannot establish exact identity. A checked parser control found equal keys across two parses and different keys when the provenance was removed, even though the coarse hashes collided.

The matched Q3 JMH fork on the final merged fixes measured 37.117 ms/op (37.215 and 37.020 in the two measurement intervals), allocating 50,107,520 bytes/op. Intermediate builds measured 36.713–37.317 ms/op in the same control. The pre-change build allocated 2,353,043,460 bytes/op. The fork's printed JVM arguments and its setup directory both identify the scratch copy. One earlier diagnostic JMH invocation omitted the output-directory property in its fork and opened the checkout's benchmark store. The store metadata and values database modification times changed. That invocation is excluded from the comparison.

In that final fork the separate setup and teardown explanations both estimated 68.6 ms of execution and allowed 6.9 ms of planning. They reported stopping after 1,790.4 ms and 95.7 ms respectively, with 80 candidate evaluations, 59 budgeted work units and 19 mandatory incumbent offers in each. The preceding control recorded 297.0 ms and 84.7 ms with the same counts. The clock includes the work performed before the first complete plan price is available. The JMH samples measure regular queries and benefit from cache reuse. The soft allowance is not a bound on cold planning latency.

## Decision log


2026-11-29. Make economic stopping an AUTO decision. Explicit exact search and caller deadlines have their own contracts. Treat the native price as an estimate and protect unfinished promising candidates with bounded effort. Keep query execution, search completeness and cache validity independently observable.

2026-11-29. At or below the cheap execution floor, even a pending rule cannot justify extra time. Above the floor the remaining reducible execution time bounds the opportunity allowance. For repeats, invest up to one predicted execution under the default second tier and preserve the record that this tier has been tried even when a refresh creates a new version of the same physical plan.

2026-11-29. A cache may serve a semantically valid incumbent for an identical query under identical evidence even when other candidates lack prices. Give this case its own authority. Deterministic replay, stale revalidation, comparison bounds and promotion require stronger evidence. Keep caller deadlines, provider-read cuts and semantic changes as independent safeguards.

2026-11-29. Exact-source reuse must hold at publication as well as at lookup. Failing tests showed that a competing publication could append a second exact source key, and complete read-set validation could re-stamp a plan under newer learned evidence. Both paths now preserve the original authority's restrictions.

2026-11-29. Comparing two broader integration suites against the frozen pre-policy classes exposed two new DISTINCT failures. The generic statement reader implements a skip over unobserved index suffixes, while its native counterpart reads the selected index directly. Only the eligible reader now advertises the skip price. The written-order JOIN also used its left child's assured bindings as the external correlation frame. Keep the bindings in its physical lookup layout and preserve the true outer frame. This restores the price of a valid competitor and the ability to refresh a fully ranked plan. Both native statement recipes were checked at execution.

2026-11-29. After statistics change, a completed or economically stopped detached search can find a new plan without re-pricing the old one. Across distinct evidence snapshots their recorded costs cannot establish a winner. Repeating the same refresh left the family stale indefinitely. When the evidence is stable over the detached build, retire the cache entry only if this worker still owns its version. The next foreground search can establish a plan under current evidence. A forced statistics transition verified three times that the next family served an ordinary cache hit and preserved the oracle results.

2026-11-29. The full LMDB run produced 63 failure or error reports before two forks timed out. Replaying the same cases against frozen production binaries identified 49 that failed at the same assertion on both versions, three that passed on both in isolation and eleven that passed only before the changes. These comparisons cover the reported cases. A matching first assertion does not guarantee identical strategy inventories or plan details.

2026-11-29. When an adjacency index became available, the detached search returned the incumbent at a finite refreshed cost of 627.37 work units. Some alternatives were unpriced and AUTO had stopped. Its consumer previously threw away every such result and the cache retried indefinitely. Foreground and detached planning now classify that receipt the same way. A worker cannot publish an exact request alias. It can release its stale owned family on stable new evidence so the next caller can establish the alias. No evidence re-stamping or promotion is available to this authority.

2026-11-29. A provider must receive the standalone right operand and the joined cardinality as separate quantities. Using the binding-dependent right output as the standalone input applied the left cardinality twice and dropped Frontier evidence after the second factor. Correcting the two inputs retained the real indexed execution choice, restored all eight factors and changed the fixture's root estimate from about 2.58 × 10¹⁷ to 2,984 rows. It also recovered the costed cyclic native strategies within the existing memory limit. No additional enumeration phase was required.

2026-11-29. Ordered aggregation can consume a finite value domain represented as a standalone input or as a child of a multiway join when its membership and multiplicity proof permits conversion. A proved grouping prefix also allows the executor to release completed group tables even when values inside each group still use hash-based DISTINCT. Preserve the competing IR implementation. Test both generic/native result equality and forced native execution for the two deep OPTIONAL queries. The medical filter tests check that a sampled statement population and a larger joined population use evidence appropriate to their respective scopes.

## Outcomes and retrospective


The final evaluation suite ran 8,340 tests. All 8,339 original outcomes and failure signatures matched the pre-change baseline, including its 103 failures and 52 errors. The added nested-right-join regression passed. The final LMDB selection ran 80 tests and passed all 80, including the eleven deltas identified by the isolated baseline comparison. Another 110 cache, adjacency, and read-set checks passed. Relevant reports are linked by the checkout-root evidence files `initial-evidence.med3-final-frozen-20261129.txt` and `initial-evidence.adjacency-auto-admission.txt` (the latter preserves the original red).

The broad LMDB run is partial. Surefire's 1,800-second fork timeout interrupted a legacy predicate-domain test during file synchronization and a multi-repository test during shutdown. It reported 4,755 tests, 59 failures, 4 errors and 14 skips before the timeout. Focused runs covered the affected cache classes that these forks did not reach. The full LMDB suite has not passed on this working tree.

The final Q3 scalar check returned one row with `?count=8309`. A separate run of eight consecutive ordinary evaluations returned that scalar eight times. Every lookup reused the exact-input incumbent at data revision 715 and feedback revision 61. The setup and teardown explanation calls were outside this sequence. JMH, the scalar log and the lookup trace are under `/private/tmp/rdf4j-med3-bench.LLIHRR/runs/final-q3-merged-fixes-20261129/`.

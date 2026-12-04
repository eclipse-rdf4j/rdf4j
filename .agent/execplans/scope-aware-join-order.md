# Use scope analysis to order RDF4J joins

This living ExecPlan follows .agent/PLANS.md. The implementation starts at RDF4J 6cb2b5a30a and sparql-lean 9e37f47.

## Purpose

A selective supplier should drive statement lookups inside a nested group or an independent SELECT. One subselect may export a graph name for a grouped subselect that in turn selects another graph. Users should see the same result occurrences in every legal source ordering and fewer scanned statements when the keys are selective.

## Progress

- [x] Locate the planner and physical preparation stages.
- [x] Capture focused failing Java planner and execution examples.
- [x] Prove the flattened-region prefix law and its selective variant.
- [x] Connect scope decisions to ordering and execution.
- [x] Verify stores, observers, witnesses and performance.

## Context and plan of work

In core/queryalgebra/evaluation the standard pipeline currently runs the early UNION pass, normalization, projection removal and QueryJoinOptimizer. Insert ScopeChangeOptimizer between the last two. It analyzes each occurrence in its invocation frame, publishes safe access keys, and opens relational groups only for a certified evaluator, source and invocation. Preserve early UNION decisions, path provenance, provider ownership, scope-sensitive FILTER reads, inherited GRAPH parameters and the original subtree when a proposed rewrite cannot be justified. Track possible and assured names separately, including aliases, overwritten and hidden names, and internal null slots.

Change QueryJoinOptimizer so a certified subselect, GRAPH, UNION or OPTIONAL can compete with ordinary operands before it is extracted into the priority list. Include the work a supplier can save on the following operand. Reuse the protected visitor, ordering hooks and existing estimates. Retain required predecessors and protect reads that must occur before a sibling becomes visible. Build the participating region as a left-deep tree so the next receiver sees the keys supplied by its entire prefix. Physical restriction uses selected keys to filter the independently evaluated receiver and joins the residual row exactly once per occurrence. Use full-row binding only when it commutes with independent evaluation for every legal prefix and orientation. Preserve failure, demand, replay, sequence and blank-node observations at the consumer.

For the generic executor, prepare actual restricted statement reads through the existing RestrictionCompiler and prepared-step contracts. Admission to costing alone cannot establish a physical route. Verify both LMDB planner configurations independently of native execution, and retain original scopes for providers and FedX without a matching evaluator contract. For filters, projections, modifiers, difference, intersection, RDF-star, paths, LATERAL and provider algebra, associate a conservative decision or a rule with its positive test and distinguishing witness.

In sparql-lean, prove by induction that each admitted prefix has the same bag as the independent compatibility join and discharge associativity/commutativity for the rebuilt region. Reuse the BGP and fixed-tree laws, selected-key residual join, and existing graph-selector/subselect bridges. Add the new theorem, counterexample and test to the model and verification roots.

## Concrete steps and acceptance

Use scripts/mvn-agent.py and the named mvnf workspaces scope-core, scope-order and scope-physical. From the repository root run python3 .codex/skills/mvnf/scripts/mvnf.py --workspace scope-physical --threads 8 --retain-logs GraphRestrictionJoinTest. Start with a method selection. Check the Surefire text in the workspace build directory printed by the runner, then run the affected suites. Use isolated outputs because the ordinary target directories contain retained benchmark recordings. Verify the Lean modules through lake build, the audit, runtime fixtures and isolated kernel replay.

The relational fixture expects three copies of (a,c) and one (d,f) from a,a,UNDEF drivers and two matching paths. The three-subselect fixture expects two copies of (b,d,2,first) in all three source orders. Check markers, supplier placement, actual keyed versus broad opens and returned statement counts separately. Exercise alias shadowing, broad or mostly unbound suppliers, OPTIONAL fallback, MINUS domains, DISTINCT collisions, failure on an empty supplier, and retained private input frames. Compare normal planning with fixed orientation and the independent reference. Run the SELECT scope corpus and public ASK, CONSTRUCT, DESCRIBE and Update WHERE, and compare selective versus high fanout work and planning overhead separately.

## Surprises & Discoveries

The standard join visitor extracts subselects before costing. Its pairwise reorder and VALUES placement may later change the order. A plan label alone does not identify an indexed source read. On LMDB a keyed subselect index may drain its input while building the index.

Even after the logical join order placed the catalog first, physical preparation initially reversed the outermost edge and repeated the whole prefix per state row. Preserving the selected direction on every edge repaired the actual first access. LMDB counts the first nonmatching record that stops an index range as a scanned record. The regression checks opens and matches as well as scans.

Lucene's scoped projection regression uses a literal full-text query and conflicting inner and outer VALUES bindings. All three tuple-function modes pass. A separate attempt to supply the Lucene search string itself through a VALUES variable reached an assertion in QuerySpecBuilder before its optimizer pipeline. The same three cases failed on the pristine RDF4J revision, so this acceptance test uses Lucene's supported literal search.

## Decision Log

Use separate certificates for full-row evaluation and a selective probe. A key exported by a SELECT can safely restrict matching outputs when binding the same supplier row throughout its body would expose hidden variables. Check the source and strategy again during preparation.

The source explicitly identifies a read view on which changing the order or number of ordinary reads is safe. A restriction provider can decline individual probes, so implementing the provider interface alone cannot authorize the logical permutation. Known Sail adapters supply this identity for a stable view. Optimizer metadata uses weak references to the certifying evaluator and source. Replaying an optimized tree on another evaluator falls back to that evaluator's ordinary access.

The operator census lives with the owner of each operator. The scope stage classifies the core tuple types, and the FedX module verifies that its provider-owned types retain their own evaluation policy. The early UNION pass still owns the meaning of its branch flags. A retained UNION can contain a separately certified ordinary BGP. A hand-constructed statement pattern that uses a constant and a live variable with the same internal name retains its scope, since the stock evaluator suppresses duplicate output writers by name.

Publicly prepared joins may receive caller bindings that a projection drops. A permutation that moves a dependent operand ahead of that projection could expose a previously hidden caller value. The join planner therefore requires either an empty local input established by the Sail entry contract or independently evaluated operands on every affected edge. Physical preparation also checks the actual invocation before using a probe for a dependent join. Direct caller tests cover concrete bindings, explicit-null slots and the empty-input control.

The existing GRAPH planner prices multiple suppliers and the order of patterns inside a bare GRAPH. The regional planner takes over when a guaranteed prefix key reduces estimated work for an additional receiver, such as a scoped SELECT. LMDB also gives its grouped-key and native GRAPH implementations the first opportunity to claim their supported shapes. This preserves selective access through the new routes alongside the store's existing indexes.

## Benchmark observations

The `6cb2b5a30a` baseline engine and the candidate used the same `GraphRestrictionJoinBenchmark` fixture. Both used local Java 27.0.1, the `SCOPED_SUBSELECT` shape, `AUTO` policy, standard optimization, 4,096 statements, four supplied occurrences and four distinct subject keys. Each fanout used one fork, two one-second warmups and five one-second measurements. The optimized-plan method disabled telemetry, and the full-result method enabled it.

| Benchmark | Fanout | Baseline ms/op | Candidate ms/op |
| --- | ---: | ---: | ---: |
| Optimized plan | 1 | 0.088 ± 0.016 | 0.311 ± 0.517 |
| Optimized plan | 32 | 0.084 ± 0.011 | 0.207 ± 0.391 |
| Full result | 1 | 3.061 ± 1.693 | 0.288 ± 0.430 |
| Full result | 32 | 0.287 ± 0.108 | 0.322 ± 1.050 |

Baseline source-arbitration telemetry recorded one unbound-subject `posc` open and 4,096 scanned and matched records at both fanouts. The native DISTINCT table peaked at 4,096 and 128 keys, respectively. The candidate prepared a right-side `distinct/original-domains` restriction and used four keyed `spoc` opens at both fanouts. At fanout 1 it scanned 8 records and matched 4. At fanout 32 it scanned 132 and matched 128. A separate public query evaluation on each jar returned the same exact bag at both fanouts, with only the `?s` column and fixture subjects `s0` through `s3` each occurring once.

The errors shown are JMH's 99.9% intervals. This short local run overlapped other verification jobs and has wide intervals. The candidate's planning sample means rose, and full-result latency showed a lower sample mean at fanout 1 and overlapping intervals at fanout 32. The source telemetry directly measures the reduction in statement reads. The measured candidate includes the source and invocation guards. The follow-up for bare GRAPH regions landed afterward. This fixture uses a projected DISTINCT receiver.

## Idempotence and recovery

Metadata must expire on a stale shape, invocation or policy. Reapplication should preserve legal plans. The legacy scoped tree remains available as a fallback. Collect reports before another verify overwrites them and preserve untracked evidence.

## Outcomes & Retrospective

The implementation is present in both checkouts. The complete query-algebra evaluation suite reported 4,830 tests with zero failures or errors and two skips. The focused LMDB gate passed all 277 tests, including the original work limits for multi-key GRAPH, native wildcard scans, grouped subqueries and native GRAPH fusion. A matched 126-test core run also passed before and after moving bare GRAPH seek analysis behind the profitable-receiver check.

The baseline nested-group test saw one broad predicate lookup. The GRAPH-chain test observed the next-edge predicate before the catalog lookup. The separate physical fixture returned the correct duplicates, but its subject lookup argument was null. See initial-evidence.txt. The generic physical fixture now passes. The pristine LMDB baseline failed all four selective-read assertions, including 128 visited statements for two duplicate drivers. The new Lean test module passed isolated kernel replay, all six focused fixtures and the full 1,187-check runtime suite.

The complete Lean kernel replay also passed. From a clean build of the changed sources, `python3 scripts/recheck.py` rechecked all 291 model and test modules in isolated processes. This supplements the evaluator comparison and the repository's axiom audit. The successful-bag theorem explicitly requires occurrence-specific frames and preservation at each admitted prefix. The tests also give counterexamples for the first row and first fatal error, which cannot be justified by bag equality alone.

At the store boundary, the two-driver LMDB query performs two index opens, returns two matches and scans four records, counting the two range terminators. Its three-subselect counterpart opens the graph catalog supplier first under all three tested source orders. The standalone projection, projected UNION, and projected OPTIONAL tests use real statement-source arguments to distinguish successful selected-key execution from a full scan. A mostly-unbound supplier exercises the independent-cost fallback.

Using the final installed evaluator, Sail base, MemoryStore, NativeStore, Lucene API and Lucene completed 3,683 test cases with zero failures or errors and five skips. The three FedX executions completed 272 focused unit cases with zero failures or errors, and one integration case was skipped. Repository formatting produced no source changes, and both checkouts passed their diff whitespace checks.

The full LMDB Surefire run reported 13,822 tests, zero assertion failures, one error and 42 skips. The only error was the 60-second timeout in `backupRemainsConsistentWhileMutationsAndAutoGrowRace`, also reproduced on pristine `6cb2b5a30a`. The run included all behavioral changes. After the final change that avoids redundant GRAPH eligibility checks, an additional LMDB verify passed the 277 focused cases and the default Failsafe suite (55 executed, 107 skipped). The full and focused verify logs are in the named `scope-lmdb-suite` and `scope-lmdb-route` workspaces, respectively.

# Restrict GRAPH inputs for OPTIONAL, MINUS and grouped SUM

Maintain this ExecPlan under [PLANS.md](../PLANS.md). On the 96-graph LMDB fixture, two supplied graph names should open at most two statement iterators. The reference opens 96. SELECT results are bags, including repeated and partially bound solutions.

## Proof contract

[GraphScans.lean](GH-6524-GraphScans.lean) imports the semantics at [sparql-lean revision 5525a1ac33](https://github.com/hmottestad/sparql-lean/tree/5525a1ac337d3d872dc4fad2f6388f357e5578cc). Run `lake env lean /absolute/path/to/GH-6524-GraphScans.lean` in that checkout. The model uses a finite named-graph domain and evaluates each body with its original input. RDF4J must additionally preserve its dataset, graph identity, evaluation effects and source view.

| Operator | Checked law | Physical obligation |
| --- | --- | --- |
| OPTIONAL | `optionalGraph` applies `graph_prune_bound` to each original left occurrence. | Use a bound selector as a lookup key. Merge each compatible right row and test the original condition. Return the left occurrence once if all candidates fail. UNDEF keeps the unrestricted selector. |
| MINUS | `minusGraph` preserves the complete original witness bag. An attached graph name different from the left selector contradicts compatibility. | Check compatibility and nonempty intersection of the original operand domains. Stop at the first witness. Missing and disjoint witnesses retain the left occurrence. |
| Grouped SUM | `groupedSum` specializes `group_bucket_exact` to SUM. `selectedGroupedSums` applies `having_group_key` to the full list of explicit groups. | Seek only a grouping key. Every retained bucket must receive the same ordered occurrences, with RDF terms, errors and duplicates intact. Run the existing accumulator and DISTINCT handling. A missing key yields zero groups. A repeated supplier repeats the finished output. |

## Implementation and fallback

For a left join or difference whose right operand contains a GRAPH, select a prepared right restriction using the original left as the driver. Respect execution policy, cost, inherited graph frames, lexical scope and observable evaluation. Use the existing OPTIONAL/MINUS witness iterator with a non-inner invocation owner. Keep the standard operator and its compositional restriction available when there is no admissible direct probe. Selecting from the original named-graph catalog only requires an independent, repeatable body and safe demand. Bypassing the membership lookup requires a separate source and body witness. In `GRAPH ?g { GRAPH <urn:g0> { … } }`, the inner match establishes nothing about the outer graph's existence. Seek its name in the original catalog before opening the inner body.

SUM requires a prepared access that preserves the original member sequence. A variable GRAPH selector selects a whole graph and can run its ordinary body with the original active graph and semantic input. A filter, projection or extension can transport this certificate along its existing slot map when its scalar operations are local and have no observable callbacks. For ordinary UNION, `orderedUnionSelection` proves that selecting within the left and right sequences and then concatenating gives the original selected sequence. Require an ordered certificate from both prepared arms. Transfer only explicit grouping keys into members. Keep the independent path for global aggregates, opaque access, observable scalar evaluation or a child that only certifies bag equality. COUNT retains its existing whole-group rule. `limitObservesOrder` gives a checked counterexample to substituting a reordered result below LIMIT. A SUM restriction may let a physical join choose a different driver. Require bag-observing ancestors and pure row-local scalar consumers before publishing that certificate. Ranked or order-sensitive consumers keep the original physical evaluation.

## Milestones and validation

1. Replay the laws. Add a Surefire reproducer comparing the unrestricted generic evaluator with AUTO and the native result bag. Use one predicate occurrence per graph and both an existing and a missing selector. Record body opens and source rows scanned.
2. Wire standalone witness probes and verify duplicates, absent graph names, UNDEF, conflicting witnesses and OPTIONAL condition rejection.
3. Certify ordered members for SUM. Verify numeric encounter order, duplicate suppliers, explicit empty groups and composed group keys. Run the existing GRAPH restriction, join-priority and LMDB regressions.

The fixture has graphs `urn:g0` through `urn:g95`. Graph `urn:gN` contains `urn:sN urn:p (N+1)` as an xsd:int. The supplier contains `urn:g1` and `urn:missing`. AUTO and FORCE_INDEPENDENT receive identical data and queries. Assert the full RDF binding sets, including literal datatypes and the absent bindings. Sum actual opens and source rows across statement-pattern nodes in an independently executed telemetry run.

| Generic LMDB query | Expected result occurrences | Independent opens / source rows | AUTO opens / source rows |
| --- | --- | --- | --- |
| OPTIONAL | `(g1,s1,2^^xsd:int)`, `(missing,–,–)` | 96 / 9,216 | 2 / 96 |
| MINUS | `(missing)` | 96 / 9,216 | 2 / 2 |
| GROUP BY ?g with SUM(?v) | `(g1,2^^xsd:integer)` | 96 / 9,216 | 2 / 96 |

Native LMDB compiles a distinct physical plan. Compare all three result bags. Assert its reported OPTIONAL scan opens at the native plan root. Generic statement-pattern counters describe the generic evaluator.

## Progress

- [x] Pin proof inputs and define executable laws.
- [x] Capture the 96-open baseline and implement the physical rules.
- [x] Verify bags, access counters and regressions.

## Surprises & Discoveries

The restriction iterator already contains both witness modes. The ordinary top-level evaluation entry point selects the broad path. The existing GROUP certificate accepts COUNT because a bag-only certificate permits member reordering. The first independent comparison observed 9,216 source rows for each query. The first direct probes opened two statement iterators each. MINUS scanned two source rows because the matching occurrence was an early witness. The intermediate grouped UNION regression opened 192 statement iterators. A deterministic application function inside SUM received two calls in the restricted execution versus 192 in the reference, counting the query and its telemetry execution.

## Decision Log

Keep RDF4J's graph-scope and original-domain checks. For SUM, select the original ordered members before invoking GroupIterator. Floating-point addition and mixed numeric promotion make regrouping or reordering unsafe. The ordered GRAPH access uses the ordinary body evaluation, records occurrences for replay, and retains the graph catalog's selection semantics. MINUS can stream that pure body and release its cursor after its first witness. The deciding difference is how the caller observes a candidate. A caller-supplied deterministic function can still observe how many times it was invoked. Require local built-in scalar evaluation for ordered SUM and transport through filters and extensions.

## Outcomes & Retrospective

All six Lean declarations type-checked against the pinned checkout. The 13 cases in LmdbGraphWitnessAndSumTest passed, including the exact RDF terms and counters in the table. Grouped UNION and alias transport retained ordered floating-point and DISTINCT inputs. Pure nested GRAPH checked the outer catalog before its single inner open. The application callback received the reference occurrence sequence. Both orders of the supplier below LIMIT retained the reference first group.

Final Maven verification completed with 70 passing focused LMDB tests, 17 passing cross-store repository tests, and 4,724 query-algebra evaluation tests reported with zero failures or errors and one skipped. The LMDB selection included the original LmdbGraphValuesJoinOrderTest and native graph-boundary and restriction regressions.

From the RDF4J root after the quick install, reproduce the Java checks with these selections.

    mvn -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -DskipITs -Dtest=LmdbGraphWitnessAndSumTest,LmdbGraphValuesJoinOrderTest,LmdbGraphPathRestrictionTest,LmdbNativeGraphRestrictionJoinTest,LmdbNativeGraphBoundaryTest verify
    mvn -o -Dmaven.repo.local=.m2_repo -pl core/queryalgebra/evaluation verify
    mvn -o -Dmaven.repo.local=.m2_repo -pl compliance/sparql -PskipUnitTests -Dit.test=GraphRestrictionRepositoryTest verify

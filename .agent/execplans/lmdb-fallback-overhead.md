# Reduce the cost of executing an existing LMDB query plan

Large SPARQL reports should take less CPU time and allocate fewer objects when both native evaluation and direct adjacency are disabled. Keep each report's physical operators and ordinary index access paths fixed. For example, a nested-loop join must still be a nested-loop join with the same inputs. Count both elapsed time and allocated bytes for the whole result, including what a consumer pays to read the returned terms.

## Progress

- [x] Preserve physical algorithms on separate branch.
- [x] Extract measured same-plan overhead changes.
- [x] Verify original and extracted plans match.
- [x] Measure full consumption on split branch.
- [ ] in_progress — Reprofile and validate subsequent overhead fixes.

## Context and orientation

`fcef900358` is the original evaluator. `GH-0000-lmdb-fallback-overhead` starts from it. The first extracted revision is `2a3ccc1b31`. `GH-0000-lmdb-fallback-analytics` preserves the alternative physical algorithms and their original commits. The large speedups from that branch's indexed groups and join algorithms belong to its own measurements.

The procurement workload in `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/benchmark/LmdbNestedOptionalDistinctBenchmark.java` creates 200,000 awards and emits 21,600,000 rows. The query uses OPTIONALs, DISTINCT and a wide projection. A second workload in `testsuites/benchmark-common/src/main/java/org/eclipse/rdf4j/benchmark/common/ThemeQueryCatalog.java` uses the `EXPLORATION` theme's sixth query (zero-based index 5). It scans named graphs and groups counts and lexical lengths by predicate, datatype and language. The complete fixture has 14,561,110 statements in 11 named graphs. Its 61 ordered result rows represent 3,682,061 literal quads.

## Decisions and discoveries

Keep each measured change in its own commit. The extracted core shares owned OPTIONAL rows with the existing identity projection, iterates compact result bindings directly, hashes array-backed DISTINCT keys without temporary wrappers, defers formatting the decimal SUM/AVG subtotal, and reuses validated lengths and buffers in the existing ordinary index cursor. It also carries the binding-mask fix needed by the projection and the benchmark controls. At `2a3ccc1b31` the LMDB strategy-selection code is byte-identical to `fcef900358`.

The earlier isolated compact-iteration comparison read all terms of 21.6 million rows in 21.021 versus 19.378 seconds and allocated 48.660 versus 27.838 GB. At a smaller scale the repository JSON writer produced byte-identical output. These figures measure that one change. Verify the combined overhead branch against the original tree independently.

A further cache of immutable bindings remains experimental. It saved 7.47 GB on full term reads, but counting the same 21.6 million rows allocated an extra 0.51 GB and a sparse projection used more CPU. Preserve the artifacts in `/private/tmp/rdf4j-procurement-079.nSpQZD` when evaluating alternatives.

Propagating the fields that ordinary GROUP needs through its existing FILTER and BIND eliminated three unnecessary subject reads in the focused reproduction. All eleven tests then passed, including custom accessors, overwritten bindings and dynamic language/direction uses. On the full literal datatype histogram, both versions returned the same seven ordered RDF rows and scanned exactly 14,561,110 statements once through `spoc`. The distinct-subjects-per-class control returned the same 54 rows and visited 3,057,507 prefixes with the same single ordinary cursor. The optimized query plans and physical work counters matched byte for byte for both queries. The evidence is under `/private/tmp/rdf4j-lmdb-overhead-adapt.TdN5sH/group-existing-work`.

BIND can now assign directly into a fresh, unobserved row delivered by a stock term-kind FILTER. The FILTER still evaluates its scalar condition on each statement, records the same outcomes and passes its accepted rows to the same GROUP. Nine tests passed, including custom factories, prior results, correlated inputs, assignment errors and nested scopes. The Q5 and Q3 plans, physical access counters and ordered RDF rows again matched byte for byte. In six isolated JVM forks, Q5 took 2.104 s on `2a3ccc1b31`, 1.676 s with field pruning, and 1.669 s with row ownership enabled as well. Query-thread allocation was 6,073.66, 4,672.91 and 4,319.43 MB, respectively. Field pruning reduced elapsed time by 20.4%. The additional BIND change saved 353.48 MB and its paired wall times were mixed. The raw results, class origins and captured reports are in `/private/tmp/rdf4j-lmdb-overhead-adapt.TdN5sH`.

## Work and acceptance

Build baseline and candidate in separate Git-backed checkouts. Keep the same JDK, heap, dataset, ordinary index configuration and query text. Confirm effective native evaluation and direct adjacency are both false. Save optimized plans and execution counters outside the timed region. Compare operator types, join order, selected indexes, rows and physical cursor work. Compare typed result bags, ordered results when ORDER BY determines order, first-row latency, elapsed time for all rows, consuming-thread CPU and allocation. Alternate fresh JVMs with warm-up. Record profiling runs separately. For a cancellation change, request a stop while the worker is scanning and time its exit and resource release. The user allows a few seconds and extra rows during that interval.

Run the following from the root of a checkout dedicated to measurement. The nested OPTIONAL fixture configures ordinary indexes with adjacency disabled. The catalog benchmark exposes both feature flags. Preserve the shared cached dataset when building or cleaning modules.

    scripts/run-single-benchmark.sh --module core/sail/lmdb --class org.eclipse.rdf4j.sail.lmdb.benchmark.LmdbNestedOptionalDistinctBenchmark --method nestedOptionalDistinctReadTerms --param nativeEvaluationEnabled=false --param awardCount=200000 --forks 3
    scripts/run-single-benchmark.sh --module core/sail/lmdb --class org.eclipse.rdf4j.sail.lmdb.benchmark.ThemeQueryBenchmark --method executeQuery --param themeName=EXPLORATION --param z_queryIndex=5 --param nativeEvaluationEnabled=false --param directAdjacencyEnabled=false --forks 3

Use the repository `mvnf` runner for the smallest relevant test and then for the affected modules in a private checkout. The procurement integration oracle in `LmdbProcurementReportTest` checks retained results against MemoryStore. For the repeated lexical-length expression, check custom function callbacks, evaluation errors, unbound inputs and mutable rows. Accept an expression reuse change only when the original aggregate collectors still see the right value on every input mapping. Preserve scratch variants for controlled comparisons.

## Outcomes and recovery

On Q8 the ordinary nested-loop join created 10,879,221 unordered LMDB statement iterators and zero ordered ones. Each iterator previously carried state for ordered seek hints. Keeping those fields in a holder used only by ordered iterators reduced each unordered iterator from 272 to 208 bytes on the measured JVM. The predicted saving was 696.27 MB and the measured saving was 696.30 MB per query. Two independent forks per arm on `22658baa90` took 8.874 versus 8.676 seconds, with 2.23% less elapsed time and CPU. The optimized plan, record sequence, 36,155,283 physical quad checks and 56 ordered output rows matched. All 56 focused tests passed before and after. The ordered iterator and its holder used eight extra bytes together. The successful-seek control took 0.14 ms longer per 4,096 ordered cursors, and a selective query took 0.31 ms longer. A separate dense fixture varied its physical work by 21 opens and is excluded from the same-work claim. See `metrics.txt` and `ordered-metrics.txt` under `/private/tmp/rdf4j-q8-ordinary-lookup.OcNvs7`.

Two balanced pairs of fresh JVMs compared `fcef900358` directly to the overhead core `2a3ccc1b31`. Both returned 21,600,000 rows on the 200,000-award procurement report. Counting those rows took 14.946 versus 12.021 seconds in the median, a 19.54% paired improvement. Query-thread CPU fell 19.44% and allocation fell from 20.104 to 15.286 GB. Reading all 537,393,216 bound terms took 22.514 versus 20.563 seconds, a paired improvement of 8.66%. CPU fell 8.69% and allocation fell from 52.807 to 27.860 GB. The term checksum was 4195924284927206724 for every full read.

The separate physical trace on the 4,096-award fixture matched both plan fingerprints and every measured access counter. Its 181-node plan contains 18 left joins, 10 inner joins and 30 statement patterns. Each version opened 45,330 logical statement cursors and performed 54,601 range seeks and 56,374 next operations. The optimized plan and join-plan fingerprints also matched on the full 200,000-award fixture. The comparisons and per-fork timing logs are in `physical-comparison.txt`, `full-plan-comparison.txt`, `branch-match-count` and `branch-match-terms` under `/private/tmp/rdf4j-procurement-079.nSpQZD/plan-probe`.

An isolated full verification at `57cfddcd2f` passed 4,731 evaluator tests (two skipped), 13,778 LMDB unit tests (42 skipped), and 162 LMDB integration tests (107 skipped), all with zero failures and errors. The compact binding suite passed 15 tests, the legacy MapDB checks passed two, and the MapDB3 checks passed 15. Reports and Maven commands are under `/private/tmp/rdf4j-analytics-integrated-verification.JMUBwg`.

The integrated `0e094ac332` to `57cfddcd2f` Q8 and selective checks also matched on optimized plan, typed rows and physical work. The warmed post-commit Q8 recording attributed about 2.07 GB of sampled allocations to staging arrays for raw statement records, compared with about 23 MB for a temporary heap byte buffer in key encoding. The physical audit found 3,057,508 fresh raw cursors and 582,226 expansions to a 64-row staging buffer. Investigate whether the first or last refill needs that space before changing the storage. The recording and controls are under `/private/tmp/rdf4j-q8-bound-overhead.v2BsFo/exact`.

The raw record cursor now grows its private staging buffer only when a matching row exceeds the existing capacity. Q8 made 889,967 empty four-row requests and 243,018 requests for 64 rows that returned four or fewer. Deferring staging saved 672.34 MB out of 14.604 GB per full Q8 query, within 0.12 MB of the 672.46 MB predicted by the array counts. The query returned the same 56 ordered rows and made the same 10,879,221 range seeks and 25,276,063 next calls. Median wall time went from 8.563 to 8.511 seconds with overlapping runs. The selective control allocated 16.42% less. The long flat and caller-buffer bulk controls used 0.65% and 0.60% more CPU respectively in this comparison. Three of eight initial staging scenarios failed before the fix and all 88 focused tests passed with the final change. Results, physical counters and the measured 200-byte raw cursor layout are under `/private/tmp/rdf4j-q8-bound-overhead.v2BsFo`.

For a single grouping expression, the ordinary in-memory GROUP now stores its one nullable RDF value and existing hash directly in the map key. Previously each member required a list and its backing array for the one value. Accessor and hash evaluation order are preserved and custom collection factories still construct their own keys. Against `57cfddcd2f`, Q9 allocated 6.538 GB versus 6.912 GB, a saving of 374 MB (5.41%) in both warmed pairs. Wall time changed by −1.46% and +0.05%, and CPU time by −1.75% and −0.65%. Both versions scanned exactly 14,561,110 statements using one `spoc` cursor and returned the same 114 ordered typed rows. Only the parser-generated HAVING identifier needed normalization for the optimized-plan comparison. The warmed small two-key control had paired wall changes of +0.10% and +1.36%, with all 297 rows equal. The same four callback, factory and term-identity tests passed before and after. See `/private/tmp/rdf4j-q9-direct-group-key.1eyjnX` for plans, reports and independent-fork measurements.

Full verification at `4aba004e6c` ran 4,733 evaluator tests, 13,787 LMDB unit tests and 162 LMDB integration tests. Failures and errors were zero and the skip list matched the prior full run. The integrated Q8 and Q9 profiles confirmed the same ordinary plans, index work and typed results. The reports are in `/private/tmp/rdf4j-overhead-4aba-verify.sbkWyG` and the profiles in `/private/tmp/rdf4j-integrated-ordinary-hotpaths.Scd1bT`.

On the graph report that groups literal lengths, profiling found the ordinary AVG formatting each running integer subtotal as an RDF literal. The numeric accumulator now holds an exact stock BigInteger directly until RDF output or promotion requires it. SUM and AVG keep their existing collectors. Custom value factories and BigInteger subclasses retain their observable calls. Across opposite-order pairs, the full 3,682,061-member query allocated 12.041 versus 11.717 GB, a 323 MB saving (2.68%). Wall time changed by −0.73% and +0.05%. Both versions produced the same plan and 61 typed rows. A smaller named-graph control independently matched all measured physical access counters. The decimal-only control retained the same median allocation. The allocation regression measured 44.57 MB against a 2.10 MB ceiling on stock code, and the final 73 focused tests passed. See `/private/tmp/rdf4j-exploration-scalar-4aba.wFeHz8/final-summary.txt` and the test evidence under the same directory.

## Cumulative catalog measurements

The following measurements compare the original `fcef900358` with `4aba004e6c`. Each query ran in four fresh Java 27 JVMs in alternating order, two forks per revision, with two full warmups and two measured executions per fork. Native evaluation and direct adjacency were disabled. Elapsed time covers all result rows. Allocation and CPU were measured on the consuming thread. Both fork orders agreed on the direction of each change.

| Analytical query | Original elapsed | New elapsed | CPU change | Allocation per execution |
| --- | ---: | ---: | ---: | ---: |
| Q5 literal datatype histogram | 2.049 s | 1.568 s | −23.44% | 6.074 → 4.172 GB |
| Q8 class linkage | 8.554 s | 8.405 s | −1.76% | 15.298 → 13.929 GB |
| Q9 high in-degree objects | 7.447 s | 6.354 s | −12.96% | 7.758 → 6.477 GB |

The optimized plans, ordered typed rows, cursor counts and cursor operation sequences matched for all three queries. The physical traces are in `physical.txt` and individual fork results are in `timing.txt`, both under `/private/tmp/rdf4j-cumulative-overhead.xA7uPs/matched-fcef-4aba`.

Binding each scope callback once per iterator reduced allocation on the procurement count, but full term consumption took 2.5% and 5.6% longer in the paired runs. Reordering variable-width integer decoding improved uniform five-byte input by 12.3%, but slowed the measured Q8 and Q9 width mixes. Replacing the width table with arithmetic gave no measurable improvement on replay of real matched and filtered keys. These experiments are preserved under `/private/tmp/rdf4j-adaptive-scope-57cf.sFhPAr` and `/private/tmp/rdf4j-varint-native-payload.KaOBzL`.

The original measured branch and its per-fix history remain reachable. Individual overhead commits can be compared by building adjacent revisions in separate directories.

This plan was created at the branch split to measure same-plan improvements independently from physical query planning.

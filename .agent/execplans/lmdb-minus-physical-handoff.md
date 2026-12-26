# Execute the priced MINUS and finite-domain access paths

This living plan follows `.agent/PLANS.md`.

## Purpose and context

MEDICAL_RECORDS query 9 counts encounters after excluding those with an observation below 60. On the full benchmark store, the optimizer can prove that the ten integer values from 50 through 59 cover this comparison. The optimizer prices a hash-based SPARQL MINUS which builds the excluded rows once. The native aggregate compiler instead emits a test for each encounter and starts each test by walking global observation lists. On the same store, upstream main took 89 ms/op and the current branch took 5,520 ms/op. A scratch change to traversal order alone removed almost all of the latter time. The count must remain 16,352.

The goal is to preserve executable choices across the optimizer/compiler boundary and evaluate the cost of using an exact finite restriction in its actual calling context. The comparator, finite key probes, and membership testing after a selective input can have different costs even when all three produce the same rows.

## Progress

- [x] Traced priced and executed operators.
- [x] Reproduced physical and range-cost mismatches.
- [x] Implemented physical handoff and memory costing.
- [x] Verified semantics, costing and full-fixture performance.

## Plan of work

Start with a focused test at the planning/execution boundary. A materialized hash anti-join independently reads its right input once per invocation, then tests compatible left rows against the result. Preserve the comparison domain of SPARQL MINUS, including partially bound names and rows without a shared bound name. Check nesting, caller bindings and the existing resource bounds. Reuse the existing evaluator where it owns these semantics. Unannotated algebra still needs an executable plan.

Trace the comparator rewrite from `PackedLogicalRuleProgram` in `core/queryalgebra/evaluation` through `LmdbPackedCostModel` and native access planning in `core/sail/lmdb`. Establish whether the comparator remains a candidate. Check candidate prices against actual index work with expensive and cheap finite probes, an incoming binding, and unavailable evidence. Keep semantic eligibility independent of candidate ranking.

## Concrete steps and acceptance

At the checkout root, use the named Maven workspace runners to capture a focused failing test before changing each production path. Preserve its report in a top-level workspace-specific initial evidence file. Rerun the same selection after editing, then run the relevant existing semantic and planning tests. Use output values, selected strategies and bounded work counts as regression assertions. Use timing only for the paired performance check.

Rerun `ThemeQueryBenchmark.executeQuery` on a fresh clone of the 16,482,110-triple fixture with MEDICAL_RECORDS, index 9, IR auto, Telemetry and sketches disabled. Keep the existing matched run's JVM flags, warmup and measurement schedule. Check the resulting count, actual plan and time. The prior command and JMH JSON files are under `/private/tmp/rdf4j-med3-bench.LLIHRR/runs/q9-current-main-matched-20261129`.

## Discoveries and decisions

The earlier branch build already used the ten-value rewrite and took 71.6 ms/op. Current exact search still produced the slow traversal. Changing the AUTO budget or disabling the rewrite globally cannot address the lost physical decision. The rewrite adds an algebraic alternative to the memo. Its actual price depends on the access path and the bindings available when it runs.

An independent 10,000-row store check used two ten-value ranges of the same numeric predicate, with 9,500 and 130 matches. With a selective joining pattern the exact planner retained the comparator for the common range and selected the finite relation for the rare range. Suppressing only the integer-range rule in a scratch class produced the same four query results. See the plans in `/private/tmp/lmdb-range-comparator-check.juLK1X`. This check establishes that the logical expression survives candidate generation. It does not calibrate a general selectivity model from these four queries.

Two failing access-path tests showed that the current row cursor and code generator made opposite decisions for the same evidence. Compare the work of enumerating all keys with scanning the available endpoint and applying membership. Propagate the binding shape into generated regular and witness pipelines, including nested existential tests.

The independent hash handoff test compared ordinary and native COUNT over the same marked Difference. Both produced three. Native execution opened the excluded-pattern input four times and the ordinary evaluator opened it once. The test also verifies that the enclosing native aggregate runs. Integrate the one-build algorithm as a streaming operator within that aggregate.

The streaming bridge now passes the expanded case including an unbound left variable. The count is four and both implementations open the right side once. Tests of finite access cover both winners in generated rows and nested existence checks. Scopes and final full-fixture performance are still being verified.

The first complete-store trial of the bridge took 1,076 ms/op and allocated 4.16 GB/op. This implements the prescribed hash algorithm but leaves excessive row conversion relative to the 89 ms/op reference. Add a tested native hash path for domains where RDF term identity can be compared directly using stored IDs, streaming native rows through the aggregate. Preserve the bounded ordinary implementation for shapes requiring full compatibility or spill. Compare against the same fixture, including a control which suppresses only the integer-range rewrite.

The optimizer's Pareto front retains candidates that can still win on a competing resource. Compare execution work with the local hash table's peak and retained bytes, counting live keys and table growth. Use separate spill quantities when they are known. Carry memory evidence through `PackedCostVectorArena` into actual candidate dominance and explain output. Verify that alternative plans trading time for memory both survive, a dominated plan can be dropped, and unknown memory is represented explicitly. Cumulative allocation measured by JMH is a different quantity.

The native hash passed its focused regression with one native right scan and zero RDF value conversions. In the first matched complete-store measurement it ran in 51.751 ms/op, allocating 61.36 MB/op and returning 16,352. The correct path was reported under the native aggregate. The packed frontier regression initially discarded the slower lower-memory candidate (`DOMINATED` where `INSERTED` was required). Final verification must use the build which includes both fixes.

The costing and execution paths now use the same native hash reservation geometry. Rehashing can hold both the old and new arrays. Workspace admission and later spill have different outcomes. A successful native admission allows the planner to estimate peak bytes and disk index operations. A refused workspace delegates to the bounded compatibility evaluator. A parent with unsized children retains the available peak estimate with an open upper bound. A runtime counter on the logical Difference measures completed independent RHS builds separately from leaf index probes inside each build.

The resource comparison follows the multi-objective cost-vector approach of Trummer and Koch. Gretscher and Dittrich's experiments address a separate tradeoff between optimizer effort and execution cost. Their results motivate keeping physical alternatives visible to the search. Neither paper supplies a byte price for RDF4J. Those estimates come from the native membership implementation. [Multi-Objective Parametric Query Optimization](https://www.vldb.org/pvldb/vol8/p221-trummer.pdf) · [How to Optimize SQL Queries?](https://www.vldb.org/pvldb/vol18/p3910-gretscher.pdf)

## Interfaces and dependencies

The algebra node is `Difference`. LMDB annotates its intended implementation in `LmdbMappedSemiAntiCosting`. `LmdbNativeAggregatePlanner` compiles algebra into executable native operators. `LmdbNativeKernelLowering` turns those operators into generated code. The ordinary `MinusQueryEvaluationStep` already implements independent materialization, compatibility checks and bounded overflow handling. Audit each place that can select another physical implementation after these decisions.

## Recovery, artifacts and outcomes

Use private fixture clones and separate named Maven workspaces for the two reproductions. Reruns can replace their own Surefire reports after initial evidence has been saved. Results and accepted implementation decisions will be recorded here as the regressions turn green.

The final combined physical and resource build returned 16,352 in 48.108 ms/op (47.919 and 48.297) on the full fixture. It built the excluded encounter keys once and recorded 766.7 kB of native index reservations at the high-water mark. The estimate was 766.7 kB and execution matched the zero-spill forecast. The 67.1 MB ceiling applies to admission. The 61.27 MB/op in the JMH GC profiler measures total allocated bytes across the entire query. The matched results and execution plan are in `/private/tmp/rdf4j-med3-bench.LLIHRR/runs/q9-final-native-hash-20261129/q9-final.{json,log}`.

Suppressing only the integer-range alternative in a scratch build kept the same scalar, native MINUS strategy, measured index peak and zero spills. The comparator-only build took 51.027 ms/op and allocated 63.72 MB/op. It estimated 24.8k RHS rows and a 3.1 MB index. With the finite alternative available, the planner estimated 9.9k RHS rows and chose the ten-value restriction. With one fork and two measurement iterations per variant the few-millisecond difference is directional. The physical handoff accounts for the seconds-scale regression. The control is in `/private/tmp/rdf4j-med3-bench.LLIHRR/runs/q9-no-anchor-control-20261129/q9-no-anchor.{json,log}`.

Pressure costing distinguishes the number of different keys (table size) from the number of input rows (attempted disk probes). With 10,000 input rows, two keys and a zero-key resident limit, the index performs 9,999 subsequent build probes and two disk insertions. When a nonempty prefix fits, its input order can affect the number of probes. The planner exposes the interval and charges its upper endpoint. The native executor and cost model also use the same assured RDF-term proof for index keys, including graph variables which can remain unbound. The default-context execution already chose a correct fallback; the failing regression demonstrated an impossible reservation in the planner.

Final verification included 210 packed frontier and cache cases, 23 LMDB physical cost cases, 11 focused native Difference cases and 53 ordinary MINUS scope/evaluation cases, all passing. The native tests exercised bag and null semantics, repeated LATERAL inputs, volatile RHS evaluation and cleanup after a forced failure on the second input pull, including closing both spill files and releasing the query's memory reservation. The direct tuple-domain, failure and nullable-MINUS suites also passed.

Broader checks had nine island/hoisting expectations that also failed on the identical tests with pre-Q9 binaries (`/private/tmp/q9-island-baseline-5fotjz3p/comparison.tsv`). A grouped adjacency range expectation passed in one run and failed in another; its pre-Q9 control also failed. A V2 composite Omni estimate expected 37 and obtained zero on both versions. See `/private/tmp/q9-range-historical.txt`, `/private/tmp/q9-pareto-baseline-omni.log` and the workspace evidence `initial-evidence.q9-current-nov29.txt`.

Revision on 2026-11-29 incorporated the request to compare range filtering with finite value enumeration and membership.

Revision after the first complete-store trial added native hash delivery to address measured execution overhead.

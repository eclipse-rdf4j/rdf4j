# The branch against upstream main on held-out queries (December 3, 2026)

Branch `GH-0000-lmdb-predicate-guarantees` at `729acc884a`/`ca46adcf4a`, upstream main at `fcef900358`.

## What was run

`LmdbStockComparisonCampaignTest` (in the LMDB module's tests) loads the generated graph of `LmdbHeldOutWorkload` and
runs 120 generated join queries of three to six triple patterns (`SELECT *`, seeds 11 and 12, which no planner work
on this branch has looked at), after 40 other queries have warmed the virtual machine up. For each query it records
the time until `evaluate()` returns (parsing, planning, compilation), until the first row and until the last row,
for the first execution of the text and as the median of three repeats, with the row count and an
order-independent digest of the rows. A query stops after 10 seconds and is counted as timed out. The class uses
only API that upstream main has; `campaign.sh` copies it into a checkout of main, and every arm runs in its own
virtual machine.

Arms: `stock` is upstream main with its defaults. `branch-auto` is the branch with its defaults.
`branch-exact` searches to the end (`rdf4j.optimizer.lmdb.cascades.mode=exact`), `branch-greedy` gets a search
budget of one unit, `branch-cap20` is the default mode with `auto.maxPlanningMillis=20`. Engines: `ordinary` (native
evaluation off), `native`, `adjacency` (native with direct adjacency). Two sizes of the same graph: 4 thousand and
106 thousand statements. Experimental optimizations are off everywhere, as they are by default.

Limits of the evidence: one machine, shared with other work (load 15 to 30) for every arm, so single numbers are
noisy and ratios of medians over 120 queries are what to read. Basic graph patterns only: no OPTIONAL, paths,
aggregates or ORDER BY, which are where much of the branch's work went. A generated graph, not a real one. The
`branch-exact` arm at the larger size was cut by a test time limit after 115 queries.

## Results

Every arm returned the same bag of rows for every query it finished (about 2,000 query executions compared).

| engine | statements | arm | finished | timed out | planning p50 / p95 / max, ms | whole query, first execution: geometric mean against stock | slower / faster by 25% | repeats: planning p50, ms | repeats: geometric mean against stock | slower / faster |
|---|---|---|---|---|---|---|---|---|---|---|
| ordinary | 4 thousand | stock | 120 | 0 | 0.8 / 1.3 / 55 |  |  | 0.5 |  |  |
| ordinary | 4 thousand | branch-auto | 120 | 0 | 19.2 / 137.4 / 577 | 7.89 | 117 / 2 | 2.0 | 4.30 | 117 / 2 |
| ordinary | 4 thousand | branch-exact | 119 | 1 | 107.3 / 1203.2 / 4270 | 33.89 | 118 / 1 | 6.7 | 10.90 | 117 / 1 |
| ordinary | 4 thousand | branch-greedy | 120 | 0 | 11.3 / 37.5 / 63 | 6.14 | 116 / 3 | 10.8 | 8.08 | 119 / 1 |
| ordinary | 106 thousand | stock | 97 | 23 | 1.0 / 2.5 / 4 |  |  | 0.8 |  |  |
| ordinary | 106 thousand | branch-auto | 92 | 28 | 117.9 / 407.8 / 504 | 12.03 | 87 / 0 | 2.3 | 6.82 | 87 / 1 |
| ordinary | 106 thousand | branch-exact | 86 (run cut short: 5 not run) | 29 | 204.9 / 1320.9 / 9021 | 21.63 | 85 / 0 | 4.9 | 5.85 | 80 / 2 |
| ordinary | 106 thousand | branch-greedy | 95 | 25 | 34.1 / 137.0 / 863 | 7.81 | 86 / 1 | 32.1 | 9.78 | 89 / 2 |
| native | 4 thousand | stock | 120 | 0 | 0.8 / 1.7 / 19 |  |  | 0.7 |  |  |
| native | 4 thousand | branch-auto | 120 | 0 | 23.0 / 143.7 / 247 | 5.69 | 110 / 0 | 3.3 | 2.70 | 108 / 1 |
| native | 4 thousand | branch-cap20 | 120 | 0 | 23.5 / 92.9 / 142 | 5.43 | 112 / 0 | 2.8 | 2.93 | 106 / 4 |
| native | 106 thousand | stock | 98 | 22 | 1.3 / 4.6 / 8 |  |  | 1.0 |  |  |
| native | 106 thousand | branch-auto | 98 | 22 | 111.6 / 960.2 / 2207 | 6.13 | 86 / 0 | 2.7 | 1.81 | 68 / 8 |
| native | 106 thousand | branch-cap20 | 98 | 22 | 70.7 / 153.7 / 169 | 4.52 | 76 / 1 | 57.0 | 4.82 | 70 / 3 |
| native | 106 thousand | branch-greedy | 98 | 22 | 33.1 / 91.9 / 146 | 3.21 | 74 / 2 | 31.7 | 3.91 | 71 / 1 |
| adjacency | 4 thousand | stock | 120 | 0 | 0.9 / 1.8 / 5 |  |  | 0.7 |  |  |
| adjacency | 4 thousand | branch-auto | 120 | 0 | 20.1 / 128.4 / 209 | 5.45 | 111 / 2 | 2.1 | 2.01 | 95 / 5 |
| adjacency | 106 thousand | stock | 98 | 22 | 1.2 / 4.3 / 7 |  |  | 1.0 |  |  |
| adjacency | 106 thousand | branch-auto | 97 | 23 | 121.7 / 295.5 / 334 | 7.01 | 86 / 0 | 2.9 | 1.90 | 75 / 0 |

Reading the table:

- **No arm of the branch finishes more queries than stock.** At the larger size stock times out on 22 or 23 of
  120; the branch's default on 22, 23 and 28. On the ordinary engine the branch finishes one query that stock does
  not and loses six that stock finishes.
- **Planning.** Stock plans in about 1 ms. The branch's default takes 20 ms on the small graph and 110 to 120 ms
  on the larger one at the median, 0.3 to 1 s at the 95th percentile, and up to 2.2 s: a query that returns 5 rows
  in 4 ms on stock was planned for 2.2 s. Without any search the branch still takes 11 to 34 ms.
- **First execution.** The branch's default is slower on 86 to 117 of the queries both finished and faster on 0 to
  2; 5.5 to 12 times in the geometric mean.
- **Repeats.** With the plan cache warm the default is 1.8 to 2.7 times slower on the native engines and 4.3 to 6.8
  times on the ordinary engine.
- **A ceiling on planning time** takes the tail away (2.2 s to 0.17 s) and makes repeats worse (planning 57 ms
  instead of 2.7): a search that was stopped is taken up again by every later execution.
- **More search does not pay here.** Exact search is slower than the default at first execution by its planning
  time; on repeats it is slightly better on the larger ordinary arm (5.9 against 6.8 times stock) and much worse
  on the small one (10.9 against 4.3).

## Where the time goes

Queries whose plan no optimizer can change (a scan, a lookup, a count), repeats, 106 thousand statements:

| query | rows | stock, ordinary | branch, ordinary | stock, native | branch, native | stock, adjacency | branch, adjacency |
|---|---|---|---|---|---|---|---|
| `?s ?p ?o` | 106,289 | 35.7 ms | 93.0 ms | 53.2 ms | 58.0 ms | 59.6 ms | 63.6 ms |
| `?a knows ?b` | 57,132 | 17.7 ms | 38.9 ms | 25.7 ms | 28.7 ms | 21.1 ms | 31.2 ms |
| `person1 knows ?b` | 23 | 0.20 ms | 1.39 ms | 2.32 ms | 1.87 ms | 0.77 ms | 2.04 ms |
| `person1 knows ?b . ?b livesIn ?c` | 23 | 0.56 ms | 1.97 ms | 13.1 ms | 4.29 ms | 0.84 ms | 2.32 ms |
| `COUNT` over `?a knows ?b` | 1 | 9.96 ms | 16.4 ms | 2.35 ms | 4.87 ms | 4.23 ms | 1.90 ms |

(The branch's ordinary column is the arm without search; the plan is the same.)

- On the ordinary engine a row costs the branch 2.2 to 2.6 times what it costs stock, whatever the plan. That is
  the evaluator, not the planner.
- On the native engines the two trees are close on these queries: scans within 10 to 50%, lookups between
  faster and 2.7 times slower depending on the arm. The stock native column was measured while a test suite ran
  next to it and its small numbers are noisy (13 ms for a two-pattern lookup). A plan cache hit costs the branch
  1.3 to 1.5 ms of planning path where stock spends 0.5 to 1.
- Planning in the default mode, by phase (median over the held-out queries, `explain`, ordinary / native): search
  8 / 6 ms for 15 units of search work, materialization of the plan 3.9 / 2.9 ms, cache 0.7 / 0.5 ms, and 7 / 4 ms
  outside the planner. Exact search costs 12 to 15 ms for three patterns, 41 to 97 for four, 146 to 606 for five
  and 721 to 936 ms for six (median, processor time of the planning thread).

## What it means for the default

On this workload the branch's planner is not a better default than stock's on any engine or size: it does not
finish more queries, and it charges 20 to 120 ms of planning to queries that stock plans in one. One thing it does
better here: the count on the adjacency engine (1.9 ms against 4.2). The comparison says nothing about the query shapes it does not contain.

What would have to change before the question is worth asking again, in the order the numbers suggest:

1. Planning cost by one to two orders of magnitude: the fixed part (11 ms without search, 2 ms on a cache hit) and
   the price of a unit of search (about half a millisecond in the default mode).
2. A planning allowance that does not follow the incumbent's estimate up to 2 s, and a stopped search that a
   repeat does not have to continue.
3. The per-row cost of the ordinary evaluator on this branch (2.2 to 2.6 times stock's).
4. Then the same campaign on shapes the branch targets (OPTIONAL, paths, aggregates, ORDER BY with LIMIT), on a
   quiet machine, with a real graph.

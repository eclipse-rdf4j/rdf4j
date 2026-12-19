# Keep packed parallel aggregates factorized under OPTIONAL/JOIN and price the plan that actually runs

This ExecPlan is a living document. The sections `Progress`, `Surprises & Discoveries`, `Decision Log`, and `Outcomes & Retrospective` must be kept up to date as work proceeds. It is maintained in accordance with `.agent/PLANS.md` at the repository root.

## Purpose / Big Picture

On a large LMDB store, this query (class histogram with an optional label) takes 0.3 s when the serial packed aggregate runs, and times out after 60 s when the optimizer picks the parallel packed aggregate, which it does by default:

    SELECT ?c (SAMPLE(?l) AS ?label) (COUNT(?s) AS ?n)
    WHERE { ?s a ?c . FILTER(!STRSTARTS(STR(?c), "http://www.w3.org/")) OPTIONAL { ?c rdfs:label ?l } }
    GROUP BY ?c ORDER BY DESC(?n) LIMIT 40

The serial run counts about 622 classes, carrying each class's subject count as a weight. The parallel run instead enumerates every subject (about 500 million rows), probing the OPTIONAL and updating a shared, locked group table once per subject. The cost model cannot see the difference, so parallel looks about 9 times cheaper.

After this change, the parallel planner keeps the same compact, weighted plan the serial planner uses. The cost model prices composite inputs (FILTER, BIND, OPTIONAL and JOIN wrapped around a basic graph pattern) by the number of factors they really process. The parallel planner also stops re-rooting a GROUP BY key onto a variable that is not grouped. You can see it working in new unit tests in `core/sail/lmdb` that fail before and pass after, and by rerunning the query above, which should return the same 40 rows in under a second whether parallel is forced or not.

## Progress

- [x] (2026-12-16 10:05Z) Investigation and design (see Context and Decision Log).
- [x] (2026-12-16 10:10Z) Root `-Pquick` install green (one online fetch for a missing `jelly-rdf4j-sparql` jar).
- [x] (2026-12-16 11:10Z) M1 red tests: OPTIONAL/JOIN demand in the morsel planner.
- [x] (2026-12-16 11:25Z) M1 implementation and green.
- [x] (2026-12-16 11:21Z) M2 red test: projected factor count on a packed plan (compile failure, no `projectedFactors`).
- [x] (2026-12-16 11:30Z) M2 implementation and green.
- [x] (2026-12-16 11:26Z) M3 red tests: composite serial aggregate quote.
- [x] (2026-12-16 11:45Z) M3 implementation; new tests green; one existing assertion shifts (see Surprises).
- [x] (2026-12-16 11:10Z) M4 red test: parallel quote priced from the morsel leaf plan (compile failure, then MEMBERSHIP_TEST assertion).
- [x] (2026-12-16 11:20Z) M4 implementation and green.
- [x] (2026-12-16 11:25Z) M5 red tests: keep a GROUP BY root when splitting (planner, quoteCapacity, end-to-end).
- [x] (2026-12-16 11:40Z) M5 implementation and green.
- [x] (2026-12-16 13:20Z) Targeted test sweep, formatter, copyright check (full-module sweep skipped at the user's request after one accidental run, see Artifacts).

## Surprises & Discoveries

- Observation: `LmdbNativeFactorAlgebra.aggregateQuote` uses the weighted-key price only when the input is an `ExtensionPlan`. Every OPTIONAL input is priced once per logical left row, which explains the serial estimate of 1063 s against the measured 0.3 s.
  Evidence: `LmdbNativeFactorAlgebra.java`, `if (!(input instanceof ExtensionPlan) || SlotPlan.requiresPhysicalCells(input)) return ordinary;`.
- Observation: parallel workers already evaluate their job template through `LmdbNativeFactorAlgebra.open` (`WorkerPlan.projections` in `LmdbNativePackedMorsels.java`). So a weighted root leaf under a `LeftJoinPlan` flows through the factorized join unchanged; M1 needs no runtime change.
- Observation (M3): one existing test (two parameterized invocations) changes outcome with the composite quote; `boundOptionalQuoteUsesWeightedCountsOnlyForAssuredArguments` also diverged at first (right matches were multiplied in) and was fixed by the weight-only rule in the Decision Log. `LmdbNativePackedFtreeTest.packedOptionalReusesIndependentBoundRuns` asserts `GROUP_UPDATE == LmdbNativeCostVectors.rows(left,row,0L)`; the fixture's left pattern has a static estimate of 2 but the graph statistics say 3 subjects, and the factor-based price follows the statistics (3). Left unchanged, reported to the lead.
  Evidence: `expected: <2.0> but was: <3.0>` at `LmdbNativePackedFtreeTest.java:756`.

## Decision Log

- Decision (M3 review): `packedOptionalReusesIndependentBoundRuns` now asserts GROUP_UPDATE equals the observed left factor count (3) instead of the fixture's static rows estimate (2); the price matches the 3 runtime factors, the old assertion relied on a static estimate.
  Date/Author: 2026-12-16 / reviewer.
- Decision (M4): `Capacity.leafPlan` is `PartitionWork.packed` for inputs that are not a patterns-only MultiJoinPlan. `partitionWork` strips `packed` (`withoutPacked`) when it descends into the first pattern of a non-patterns-only MultiJoinPlan, because that plan is not a plan of the spine leaf and would mis-price `compositeQuote`. UNION sums already drop it.
  Date/Author: 2026-12-16 / Claude (M4).
- Decision (M5): `Planner.planForMorsels` takes `pinnedRootMask` and skips re-rooting only in the non-borrow path; the 4-argument overload was removed and its callers updated. `MorselPlan` gains `compactRoots` (>= 0 when a kept GROUP BY root has fewer than `minimumRoots` values); its `rowsPerMorsel` is `min(morselRows, max(1, roots / threads))` (same cap as the weighted case). `PartitionWork.compactDomain` is OR-ed in `plus`; `Job.weighted` now also means compact domain, and the admission checks in `quoteCapacity` and `Session.open` skip the floor for it. `split` and `partitionWork` share the same `planForMorsels(..., groupMask)`, with `groupMask` from `quoteCapacity` groups and `aggregate.groups`.
  Date/Author: 2026-12-16 / Claude (M5).

- Decision (M2): `LmdbNativePackedFtreeQuote.quote` now calls a private `lanes(...)` helper (root lanes plus `expand`) that `projectedFactors` shares. `projectedFactors` computes lanes with no hidden/summary slots, keeps the root, demanded nodes and their ancestors, and multiplies per-parent expansions.
  Date/Author: 2026-12-16 / Claude (M2).
- Decision (M3): the composite path (`compositeQuote`) is used only when the spine contains a FILTER, non-lexical OPTIONAL or JOIN; an Extension-only spine keeps the old weighted-root path unchanged. Every spine operator is charged per projected factor at the demand reaching the leaf (operators never coarsen factors and demand only grows towards the leaf, so that is the finest granularity any operator sees); a right side multiplies the running factor count by its matches (max 1 for OPTIONAL), except when the right side is served by borrowed bound runs and the aggregate is a pure ungrouped COUNT(*), where its matches only add weight. The leaf's own GROUP_UPDATE is dropped from the leaf quote and charged once at the top; the leaf's chunk OPEN is not charged (matches prior composite pricing). DECODED_ROW is charged per final factor.
  Date/Author: 2026-12-16 / Claude (M3).

- Decision: in `LmdbNativeFactorAlgebra.join`, `demand` uses `leftDemand(rightPlan, 0L)` only when replay-safe and keeps the old formula otherwise, so runtime behavior is unchanged. The statistics-only JOIN variant uses a `UnionPlan` of two edges and worked, so no end-to-end-only fallback was needed.
  Date/Author: 2026-12-16 / Claude (M1).

- Decision: scope is options 1 (demand), 2 (composite serial quote) and 3c (keep GROUP BY root) plus honest pricing of re-rooted plans. Group-aligned worker tables, per-worker combiners, runtime overrun fallback, and explain parity are out of scope.
  Rationale: user choice on 2026-12-16; those are larger or riskier and are recorded as follow-ups.
  Date/Author: 2026-12-16 / user + Claude.
- Decision: one helper `LmdbNativeFactorAlgebra.leftDemand` is the single source of truth for what an inner/optional join demands from its left input, used by both the serial factor join and the parallel morsel planner.
  Rationale: the bug came from the two planners disagreeing. Sharing one helper means they cannot drift apart again.
  Date/Author: 2026-12-16 / Claude.
- Decision: no commits during implementation unless the user asks; work stays in the working tree on the current branch.
  Rationale: repository CLAUDE.md forbids committing without an explicit request; this overrides PLANS.md's "commit frequently".
  Date/Author: 2026-12-16 / Claude.

## Outcomes & Retrospective

M4 and M5 done. The parallel aggregate over a composite input is now priced from the plan the workers run, and a GROUP BY root is never re-rooted away: it is split into compact morsels (6 morsels for 6 classes instead of 19). M4 could not show "serial now wins selection": the cost model weights are applied elsewhere, and the re-rooted quote is only guaranteed to be charged (>= re-rooted / workers per feature), so that assertion is made at the quote level. Remaining follow-ups: group-aligned worker tables, runtime overrun fallback, explain parity.

## Context and Orientation

All production code lives in `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/`, all tests in `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/`. Below, paths are relative to those directories.

Terms. A *slot* is an integer index for a query variable in a `RowState` row; a *mask* is a `long` bitset of slots (`1L << slot`), and `-1L` means "every slot / unknown". A `SlotPlan` is a node of the native physical plan: `PatternPlan` (one triple pattern), `MultiJoinPlan` (a basic graph pattern of several children plus filters), `FilterPlan`, `ExtensionPlan` (BIND), `JoinPlan`, `LeftJoinPlan` (OPTIONAL), `UnionPlan`. A *packed f-tree* (`LmdbNativePackedFtree.Plan`) is a factorized evaluation plan for a basic graph pattern. Variables form a tree with a *root* variable. Each root value carries its children as nested lists instead of a flattened cross product. A *factor* is one such group. When a downstream operator does not read a child variable, the child can be left hidden and only its count (the *multiplicity* or *weight*) is carried. This is called *borrowing* a weighted root (`LmdbNativeFactorAlgebra.canBorrowAggregateRoot`, `weightedRootKeys`). A *morsel* is a contiguous range of root values handed to one parallel worker (`LmdbNativePackedMorsels`). *Re-rooting* means choosing a different root variable so that there are enough root values to cut into morsels (`LmdbNativePackedFtree.Planner.planForMorsels`, the block that builds a `splittable` mask and calls `chooseFtree` a second time). A *quote* (`LmdbNativeCostQuote`) is the cost model's price for a strategy, made of `LmdbNativeCostVector` features such as `GROUP_UPDATE`, `INDEX_SEEK`, `BATCH_ROW` and `DECODED_ROW`, each with low, expected and high values.

How the pieces fit. For a GROUP BY over an input plan, the optimizer asks for strategy proposals. `LmdbNativePackedFtree.proposeParallelAggregate` builds the parallel one. It calls `LmdbNativePackedMorsels.quoteCapacity(input,row,groups,aggregates)`, which walks the *left spine* of the input with `partitionWork(plan,row,reads)`. Here `reads` is the mask of variables observed downstream; for an aggregate it starts as `LmdbNativeFactorAlgebra.weightedAggregateReads(groups, aggregates)`. At the leaf, `planForMorsels` either borrows the weighted root (if `canBorrowAggregateRoot` holds) or asks `Planner.planForMorsels` for a plan with at least `max(morselRows()+1, 2*parallelMinRootsPerPartition())` roots, which may re-root. The proposal is priced by `parallelQuote(serialQuote, ...)`, which divides the serial quote by an expected speedup. For composite inputs the serial quote comes from `LmdbNativeFactorAlgebra.aggregateQuote(input,row,groups,aggregates)`. At run time, `LmdbNativePackedMorsels.Session.open` calls `split(plan,row,reads,continuation,jobs)`, which mirrors `partitionWork` and creates the jobs. Workers evaluate each job with `LmdbNativeFactorAlgebra.open`.

The defect. In both `partitionWork` and `split`, the `JoinPlan` and `LeftJoinPlan` branches recurse into the left input with `reads = -1L`. With every variable demanded, `canBorrowAggregateRoot` fails, because it requires that not every produced variable is read. The planner then re-roots `?s a ?c` from `?c` (622 values) onto `?s` (hundreds of millions). The serial factorized join, `LmdbNativeFactorAlgebra.join`, demands only `memoReadMask(right) | right.producedMask()` from its left input (`memoReadMask` is a static method of `LmdbNativeAggregateCompiler`: the slots that fully determine the right side's rows, or `-1L` if unknown). For the example query that is `{?c, ?l}`, so `?s` stays hidden.

Useful existing pieces. `LmdbNativePackedFtreeQuote.quote(plan,row,site,demandedMask,outputRows)` computes per-node *lanes*, the expected number of values at each f-tree node, from root counts (`roots(...)`, also behind `rootCount(plan,row)`) and per-edge fanouts. It charges zero for hidden, borrowable leaf children. `LmdbNativeFactorAlgebra.weightedExtensionReads(extension, reads)` and `FilterPlan.groupedReadMask()` extend a read mask through BIND and FILTER. `PartitionWork.packed` holds the morsel plan that `partitionWork` already built.

Test helpers. `LmdbNativePackedMorselsTest` builds a 128-subject LMDB store in `setUp`. Each subject has `rdf:type ex:Root` and 3–5 `ex:p` literal values in 1..5, among other triples. `setUp` also sets the system properties `rdf4j.lmdb.parallel.threads=4`, `rdf4j.lmdb.packedFtree.parallel.minRootsPerPartition=1` and `LmdbNativePackedMorsels.ROWS_PROPERTY=7`. Use `assertSameBag(query, LmdbNativePackedFtree.AGGREGATE_PARALLEL, null)` to compare a forced strategy against the generic evaluation. Use the counters `LmdbNativePackedMorsels.AGGREGATE_RUNS` and `MORSELS` to prove parallel execution and the morsel count. `assuredCountsQuoteTheCompactRoot` shows how to build a statistics-only row: `LmdbNativeFanOutFactsTest.StatsSource`, `LmdbNativeFactorizedQuoteTest.edge(s, predicate, o, rows)` and `LmdbNativeFactorizedQuoteTest.row(stats)`. It also shows how to call `quoteCapacity` directly, closing `row.memoryScope` afterwards. `boundOptionalQuoteUsesWeightedCountsOnlyForAssuredArguments` shows how to quote a `LeftJoinPlan` via `LmdbNativeFactorAlgebra.aggregateQuote`.

## Plan of Work

Each milestone is test-first: write the smallest failing test, run it and record the failure, then change production code, then rerun it and record the pass. Follow the repository CLAUDE.md rules: never use `-am` or `-q` when running tests, prefer `python3 .codex/skills/mvnf/scripts/mvnf.py`, and give every touched Java file a `// Some portions generated by Claude` line below its header if it lacks an agent signature. Use the narrowest visibility (package-private or private) for every new member.

### Milestone 1: OPTIONAL/JOIN demand in the morsel planner

Goal: the parallel planner keeps the weighted `?c` root for the example query shape. At the end, a quote test and an end-to-end test prove that the OPTIONAL's left input is partitioned over the compact object-key domain, not the subject domain.

Add to `LmdbNativeFactorAlgebra`:

    /** Bindings an inner or optional join observes from its left input, given downstream reads. */
    static long leftDemand(SlotPlan right, long reads)

It returns `-1L` when `reads == -1L` or when `!SlotPlan.encounterOrderReplaySafe(right)`, because `join()` then scalarizes the left input. Otherwise it returns `reads | memoReadMask(right) | right.producedMask()`. A `memoReadMask` of `-1L` naturally yields `-1L`.

In `LmdbNativePackedMorsels.partitionWork` and `split`: in the `JoinPlan` branch, pass `LmdbNativeFactorAlgebra.leftDemand(join.right, reads)` instead of `-1L`. In the `LeftJoinPlan` branch, do the same only when `optional.lexicalSharedSlots == null && optional.lexicalProblemSlots == null`, and keep `-1L` otherwise, because lexical OPTIONALs evaluate in a separate binding frame. In `LmdbNativeFactorAlgebra.join`, compute `demand` through the same helper's non-`-1L` formula (`memoReadMask(rightPlan) | rightPlan.producedMask()`, that is `leftDemand(rightPlan, 0L)` when replay-safe). This keeps runtime behavior identical and the formula in one place.

Tests in `LmdbNativePackedMorselsTest`:

First, a parameterized quote test `optionalAndJoinRightSidesKeepTheWeightedLeftRoot` (variants `optional`, `join`). Use the `StatsSource` setup of `assuredCountsQuoteTheCompactRoot`: predicate 1 with 1,000,000 subjects and 5 object keys, plus a second predicate 2 for the right side, served by adjacency. Build `new LeftJoinPlan(edge(0,1,1,1_000_000D), edge(1,2,2,10D), null, false, null)` or `new JoinPlan(edge(0,1,1,...), <a non-pattern right side reading slot 1 and producing slot 2>)`. For the join variant, a `UnionPlan` of two `edge(1,2,2,...)` patterns works. Use groups `{1}` and aggregates `COUNT(?0)` (via `AggregateSpec.slot("n",0,false,AggKind.COUNT)`) plus a `SAMPLE` over slot 2 (find the `AggregateSpec` factory used elsewhere in tests for SAMPLE, e.g. grep `AggKind.SAMPLE` in the test tree). Assert `capacity.roots() == 5`. If building a statistics-only `UnionPlan` right side proves impractical, the end-to-end JOIN test below is sufficient for the join variant; record that in the Decision Log.

Second, an end-to-end parameterized test `optionalClassHistogramPartitionsTheClassKeys`. In the test body, add data like `skewedPackedMorselsPreserveLexicalOptionalBindings` or the tests that add triples with a fresh connection: for each of the 128 subjects `ex:s{i}`, add `ex:s{i} ex:kind ex:k{i % 6}`; give classes `ex:k0`..`ex:k3` an `ex:classLabel` literal, and `ex:k1` two labels. Await direct adjacency again if the test class does so after extra writes. Query variants:

    SELECT ?c (SAMPLE(?l) AS ?label) (COUNT(?s) AS ?n) WHERE { ?s ex:kind ?c FILTER(!STRSTARTS(STR(?c), "urn:")) OPTIONAL { ?c ex:classLabel ?l } } GROUP BY ?c
    SELECT ?c (COUNT(?s) AS ?n) WHERE { ?s ex:kind ?c OPTIONAL { ?c ex:classLabel ?l } } GROUP BY ?c
    SELECT ?c (COUNT(?s) AS ?n) WHERE { ?s ex:kind ?c { ?c ex:classLabel ?l } UNION { ?c ex:classLabel ?l } } GROUP BY ?c

For SAMPLE, comparing bags with the generic engine may be nondeterministic when a class has two labels. If so, project `(COUNT(?l) AS ?labels)` instead of SAMPLE in the bag-compared variant, and keep one SAMPLE variant that asserts only row count and per-class `?n`. Assert that `AGGREGATE_RUNS` increased and that the `MORSELS` delta is between 2 and 6 (six class keys). Before the fix, expect about 19 morsels (128 subjects / 7 rows per morsel) or a decline.

Acceptance: both tests fail before the change and pass after, and the whole `LmdbNativePackedMorselsTest` class stays green.

### Milestone 2: projected factor count on a packed plan

Goal: one number that says how many factors a downstream operator processes when it reads `demandedMask` from a given packed plan. It must be consistent with the root counts used by admission. At the end, a unit test shows that the serial plan yields about the object-key count and the re-rooted plan yields about the subject count.

In `LmdbNativePackedFtreeQuote`, extract the lane computation that `quote(...)` already performs (root lanes = `min(roots.count, acceptedValues)`, then `expand` per child) into a private helper returning `double[] lanes` indexed by node ordinal. Make `quote` use the helper, with no behavior change; the existing quote tests prove that. Then add:

    /** Expected distinct tuples projected on the root and the demanded nodes; hidden children only add weight. */
    static double projectedFactors(LmdbNativePackedFtree.Plan plan, RowState row, long demandedMask)

Compute it as follows. Take the closure of the root plus every node whose slot is in `demandedMask`, plus all their ancestors. The result is the root lanes multiplied, along each kept branch, by that branch's per-root expansion. In a tree, the lanes of a kept node already include its ancestors' lanes, so the total equals the sum over the root's lanes of the product of independent kept child subtrees. Implement it recursively: `perParent(node) = Π over kept children c of (lanes[c]/lanes[node]) * perParent(c)`, and the result is `lanes[root] * perParent(root)`, guarding divisions by zero. A `demandedMask` of `-1L` keeps all nodes. Return `Double.NaN` if the plan has no root seed statistics.

Test: new class `LmdbNativePackedFtreeProjectedFactorsTest` (new file with the exact repository header and the signature line). Use `StatsSource` with predicate 1, 1,000,000 subjects and 5 object keys, and `LmdbNativeFactorizedQuoteTest.edge(0,1,1,1_000_000D)` wrapped in a `MultiJoinPlan`. Plan it with `Planner.plan(join,row,slots)`, which should root at slot 1, and assert `projectedFactors(plan,row,1L<<1)` is within 5 ± 1. Then plan with `Planner.planForMorsels(join,row,slots,4_000L)`, which should root at slot 0 (assert that), and assert the same demand gives at least 500,000. Look at `LmdbNativePackedFtreeRootUnaryQuoteTest.parallelMorselsChooseASplittableRootOfAMultiEdgeTree` for how to set up a re-rooting statistics source. If a single edge does not re-root (for example, because its seed is not a key seed), use that test's multi-edge setup instead.

### Milestone 3: composite serial aggregate quote

Goal: the serial quote for FILTER/BIND/OPTIONAL/JOIN over a packed leaf charges per projected factor, not per logical row. At the end, the quote for the example shape charges about one group update and one right-side seek per class key.

In `LmdbNativeFactorAlgebra`, add a package-private overload `aggregateQuote(SlotPlan input, RowState row, int[] groups, AggregateSpec[] aggregates, LmdbNativePackedFtree.Plan leafPlan)`. Have the existing four-argument `aggregateQuote` call it with `leafPlan = null`, meaning "plan the leaf serially with `Planner.plan(anchor,row,slotsOf(anchor.producedMask()))`". The algorithm:

1. Start with `reads = weightedAggregateReads(groups, normalizeWeightedCounts(input, aggregates))`.
2. Walk the left spine from the top, recording each operator and the demand at its input. For `ExtensionPlan`, use `weightedExtensionReads`. For `FilterPlan`, use `reads | groupedReadMask()`; a negative mask means fall back. For a non-lexical `LeftJoinPlan` or a `JoinPlan`, use `leftDemand(right, reads)` and record the right side. Stop at a `PatternPlan` (wrap it in a `MultiJoinPlan`) or a `MultiJoinPlan` leaf. Fall back to today's behavior (the existing `ExtensionPlan` path, then `aggregateMorselQuote`) for any other node, for `-1L` demand at a join, or if `SlotPlan.requiresPhysicalCells(input)`.
3. Price the leaf with `LmdbNativePackedFtreeQuote.quote(leaf, row, Site.AGGREGATE, demandAtLeaf, outputRows)`. If it returns null, fall back.
4. For each spine operator, add its per-factor cost multiplied by `projectedFactors(leaf,row,demandAtThatOperator)`. That is: filter, `INTERPRETED_ROW` plus `NativeScalarCosts.forInput`-equivalent per factor; extension, `NativeScalarCosts.copies(copies)` per factor; join/optional right side, the right plan's cost with the left bound, as `LmdbNativeCostVectors.plan(right,row,boundMask)` repeated per factor (mirror the `LeftJoinPlan` case of `LmdbNativeCostVectors.plan`, and the borrowed-run branch of `aggregateMorselQuote` for served right patterns: `INDEX_SEEK` and `BATCH_ROW` per left factor).
5. Add `GROUP_UPDATE` and `DECODED_ROW` per `projectedFactors(leaf,row,reads)` times the right side's expansion factor. For an OPTIONAL, at least one row per left factor survives.
6. Keep the expected values below the existing ordinary quote's high, as the current extension path does with `Math.max(compact.high, ordinary.high)` for high.

Keep the existing `ExtensionPlan`-only weighted path working, either by subsuming it (if all its tests stay green) or by trying the new path only for spines that contain a `FilterPlan`, `LeftJoinPlan` or `JoinPlan`. Record which in the Decision Log.

Tests in `LmdbNativePackedMorselsTest`, next to `boundOptionalQuoteUsesWeightedCountsOnlyForAssuredArguments`. Add `optionalOverCompactRootQuotesPerGroupKey`. Use `StatsSource` with predicate 1, 1,000,000 subjects and 5 object keys, and predicate 2 with a fanout of about 1, both served. Quote `new LeftJoinPlan(edge(0,1,1,1_000_000D), edge(1,2,2,5D), null, false, null)` with groups `{1}`, `COUNT(?0)` and `SAMPLE(?2)`. Assert that the expected `GROUP_UPDATE` is ≤ 50 and the expected `INDEX_SEEK` is ≤ 50; today both are about 1,000,000. Also add a FILTER-wrapped variant (a `FilterPlan` over the edge that reads slot 1). The existing `boundOptionalQuoteUsesWeightedCountsOnlyForAssuredArguments`, `packedQuotePricesOnlyObservedLeafValues` and `assuredCountsQuoteTheCompactRoot` must stay green.

### Milestone 4: price the parallel aggregate from the plan workers run

Goal: when the parallel morsel plan differs from the serial plan (re-rooted), the parallel quote reflects the re-rooted factor count. At the end, a re-rooted composite input can no longer look cheaper than serial merely by dividing the serial price.

In `LmdbNativePackedMorsels.Capacity`, add a component `Plan leafPlan`: the `PartitionWork.packed` from the left-spine leaf, set when the input is not a patterns-only `MultiJoinPlan`, and null for UNION sums (`PartitionWork.plus` drops `packed`). Keep `rootPlan` unchanged. In `LmdbNativePackedFtree.proposeParallelAggregate`, when the input goes through `LmdbNativeFactorAlgebra.aggregateQuote` and `capacity.leafPlan() != null`, call the M3 overload with that plan instead of the four-argument one. Then apply `parallelQuote` as today.

Test: `rerootedCompositeParallelQuoteChargesTheRerootedFactors` in `LmdbNativePackedMorselsTest`. Use a `StatsSource` where the serial root has few keys (5) and the alternative has many (1,000,000). Use a composite input whose left cannot borrow, for example a `FilterPlan` reading slots 0 and 1 over the edge, so the demand includes both endpoints. Set `rdf4j.lmdb.packedFtree.parallel.minRootsPerPartition` high enough (for example 1000, restored after) to force re-rooting. Call `LmdbNativePackedFtree.proposeParallelAggregate(...)`; check its visibility, and if it is private, test through `quoteCapacity` plus the M3 overload, or through an existing package-private entry point. Assert that `capacity.leafPlan().root.slot == 0`, and that the parallel quote's expected `INTERPRETED_ROW` (or `GROUP_UPDATE`) is at least `projectedFactors(rerooted)/workers`. If this M4 test cannot express "re-rooted is now more expensive than serial", say so in Surprises.

### Milestone 5: keep a GROUP BY root when splitting

Goal: never re-root a grouped aggregate away from a root that is a GROUP BY key. Instead, split that root's domain into at least two morsels and let the M3/M4 prices decide whether parallel is worth it.

Change `LmdbNativePackedFtree.Planner.planForMorsels(MultiJoinPlan, RowState, int[], long minimumRoots)` to take an extra `long pinnedRootMask`. When the first `chooseFtree` result's root slot is in the mask, skip the re-root block. Keep a three-argument-compatible overload or update the callers; tests call it directly, so update those calls with `0L`.

In `LmdbNativePackedMorsels`:
- Pass the GROUP BY mask from `quoteCapacity(plan,row,groups,aggregates)` into `partitionWork` (add a parameter `long groupMask`, `0L` for the rows path), and from `Session.open` (where `aggregate.groups` is known) into `split`. Then pass it on to `planForMorsels`.
- When the kept root's count is below `minimumRoots`, mark the `MorselPlan` as `compactDomain`, with `rowsPerMorsel = max(1, roots / configuredThreads())`. Carry the flag in `PartitionWork` (OR in `plus`) and in `Job`.
- Make the admission checks in `quoteCapacity` (`!work.weighted && work.roots / 2D < floor`) and in `Session.open` (`!weighted && roots / 2L < floor`) treat `compactDomain` like `weighted`.

Tests:
- `Planner.planForMorsels(..., minimumRoots, 1L<<groupSlot)` keeps the root (planner unit test next to the M2 test).
- In `LmdbNativePackedMorselsTest`, a quote test: `quoteCapacity` on a two-pattern BGP (`?s ex:kind ?c . ?s ex:p ?x`, built from `edge`s sharing slot 0) with group `{c}` and `SUM(?x)`. It gives `roots()` equal to the class-key count when the floor would otherwise re-root.
- An end-to-end test: `SELECT ?c (SUM(?x) AS ?t) WHERE { ?s ex:kind ?c . ?s ex:p ?x } GROUP BY ?c`, with the M1 data and a floor that forces re-rooting today (for example 16). It returns the same bag as generic, `AGGREGATE_RUNS` increased, and the `MORSELS` delta is ≤ 6.
- `LmdbNativePackedFtreeRootUnaryQuoteTest.parallelMorselsChooseASplittableRootOfAMultiEdgeTree` stays green (no pin).

## Concrete Steps

Working directory: repository root `/Users/hottestad1/Documents/Programming/rdf4j`.

Build all modules into the workspace repository before testing (mvnf also does this). If the sandbox refuses to delete `.zip` test resources during `clean`, run the command outside the sandbox.

    mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick install 2>&1 | tee maven-build.log | tail -5

Run a single test method (red, then green):

    python3 .codex/skills/mvnf/scripts/mvnf.py LmdbNativePackedMorselsTest#optionalClassHistogramPartitionsTheClassKeys --module core/sail/lmdb

The reports are in `core/sail/lmdb/target/surefire-reports/`. Paste 1–30 lines of the failing and passing summaries into Artifacts and Notes for each milestone.

Format and check headers before handoff:

    mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources
    (cd scripts && ./checkCopyrightPresent.sh)

## Validation and Acceptance

Each milestone's new tests fail before its production edit and pass after. At the end, run these classes and expect zero failures: `LmdbNativePackedMorselsTest`, every `LmdbNativePackedFtree*Test`, `LmdbNativePackedParallelAdmissionTest`, `LmdbNativePackedParallelQuoteOwnershipTest`, `LmdbNativePackedReducerParallelQuoteTest`, `LmdbNativeVariantDeclineIdentityTest`, `LmdbNativePackedVariantInventoryTest`, `LmdbNativeWeightedPipelineTest`, `LmdbNativeFactorizedQuoteTest`. Then run the full module with `python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb`. Manual acceptance on the user's server: the Purpose query returns 40 rows identical to forced serial, in under 1 s, with and without forcing the parallel variant.

## Idempotence and Recovery

All edits are additive or local and can be reverted file by file with `git diff`. Tests that set system properties must restore them, as the existing tests do via the `previous` map or `try/finally`. No data migration is involved.

## Artifacts and Notes

M1 red (before production change), `LmdbNativePackedMorselsTest`:

    optionalAndJoinRightSidesKeepTheWeightedLeftRoot(String)[1] and [2]: the right side only reads the class key, so ?s can stay weighted ==> expected: <5.0> but was: <1000000.0>
    optionalClassHistogramPartitionsTheClassKeys[1],[2]: partition the six class keys, not the 128 subjects, got 19 morsels
    optionalClassHistogramPartitionsTheClassKeys[3] (UNION right side): QueryEvaluationException ... 'packedFtreeAggregate(parallel)' could not be forced ... ('insufficient packed root work (estimated roots=4.0, estimated partitions=1.0)')

M1 reviewer addition: a deterministic SAMPLE end-to-end variant (FILTER(?c != ex:k1)) was added by the reviewer; `LmdbNativePackedMorselsTest` ran 72/72 green with it.

M1 green (after): the five new test invocations pass (tests=5, failures=0). Full classes: `LmdbNativePackedMorselsTest` tests=71 failures=0; `LmdbNativeFactorizedQuoteTest` tests=17 failures=0; `LmdbNativeWeightedPipelineTest` tests=42 failures=0.

M2 red: `LmdbNativePackedFtreeProjectedFactorsTest` did not compile (`cannot find symbol: method projectedFactors(Plan,RowState,long)`).
M2 green: `LmdbNativePackedFtreeProjectedFactorsTest` tests=2 failures=0 (serial plan root slot 1 projects 4..6 factors; re-rooted plan root slot 0 projects >= 500000).

M3 red: `LmdbNativePackedMorselsTest.optionalOverCompactRootQuotesPerGroupKey[1],[2]` ==> "one group update per class key, got 1000000.0".
M3 green: both invocations pass. Classes run with the change: LmdbNativePackedMorselsTest (75 tests), all LmdbNativePackedFtree*Test, LmdbNativeFactorizedQuoteTest, LmdbNativeWeightedPlanCountCostTest, NativeAggregateMetadataCostTest, LmdbNativePackedReducerParallelQuoteTest, LmdbNativePackedParallelQuoteOwnershipTest, LmdbNativePackedParallelAdmissionTest, LmdbNativeVariantDeclineIdentityTest, LmdbNativePackedVariantInventoryTest, LmdbNativeWeightedPipelineTest: 342 tests, 2 failures, both `packedOptionalReusesIndependentBoundRuns` (see Surprises).
Full `core/sail/lmdb` module after M3: tests=16143 failures=2 errors=0 skipped=43; the only failures are the two `packedOptionalReusesIndependentBoundRuns` invocations (static estimate 2 vs statistics 3).

M4 red: `LmdbNativePackedMorselsTest.rerootedCompositeParallelQuoteChargesTheRerootedFactors` first did not compile (`cannot find symbol: method leafPlan()`); with `Capacity.leafPlan` added but unused: "parallel MEMBERSHIP_TEST must charge the re-rooted plan's 1000000.0 over 4 workers, got 2.840909090909091" (serial 5, re-rooted 1,000,000).
M4 green: same test passes (tests=1 failures=0).
M5 red: `aPinnedRootIsKeptEvenWhenItHasTooFewValuesToSplit` "[the pinned class-key root must not be re-rooted] expected: 1 but was: 0"; `groupedBasicGraphPatternKeepsTheGroupKeyRoot` "the GROUP BY key stays the root instead of the million subjects ==> expected: <5.0> but was: <1000000.0>"; `groupedBasicGraphPatternPartitionsTheGroupKeys` "partition the six class keys, not the 128 subjects, got 19 morsels".
M5 green: `LmdbNativePackedFtreeProjectedFactorsTest` tests=3 failures=0; the two `LmdbNativePackedMorselsTest` tests pass.

Targeted sweep after M5 (LmdbNativePackedFtree*Test, ...ParallelAdmission, ...ParallelQuoteOwnership, ...ReducerParallelQuote, VariantDecline, PackedVariantInventory, WeightedPipeline, FactorizedQuote, PackedMorselsTest): tests=467 failures=0 errors=0 skipped=107. A full-module run made before the instruction change gave tests=16147 failures=1 (my M4 test, whose premise changed once M5 pinned the GROUP BY key; fixed by grouping on the label slot so the class key is unpinned and still re-rooted). The full-module sweep is not repeated, at the user's request. Formatter and `checkCopyrightPresent.sh` ran clean.
M4 test note: after M5 the M4 test groups by the label slot (slot 2); grouping by the class key would now be pinned and never re-rooted.

## Interfaces and Dependencies

No new dependencies. At the end these package-private members exist:

    // LmdbNativeFactorAlgebra
    static long leftDemand(SlotPlan right, long reads)
    static LmdbNativeCostQuote aggregateQuote(SlotPlan input, RowState row, int[] groups, AggregateSpec[] aggregates, LmdbNativePackedFtree.Plan leafPlan)
    // LmdbNativePackedFtreeQuote
    static double projectedFactors(LmdbNativePackedFtree.Plan plan, RowState row, long demandedMask)
    // LmdbNativePackedFtree.Planner
    static Plan planForMorsels(MultiJoinPlan join, RowState row, int[] slots, long minimumRoots, long pinnedRootMask)
    // LmdbNativePackedMorsels.Capacity gains: Plan leafPlan()

# LMDB query configuration reference

This page describes query controls in the pinned LMDB source. A property is a gate at a particular compile, planning, proposal, bind/open, or memory-admission point; it is not a promise that the named route can serve every shape. Use [routing and hosts](query-routing-and-hosts.md), [strategy families](query-strategy-families.md), [physical access](query-physical-access.md), [joins and factors](query-joins-and-factors.md), [paths](query-paths-and-special-operators.md), [code generation](query-ir-and-codegen.md), and [cost adaptation](query-cost-learning-and-adaptation.md) to understand the surrounding exact fallback. The branch delta catalogued as Q14 exposes query controls and records their consumers; the per-feature property reads are not a promise that every setting is new, dynamically sampled, or consistent across all call sites.

## Per-store accelerator selection

These persisted `LmdbStoreConfig` settings are captured when a store is constructed; restart the repository after changing any of them. All three default to `false`, and JVM runtime properties or legacy tuning values do not enable them:

| Setting | Default | Effect when enabled |
|---|---:|---|
| `nativeEvaluationEnabled` | `false` | Selects `LmdbNativeEvaluationStrategyFactory`. The runtime property `rdf4j.lmdb.nativeQueryEngine.enabled` still controls routing inside that factory, but setting the property alone does not select it. |
| `directAdjacencyEnabled` | `false` | Creates the in-memory adjacency index and enables its startup/commit maintenance. `directAdjacencyMode` and related tuning are dormant while false. |
| `valueOverlayEnabled` | `false` | Creates the compressed value overlay registry and enables its warm-up, mutation, and compaction lifecycle. `rdf4j.lmdb.valueOverlay.*` values tune this feature but do not activate it. |

Set each option explicitly for repositories that should use it, for example `config.setNativeEvaluationEnabled(true)`, `config.setDirectAdjacencyEnabled(true)`, and `config.setValueOverlayEnabled(true)`. This separation allows a deployment to enable each accelerator independently while preserving the ordinary strict/standard query evaluation mode.

### Reusing a saved adjacency index

Eligible persistent format-10 stores with full direct adjacency enabled attempt to save and
reuse an [immutable adjacency checkpoint](storage-adjacency-lifecycle.md#reopening-an-immutable-adjacency-checkpoint)
by default. This leaves the three per-store accelerator defaults above unchanged. To skip
restore and prevent checkpoint writes for all repositories in the JVM, start it with
`-Drdf4j.lmdb.directAdjacency.snapshot.enabled=false`. Existing files stay in place.
The ordinary build policy still applies, including `directAdjacencyBuildOnStart`.

Set these JVM properties before opening the repository.

| Property | Default | Effect |
|---|---:|---|
| `rdf4j.lmdb.directAdjacency.snapshot.enabled` | `true` | Allows checkpoint creation, restore and replay. Only a case-insensitive `true` enables the feature when a value is supplied. |
| `rdf4j.lmdb.directAdjacency.snapshot.lazyVerification` | `true` | Verify eligible mapped bodies and posting sections on first use. Set to false for eager verification. Routing metadata is always checked before use. |
| `rdf4j.lmdb.directAdjacency.snapshot.maxReplayBytes` | `4194304` | Limits the confirmed update log to 4 MiB by default. The range is 0 through 64 MiB. Zero still permits reuse after an unchanged clean close. |
| `rdf4j.lmdb.directAdjacency.snapshot.minIntervalSeconds` | `900` | Minimum wait after a successful restore or a full save attempt before another full save in the same open repository. A refresh also needs an eligible publication. No timer initiates a save. |
| `rdf4j.lmdb.directAdjacency.snapshot.minFreeBytes` | `0` | Minimum free bytes to leave on the output volume. On volumes larger than 200 GiB the effective reserve is at least 10 GiB, even when set to zero. A larger setting takes precedence. Other writers can consume the available space between checks. |

### Snapshot reads during LMDB map growth

The current resize behavior depends on the read path. A map-backed reader whose LMDB snapshot is invalidated by environment growth fails safely with a `SNAPSHOT transaction invalidated` error that asks the caller to retry the transaction after the resize. Repository APIs may wrap that `SailException` in a `RepositoryException`. A query that can be served by a built immutable adjacency view can continue against its original `SNAPSHOT_READ` revision while a fresh query sees committed growth. Adjacency may decline a shape and fall back to mapped reads, so enabling it does not guarantee that every query avoids resize invalidation; callers should keep handling the retryable failure.

## JVM properties and read boundaries

JVM properties are deployment settings; Server and Workbench do not list or mutate them. Configure properties in JVM startup options and inspect the consuming code for defaults and sampling time. Java boolean parsing, exact lowercase `false` checks, and case-insensitive `false` checks remain distinct at their existing call sites.

`nativeQueryEngine.enabled` and `nativeQueryEngine.forceRootGeneric` are captured when an evaluation strategy is constructed. `NativeExecutionContext` snapshots its value-resolution-cache choice for one evaluation. `LmdbRuntimeProperties` retains only internal helpers: `hotCounters` is cached when the helper class initializes, while `adjacencySynopsisEnabled()` samples its property at a query-access boundary. There is no runtime catalog or mutator.

A property change only affects consumers that sample it afterward; it does not re-plan an active query. The per-store accelerator settings above remain separate from these JVM controls. The Workbench strategy selector is per query and appears only for a repository whose effective native engine is enabled; see [query strategies and Workbench](integration-runtime-controls-and-workbench.md).

| Property | Default and parser | Consumer boundary / effect |
|---|---|---|
| rdf4j.lmdb.nativeQueryEngine.forceRootGeneric | false; Boolean.getBoolean. | Captured by LmdbNativeEvaluationStrategy construction; later changes do not change an existing strategy. Selects the generic claim-suppressed root posture. |
| rdf4j.lmdb.nativeQueryEngine.forceInteriorIslands | false; Boolean.getBoolean. | Sampled by the aggregate planner. Forces interior generic island conversion where the compiler has a decline point. |
| rdf4j.lmdb.islands.forceReuseMode | Unset; exact symbolic values REEVALUATE_PER_INPUT or MEMOIZE_BY_KEY affect eligible generic island testing/diagnosis. | Sampled at generic-island open; illegal/noneligible behaviors remain guarded by tuple facts. Production defaults choose the semantics-driven mode. |
| rdf4j.lmdb.nativeLateral.enabled | On unless exact case-insensitive false. | Sampled by planner when considering native LATERAL; otherwise the scope-change subtree falls through to the island path. |
| rdf4j.lmdb.nativeTripleTerms.enabled | On unless exact case-insensitive false. | Sampled at native triple-term compilation/value codec use, in addition to source scan capability. |
| rdf4j.lmdb.nativeFunctions.enabled and nativeFunctions.{strings,dateParts,casts,hashes,rdfTerm}.enabled | Each defaults on; exact case-insensitive false opts out. | Function-registration/capability gate; added families are separately kill-switchable while the core expression set remains available. |
| rdf4j.lmdb.datePart.inlineFastPath.enabled | On unless exact case-insensitive false. | Per date-part registration/fast-path decision. |
| rdf4j.lmdb.computedIntern.rowPath.enabled | On unless exact case-insensitive false. | Captured by planner construction; permits row-path computed BIND values that need evaluation-local runtime IDs. |
| rdf4j.lmdb.customAggregates.native.enabled | On unless exact case-insensitive false. | Sampled while aggregate calls compile; unsupported registry/arity still declines to generic evaluation. |
| rdf4j.lmdb.factor.selection.enabled | On unless exact lowercase false. | Read at factor-row transport construction; controls whether selection state may travel with eligible factor sidecars. |
| rdf4j.lmdb.packedFtree.algebra.enabled | On unless exact lowercase false. | Sampled by structural factor-algebra admission; also requires packed f-tree and factor-row gates. |
| rdf4j.lmdb.generatedKeys.enabled | On unless exact case-insensitive false. | Read when a generated-key plan is activated; this specializes proven duplicate elimination, not arbitrary DISTINCT semantics. |
| rdf4j.lmdb.leftjoin.wellDesignedCheck | true; Java boolean parser. | Sampled at left-join/island planning to decide whether the conservative well-designedness guard is required. |
| rdf4j.lmdb.nativeDecisions.trace | false; Boolean.getBoolean. | Writes every decision record to standard error as it is taken. |
| rdf4j.lmdb.janinoCodegen.debug | false; Boolean.getBoolean. | Debug diagnostics only, read at the relevant failure/report site. |
| rdf4j.lmdb.janinoCodegen.failOnError | false; Java boolean parser. | Read when code generation or instantiation fails. True turns those failures into validation failures; by default the failed shape remains cached and a caller may use its supported interpreter/decline route. Execution-time kernel errors still propagate; strict mode wraps non-control failures as validation errors. This is a strict-validation control, not a production eligibility promise. |
| rdf4j.lmdb.janinoCodegen.dumpDir | Unset; path string. | Read when generated source is dumped after compilation. If set, the codegen service creates the directory and writes generated `.java` diagnostics there; filesystem errors are logged and ignored. |
| rdf4j.lmdb.membership.impl | hash; only exact string off disables membership probing. | Read while an eligible pattern membership probe is constructed. |
| rdf4j.lmdb.wcoj.debugParallel | false; Boolean.getBoolean. | Debug-only parallel leapfrog diagnostics, sampled once when its parallel helper class initializes. |
| rdf4j.lmdb.factorizedRows.keysOnlyRoot.enabled | On unless exact lowercase false. | Sampled when factorized row execution considers the DISTINCT-only keys-root shortcut; absent means enabled, and capability checks still reject unsafe shapes. |
| rdf4j.lmdb.wildcardAdjacencyBatch.enabled | true; Java boolean parser. | Read when the wildcard-adjacency batch proposal is considered; false removes that candidate while preserving other registered routes. |
| rdf4j.lmdb.packedProjectionWindows.enabled | true; Java boolean parser. | Sampled when a packed projection cursor opens. It enables bounded windows for independently demanded packed projections; it does not alter the result semantics. |
| rdf4j.lmdb.janinoCodegen.boundedOrder, `.boundedGroups`, `.countSpecialization` | On unless exact lowercase false. | Sampled while the shape-only kernel IR is built. These gates select bounded top/order/group and small count-guard specializations when their shape predicates pass; disabling them leaves the corresponding general kernel path. |
| rdf4j.lmdb.janinoCodegen.factorPlans, `.factorWindows`, `.factorMarginals` | On unless exact lowercase false. | Sampled during IR/factor projection construction. These gate factor-plan lowering, prefix-local count guards, and reusable weighted factor projections; a setting cannot make an ineligible factor shape eligible. |
| rdf4j.lmdb.janinoCodegen.factorGuardPeeling | false; Boolean.getBoolean. | Opt-in aggregate lowering read when considering selected-factor filter peeling. It only applies to eligible count-only filtered aggregates and also requires factorPlans not be explicitly false. |
| rdf4j.lmdb.janinoCodegen.distinctDeadValueDemotion | true; Java boolean parser. | Sampled during lowering of eligible DISTINCT pipelines. It permits a keys-only enumeration when dead values cannot affect the observable result; false or malformed text disables this rewrite. |
| rdf4j.lmdb.janinoCodegen.weightedComputedGroups | On unless exact lowercase false. | Read during aggregate-lowering admission; permits a bounded weighted COUNT shortcut for supported computed grouped values, with structural checks retaining the ordinary aggregate route otherwise. |

## Numeric memory, batch, sort and compiler settings

Numeric settings are plain JVM system properties. KiB, MiB, and GiB below use powers of 1,024. Values labelled per query or rows are counts, not byte guarantees. System-property changes affect only future read points unless the row says the value is frozen/captured.

For each query-memory limit, a positive byte value takes precedence over the corresponding percentage. Percentages accept decimal values greater than zero and up to 100. An absent or invalid percentage uses the default. The computed limit rounds down to whole bytes with a minimum of one byte.

| Property | Default, units and validation | Read time and practical bound |
|---|---|---|
| rdf4j.lmdb.directAdjacency.mappedPageChargePercent | 15% by default. Specify an integer from 1 through 100. | Captured at store creation. Sets the [adjacency budget charge for verified, pageable checkpoint data](storage-adjacency-lifecycle.md). |
| rdf4j.lmdb.queryMemory.maxBytes | Positive byte override for the process-wide limit. Absent or invalid values use `maxHeapPercent`. | Frozen at first initialization. Process-wide ledger for memory reserved by query operators. |
| rdf4j.lmdb.queryMemory.maxHeapPercent | 70% of `Runtime.maxMemory()`. | Frozen at first initialization. |
| rdf4j.lmdb.queryMemory.perQueryMaxBytes | Positive byte override for the per-query limit, clamped to the effective process-wide limit. Absent or invalid values use `perQueryMaxPercent`. | Frozen at first initialization. Per-query subledger within the process-wide limit. |
| rdf4j.lmdb.queryMemory.perQueryMaxPercent | 75% of the effective process-wide limit, including when that limit is configured in bytes. | Frozen at first initialization. |
| rdf4j.lmdb.runtimeValues.maxBytes | max(16 MiB, min(512 MiB, maxMemory/8)) bytes; explicit value must parse as positive long. | Read when an evaluation first needs to construct its runtime-value budget. A runtime interner refusal is an evaluation error; values do not spill. Nested native roots share the query owner's budget. |
| rdf4j.lmdb.nativeBatch.rows | 16,384 rows; clamped to 1–65,536. nativeBatch.enabled defaults true. | Read when a batch is configured/created. Row arrays scale with slot width × capacity; row count is not a byte ceiling. |
| rdf4j.lmdb.nativeGroup.maxBytes | 64 MiB; values below 4,096 or malformed values throw IllegalArgumentException. | Read when a count-group store is created. It governs that operator's arena/spill-workspace reservation, not runtime Values or all query memory. |
| rdf4j.lmdb.nativeSort.maxBytes | 64 MiB; malformed values use default, configured values are floored at 16 bytes. | Read when a spill-sort store configures itself; the sorter spills bounded packed rows into temporary runs. |
| rdf4j.lmdb.native.fused.maxBytes | 8 MiB by default. | Read into a static budget when LmdbFusedSipFactorizedRuntime initializes; session suballocations share it. |
| rdf4j.lmdb.nodePredicateRoute.maxBytes | 4 MiB; bytes. | Read for route construction. The exact projected-array estimate must fit before build; refusal preserves the global predicate route. |
| rdf4j.lmdb.nodePredicateRoute.minimumSavings | 0.25; modeled-work fraction. | Read with route construction; the estimated route must clear this saving before its extra projected memory/work is admitted. |
| rdf4j.lmdb.janinoCodegen.thresholdRows | 128 rows; maxEntries defaults 512 with a minimum of one. | Threshold is checked at kernel request; entry cap is sampled when a new shape is inserted. One shared process cache stores id-free compiled classes; failed shapes stay cached until eviction. |
| rdf4j.lmdb.janinoCodegen.maxTrackedShapes | 16,384 shape-count entries per tracker; trimmed positive integer. Invalid, overflowing or nonpositive values use the default. | Captured at tracker construction; set at JVM startup and restart the JVM to change existing trackers. IR rows/aggregates share one process-wide tracker and legacy Janino aggregates use another (32,768 retained histories total by default across repositories). Recent-access eviction restarts an evicted count at one. Separate from the 512-entry compiled-class cache and query-memory byte caps. |
| rdf4j.lmdb.nativeSpecialization.thresholdRows | 32,768 rows; maxEntries 128 and maxGeneratedBytes 512 KiB by default. | Read at request/eviction/compile publication. The process LRU keys (slotCount, readMask); a byte or entry refusal uses the interpreter. This uses Java Class-File API hidden classes, not Janino. |
| rdf4j.lmdb.janinoCodegen.vectorSize | 2,048 rows. | KernelRuntime's compiled-kernel batch helper uses its class-level configured size. |
| rdf4j.lmdb.adjacency.dualAccess | True. | Allows eligible lexical postings to serve both candidate enumeration and membership tests for bound IDs. Set to false before opening the store to disable optional directory construction and these bound probes. Memory and coverage checks still apply. |
| rdf4j.lmdb.vector.enabled | False. | Experimental JDK Vector API reductions for dense domain intersections, weighted ID filters and balanced packed posting pairs. Set at JVM startup with `--add-modules=jdk.incubator.vector` on a JDK that includes the module. Each implementation checks a private sample before use. With the module unresolved or an implementation unavailable, the engine runs the scalar path. |
| rdf4j.lmdb.vector.diagnostics | False. | Record process-wide internal counters when a vector path executes. Used in focused routing tests. Enable at startup for diagnostics only. |
| rdf4j.lmdb.packedFtree.vectorRows | 2,048 rows, normalized to the nearest lower power of two after clamping to 64–65,536. | Static physical block width when the packed f-tree class initializes; it scales each active variable's packed vector. |
| rdf4j.lmdb.packedFtree.rootBatchRows | 1,024 rows; clamped at least 64 and at most vector width. | Class initialization; root refill batch, not the capacity of all descendants. |
| rdf4j.lmdb.packedFtree.initialNodeRows | Defaults to vector width; clamped 64–vector width. | Class initialization; initial node-vector allocation size. |
| rdf4j.lmdb.packedFtree.exactOrderVariables | 9 variables, minimum 3. | Class initialization; cutoff for exact f-tree variable-order search before beam use. |
| rdf4j.lmdb.packedFtree.orderBeamWidth | 128 alternatives, minimum 8. | Class initialization; search frontier width, not an operator row cap. |
| rdf4j.lmdb.packedFtree.parallel.minRootsPerPartition | 1,024 roots; positive configured values accepted. | Read at packed grouped-sink partition admission. It is a minimum partition work count. |
| rdf4j.lmdb.packedFtree.parallel.morselRows | Defaults to the packed root-partition threshold (1,024 roots); minimum 1. | Read when packed root morsel ranges are formed; target roots per morsel, not a cap on a worker's packed input state. |
| rdf4j.lmdb.packedFtree.parallel.outputRows | 256 output rows; clamped 1–4,096. | Read when a packed worker session opens. Sets rows per result page; the page arrays are included in a query-memory reservation when row output is used. |
| rdf4j.lmdb.packedFtree.parallel.queuePagesPerWorker | 2 pages; clamped 1–16. | Read when a packed worker session opens. Bounds queued output pages per worker; the reservation scales with workers × pages × page width. |
| rdf4j.lmdb.packedProjectionBuild.maxLanes | 2,048 lanes, valid range 1–65,536; out of range throws. packedProjectionBuild.enabled and .nested.enabled default true. | Read when the builder opens; lane cap bounds staged intermediate construction, not borrowed source storage. The builder is considered only for an admitted single nonterminal spine. |

## Join, membership, path and parallel thresholds

| Property | Default and units | Read point and refusal behavior |
|---|---|---|
| rdf4j.lmdb.nativeHashJoin.minRows / .maxBuildRows | 4,096 estimated/probe rows; 1,048,576 build rows. | Read at hash candidate construction/open. Shape, correlation, key width, and the secondary row cap still apply. |
| rdf4j.lmdb.mergeJoin.minRows / .maxRunRows | 4,096 rows; 16,384 rows per run. | Read when an ordered merge proposal is considered. Requires compatible ordered inputs and bounded runs. |
| rdf4j.lmdb.leftjoin.hash.minProbes / .maxRows | 1,024 probes; 1,000,000 build rows. | Read during OPTIONAL payload-hash admission; source/probe eligibility remains required. |
| rdf4j.lmdb.leftjoin.sweep.maxRows | 1,000,000 rows. | Read for the opt-in single ordered sweep path; over-cap shapes retain another OPTIONAL route. |
| rdf4j.lmdb.markJoin.missThreshold / .maxKeys / .maxSweepRows | 64 misses; 4,000,000 keys; 16,000,000 rows. | Read at mark-join admission. markJoin.enabled defaults false via Boolean.getBoolean; this strategy remains opt-in. |
| rdf4j.lmdb.membership.missThreshold / .maxSize | At least 64 observed probes; 4,000,000 keys. | Runtime build admission for a repeated pattern probe. membership.impl defaults hash; exact off disables this layer. |
| rdf4j.lmdb.adjacencySemijoin.streamMinProbes / .streamMinRejects / .streamMinRejectionPercent | 64 probes; 8 rejects; 12 percent. | Captured into stream-admission settings as the operator is opened; starts the ordered merge-semijoin only after enough observed misses/rejects. |
| rdf4j.lmdb.adjacencySemijoin.streamDenseMinProbes / .streamMinKeyCount | 512 probes; 2,048 keys. | Same admission record; dense ordered domains use a stricter floor. streamKeys defaults on unless case-insensitive false. |
| rdf4j.lmdb.nativePath.targets.maxValues / .memo.maxValues | Targets default 65,536 values; path memo defaults 1,048,576 values (clamped to the factor-tail cap). | Read when a path operation chooses target/memo support; over-budget result retention bypasses the memo/target fast path rather than truncating semantics. |
| rdf4j.lmdb.nativePath.frontier.parallelMin / rdf4j.lmdb.wcoj.parallelMinCandidates | 512 nodes/candidates each. | Read when path frontier or leapfrog parallel expansion is considered. Parallel executor/source/resource checks are separate. |
| rdf4j.lmdb.prefixRun.parallelMinEstimate / rdf4j.lmdb.existsIntersection.parallelMinEstimate | 500,000 estimated rows each. | Read when prefix-run or existence-intersection partitioning is considered. Below the threshold the serial route remains. |
| rdf4j.lmdb.parallel.threads / .maxTasks | Threads default max(1, CPUs - 1), clamped 0–64; maxTasks defaults CPUs + 1, clamped 1–65. | Read per worker admission. The actual pool is process-wide, fixed at 65 daemon workers with a 65-entry queue; per-query grants are also bounded by a task reservation. |
| rdf4j.lmdb.parallel.rangePartition.factor | 4, clamped 1–16. | Read when computing over-partition target; target is also capped by 64 and by one partition per 4,096 estimated rows. |
| rdf4j.lmdb.parallel.minWorkEstimate | 2,048 native work units; finite nonnegative configured values accepted. | Read at parallel proposal admission; admission only lets the strategy compete—the startup-cost price and arbiter may still choose serial. |
| rdf4j.lmdb.parallel.startupWork | 12,500 native work units; finite nonnegative configured values accepted. | Read when parallel strategy work is priced. This is a modeled intercept, not a latency measurement. |

Packed factor rows/tree sizing and property-path gates have additional exact
semantics in [joins and factors](query-joins-and-factors.md) and
[paths](query-paths-and-special-operators.md). `chunkPipeline` is not a
standalone arbitration candidate, but `factorizedRows` can use
`LmdbNativeChunkPipeline.tryOpenPrefix` as an internal prefix route when its
shape permits. `chunkPipeline.enabled` gates that route. In the normal
ordered-root pipeline, `merge.enabled` and `sip.enabled` separately enable
merge walks and sideways-information-passing optimizations; neither is required
for the prefix route itself. `externalRoot.experimental` gates the
worker-supplied-root path, whose implementation deliberately omits merge walks
and SIP because workers do not share one globally ordered root stream. These
switches do not make `chunkPipeline` independently forceable.

## Cost learning

| Property | Default and meaning |
|---|---|
| rdf4j.lmdb.advisoryLearner.enabled | false; Boolean.getBoolean, read at each decision. Turns on the [advisory learner](query-cost-learning-and-adaptation.md), which narrows prices inside their quoted intervals and writes `native-advisory-learner.tsv` when the store closes. |
| rdf4j.lmdb.adaptiveProbe.bufferRows | 4,096 rows; malformed or non-positive values use the default. The rows a cancellable kernel may buffer before it trips its capacity. |

## Defaults that are easy to mistake for fallback promises

- A feature defaulting on still requires shape recognition, source capabilities, current generation, memory admission, and successful bind/open. A disabled specialist usually returns to its ordinary native or generic route; it does not mean the query becomes unsupported.
- The Java boolean parser accepts true, not on. The unlessFalse parser has the opposite polarity: almost every value except exact lowercase false enables it. Do not copy a property's parser from a similarly named neighbor.
- A candidate can be selected and later decline before producing output; only a registered alternative is then available. After a result has escaped, errors/cancellation close and fail the chosen route rather than replaying the whole query.
- Numeric row/value caps and process-level cache entry counts are cardinality limits. They do not prove a Java-heap byte bound unless a documented reservation is charged. See [memory](query-memory-and-result-lifecycle.md) and [cache ownership](query-plan-caches-and-invalidation.md).
- Construction, on-disk layout, store path and capacity settings require their documented initialization or migration procedure. Neither Server nor Workbench changes JVM properties or rebuilds an active store.

## Source and configuration test map

[LmdbRuntimePropertiesTest](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbRuntimePropertiesTest.java) covers cached hot-counter reads, live adjacency synopsis reads, and selected consumer defaults; it does not establish agreement for every engine property. [LmdbNativeAdvisoryLearnerTest](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeAdvisoryLearnerTest.java) covers the learner toggle and what it writes. Direct per-feature gate tests are linked in their family guides and [query test map](query-test-map.md). These links identify source contracts, not current pass evidence.

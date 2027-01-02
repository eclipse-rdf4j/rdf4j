# LMDB query IR and code generation

This guide separates three mechanisms that are easy to conflate: compiling a logical/native plan to kernel IR, emitting and caching Janino whole-stage kernels, and the later Java Class-File-API specialization for one hot batch filter. They have different admission points, keys, lifetimes, and fallbacks. The branch delta catalogued as Q7 covers native query IR, Janino emission, and batch specialization; Java/SPARQL semantics and generic fallback remain the correctness baseline, and the mechanisms below are not claims of measured speedup.

## From slot plan to a shape-only kernel

[`LmdbNativeKernelLowering`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelLowering.java) performs recognition over an already compiled slot plan. It does not open the data source or reserve execution resources. On success it returns an [`LmdbNativeKernelIr.Kernel`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelIr.java) and a separate `LmdbNativeKernelBindings` descriptor. Unsupported structure declines at this layer; whether the shape is accepted by a row/aggregate route and whether it actually opens are later decisions.

The IR uses integer column positions and symbolic constant/entry/column operands. It describes a pipeline of operators such as source enumeration, probes, filters, joins, UNION, EXISTS, path expansion, BIND hooks, output modifiers, and a row or aggregate terminal. `NULL_ID` is the unbound sentinel; dictionary identifiers remain encoded longs until a hook or final value consumer needs an RDF value. Node requirements summarize source views and hook/semantic needs so the bind stage can decide whether a concrete plan can run against the current snapshot.

The canonical `shapeKey()` describes the generated program, not store contents. It must not contain store ids or plan-local synthetic ids. Those inputs—source views, constants, entry bindings, domains, hooks, cancellation and aggregate state—arrive through `KernelContext` at bind time. This is what makes the compiled-class cache process-wide and shareable across stores without confusing their id spaces. Shape-affecting choices belong in the key; source-specific values do not.

Lowering supports multiple exact tiers instead of requiring every filter to become an id-only instruction. Depending on the route, a predicate can be an id-inline operation, a small hook callback, or an aggregate residual hook over a scratch row. A rejected filter lowering does not by itself reject a whole kernel; unsupported pipeline structure, exceeded slot/table limits, missing semantic evidence, or an unsatisfied binding requirement can. See the detailed gates in [`LmdbNativeKernelLowering`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelLowering.java) and the source map in [`query-test-map.md`](query-test-map.md).

## Scalar instructions and counted runs

A pure filter carries its operation and register arguments in the kernel shape. Each worker binds the pinned evaluator and its codec. For small closed combinations of `BOUND` and variable `sameTerm`, the interpreter runs a Boolean fragment and Janino emits the equivalent guarded Java. A recording filter can receive the final outcome without evaluating the expression again. Text, metadata, calendar and general expression operations still use their typed evaluators. Opaque or effectful expressions keep their original row protocol. A term-kind proof that can only report unknown contributes no instruction. An informative child of a partial proof still matters. Early rejection cannot skip an earlier unresolved callback.

A global `COUNT(*)` may carry the size of a visible adjacency run through an independent continuation. For example, six incoming links and six matching objects at the same key contribute 36 solutions. A left join with no matches contributes its input weight. An independent OPTIONAL arm with matches sums their weights before the continuation. An existence test still asks for a single witness. MINUS retains the shared-binding test established by lowering. Weights are multiplied with overflow checks when a solution contributes. A rejected prefix cannot overflow the final count.

The analysis checks which columns later operations read in each arm, including lexical compatibility tests. It retains the original traversal for observed payloads, unproved effects, grouping and distinct inputs. Wildcard pair counts use a separate terminal rule that also checks grouping columns and each counted argument. Projection schedules and parallel range ownership must agree with any folded runs.

Both tiers check whether a register written during one iteration can be read on the next before it is assigned again. For example, a probe can supply the value used by an earlier filter on the next row. Such counts keep serial row order and the individual register writes, including at the last probe. A register assigned unconditionally before use can still participate in a counted run.

For an unordered materialized row kernel, the generated sink can finish when enough rows survive duplicate elimination to cover both offset and limit. It unwinds open cursors and propagates cleanup failures. A zero limit requests no input. Ordered queries retain the ordering step and resumable row kernels retain their own continuation protocol.

## Janino whole-stage route

[`LmdbNativeKernelEmitter`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelEmitter.java) turns a well-formed IR tree into one Java class implementing `JaninoKernel`. Pipeline nodes become small methods with nested loops and continuation calls; register columns are primitive `long` fields, and shared structures/value semantics use `KernelRuntime` and `KernelHooks`. This fuses the represented pipeline in one generated class, but does not mean every query operator or surrounding root modifier is in that class.

[`LmdbNativeJaninoCodegen`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeJaninoCodegen.java) admits compilation when `rdf4j.lmdb.janinoCodegen.enabled` is true (default) and the observed-row count reaches `rdf4j.lmdb.janinoCodegen.thresholdRows` (default 128). The first request records a shape entry and submits the source compilation to one process-wide daemon compiler by default. The compiled constructor/class is cached by canonical shape key in a process-wide access-ordered cache (`rdf4j.lmdb.janinoCodegen.maxEntries`, default maximum 512 entries); each cursor/open instantiates a kernel and binds the current context. `rdf4j.lmdb.janinoCodegen.synchronous=true` changes compilation to the requesting thread and waits for the result. It is a validation/debug mode with different request latency behavior, not a runtime speed claim.

Compilation-admission open counts have their own bounded histories in [`LmdbNativeShapeCounter`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeShapeCounter.java). `rdf4j.lmdb.janinoCodegen.maxTrackedShapes` defaults to 16,384 entries **per tracker**. There are two process-wide trackers: IR row and aggregate routes share one, and the legacy Janino aggregate route owns the other, for at most 32,768 retained shape histories by default across repositories. Recent accesses preserve active count history while cold entries are evicted individually; an evicted shape restarts at one, potentially delaying compilation without changing query results. This entry count is separate from both the 512 compiled-class cache limit and query-memory byte reservations. The positive integer setting is trimmed and captured when each tracker is constructed; absent, malformed, overflowing, zero or negative values use 16,384 rather than enabling unbounded storage. Set it at JVM startup and restart the JVM to change both existing trackers.

If a compile is pending, disabled, under threshold, fails, or cannot be instantiated, `kernel()` may return `null`. The native execution caller can then use the IR interpreter if its route and shape support it, otherwise it can decline to a remaining strategy. Normal compile failure is remembered in the cache to avoid repeated compilation attempts for one shape; `rdf4j.lmdb.janinoCodegen.failOnError=true` turns compile/instantiation failures into validation errors rather than ordinary decline. `rdf4j.lmdb.janinoCodegen.dumpDir` optionally writes generated source for diagnosis. The exact reason is available through the lowering/explanation path; a null is not evidence that the shape was semantically unsupported.

The interpreter implements the same `JaninoKernel` bind/fill contract by walking the IR. `kernelInterpreter.enabled` defaults true; `kernelInterpreter.warmup` also defaults true and allows an interpreter route to serve when Janino is pending or unavailable. Interpreter support is explicit: unsupported node kinds, `PARTITIONED_GROUPS` aggregate state, non-pull-safe resumable producers, or unsupported terminals decline. For unordered resumable row pipelines the interpreter can pull on downstream demand; blocking ORDER BY remains materialized. The interpreter is not an all-query generic evaluator and it does not make an unsupported IR shape eligible.

### Unicode masks in incoming scans

For a pure filter on an incoming object, the planner can derive required features from a constant
needle. For example, `CONTAINS(STR(?o), "AЖ߆")` requires both ordered pairs `AЖ` and `Ж߆`.
The first pair can be common while the second rules out an entire shard. A dot in a supported
regex breaks the pair sequence. An expression that changes the text needs its own proof.

1. Test the shard's high-byte and scalar masks for eligible code points, then its 16 KiB
   mask of adjacent pairs when available. A miss skips at most the remainder of the shard.
2. On surviving 64-page groups, check the 256-byte scalar hash and the applicable band
   summaries. The pair mask belongs to the shard. Group boundaries can move after a fold,
   so shared spans must respect both original and current boundaries.
3. Within a surviving group, inspect page bands and the slices whose band layout is known.
   A missing bit rejects only the extent for which the index has complete evidence.
   A hit can be a hash collision or involve different strings. Surviving rows still need
   the original filter unless an independent exact membership proof is available.

The probe stores distinct scalar and ordered-pair hashes once. Scalar bands start at U+0400.
Pairs can include ASCII. For eligible generated incoming projections Janino embeds up to
64 probe words per site. It combines bits that share a word and tests them with constant
offsets and masks. The query worker checks the ordered probe words and expression shape
before accepting the generated test. The generated class borrows arrays for the duration
of the call. Snapshot identity, dictionary IDs and exact matchers stay with the worker.
Larger probes can still use the shared page program.

For a positive `FILTER`, an absent branch of `AND` rejects that span. Both branches of
`OR` must prove absence, so the second branch only needs to check the prefix rejected
by the first. These rules also preserve errors that would prevent a row passing a filter.
They cannot establish the projected Boolean value or justify complementing a candidate set.

## Separately gated lowering seams

The following controls are read at lowering/strategy boundaries. Defaults are from the current source, not a claim that every seam is used by every query.

| Property | Default | What the gate controls |
|---|---:|---|
| `rdf4j.lmdb.janinoCodegen.scanSources` | true | Lets supported source nodes lower to direct LMDB scan cursors when the needed adjacency view is unavailable. A failed adjacency bind may otherwise retry lowering with scan preference. |
| `rdf4j.lmdb.janinoCodegen.unionSources` | true | Allows a `UnionPlan` operand in the kernel IR. Cost arbitration and exact structural admission still apply. |
| `rdf4j.lmdb.janinoCodegen.planBridge` | false | Allows the total-coverage `PlanRows` bridge for a native slot plan that direct IR lowering cannot express. It is a separate route and not proof that arbitrary generic algebra is lowered. |
| `rdf4j.lmdb.janinoCodegen.hashJoin` | true | Allows the supported two-pattern hash build/probe IR shape when the shared native hash-join cost gate favors it. |
| `rdf4j.lmdb.janinoCodegen.wcoj` | true | Allows supported simple-cycle intersection nodes. This is a specific IR admission gate, distinct from general WCOJ planning. |
| `rdf4j.lmdb.janinoCodegen.rowExists` | true | Allows sticky row-rung EXISTS filters to lower as in-kernel witnesses; refused shapes retain the residual filter tier. |
| `rdf4j.lmdb.janinoCodegen.aggResidual` | true | Keeps supported aggregate producer filters in-kernel through the residual hook tier rather than declining the aggregate kernel. |
| `rdf4j.lmdb.janinoCodegen.bindHooks` | true | Allows computed BIND lowering only for expressions already admitted by the supported expression compiler. |
| `rdf4j.lmdb.janinoCodegen.contextColumns` | true | Allows context-bearing patterns to bind through a context column where source/layout checks pass. |
| `rdf4j.lmdb.janinoCodegen.outputMods` | true | Allows supported ORDER/LIMIT/OFFSET consumer modifiers to be represented by the kernel terminal. The ordinary sort/slice path remains when it declines. |
| `rdf4j.lmdb.janinoCodegen.mixedBinding` | true | Retries binding with only unavailable adjacency-pattern sites routed through scans instead of an all-or-nothing source retry. |
| `rdf4j.lmdb.janinoCodegen.distinctNumericAggregates` | true | Generates membership state for numeric DISTINCT aggregation while exact RDF numeric arithmetic remains in hooks. |
| `rdf4j.lmdb.janinoCodegen.wildcardPredicates` | false | Allows the compiled wildcard-predicate emitter; an eligible IR interpreter can remain available when off. |
| `rdf4j.lmdb.janinoCodegen.synchronous` | false | Compiles on the requesting thread and waits instead of using deferred compile. |

Other gates such as bounded groups/order, count specialization, factor plans/marginals/windows, weighted computed groups, vector tail, resumability, probe-close seek and node-predicate lowering are shape- or route-specific. The authoritative exhaustive controls and parsers are in [`query-configuration.md`](query-configuration.md); don’t infer an active route from a switch alone.

## Batch filter specialization is not Janino

[`LmdbNativeSpecialization`](../../../core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeSpecialization.java) handles a narrower operation: a batch filter whose read slots are proven. It first runs the ordinary Java filter. Once the observed-row threshold is reached (default 32,768), one daemon compiler may define a hidden class with the Java 25 Class-File API. That class copies only the filter's read-mask slots into `RowState`, recomputes the bound mask, applies the unchanged filter, and compacts the selection vector. A query can pick up an available specialized kernel at a later batch boundary; existing running code is not rewritten mid-batch.

Its process-wide LRU key is `(slotCount, normalizedReadMask)`, while the filter is supplied at call time, so generated classes are independent of store and id-space. Current defaults cap the cache at 128 entries and 512 KiB of generated byte arrays; oversized or failed compilation is rejected and leaves the interpreted batch filter in place. This is distinct from whole-stage IR lowering, has a different threshold/cache/key, and says nothing about HotSpot JIT compilation.

## Resource and failure boundaries

IR recognition is source-independent. Binding attaches snapshot/source resources and query hooks; execution closes the scanner/cursor or aggregate scope that owns them. Janino cache entries retain compiled classes; per-open kernel instances retain their bound references only for that execution. Batch-specialization entries retain shape-only hidden kernels. Query row/factor buffers are not automatically covered by these class-cache limits—see [query memory and result lifecycle](query-memory-and-result-lifecycle.md).

A lowering decline or unavailable codegen tier is before output, so the dispatch may try an interpreter or another strategy where registered. After rows have escaped, a runtime exception/cancel must propagate with cleanup; switching to a second evaluator could duplicate or omit rows. The failure boundary is described by [strategy arbitration](query-arbitration-and-explanation.md).

## Illustrative route example (source-only)

For an eligible two-pattern join followed by a filter, slot compilation can recognize the producer/filter shape, lowering can build `Probe`/`HashBuild`/`HashProbe` and filter nodes, and the generated/interpreted kernel can read primitive ids and call hooks only where its IR requires RDF-level semantics. If the shape is below the Janino row threshold, the interpreter may be used while compilation is pending; if lowering or interpreter support declines, another row candidate remains available. This is a source-only control-flow sketch; actual route selection depends on the query shape and compiler support.

Representative source contracts: [`LmdbNativeKernelLoweringTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelLoweringTest.java), [`LmdbNativeKernelIrEmitterTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelIrEmitterTest.java), [`LmdbNativeKernelInterpreterParityTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelInterpreterParityTest.java), [`LmdbNativeKernelInterpreterRowParityTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelInterpreterRowParityTest.java), [`LmdbNativeKernelInterpreterWarmupTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeKernelInterpreterWarmupTest.java), [`LmdbNativeSpecializationTest`](../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/LmdbNativeSpecializationTest.java), and [`LmdbNativeKernelAdversarialDeclineTest`](../../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbNativeKernelAdversarialDeclineTest.java). These links identify source contracts, not current pass evidence.

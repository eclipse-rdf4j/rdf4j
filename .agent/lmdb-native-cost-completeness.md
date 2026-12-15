# Complete LMDB native strategy cost models

This ExecPlan follows `.agent/PLANS.md` and records the task begun on 14 December 2026.

## Purpose / Big Picture

Choose native execution strategies using the work their selected implementations actually perform. Keep proven minimum/maximum work separate from sampled expectations. Price storage access, scalar expressions, build and replay lifetimes, first-result startup, batching, and parallel coordination consistently. A useful estimate may remain uncertain; uncertainty must never become proof of zero work or an invented finite ceiling.

Publish every independent fix as a separate commit on `HASMAC-AS/rdf4j`, branch `GH-0000-lmdb-native-cost-model-completeness`, and update its remote ref immediately after each commit. Do not publish a PR or contact reviewers. No coauthor or assistance trailers are added.

## Base and Integration

The audit began at `457c85e402b102e13c3cd2fa50445878acab9324`, then integrated updated HASMAC main `bbf6e0847c0c2cf3dc9deb718a0031aecf7776f4`. The merge is `4c41bc0ae408bcd684685b9377f9cde544ca4b4e`. Final source and cumulative patch are to be delivered against the updated main commit, so unrelated upstream changes are excluded from the diff. The performance baseline was also refreshed on that exact main commit.

## Progress

- [x] Read repository instructions, inventory strategy entry points and assign three independent audits.
- [x] Build the original tree with tests compiled; preserve failing-before evidence for confirmed defects.
- [x] Repair numerical advice, metadata validation, physical pattern access, scalar work and binding scopes.
- [x] Repair replay lifetimes, blocking phases, parallel work, aggregate populations, paths and ordered admission.
- [x] Integrate updated fork main and compile all dependencies and 1,362 LMDB test source files.
- [x] Model the newly merged OPTIONAL condition-check operator, including native callbacks and eager RHS work.
- [x] Repair hash quote bounds, filtered fallback work, whole probe pages and raw build page read-ahead.
- [x] Repair delegated LATERAL kernel bodies and startup; validate 56 adjacent tests.
- [x] Complete cross-operator cache ownership, hybrid batch LATERAL and full hash-admission comparisons.
- [x] Preserve selected bushy batch phases, grouped physical publication, parallel source setup and ordered wrapper frames.
- [x] Complete weighted PlanRows packed/merge/grouped-hash/native recipes and merge-adapter refusal bounds.
- [x] Refresh the obsolete forced-batch DISTINCT fixture without changing result or consumer assertions.
- [x] Finish all three independent audit queues with no remaining confirmed defect.
- [x] Clean compilation passed (693 main and 1,378 test sources); combined model suite passed (1,313 tests, one opt-in skip); result parity passed (183 tests).
- [x] Stopped the final benchmark at the user's explicit delivery request; no completed after-performance comparison is claimed.
- [x] All functional changes published; deliver the final source tree, cumulative patch and completed validation evidence.

## Context and Orientation

Code and matching tests are in `core/sail/lmdb/src/{main,test}/java/org/eclipse/rdf4j/sail/lmdb/evaluation`. `LmdbNativeCostVector` stores physical feature counts with low/expected/high values. `LmdbNativeCostQuote` separates startup, streaming and independently buffered phases. `LmdbNativePlanExecutionProfile` describes the execution tier and lifetime of each operator. Specialized proposals use `LmdbNativeStrategyProposal`; `LmdbNativeSelector` prices and ranks admitted candidates through `LmdbNativeStaticPrior`. `LmdbNativeWork.planning` and `expectedWork` are heuristic channels and must not be used as hard proofs.

A lexical occurrence can own its own evaluation cache. A keyed subquery index can instead survive individual cursor closes within one execution attempt. A parallel root window can require a fresh private hash build. These are different repetition counts, even when the logical algebra looks similar.

## Completed Corrections

### Physical inputs and proof strength

Pattern costs now use physical source populations for ceilings rather than average fanout. Binding masks distinguish available slots from slots guaranteed to be bound. Nullable masks retain alternative access paths, and hypothetical bindings do not borrow unrelated live values. Forced sources, contexts, multiple source positions, retained ranges, known-empty proofs and node adjacency directory work have explicit treatment. Negative or overflowing composite, packed-tree and aggregate metadata is unavailable evidence, not an exact empty domain.

### Scalar expressions and binding scopes

FILTER dispatch and typed scalar expression work are charged at their actual placement depth. Aggregate filters, folded tails, EXISTS/witness bodies and delegated native operators retain their callbacks. LATERAL quotations use its lexical input frame and a read-only costing view. OPTIONAL problem bindings and retries, independent/shared MINUS frames, alias selection and entry-compatibility wrappers follow the same visibility rules as execution. Pricing never evaluates effectful user functions to infer their cost or truth value.

### Cache, replay and blocking work

Generic islands are repeated or replayed according to their real contract. Keyed subquery probes, generic index builds, lookup/replay alternatives and wrapped cache lifetimes are separate. Alias memo quotes include key lookup, capture, replay and possible adaptive-sweep work. Native drains retain their trigger and required first-result work. Ordered union quotes retain both initial heads, copied rows and merge work. Opaque aggregate PlanRows producers keep their native body quote instead of disappearing behind a failed physical-plan description.

### Joins and execution phases

Merge joins separate two input scans, run buffering, lookahead, oversized-run rescans, joined output and post-join filters. Hash quotes keep sampled build/probe/output means separate from source-backed physical ceilings, retain refused-build fallback work, and distinguish full build startup from whole producer pages. Raw pattern pages can be read before an insertion cap refuses a build; residual index seeks and source records follow that page, while insertion and binding stop at the cap. The selected implementation's setup, scalar placement and source access must enter the admission comparison as well as its displayed quote.

### Parallel and specialized aggregation

Worker traversal is separated from coordinator reduction. Worker partials, independent source positioning, key/window startup and private hash-build replay are counted. Unknown skew retains full serial ceilings. Parallel slowdown expectations remain finite and inside their intervals. Aggregate group populations use valid domains, group ordering uses emitted groups, complete ranges avoid nonexistent partial-hash charges, and weighted PlanRows COUNT retains its chunk and fallback contracts. Plain adjacency count joins, folded tails, DISTINCT execution tiers and compiler fallbacks have explicit physical quotes.

The weighted PlanRows handoff now preserves the actual merge, grouped hash or native chain when packed borrowing is disabled. Actual cursor witnesses distinguish 5,000 grouped physical updates from 10,000 logical outputs, and retain all source/build work before the first global aggregate result. A merge adapter can refuse its memory reservation before source opening; the cost envelope takes minimum floors and maximum ceilings across merge/native alternatives while retaining the expected merge work. The apparent packed-to-hash opening fallback was rejected as unreachable for the admitted two-pattern COUNT shape and has a passing no-adjacency packed-opener control.

### Paths and ordered admission

Optimized paths price seed enumeration and traversal independently from returned endpoints. General paths retain eager traversal, and zero-length membership includes uncovered ranges. Fixed endpoints and lexical masks affect row expectations without inventing finite reachability proofs. Ordered kernels use their actual execution tier, startup and sliced output; disabled, correlated or non-resumable strategies are declined before ranking. Proven empty output does not acquire phantom publication work under slicing.

### Advisory learning

Advice arithmetic saturates instead of overflowing into unusable values. Persisted invalid evidence is rejected. Learned access keys include the actual source route and lexical scope. Advice stays inside physical bounds and never upgrades an estimate into a proof.

## Research and Design Decisions

The accounting follows two useful precedents without changing RDF4J's fitted coefficients:

- PostgreSQL separates startup, total execution and rescan costs; this supports distinguishing full build work, per-open probes and retained materialization. Source: https://doxygen.postgresql.org/costsize_8c_source.html
- PostgreSQL's JIT decision is sensitive to estimated work, supporting explicit compilation/fallback charges rather than relabeling all child work as generated. Source: https://www.postgresql.org/docs/current/jit-decision.html
- Morsel-driven execution separates worker-local work from coordination and partition ownership. This informed the treatment of private builds per root window and serial coordinator work. Source: https://db.in.tum.de/~leis/papers/morsels.pdf

Reuse the existing feature vocabulary and native primitives. Add no public API, dependency or source scan just to estimate a plan. Preserve calibrated prices; correct counts, lifetimes and bounds first. Bound optional metadata enumeration (for example the exact VALUES memo-key estimate) and use uncertainty when evidence is unavailable.

## Surprises & Discoveries

Several old hash fixtures stopped admitting hash after source setup was correctly priced. Their smaller-first indexed chains were actually cheaper than repeated private builds. Revised fixtures prove that refusal, then use real data and a genuinely competitive physical order to test the hash path. They preserve exact result bags, cursor ownership, complete builds and page/read-ahead bounds.

The updated main introduced `OptionalConditionCheckPlan`. Its native cursor preserves every driver row, probes only the first RHS witness and may run effectful conditions. It cannot be priced as an arbitrary whole-store sweep or as generated child execution. Actual cursor counters exposed the missing model.

A branch can be algebraically simple while physically delegated. LATERAL VALUES through PlanRows still executes ValuesCursor/LateralCursor. The quote must retain native dispatch and any blocking native child before pricing the generated result adapter.

Offline dependency resolution uses the existing `workspace-central` cache identity. Temporary worktrees isolate auditor edits. The root alone stages, commits and publishes, and no other Maven job runs during benchmark measurement.

## Validation and Acceptance

Focused tests first establish physical behavior or explicit metadata contracts and fail against the old quote. Adjacent tests then check preservation of existing semantics. Tests include exact result bags, source/cursor counts, first-output work, scalar callbacks, distinct physical versus logical multiplicity, and refusal/fallback behavior.

The first broad pass ran 1,071 tests and exposed fixture and model issues that were resolved individually. The current-main pass ran 1,100 tests with one obsolete ORDER admission expectation, since corrected and independently validated. A later integration pass ran 1,194 tests with eight forced-batch errors confined to the old fused DISTINCT fixture; its corrected real residual-scan source passed all 29 cases. The initial six-suite result-parity run passed 105 tests; final validation repeats it on the completed merged tree and includes the new-main scope and real parallel/ranked execution cases.

The current-main benchmark passed with a generic LMDB result-bag oracle. It uses 3,000 people, five interleaved measurements per admitted strategy, a shared one-second warmup per query, four workers and `spoc,posc` indexes with adjacency. These are short synthetic comparisons of strategy regret, not a claim about production latency or universal optimality. Final timings and validation counts will be recorded after the remaining fixes.

## Concrete Reproduction

Use the repository's JDK 25 toolchain and cached Maven dependencies. The local helper `cost-evidence/setup/run-maven.sh` sets the toolchain, uses offline `workspace-central` settings, and limits Maven to four active processors. Fast iterations run one LMDB module with `-Dmaven.compiler.useIncrementalCompilation=false`, a named test selection, `-DforkCount=1` and a 2 GiB test heap. The final gate must clean and compile every LMDB production and test source before running the selected suites.

The broad model selection is `*Cost*Test,*Quote*Test,*WorkTest,*PlanExecutionProfileTest,*Selector*Test,*StrategyProposalTest,*AdvisoryLearner*Test,*AccessFactsTest`, plus explicit bushy-profile coverage and every changed regression class not matched by those patterns. The exact selection is preserved with the reproduction commands in the evidence archive. Targeted baseline logs and passing logs are preserved in `cost-evidence`; use the last Maven summary for each run rather than summing stale Surefire XML from different runs.

## Idempotence and Recovery

Stage explicit reviewed paths or hunks only. Every published tree is checked against the staged Git tree. The authenticated GitHub commit is followed immediately by an expected-SHA ref update; then fetch and align local HEAD. Stop publication on a failed push before creating another commit. Never rewrite upstream or fork main. Retain failed/passing evidence, and keep caches and temporary worktrees outside the tracked deliverable.

## Limits and Honest Uncertainty

Missing source metadata, arbitrary function work, variable-width text processing, runtime memory admission and skew can prevent finite bounds or accurate point estimates. Known components are still charged and unknown remainders are explicit. This audit closes reproducible accounting and admission defects; it cannot prove that a cardinality estimate is exact or that one strategy will win on every machine and dataset.

## Artifacts and Final Verification

Deliver the published branch and a compare link against `bbf6e0847c0c2cf3dc9deb718a0031aecf7776f4`, a complete `git archive` of the final source tree, a cumulative binary-capable Git patch, and validation evidence. Check archive CRCs and file inventory. Apply the patch to a temporary index at the declared base and verify that its resulting tree equals the published HEAD tree. Verify local and remote commit identity after the final publication.

## Outcomes & Retrospective

All confirmed source corrections are individually committed and pushed, and the three independent review queues are closed. The final clean LMDB build passed in 1:25, compiling 693 production and 1,378 test sources. The combined model suite passed 1,313 tests with zero failures/errors and one opt-in coverage-matrix skip. The parity suite passed all 183 tests. The user requested immediate delivery and stopped further tests while the after benchmark was running; it was interrupted and is not used as a completed comparison. The delivered patch and complete source archive are generated from the final published revision.

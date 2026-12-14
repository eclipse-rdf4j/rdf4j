# Close gaps in LMDB native strategy costs

This ExecPlan is maintained according to `.agent/PLANS.md`.

## Purpose / Big Picture

LMDB compares streaming cursors, batch execution, compiled kernels, joins, and specialized aggregates using physical work estimates. Missing operations make expensive strategies appear cheap; charging reusable work repeatedly hides useful strategies. Align the estimates with actual execution, preserve uncertainty, and prove each correction with focused regression tests.

The base is upstream `457c85e402b102e13c3cd2fa50445878acab9324`. Publish each independent fix as a separate commit on HASMAC-AS/rdf4j branch `GH-0000-lmdb-native-cost-model-completeness`, pushing immediately after every commit. No issue number was supplied.

## Progress

- [x] (2026-12-14) Read repository instructions and selected current upstream as the base.
- [x] (2026-12-14) Assigned independent audits of operator costs, specialized strategies, and scalar/numerical infrastructure.
- [ ] in_progress: Build, reproduce confirmed gaps, and implement each fix with focused validation and immediate publication.
- [ ] Complete a second audit and relevant LMDB regression suites.
- [ ] Verify pushed commits and deliver complete source, diff, and evidence.

## Surprises & Discoveries

The fork's main branch predates the latest native filter and aggregate changes. Current upstream avoids auditing obsolete code. Source review identified missing scalar FILTER work, incorrect island replay assumptions, lateral binding-scope mismatches, missing merge-join emission/filter work, unscaled resident parallel aggregates, and advisory-learner overflow. Each remains subject to reproduction before a production edit.

Maven Central is unreachable directly. Existing cached dependencies use `workspace-central`; the local settings preserve that identifier and the original Maven Central URL for offline use. Dependencies were copied into the new checkout. Three temporary source worktrees were moved to `/tmp` after the workspace filled during compilation; no work was discarded.

## Decision Log

Correct operation counts and execution boundaries before changing fitted coefficients. Reuse the physical-feature vocabulary. Add no dependencies or public APIs. Apply test-first changes within this overall ExecPlan, retain failed and passing reports, and let only the primary checkout commit and push. Parallel auditors use isolated worktrees and supply changes for sequential integration.

## Outcomes & Retrospective

The root quick build completed successfully. Initial regression runs reproduced 42 failures out of 74 checks and 19 failures out of 20 additional checks. Advisory-price saturation now passes its new numerical tests and adjacent learner/vector/quote suites: 29 tests, zero failures or errors. Publication proceeds one fix at a time.

## Context and Orientation

Production classes are in `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation`; matching tests are in `src/test/java` under the same package. `LmdbNativeCostVector` counts operations. `LmdbNativeCostQuote` separates startup, streaming, buffered work, and output demand. `LmdbNativePlanExecutionProfile` models each executor. `LmdbNativeStrategyProposal` converts specialized proposals. `LmdbNativeSelector` compares their prices using `LmdbNativeStaticPrior`.

An island is a subtree executed through a separate evaluator. Some islands buffer results for repeated use; others execute for every input. Bounds are proven minimum/maximum counts, while expectations are estimates. Startup work is paid before output; streaming work may be avoided by a LIMIT.

## Plan of Work

For each mismatch, write a small plan with known inputs and assert the physical work implied by actual execution. Run the test before editing production and preserve the failing report. Make the smallest correction, rerun that test and adjacent suites, inspect and format the diff, then commit and push. Continue auditing operator coverage, specialized paths, consumption boundaries, numeric stability, and uncertain estimates until independent review finds no further concrete gap in this scope.

Initial milestones cover ordinary scalar filters, repeat versus replay, lateral scope, merge joins, resident parallel aggregates, plain adjacency count quotes, and learner arithmetic. Extend these milestones when new evidence reveals another missing cost. Never grant a parallel speedup to work performed by a serial coordinator.

## Concrete Steps

Run from the repository root. Set `JAVA_HOME=/workspace/scratch/d0a0e51b9386/toolchain/jdk-25.0.5+8`, put its `bin` and `/workspace/scratch/d0a0e51b9386/toolchain/maven-mvnd-1.0.6-linux-amd64/mvn/bin` on PATH, and set `MAVEN_OPTS=-Xmx3g -XX:ActiveProcessorCount=8`.

The root build is `mvn -s cost-evidence/setup/cache-settings.xml -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install`, logged in `maven-build.log`. Retry without parallel Maven threads after a nonresolution failure. If unrelated frontend downloads fail, retain that evidence and use documented `-DskipFrontend=true` or a targeted LMDB dependency build with `-pl core/sail/lmdb -am -Pquick` and tests skipped.

Run focused tests with `mvn -s cost-evidence/setup/cache-settings.xml -B -ntp -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -Dtest=TestClass test`. Tests never use `-am` or `-q`. Copy Surefire reports to `cost-evidence` before another run. Format changed Java sources before committing. Use `git add` with explicit paths, `git commit -m 'GH-0000 ...'`, then immediately `git push origin HEAD`.

## Validation and Acceptance

Every correction has failing-before and passing-after evidence. Scalar filters charge their expressions; repeatable subtrees match invocation counts; lateral quotes use visible bindings; merge joins charge combinations and predicates; parallel quotes separate worker and coordinator costs; learned advice remains finite and inside proven intervals. Adjacent existing assertions remain valid. Cross-strategy query-result tests ensure strategy-selection changes preserve results.

## Idempotence and Recovery

Keep fixes small. Never overwrite another auditor's work or rewrite upstream/main. Preserve untracked evidence. If a push fails, resolve and publish that commit before creating another. Rebuild changed modules before cross-module tests. Broaden checks only to resolve a concrete remaining risk or satisfy the relevant suite.

## Artifacts and Notes

Final delivery includes the branch, individual commit links, complete source, cumulative diff, and compact test evidence. Full development logs remain in `cost-evidence` and `maven-build.log`.

## Interfaces and Dependencies

Keep helpers private or package-private. Reuse `NativeScalarCosts`, the low/expected/high arithmetic, and `LmdbNativeCostVectors.repeated`. No query/storage API or new dependency is required.

Revision 2026-12-14: Initial plan records source inventory, isolated audit ownership, known reproduction targets, and build-environment recovery.

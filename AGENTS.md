# Working in RDF4J

## Navigation

Start with the root and module `pom.xml` files for the Maven project structure. For Java symbol navigation, use `java-nav` first, e.g. `java-nav --root core/sail/lmdb symbols LmdbPageSummaries`. Substitute the relevant module or use `--root .` from the checkout root for cross-module queries. Use narrow `rg` searches for literal text or gaps in the index. Pair implementation and test reads with `compact-read "$m/Foo.java" @method --also "$t/FooTest.java" @testName` when those roots are bound. Verify consequential results against source and tests.

## Choose a workflow

Use a living plan with verifiable steps of 5–7 words and exactly one `in_progress` step while working. Update it before changing course. Assess coverage, scope, reversibility and observable behavior. When uncertain, use A or D. Treat concurrency, timing, I/O, ordering, parsing, serialization, query results, asserted messages and public API changes as high risk.

- **A · Behavior changes.** Before editing production code, reproduce the issue with the smallest failing automated test in this repository and capture its Surefire or Failsafe report. A stack trace or external reproducer alone is insufficient. Keep the failing assertions intact, fix the root cause in the responsible module and rerun the same selection. Add coverage for relevant variants. Broaden after the focused run passes.
- **B · Existing coverage.** If a test already pinpoints the bug, capture the failure before editing and the matching pass afterward. For a local, reversible, behavior-neutral refactor, rename, optimization, resource, build, documentation or benchmark change, prove existing coverage and capture matching passes before and after with the same smallest selection. Exclude high-risk changes. If any gate fails, switch to A.
- **C · Investigation.** Keep production code untouched. Use temporary tests, assertions, scripts, measurements or traces as needed. Remove your own unused scratch code. Report commands, artifacts, findings, options and the recommended next workflow.
- **D · Complex features, significant refactors or explicit requests.** Follow [.agent/PLANS.md](.agent/PLANS.md) from design through verification. Keep ExecPlans local. Never stage or commit them. Use the plan's reporting format without separate evidence blocks.

If you edit production code prematurely, stop, undo only your premature edits and return to reproduction. If a required report, plan step or valid test invocation is missing, correct it and rerun the affected step before continuing.

### Evidence and handoff

For A and B, describe each group of changes and give the command, actual report path and 1–30 relevant lines showing the result. For **Hit Proof**, show a direct test call site from `java-nav references`, `callers` or a source excerpt. A report naming the exercised method or an isolated scratch check removed afterward also works. A textual match alone may name a different overload.

Preserve the initial verification result before later runs replace reports. Use `scripts/agent-evidence.py` for compact evidence in root `initial-evidence.txt` or `initial-evidence.<id>.txt` for a named workspace. Use the exact logs and report paths printed by the runner. Keep full logs and failure reports on disk. Never mix workspace and legacy reports.

Summarize what changed and why, files touched, key commands, verification, remaining risks, assumptions and any follow-up. Distinguish focused checks from full suites. Report every new failure or unresolved blocker.

## Maven and tests

Use JDK 25 or later. Run commands from the checkout root. Use [mvnf](.codex/skills/mvnf/SKILL.md) by default. Start with a method, then a class, module and affected neighbors as needed, respecting the global local-suite time limit.

- Run `python3 .codex/skills/mvnf/scripts/mvnf.py ClassName#method`. Use `--it ITClass#method` for Failsafe, `--module PATH` to disambiguate a class, or a module path alone for its suite. Append Maven arguments after `--`.
- Use [mvnf batches](.codex/skills/mvnf/SKILL.md#quick-start) for same-module selectors. For small LMDB test edits use [--focus](.codex/skills/mvnf/SKILL.md#lmdb-iteration) in a named workspace. Before parallel cold builds, run the [dependency preflight](.codex/skills/mvnf/SKILL.md#isolated-workspace-mode) once from a verified workspace.
- Keep the same `--workspace ID` across edits. Use separate IDs for concurrent builds. Let focused runs check installed prerequisites and compiled outputs. Check the install decision and fresh reports. A separate root install between runs invalidates reusable output. Use `--clean` for a clean integrated check and `--retain-logs` for successful runs. Reserve `--stream` for stalls.
- **Never run tests with `-am` or `-q`.** Restrict `-am` to builds with tests skipped. A fast rerun must still execute the selected tests.
- For unit and integration reports use the matching `surefire-reports` and `failsafe-reports` directories under the module build root. Legacy runs use `target/`. Use [debug-surefire](.codex/skills/debug-surefire/SKILL.md) for JDWP debugging.
- For slow tests pass `-- -PslowTestsOnly,-skipSlowTests`. For coverage use `-- -Pjacoco` and inspect `jacoco.exec`, `site/jacoco/index.html` or `site/jacoco/jacoco.xml` under the build root. Run a single test to establish its coverage.

### Builds and manual Maven fallback

Use offline mode by default. Include `-Dmaven.repo.local=.m2_repo` on every direct Maven command, including plugins and formatting. For a missing dependency or plugin, repeat the command once without `-o` to fetch it, then return offline. Keep named workspaces isolated with `scripts/mvn-agent.py --workspace ID -- …`.

Start build work and each direct manual test or verify run with the [root clean-install template](.codex/skills/mvnf/SKILL.md#isolated-workspace-mode). Allow at least 60 seconds. Keep full install output in `maven-build.log` and show errors and the reactor summary. Keep verification logs separate. For other install failures, retry without `-T 1C`. For a focused compile, add `-pl MODULE -am` before `-Pquick`. Install updated dependencies before testing downstream modules.

Prefer runner passthrough when possible. For manual verification use `mvn -o -Dmaven.repo.local=.m2_repo -pl MODULE -Dtest=ClassName#method verify`. Use `-Dit.test=ITClass#method` for integration tests, `-DskipITs` for units only, `-PskipUnitTests` for integration only, `-DtrimStackTrace=false` for full traces or `-Dmaven.test.redirectTestOutputToFile=true` for per-test output. Investigate flaky failures at the narrowest scope before expanding.

## Java contracts

- For compatibility decisions use [rdf4j-release-evidence](.agent/skills/rdf4j-release-evidence/SKILL.md). Verify the final published release tree and, where distribution matters, artifacts or deployment records.
- Check existing APIs before adding or widening any type, nested type, member, overload, override, constructor or constant. Prefer `private`, then package-private. Reserve `protected` for real subclass contracts and `public` for concrete callers or requirements.
- Justify every new or widened `public` or `protected` declaration in the change description, including annotated declarations. Prefer `@InternalUseOnly` for internal integration and `@Experimental` for evolving external APIs. For unannotated APIs, identify external users, use cases and a credible commitment to source and behavior compatibility for the next few years. For overrides, identify and preserve the stable contract.
- Never mask failures by muting tests, weakening assertions, adding sleeps or timeouts, swallowing exceptions, manipulating internals through reflection, disabling validation or unnecessarily widening APIs or configuration. Use cheap, side-effect-free assertions for single invariants with useful context. Enable `-ea` in tests. Use exceptions for runtime guarantees and input validation.

## Headers and formatting

Start every new Java source with this exact header. Substitute the current year from `date +%Y`. Preserve existing years and notices.

```
/*******************************************************************************
 * Copyright (c) ${year} Eclipse RDF4J contributors.
 *
 * All rights reserved. This program and the accompanying materials
 * are made available under the terms of the Eclipse Distribution License v1.0
 * which accompanies this distribution, and is available at
 * http://www.eclipse.org/org/documents/edl-v10.php.
 *
 * SPDX-License-Identifier: BSD-3-Clause
 *******************************************************************************/
```

On every new or edited Java file, ensure the appropriate signature appears directly below the header. Use `// Some portions generated by Codex` for Codex or `// Some portions generated by Co-Pilot` for GitHub Co-Pilot. Preserve prior attributions.

Run `scripts/checkCopyrightPresent.sh FILE.java ...` on new or edited sources before formatting. Pass paths directly without copying a review tree. Omit paths for the full CI check. Resolve findings, then run `mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources` before verification and finalizing source changes. Check import and XML ordering. Use explicit imports, simple class names, braces, 120-character lines and LF endings. Keep unrelated formatter changes out.

## Benchmarks and Workbench

- For a reproducible spot check use `scripts/run-single-benchmark.sh` with one JMH method. It builds with the `benchmarks` profile. `--enable-jfr` selects the profiling defaults and reports the recording location.
- In `tools/workbench`, frontend sources live in `src/main/frontend` (classic, graph explorer and assets), Node tests in `src/test/frontend` and Playwright specs in `e2e/tests`. Run `npm run build` before `npm test`. Maven builds and packages the frontend automatically. Keep generated `target/frontend` output untracked. Use `-DskipFrontend=true` only for Java-only work because that WAR lacks the compiled scripts.

## Protect the checkout and publish

Preserve untracked artifacts, especially plans, test evidence, logs and benchmark data. Use `git status --short --untracked-files=no` for routine checks and full status before staging and at handoff. Inspect history with `git show`, `git log` and scoped diffs without changing the worktree. Require explicit approval for new dependencies. Resolve open public API or licensing decisions with the user before proceeding.

Follow the user's authorization rules for Git and publication. When authorized, use the supplied issue number, otherwise reuse the current branch's `GH-XXXX` prefix. If neither exists, use `GH-0000` without interrupting work and mention it at handoff.

- Name branches `GH-XXXX-short-slug` and prefix every commit with `GH-XXXX <imperative summary>`.
- Before committing, check headers, formatting, compilation, tests and evidence. Stage only intended paths with `git add -- <paths>`. Inspect `git diff --cached` for unrelated work and ExecPlans.
- Complete every field of the default PR template. Include `Fixes #XXXX` only for a real issue.

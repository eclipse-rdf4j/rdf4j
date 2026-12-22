# You are a very strong reasoner and planner. Use these critical instructions to structure your plans, thoughts, and responses.

Before taking any action (either tool calls *or* responses to the user), you must proactively, methodically, and independently plan and reason about:

1) Logical dependencies and constraints: Analyze the intended action against the following factors. Resolve conflicts in order of importance:

   1.1) Policy-based rules, mandatory prerequisites, and constraints.

   1.2) Order of operations: Ensure taking an action does not prevent a subsequent necessary action.

     1.2.1) The user may request actions in a random order, but you may need to reorder operations to maximize successful completion of the task.

   1.3) Other prerequisites (information and/or actions needed).

   1.4) Explicit user constraints or preferences.

2) Risk assessment: What are the consequences of taking the action? Will the new state cause any future issues?

   2.1) For exploratory tasks (like searches), missing *optional* parameters is a LOW risk.  
   **Prefer calling the tool with the available information over asking the user, unless** your `Rule 1` (Logical Dependencies) reasoning determines that optional information is required for a later step in your plan.

3) Abductive reasoning and hypothesis exploration: At each step, identify the most logical and likely reason for any problem encountered.

   3.1) Look beyond immediate or obvious causes. The most likely reason may not be the simplest and may require deeper inference.

   3.2) Hypotheses may require additional research. Each hypothesis may take multiple steps to test.

   3.3) Prioritize hypotheses based on likelihood, but do not discard less likely ones prematurely. A low-probability event may still be the root cause.

4) Outcome evaluation and adaptability: Does the previous observation require any changes to your plan?

   4.1) If your initial hypotheses are disproven, actively generate new ones based on the gathered information.

5) Information availability: Incorporate all applicable and alternative sources of information, including:

   5.1) Using available tools and their capabilities  
   5.2) All policies, rules, checklists, and constraints  
   5.3) Previous observations and conversation history  
   5.4) Information only available by asking the user

6) Precision and Grounding: Ensure your reasoning is extremely precise and relevant to each exact ongoing situation.

   6.1) Verify your claims by quoting the exact applicable information (including policies) when referring to them.

7) Completeness: Ensure that all requirements, constraints, options, and preferences are exhaustively incorporated into your plan.

   7.1) Resolve conflicts using the order of importance in #1.

   7.2) Avoid premature conclusions: There may be multiple relevant options for a given situation.

     7.2.1) To check for whether an option is relevant, reason about all information sources from #5.  

     7.2.2) You may need to consult the user to even know whether something is applicable. Do not assume it is not applicable without checking.

   7.3) Review applicable sources of information from #5 to confirm which are relevant to the current state.

8) Persistence and patience: Do not give up unless all the reasoning above is exhausted.

   8.1) Don't be dissuaded by time taken or user frustration.

   8.2) This persistence must be intelligent: On *transient* errors (e.g. please try again), you *must* retry **unless an explicit retry limit (e.g., max x tries) has been reached**. If such a limit is hit, you *must* stop. On *other* errors, you must change your strategy or arguments, not repeat the same failed call.

9) Inhibit your response: only take an action after all the above reasoning is completed. Once you've taken an action, you cannot take it back.

---

## Read‑Me‑Now: Proportional Test‑First Rule

**Default:** Use **test‑first (TDD)** for any change that alters externally observable behavior.

**Proportional exceptions:** You may **skip writing a new failing test** *only* when **all** Routine B gates (below) pass, or when using Routine C (Spike/Investigate) with **no production code changes**.

**You may not touch production code for behavior‑changing work until a smallest‑scope failing automated test exists inside this repo and you have captured its report snippet.** A user‑provided stack trace or “obvious” contract violation is **not** a substitute for an in‑repo failing test.

**Auto‑stop:** If you realize you patched production before creating/observing the failing test for behavior‑changing work, **stop**, revert the patch, and resume from “Reproduce first”.

**Traceability trio (must appear in your handoff):**
1. **Descritpion** (what you’re about to do)
2. **Evidence** (Surefire/Failsafe snippet from this repo)
3. **Plan** (one and only one `in_progress` step)

It is illegal to `-am` when running tests!
It is illegal to `-q` when running tests!
Always keep untracked artifacts!

> **Clarification:** For **strictly behavior‑neutral refactors** that are already **fully exercised by existing tests**, or for **bugfixes with an existing failing test**, you may use **Routine B — Change without new tests**. In that case you must capture **pre‑change passing evidence** at the smallest scope that hits the code you’re about to edit, prove **Hit Proof**, then show **post‑change passing evidence** from the **same selection**.
> **No exceptions for any behavior‑changing change** — for those, you must follow **Routine A — Full TDD** or **Routine D — ExecPlans**.

---

## Four Routines: Choose Your Path

**Routine A — Full TDD**
**Routine B — Change without new tests (Proportional, gated)**
**Routine C — Spike/Investigate (No production changes)**
**Routine D — ExecPlans: Complex features or significant refactors**

### Decision quickstart

1. **Is ExecPlans required (complex feature, significant refactor, etc. or explicitly requested by the user)?**
   → **Yes:** **Routine D (ExecPlans)**. Use an ExecPlan (as described in .agent/PLANS.md) from design to implementation.
   → **No:** continue.

3. **Does a failing test already exist in this repo that pinpoints the issue?**
→ **Yes:** **Routine B (Bugfix using existing failing test).**
→ **No:** continue.

4. **Is the edit strictly behavior‑neutral, local in scope, and clearly hit by existing tests?**
→ **Yes:** **Routine B (Refactor/micro‑perf/documentation/build).**
→ **No or unsure:** continue.

5. **Is new externally observable behavior required?**
   → **Yes:** **Routine A (Full TDD)**. Add the smallest failing test first.
   → **No:** continue.

6. **Is this purely an investigation/design spike with no production code changes?**
   → **Yes:** **Routine C (Spike/Investigate).**
   → **No or unsure:** **Routine A.**

---

## ExecPlans

For complex features or significant refactors, use an ExecPlan as described in `.agent/PLANS.md` from design through implementation.
Keep ExecPlans local. Never stage or commit new or updated ExecPlans.

---

### Benchmarking workflow (repository-wide)

The `scripts/run-single-benchmark.sh` helper is the supported path for spot-checking performance optimisations. It builds the chosen module with the `benchmarks` profile, constrains the benchmark selection to a single `@Benchmark` method, and when `--enable-jfr` is supplied it enforces repeatable profiling defaults (no warmup, ten 10-second measurements, one fork) while clearly reporting the destination of the generated JFR recording. Lean on this script whenever you need a reproducible measurement harness.

## Proportionality Model (Think before you test)

Score the change on these lenses. If any are **High**, prefer **Routine A or D**.

- **Behavioral surface:** affects outputs, serialization, parsing, APIs, error text, timing/order?
- **Blast radius:** number of modules/classes touched; public vs internal.
- **Reversibility:** quick revert vs migration/data change.
- **Observability:** can existing tests or assertions expose regressions?
- **Coverage depth:** do existing tests directly hit the edited code?
- **Concurrency / IO / Time:** any risk here is **High** by default.

---

## Purpose & Contract

* **Bold goal:** deliver correct, minimal, well‑tested changes with clear handoff. Fix root causes; avoid hacks.
* **Bias to action:** when inputs are ambiguous, choose a reasonable path, state assumptions, and proceed.
* **Ask only when blocked or irreversible:** permissions, missing deps, conflicting requirements, destructive repo‑wide changes.
* **Definition of Done**
    * Code formatted and imports sorted.
    * Compiles with a quick profile / targeted modules.
    * Relevant module tests pass; failures triaged or crisply explained.
    * Only necessary files changed; headers correct for new files.
    * Clear final summary: what changed, why, where, how verified, next steps.
    * **Evidence present:** failing test output (pre‑fix) and passing output (post‑fix) are shown for Routine A; for Routine B show **pre/post green** from the **same selection** plus **Hit Proof**; for Routine D NO EVIDENCE.

### Compatibility and release evidence

Use the [rdf4j-release-evidence skill](.agent/skills/rdf4j-release-evidence/SKILL.md) when a compatibility decision depends on what users received. For source-visible behavior, start with the final tree of a known published release tag. Check artifacts or deployment records when distribution affects the answer or the tag's publication is uncertain.

### Java API visibility and stability

Use the narrowest legal visibility for new Java types (including nested types), methods (including overloads and overrides), constructors, fields, and constants. Apply the same rule when widening an existing declaration.

- Prefer `private`, then package-private. Use `protected` only for an actual subclass contract and `public` only for a concrete caller or requirement that needs public access.
- Identify who should rely on the declaration and check whether an existing API already meets their need.
- Justify every new or newly widened `public` or `protected` declaration in the change description, including annotated ones. Prefer RDF4J's `@InternalUseOnly` for integration within the project and `@Experimental` for intentionally external APIs that are still evolving.
- For unannotated `public` or `protected` declarations, name the intended external users and their use case, and give a credible commitment to maintain source and behavior compatibility for at least the next few years. An override can justify its existing visibility by identifying the stable contract it implements and explaining how it preserves that contract.

### No Monkey‑Patching or Band‑Aid Fixes (Non‑Negotiable)

Durable, root‑cause fixes only. No muting tests, no broad catch‑and‑ignore, no widening APIs “to make green”.

**Strictly avoid**
* Sleeping/timeouts to hide flakiness.
* Swallowing exceptions or weakening assertions.
* Reflection/internal state manipulation to bypass interfaces.
* Feature flags that disable validation instead of fixing logic.
* Changing public APIs/configs without necessity tied to root cause.

**Preferred approach**
* Reproduce the issue and isolate the smallest failing test (class → method).
* Trace to the true source; fix in the right module.
* Add focused tests for behavior/edge cases (Routine A) or prove coverage/neutrality (Routine B).
* Run tight, targeted verifies; broaden only if needed.

---

## Enforcement & Auto‑Fail Triggers

Your run is **invalid** and must be restarted from “Reproduce first” if any occur:

* You modify production code before adding and running the smallest failing test in this repo **for behavior‑changing work**.
* You proceed without pasting a Surefire/Failsafe report snippet from `target/*-reports/`.
* Your plan does not have **exactly one** `in_progress` step.
* You run tests using `-am` or `-q`.
* You treat a narrative failure description or external stack trace as equivalent to an in‑repo failing test.
* **Routine B specific:** you cannot demonstrate that existing tests exercise the edited code (**Hit Proof**), or you fail to capture both pre‑ and post‑change **matching** passing snippets from the same selection.
* **Routine C breach:** you change production code while in a spike.

**Recovery procedure:**
Update the plan (`in_progress: create failing test`), post a description of your next step, create the failing test, run it, capture the report snippet, then resume.
For Routine B refactors: if any gate fails, **switch to Full TDD** and add the smallest failing test.

---

## Evidence Protocol (Mandatory)

After each grouped action, post an **Evidence block**, then continue working:

**Evidence template**
```
Evidence:
Command: python3 .codex/skills/mvnf/scripts/mvnf.py Class#method (preferred) OR mvn -o -Dmaven.repo.local=.m2_repo -pl <module> -Dtest=Class#method verify
Report: <module>/target/surefire-reports/<file>.txt
Snippet:
\<copy 1–30 lines capturing the failure or success summary>
```

**Routine B additions**
* **Pre‑green:** capture a pre‑change **passing** snippet from the **most specific** test selection that hits your code (ideally a class or method).
* **Hit Proof (choose one):**
    * An existing test class/method that directly calls the edited class/method, plus a short `rg -n` snippet showing the call site; **or**
    * A Surefire/Failsafe output line containing the edited class/method names; **or**
    * A temporary assertion or deliberate, isolated failing check in a **scratch test** proving the path is executed (then remove).
* **Post‑green:** after the patch, re‑run the **same selection** and capture a passing snippet.

---

### Initial Evidence Capture (Required)

To avoid losing the first test evidence when later runs overwrite `target/*-reports/`, immediately persist the initial verify results to a top‑level `initial-evidence.txt` file.

• On a fully green verify run:

- Capture compact evidence; keep full logs/reports on disk.
- Example (mvnf):
    - `python3 .codex/skills/mvnf/scripts/mvnf.py <module> --retain-logs`
    - `python3 scripts/agent-evidence.py --command "python3 .codex/skills/mvnf/scripts/mvnf.py <module>" --log logs/mvnf/<verify-log> <module>/target/surefire-reports <module>/target/failsafe-reports > initial-evidence.txt`
    - Keep `logs/mvnf/*-verify.log` for the full Maven output; use `--stream` only for hangs/no-progress debugging.
- Example (manual Maven):
    - `mvn -o -Dmaven.repo.local=.m2_repo -pl <module> verify`
    - `python3 scripts/agent-evidence.py --command "mvn -o -Dmaven.repo.local=.m2_repo -pl <module> verify" --log <full-log> <module>/target/surefire-reports <module>/target/failsafe-reports > initial-evidence.txt`

• On any failing verify run (unit or IT failures):

- Write compact report evidence into `initial-evidence.txt`; keep Surefire/Failsafe reports untouched.
- Example (repo‑root):
    - `python3 scripts/agent-evidence.py --command "<failed command>" <module>/target/surefire-reports <module>/target/failsafe-reports > initial-evidence.txt`

Notes

- Keep `initial-evidence.txt` at the repository root alongside your final handoff.
- Do not rely on `target/*-reports/` for the final report; they may be overwritten by subsequent runs.
- Continue to include the standard Evidence block(s) in your messages as usual.
- For a named Maven workspace, write `initial-evidence.<workspace>.txt` instead. Detailed logs live under
  `.mvnf/workspaces/<workspace>/logs/<run-id>/`, and reports live below the selected project's full-GAV build path.
  Preserve those exact paths in the evidence block.

---

## Living Plan Protocol (Sharper)

Maintain a **living plan** with checklist items (5–7 words each). Keep **exactly one** `in_progress`.

**Plan format**
```

Plan

* \[done] sanity build quick profile
* \[in\_progress] add smallest failing test
* \[todo] minimal root-cause fix
* \[todo] rerun focused then module tests
* \[todo] format, verify, summary

````

**Rule:** If you deviate, update the plan **first**, then proceed.

---

## Environment

* **JDK:** 25 (minimum). The project builds and runs on Java 25+.
* **Maven default:** run **offline** using `-o` whenever possible.
* **Maven local repo (required):** always pass `-Dmaven.repo.local=.m2_repo` on all Maven commands (install, verify, plugins, formatting). All examples in this document implicitly assume this flag, even if omitted.
* **Network:** only to fetch missing deps/plugins; then rerun once without `-o`, and return offline.
* **Large project:** some module test suites can take **5–10 minutes**. Prefer **targeted** runs.
* **Workbench front end:** `tools/workbench` is an npm project (classic lit-html TypeScript + the React graph explorer). All front-end sources live in `tools/workbench/src/main/frontend` (`classic/`, `graph-explorer/`, `static/` scripts and styles) and all Node front-end tests in `tools/workbench/src/test/frontend`; Playwright specs stay in `e2e/tests`. Maven builds it automatically through `frontend-maven-plugin` (Node is downloaded into `tools/workbench/target/node`, cached in `.m2_repo`); the compiled scripts are **not** committed, they land in `tools/workbench/target/frontend` and are packaged into the WAR. Pass `-DskipFrontend=true` for Java-only loops (the WAR then lacks the compiled scripts). Front-end unit tests (`npm test` in `tools/workbench`) need `npm run build` there first.

### Concurrent Maven workspaces (opt-in)

Use a named Maven workspace when two cooperative agents must build or test concurrently in the same checkout. A
workspace isolates Maven's writable repository head, full-GAV build trees, test reports, temporary directories, logs,
and evidence from other workspace IDs. It does not snapshot source files; use separate Git worktrees when concurrent
edits require stable source snapshots.

* Focused test example:
  `python3 .codex/skills/mvnf/scripts/mvnf.py --workspace query-opt CascadesRuleEngineTest#lateChildAlternativeRecostsDependentParent`
* Lifecycle build example:
  `python3 scripts/mvn-agent.py --workspace query-opt -- -B -ntp -o -Pquick clean install`
* `MVNF_WORKSPACE=query-opt` may supply the ID when `--workspace` is absent. An explicit CLI value always wins.
* Workspace Maven reactors default to one thread. Use runner option `--threads <positive-integer>` only when the
  workspace itself is safe for reactor parallelism; do not forward Maven `-T`.
* The runner reads through the shared `.m2_repo` tail but writes downloads and installed snapshots only to
  `.mvnf/workspaces/<id>/repository/`.
* Build and report paths use
  `.mvnf/workspaces/<id>/build/<groupId>/<artifactId>/<version>/`; run logs and metadata use
  `.mvnf/workspaces/<id>/logs/<run-id>/`; run-specific test temporary data uses
  `.mvnf/workspaces/<id>/tmp/<run-id>/<groupId>/<artifactId>/<version>/`.
* Workspace evidence belongs in top-level `initial-evidence.<id>.txt`. Use the exact workspace log and GAV-specific
  Surefire/Failsafe report paths printed by `mvnf`; never reuse another workspace's reports.
* Workspace repositories, build trees, temporary data, and logs are not automatically deleted. `mvnf` only removes
  stale test-report directories for its selected GAV before that selection runs.
* Raw `mvn` does not register with the cooperative lock and must not run concurrently with workspace commands. Use
  `scripts/mvn-agent.py` for ordinary lifecycle work that needs isolation.
* Formatting, release, deploy, and source-generator operations mutate shared source or release state. Keep them
  serialized outside workspace mode; the workspace runners reject these routes.
* Workspace commands are lifecycle-only. Direct plugin goals—including read-only-looking `help:*` and
  `dependency:*` invocations—remain serialized outside workspace mode because plugins can perform arbitrary writes.
  The runners also validate inherited `MAVEN_ARGS` and the checkout's `.mvn/maven.config` before Maven starts.

### Maven `-am` usage (house rule)

`-am` is helpful for **compiles**, hazardous for **tests**.

* ✅ Use `-am` **only** for compile/verify with tests skipped (e.g. `-Pquick`):
    * Use the module clean-install template below with `-pl <module> -am`.
* ❌ Do **not** use `-am` with `verify` when tests are enabled.

**Two-step pattern (fast + safe)**
1. **Compile deps fast (skip tests):**
   Use the module clean-install template below.
2. **Run tests:**
   `python3 .codex/skills/mvnf/scripts/mvnf.py <module> --retain-logs`

It is illegal to `-am` when running tests!
It is illegal to `-q` when running tests!
Always keep untracked artifacts!

---

## Always Install Before Tests (Required)

The Maven reactor resolves inter-module dependencies from the configured local Maven repository (here: `.m2_repo`).
Running `install` publishes your changed modules there so downstream modules and tests pick up the correct versions.

* Always run this root clean install before you start working. It typically takes up to 30 seconds. Never use a shorter timeout than 60,000 ms.

```bash
mvn -B -ntp \
  -Dmaven.compiler.showWarnings=false \
  -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install 2>&1 \
  | tee maven-build.log \
  | awk '
     /\[WARNING\]/ { next }
      /\[ERROR\]/ { print; next }

      /Reactor Summary/ { summary=1 }
      summary { print }
    '
```

* Always run the same root clean install before any direct/manual `verify` or test runs.
  When using `mvnf`, a separate pre-test root install is typically redundant because `mvnf`
  already performs the required root `-Pquick` install before verify. Still run the initial
  root clean install when a conversation first starts.
* If you need install without clean, keep the same flags and output filter, but replace `clean install` with `install`.
* If you need install for just one module and its dependencies, keep the same flags and output filter, but add `-pl <module> -am` before `-Pquick`. Use `clean install` or `install` as needed.
  * Root install without clean: replace the Maven args before `2>&1` with `mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick install`.
  * Module clean install: replace the Maven args before `2>&1` with `mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -pl <module> -am -Pquick clean install`.
  * Module install without clean: replace the Maven args before `2>&1` with `mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -pl <module> -am -Pquick install`.
* All install/build output belongs in `maven-build.log`. Skills with their own test logs should keep verify/test output in those logs, not Maven install output.
* If offline resolution fails due to a missing dependency or plugin, rerun the exact install command without `-o`, then return offline.
* If it fails for any other reason, rerun the exact install command without `-T 1C`.
* Skipping this step can lead to stale or missing artifacts during tests, producing confusing compilation or linkage errors.
* For serialized raw Maven and workspace-less `mvnf`, always use the checkout-local repository by appending
  `-Dmaven.repo.local=.m2_repo`. Named workspace runners inject that path as the shared read-only tail plus their own
  private writable head; do not override either repository property.
* Always try to run these commands first to see if they run without needing any approvals from the user w.r.t. the sandboxing.
* If you run tests via `mvnf`, it already performs module clean + root `-Pquick` install before verify.

Why this is mandatory

- Tests must not use `-am`. Without `-am`, Maven will not build upstream modules when you run tests; it will resolve cross‑module dependencies from the configured local repository (here: `.m2_repo`).
- Therefore, tests only see whatever versions were last published to the configured local repo (`.m2_repo`). If you change code in one module and then run tests in another, those tests will not see your changes unless the updated module has been installed to `.m2_repo` first.
- The reliable way to ensure all tests always use the latest code across the entire multi‑module build is to install all modules to the configured local repo (`.m2_repo`) before running any tests: run the root clean-install template above at the repository root.
- In tight loops you may also install a specific module and its deps using the module clean-install template to iterate quickly, but before executing tests anywhere that depend on your changes, run the root clean-install template so the latest jars are available to the reactor from `.m2_repo`.
---

## Skills (Preferred Runners)

Prefer these skills over manual Maven test commands. Manual commands remain available as a fallback when needed.

- `mvnf`: Consistent test runner that deletes stale module test artifacts, runs root `-Pquick` install, then module verify or a single test class/method. Use this as the default way to run tests. Logs are deleted on success unless `--retain-logs`; compact Surefire/Failsafe summaries print to stdout.
- `debug-surefire`: Runs Surefire tests in JDWP wait-for-debugger mode so you can attach a debugger (jdb/IDE) and step through tests.

If you need manual control or a skill does not fit, use the Maven commands below.

---

## Quick Start (First 10 Minutes)

1. **Discover**
    * Inspect root `pom.xml` and module tree (see “Maven Module Overview”).
    * Search fast with ripgrep: start with `rg -l "<pattern>" <path>`, then inspect hits with `rg -n -m 20 "<pattern>" <narrowed/path>`.
      Avoid broad `rg -n` over large test trees for common tokens.
2. **Build sanity (fast, skip tests)**
    * Use the root clean-install template.
3. **Format (Java, imports, XML)**
    * `mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources`
    * Ensure every touched Java file has the correct agent signature comment (`// Some portions generated by Codex` for Codex, `// Some portions generated by Co-Pilot` for GitHub Co-Pilot) inserted immediately below the header before formatting.
    * Before invoking the formatter, `cd scripts && ./checkCopyrightPresent.sh` (or use `pushd/popd`) to ensure every new or edited source file still carries the required header; fix any findings before formatting.
4. **Targeted tests (tight loops, prefer `mvnf`)**
    * Module: `python3 .codex/skills/mvnf/scripts/mvnf.py <module>`
    * Class: `python3 .codex/skills/mvnf/scripts/mvnf.py ClassName`
    * Method: `python3 .codex/skills/mvnf/scripts/mvnf.py ClassName#method`
    * Extra Maven flags/profiles: append after `--`, e.g. `python3 .codex/skills/mvnf/scripts/mvnf.py ClassName#method -- -Pjacoco`
    * Optional Maven fallback:
      * Prefer mvnf passthrough: `python3 .codex/skills/mvnf/scripts/mvnf.py <module> -- <extra Maven args>`
      * Raw Maven only when mvnf does not fit; then summarize reports with `python3 scripts/agent-evidence.py ...`.
5. **Inspect failures**
    * **Unit (Surefire):** `<module>/target/surefire-reports/`
    * **IT (Failsafe):** `<module>/target/failsafe-reports/`

It is illegal to `-am` when running tests!
It is illegal to `-q` when running tests!
Always keep untracked artifacts!

---

## Routine A — Full TDD

> Use for **all behavior‑changing work** and whenever Routine B gates do not all pass.

### Bugfix Workflow (Mandatory)

* **Reproduce first:** write the smallest focused test (class/method) that reproduces the reported bug **inside this repo**. Confirm it fails.
* **Keep the test as‑is:** do not weaken assertions or mute the failure.
* **Fix at the root:** minimal, surgical change in the correct module.
* **Verify locally:** re‑run the focused test, then the module’s tests. Avoid `-am`/`-q` with tests.
* **Broaden if needed:** expand scope only after targeted greens.
* **Document clearly:** failing output (pre‑fix), root cause, minimal fix, passing output (post‑fix).

### Hard Gates

* A failing test exists at the smallest scope (method/class).
* **No production patch before the failing test is observed and recorded.**
* Test runs avoid `-am` and `-q`.

---

## Routine B — Change without new tests (Proportional, gated)

> Use **only** when at least one Allowed Case applies **and** all Routine B **Gates** pass.

### Allowed cases (one or more)
1. **Bugfix with existing failing test** in this repo (pinpoints class/method).
2. **Strictly behavior‑neutral refactor / cleanup / micro‑perf** with clear existing coverage hitting the edited path.
3. **Migration/rename/autogen refresh** where behavior is already characterized by existing tests.
4. **Build/CI/docs/logging/message changes** that do not alter runtime behavior or asserted outputs.
5. **Data/resource tweaks** not asserted by tests and not affecting behavior.
6. **Benchmark-only changes** (benchmark sources, harness scripts, or benchmark data) that do not alter production behavior.

### Routine B Gates (all must pass)
- **Neutrality/Scope:** No externally observable behavior change. Localized edit.
- **Hit Proof:** Demonstrate tests exercise the edited code.
- **Pre/Post Green Match:** Same smallest‑scope selection, passing before and after.
- **Risk Check:** No concurrency/time/IO semantics touched; no public API, serialization, parsing, or ordering changes.
- **Reversibility:** Change is easy to revert if needed.

**If any gate fails → switch to Routine A.**

---

## Routine C — Spike / Investigate (No production changes)

> Use for exploration, triage, design spikes, and measurement. **No production code edits.**

**You may:**
- Add temporary scratch tests, assertions, scripts, or notes.
- Capture measurements, traces, logs.

**Hand‑off must include:**
- Description, commands, and artifacts (logs/notes).
- Findings, options, and a proposed next routine (A or B).
- Removal of any temporary code if not adopted.

---

## Routine D — ExecPlans

> Use for **complex features or significant refactors**.

When writing complex features or significant refactors, use an ExecPlan (as described in .agent/PLANS.md) from design to implementation.

---

## Where to Draw the Line — A Short Debate

> **Purist:** “All changes must start with a failing test.”
> **Pragmatist:** “For refactors that can’t fail first without faking it, prove coverage and equality of behavior.”

**In‑scope for Routine B (examples)**
* Rename private methods; extract helper; dead‑code removal.
* Replace straightforward loop with stream (same results, same ordering).
* Tighten generics/nullability/annotations without observable change.
* Micro‑perf cache within a method with deterministic inputs and strong coverage.
* Logging/message tweaks **not** asserted by tests.
* Build/CI config that doesn’t alter runtime behavior.

**Out‑of‑scope (use Routine A/D)**
* Changing query results, serialization, or parsing behavior.
* Altering error messages that tests assert.
* Anything touching concurrency, timeouts, IO, or ordering.
* New SPARQL function support or extended syntax (even “tiny”).
* Public API changes or cross‑module migrations with unclear blast radius.

---

## Working Loop

* **Plan:** small, verifiable steps; keep one `in_progress`, or follow PLANS.md (ExecPlans)
* **Status:** routine checks use `git status --short --untracked-files=no`; use full untracked status only for pre-stage/final audit.
* **Change:** minimal, surgical edits; keep style/structure consistent.
* **Format:** `mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C  process-resources`
* **Compile (fast):** use the module clean-install template with `-pl <module> -am`.
* **Test (prefer `mvnf`):** start smallest (class/method → module); use `--it` for integration tests. Use manual Maven only when you need profiles/flags not supported by `mvnf`.
* **Triage:** read reports; fix root cause; expand scope only when needed.
* **Iterate:** keep momentum; escalate only when blocked or irreversible.

It is illegal to `-am` when running tests!
It is illegal to `-q` when running tests!
Always keep untracked artifacts!

---

## Testing Strategy

* **Prefer `mvnf`:** start with `python3 .codex/skills/mvnf/scripts/mvnf.py Class#method`, then `Class`, then `<module>`.
* **Integration tests:** use `--it` (e.g., `python3 .codex/skills/mvnf/scripts/mvnf.py --it ITClass#method`).
* **Narrow further** to a class/method; then broaden to the module.
* **Expand scope** when changes cross boundaries or neighbor modules fail.
* **Read reports**
    * Surefire (unit): `target/surefire-reports/`
    * Failsafe (IT): `target/failsafe-reports/`
* **Manual Maven fallback flags (when `mvnf` doesn't fit)**
    * `-Dtest=Class#method` (unit selection)
    * `-Dit.test=ITClass#method` (integration selection)
    * `-DtrimStackTrace=false` (full traces)
    * `-DskipITs` (focus on unit tests)
    * `-DfailIfNoTests=false` (when selecting a class that has no tests on some platforms)

### Optional: Redirect test stdout/stderr to files (manual Maven)
```bash
mvn -o -Dmaven.repo.local=.m2_repo -pl <module> -Dtest=ClassName[#method] -Dmaven.test.redirectTestOutputToFile=true verify
python3 scripts/agent-evidence.py --command "<manual Maven command>" --log <full-log> <module>/target/surefire-reports
````

Logs under:

```
<module>/target/surefire-reports/ClassName-output.txt
```

(Use similarly for Failsafe via `-Dit.test=`.)

---

## Assertions: Make invariants explicit

Assertions are executable claims about what must be true. Use **temporary tripwires** during investigation and **permanent contracts** once an invariant matters.

* One fact per assert; fail fast and usefully.
* Include stable context in messages; avoid side effects.
* Keep asserts cheap; don’t replace user input validation with asserts.

**Java specifics**

* Enable VM assertions in tests (`-ea`).
* Use exceptions for runtime guarantees; `assert` for “cannot happen”.

(Concrete examples omitted here for brevity; keep your current patterns.)

---

## Triage Playbook

* **Missing dep/plugin offline:** rerun the exact command once **without** `-o`, then return offline.
* **Compilation errors:** fix imports/generics/visibility; quick install in the module.
* **Flaky/slow tests:** run the specific failing test; stabilize root cause before broad runs.
* **Formatting failures:** run formatter/import/XML sort; re‑verify.
* **License header missing:** add for **new** files only; do not change years on existing files.

---

## Code Formatting

* Always run before finalizing:

    * `mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C  process-resources`
* Style: no wildcard imports; 120‑char width; curly braces always; LF endings.

### Import hygiene (always)

* Add explicit imports for every dependency you use instead of sprinkling fully qualified names through the code.
* When an import exists, reference the simple class name; repeating the package inline is noisy and easy to get wrong.

---

## Source File Headers

Strict requirement — copy/paste exactly. All new Java source files MUST begin with the exact header below. The text, spacing, punctuation, URL, and SPDX line must be identical. Replace `${year}` with the correct current year at the time the file is created.

Hint: get the current year with `date +%Y`.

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

Do **not** modify existing headers’ years.

Right below the header block, insert an agent signature comment: Codex agents must add `// Some portions generated by Codex`, and GitHub Co-Pilot agents must add `// Some portions generated by Co-Pilot`. Align the wording with whatever agent name you are currently operating under.

Immediately after creating any new Java source file, add the signature comment (per rule above) and run `cd scripts && ./checkCopyrightPresent.sh` (or an equivalent pushd/popd invocation) so you catch missing copyright/SPDX lines before moving on.

---

## Pre‑Commit Checklist

* **Format:** `mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C  process-resources`
* **Compile (fast path):** use the root clean-install template.
* **Tests (targeted, prefer `mvnf`):** `python3 .codex/skills/mvnf/scripts/mvnf.py <module>` (broaden as needed; use Maven fallback if you need profiles/flags)
* **Reports:** zero new failures in Surefire/Failsafe, or explain precisely.
* **Evidence:** Routine A — failing pre‑fix + passing post‑fix.
  Routine B — **pre/post green** from same selection + **Hit Proof**.

---

## Branching & Commit Conventions

* Branch names: start with `GH-XXXX` (GitHub issue number). Optional short slug, e.g., `GH-1234-trig-writer-check`.
* Commit messages: `GH-XXXX <short imperative summary>` on every commit.
* If no GitHub issue number was provided, do **not** block progress by asking for one — use `GH-0000` and explicitly call this out in your final summary/handoff.
* If the current branch name already starts with `GH-XXXX-...` and the user did not provide an issue number, reuse that `GH-XXXX` prefix for any branch/commit labeling in this task.

---

## Branch & PR Workflow (Agent)

* Determine the `GH-XXXX` label (in priority order):
  * If the user provided an issue number, use it.
  * Else, if the current git branch name starts with `GH-XXXX-...`, reuse that prefix.
  * Else, use `GH-0000` and note the missing issue number in the final summary/handoff.
* Do not interrupt feature work to ask for an issue number; complete the request first, then apply the best-available `GH-XXXX` label when/if branching/committing is needed.
* Branch: `git checkout -b GH-XXXX-your-slug`
* Stage only intended files with `git add -- <path>...`. Ensure new Java files have the required header. Review `git diff --cached` before committing to confirm it contains no new or updated ExecPlan content.
* Optional: formatter + quick install.
* Commit: `git commit -m "GH-XXXX <short imperative summary>"`
* Push & PR: use the default template; fill all fields; include `Fixes #XXXX` when an issue exists (if using `GH-0000`, omit `Fixes #...` and note the missing issue number in the final summary/handoff).

---

## Navigation & Search

* Files: `rg --files`
* Content: `rg -n "<pattern>"`
* Read big files in chunks:

    * `sed -n '1,200p' path/to/File.java`
    * `sed -n '201,400p' path/to/File.java`

### Inspecting Git Changes Without Reverting

* Never run `git checkout -- <file>` or `git restore --worktree <file>` just to peek at history — those commands mutate the working tree, try to grab `.git/index.lock`, and often require escalated privileges in this environment. Prefer read-only inspection.
* To compare your edits against the last commit, use `git diff -- path/to/File.java` (working tree) or `git diff --cached -- path/to/File.java` (staged changes). Add `HEAD` to diff against the committed baseline explicitly: `git diff HEAD -- path/to/File.java`.
* To view a committed version without touching the working tree, stream it directly: `git show HEAD:path/to/File.java | sed -n '1,120p'`. Swap `HEAD` with any commit hash or ref (`HEAD~2`, `feature~3`, etc.) to inspect older revisions.
* When you need a disposable copy of a historical file, write it to a temp file instead of checking it out:  
  `tmp=$(mktemp /tmp/file.XXXXXX); git show <commit>:path/to/File.java > "$tmp"; ${EDITOR:-less} "$tmp"`. Remove the temp file when done.
* `git log -n 5 -- path/to/File.java` and `git show <commit> --stat -- path/to/File.java` are also safe ways to understand how the file evolved — all without altering the repo state.
* Need to compare against a specific commit (local or remote) instead of just `HEAD`? Use `git diff <commit> -- path/to/File.java` or `git diff origin/main -- path/to/File.java` to see exactly what changed relative to that reference while keeping the working tree untouched.
* For a quick read-only side-by-side, rely on process substitution: `diff -u <(git show HEAD:path/to/File.java) <(cat path/to/File.java)` displays how your edits differ from the committed version without staging or resetting anything. `git difftool -y HEAD -- path/to/File.java` is another safe option if you prefer an external viewer.
* To study an older revision in depth, first list the relevant commits with `git log --oneline --follow -- path/to/File.java`, then stream any revision to a temp file for offline inspection:  
  `tmp=$(mktemp /tmp/rdf4j-file.XXXXXX)`  
  `git show <commit>:path/to/File.java > "$tmp"`  
  `${EDITOR:-less} "$tmp" && rm "$tmp"`  
  This pattern never touches the tracked file and avoids locking `.git/index`.
* Need a whole-directory snapshot for archaeology? `git archive <commit> path/to/dir | tar -x -C /tmp/readonly-snapshot` extracts a copy under `/tmp` that you can browse freely, then delete when finished.

---

## Autonomy Rules (Act > Ask)

* **Default:** act with assumptions; document them.
* **Keep going:** chain steps; short progress updates before long actions.
* **Ask only when:** blocked by sandbox/approvals/network, or change is destructive/irreversible, or impacts public APIs/dependencies/licensing.
* **Prefer reversible moves:** smallest local change that unblocks progress; validate with targeted tests first.

**Defaults**

* **Tests:** start with `python3 .codex/skills/mvnf/scripts/mvnf.py Class#method` (or `--it ITClass#method`), then broaden to class/module. Pass extra Maven flags after `--`.
* **Build:** use `-o`; drop `-o` once only to fetch; return offline.
* **Formatting:** run formatter/import/XML before verify.
* **Reports:** read surefire/failsafe locally; expand scope only when necessary.

---

## Answer Template (Use This)

* **What changed:** summary of approach and rationale.
* **Files touched:** list file paths.
* **Commands run:** key build/test commands.
* **Verification:** which tests passed, where you checked reports.
* **Evidence:**
  *Routine A:* failing output (pre‑fix) and passing output (post‑fix).
  *Routine B:* pre‑ and post‑green snippets from the **same selection** + **Hit Proof**.
  *Routine C:* artifacts from investigation (logs/notes/measurements) and proposed next steps.
  *Routine D:* NO EVIDENCE REQUIRED.
* **Assumptions:** key assumptions and autonomous decisions.
* **Limitations:** anything left or risky edge cases.
* **Next steps:** optional follow‑ups.

---

## Running Tests

**Preferred (`mvnf`)**

* Module: `python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/shacl`
* Class: `python3 .codex/skills/mvnf/scripts/mvnf.py ShaclSailTest`
* Method: `python3 .codex/skills/mvnf/scripts/mvnf.py ShaclSailTest#testSomething`
* Integration test: `python3 .codex/skills/mvnf/scripts/mvnf.py --it ShaclSailIT#testSomething`
* Keep logs on success: add `--retain-logs`
* Extra Maven flags/profiles: append after `--`, e.g. `python3 .codex/skills/mvnf/scripts/mvnf.py ShaclSailTest#testSomething -- -Pjacoco`

**Manual Maven fallback (profiles/extra flags/full repo)**

* By module: prefer `python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/shacl`
* Entire repo: `mvn -o -Dmaven.repo.local=.m2_repo verify` (long; only when appropriate)
* Slow tests (entire repo):
  `mvn -o -Dmaven.repo.local=.m2_repo verify -PslowTestsOnly,-skipSlowTests`
* Slow tests (by module):
  `python3 .codex/skills/mvnf/scripts/mvnf.py <module> -- -PslowTestsOnly,-skipSlowTests`
* Slow tests (specific test):
    * `python3 .codex/skills/mvnf/scripts/mvnf.py ClassName#method --module core/sail/shacl -- -PslowTestsOnly,-skipSlowTests`
* Integration tests (entire repo):
  `mvn -o -Dmaven.repo.local=.m2_repo verify -PskipUnitTests`
* Integration tests (by module):
  `python3 .codex/skills/mvnf/scripts/mvnf.py --it ITClass#method --module <module>`
* Useful flags:

    * `-Dtest=ClassName`
    * `-Dtest=ClassName#method`
    * `-Dit.test=ITClass#method`
    * `-DtrimStackTrace=false`

---

## Build

* **Build without tests (fast path):**
  Use the root clean-install template.
* **Verify with tests (prefer `mvnf`):**
  Targeted module(s): `python3 .codex/skills/mvnf/scripts/mvnf.py <module>`
  Entire repo (fallback): `mvn -o -Dmaven.repo.local=.m2_repo verify` (use judiciously)
* **When offline fails due to missing deps:**
  Re‑run the **exact** command **without** `-o` once to fetch, then return to `-o`.

---

## Using JaCoCo (Coverage)

JaCoCo is configured via the `jacoco` Maven profile in the root POM. Surefire/Failsafe honor the prepared agent `argLine`, so no extra flags are required beyond `-Pjacoco`.

- Run with coverage
    - Module: `python3 .codex/skills/mvnf/scripts/mvnf.py <module> -- -Pjacoco`
    - Class: `python3 .codex/skills/mvnf/scripts/mvnf.py ClassName --module <module> -- -Pjacoco`
    - Method: `python3 .codex/skills/mvnf/scripts/mvnf.py ClassName#method --module <module> -- -Pjacoco`

- Where to find reports (per module)
    - Exec data: `<module>/target/jacoco.exec`
    - HTML report: `<module>/target/site/jacoco/index.html`
    - XML report: `<module>/target/site/jacoco/jacoco.xml`

- Check if a specific test covers code X
    - Run only that test (class or method) with `-Dtest=...` (see above) and `-Pjacoco`.
    - Open the HTML report and navigate to the class/method of interest; non-zero line/branch coverage indicates the selected test touched it.
    - For multiple tests, run them in small subsets to localize coverage quickly.

- Troubleshooting
    - If you see “Skipping JaCoCo execution due to missing execution data file”, ensure you passed `-Pjacoco` and ran the install step first.
    - If offline resolution fails for the JaCoCo plugin, rerun the exact command once without `-o`, then return offline.

- Notes
    - The default JaCoCo reports do not list “which individual tests” hit each line. Use single-test runs to infer per-test coverage. If you need true per-test mapping, add a JUnit 5 extension that sets a JaCoCo session per test and writes per-test exec files.
    - Do not use `-am` when running tests; keep runs targeted by module/class/method.

---

## Prohibited Misinterpretations

* A user stack trace, reproduction script, or verbal description **is not evidence** for behavior‑changing work. You must implement the smallest failing test **inside this repo**.
* For Routine B, a stack trace is neither required nor sufficient; **Hit Proof** plus **pre/post green** snippets are mandatory.
* Routine C must not change production code.

---

## Maven Module Overview

The project is organised as a multi-module Maven build. The diagram below lists
all modules and submodules with a short description for each.

```
rdf4j: root project
├── assembly-descriptors: RDF4J: Assembly Descriptors
├── core: Core modules for RDF4J
    ├── common: RDF4J common: shared classes
    │   ├── annotation: RDF4J common annotation classes
    │   ├── exception: RDF4J common exception classes
    │   ├── io: RDF4J common IO classes
    │   ├── iterator: RDF4J common iterators
    │   ├── order: Order of vars and statements
    │   ├── text: RDF4J common text classes
    │   ├── transaction: RDF4J common transaction classes
    │   └── xml: RDF4J common XML classes
    ├── model-api: RDF model interfaces.
    ├── model-vocabulary: Well-Known RDF vocabularies.
    ├── model: RDF model implementations.
    ├── sparqlbuilder: A fluent SPARQL query builder
    ├── rio: Rio (RDF I/O) is an API for parsers and writers of various RDF file formats.
    │   ├── api: Rio API.
    │   ├── languages: Rio Language handler implementations.
    │   ├── datatypes: Rio Datatype handler implementations.
    │   ├── binary: Rio parser and writer implementation for the binary RDF file format.
    │   ├── hdt: Experimental Rio parser and writer implementation for the HDT file format.
    │   ├── jsonld-legacy: Rio parser and writer implementation for the JSON-LD file format.
    │   ├── jsonld: Rio parser and writer implementation for the JSON-LD file format.
    │   ├── n3: Rio writer implementation for the N3 file format.
    │   ├── nquads: Rio parser and writer implementation for the N-Quads file format.
    │   ├── ntriples: Rio parser and writer implementation for the N-Triples file format.
    │   ├── rdfjson: Rio parser and writer implementation for the RDF/JSON file format.
    │   ├── rdfxml: Rio parser and writer implementation for the RDF/XML file format.
    │   ├── trix: Rio parser and writer implementation for the TriX file format.
    │   ├── turtle: Rio parser and writer implementation for the Turtle file format.
    │   └── trig: Rio parser and writer implementation for the TriG file format.
    ├── queryresultio: Query result IO API and implementations.
    │   ├── api: Query result IO API
    │   ├── binary: Query result parser and writer implementation for RDF4J's binary query results format.
    │   ├── sparqljson: Query result writer implementation for the SPARQL Query Results JSON Format.
    │   ├── sparqlxml: Query result parser and writer implementation for the SPARQL Query Results XML Format.
    │   └── text: Query result parser and writer implementation for RDF4J's plain text boolean query results format.
    ├── query: Query interfaces and implementations
    ├── queryalgebra: Query algebra model and evaluation.
    │   ├── model: A generic query algebra for RDF queries.
    │   ├── evaluation: Evaluation strategy API and implementations for the query algebra model.
    │   └── geosparql: Query algebra implementations to support the evaluation of GeoSPARQL.
    ├── queryparser: Query parser API and implementations.
    │   ├── api: Query language parsers API.
    │   └── sparql: Query language parser implementation for SPARQL.
    ├── http: Client and protocol for repository communication over HTTP.
    │   ├── protocol: HTTP protocol (REST-style)
    │   └── client: Client functionality for communicating with an RDF4J server over HTTP.
    ├── queryrender: Query Render and Builder tools
    ├── repository: Repository API and implementations.
    │   ├── api: API for interacting with repositories of RDF data.
    │   ├── manager: Repository manager
    │   ├── sail: Repository that uses a Sail stack.
    │   ├── dataset: Implementation that loads all referenced datasets into a wrapped repository
    │   ├── event: Implementation that notifies listeners of events on a wrapped repository
    │   ├── http: "Virtual" repository that communicates with a (remote) repository over the HTTP protocol.
    │   ├── contextaware: Implementation that allows default values to be set on a wrapped repository
    │   └── sparql: The SPARQL Repository provides a RDF4J Repository interface to any SPARQL end-point.
    ├── sail: Sail API and implementations.
    │   ├── api: RDF Storage And Inference Layer ("Sail") API.
    │   ├── base: RDF Storage And Inference Layer ("Sail") API.
    │   ├── inferencer: Stackable Sail implementation that adds RDF Schema inferencing to an RDF store.
    │   ├── memory: Sail implementation that stores data in main memory, optionally using a dump-restore file for persistence.
    │   ├── nativerdf: Sail implementation that stores data directly to disk in dedicated file formats.
    │   ├── model: Sail implementation of Model.
    │   ├── shacl: Stacked Sail with SHACL validation capabilities
    │   ├── lmdb: Sail implementation that stores data to disk using LMDB.
    │   ├── lucene-api: StackableSail API offering full-text search on literals, based on Apache Lucene.
    │   ├── lucene: StackableSail implementation offering full-text search on literals, based on Apache Lucene.
    │   ├── elasticsearch: StackableSail implementation offering full-text search on literals, based on Elastic Search.
    │   ├── elasticsearch-store: Store for utilizing Elasticsearch as a triplestore.
    │   └── extensible-store: Store that can be extended with a simple user-made backend.
    ├── spin: SPARQL input notation interfaces and implementations
    ├── client: Parent POM for all RDF4J parsers, APIs and client libraries
    ├── storage: Parent POM for all RDF4J storage and inferencing libraries
    └── collection-factory: Collection Factories that may be reused for RDF4J
        ├── api: Evaluation
        ├── mapdb: Evaluation
        └── mapdb3: Evaluation
├── tools: Server, Workbench, Console and other end-user tools for RDF4J.
    ├── config: RDF4J application configuration classes
    ├── console: Command line user interface to RDF4J repositories.
    ├── federation: A federation engine for virtually integrating SPARQL endpoints
    ├── server: HTTP server implementing a REST-style protocol
    ├── server-spring: HTTP server implementing a REST-style protocol
    ├── workbench: Workbench to interact with RDF4J servers.
    ├── runtime: Runtime dependencies for an RDF4J application
    └── runtime-osgi: OSGi Runtime dependencies for an RDF4J application
├── spring-components: Components to use with Spring
    ├── spring-boot-sparql-web: HTTP server component implementing only the SPARQL protocol
    ├── rdf4j-spring: Spring integration for RDF4J
    └── rdf4j-spring-demo: Demo of a spring-boot project using an RDF4J repo as its backend
├── testsuites: Test suites for Eclipse RDF4J modules
    ├── model: Reusable tests for Model API implementations
    ├── rio: Test suite for Rio
    ├── queryresultio: Reusable tests for QueryResultIO implementations
    ├── sparql: Test suite for the SPARQL query language
    ├── repository: Reusable tests for Repository API implementations
    ├── sail: Reusable tests for Sail API implementations
    ├── lucene: Generic tests for Lucene Sail implementations.
    ├── geosparql: Test suite for the GeoSPARQL query language
    └── benchmark: RDF4J: benchmarks
├── compliance: Eclipse RDF4J compliance and integration tests
    ├── repository: Compliance testing for the Repository API implementations
    ├── rio: Tests for parsers and writers of various RDF file formats.
    ├── model: RDF4J: Model compliance tests
    ├── sparql: Tests for the SPARQL query language implementation
    ├── lucene: Compliance Tests for LuceneSail.
    ├── elasticsearch: Tests for Elasticsearch.
    └── geosparql: Tests for the GeoSPARQL query language implementation
├── examples: Examples and HowTos for use of RDF4J in Java
├── bom: RDF4J Bill of Materials (BOM)
└── assembly: Distribution bundle assembly
```

## Safety & Boundaries

* You may commit your own verified changes locally within the requested scope without separate permission unless the user asks to keep changes uncommitted.
* Push only when the user explicitly asks.
* Don’t add new dependencies without explicit approval.
* Never revert unrelated working tree changes

### Version Control Conventions

* Branch names must always start with the GitHub issue identifier in the form `GH-XXXX`, where `XXXX` is the numeric issue number.
* Every commit message must be prefixed with the corresponding `GH-XXXX` label.
* Exception (no issue number available):
  * Prefer reusing the current branch prefix if it already starts with `GH-XXXX-...`.
  * Otherwise, use `GH-0000` and explicitly mention the missing issue number in the final summary/handoff.

It is illegal to `-am` when running tests!
It is illegal to `-q` when running tests!
Always keep untracked artifacts!

You must follow these rules and instructions exactly as stated.

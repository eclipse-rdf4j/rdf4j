---
name: mvnf
description: Run Maven tests in this repo with a consistent workflow, optionally using an isolated named Maven workspace for cooperative concurrency. Use when asked to run tests/verify in the rdf4j multi-module build or when the user says mvnf.
---

# mvnf

After `cx init MODULE --workspace ID`, `cx test SELECTOR` prints a plan only. Run mvnf for verification. When sharing reports include `--selector Class#method` and verify the producing workspace.

## Quick start

- Run a module's full test suite:
  - `python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/shacl`
- Run a unit test class or method (module auto-detected):
  - `python3 .codex/skills/mvnf/scripts/mvnf.py ShaclSailTest`
  - `python3 .codex/skills/mvnf/scripts/mvnf.py ShaclSailTest#testSomething`
- Batch two or more independent simple selectors in one module offline. Before repeating a passing selector, compare inputs and the next verification batch. Use `session-efficiency/scripts/maven_runs.py` to check compilation and overlap. Use bare `Class#method` even for injected parameters. Each selector needs a fresh passing case. The check accepts reported signatures such as `method(File)` and `method(int, boolean)[1]`.
  - `python3 .codex/skills/mvnf/scripts/mvnf.py --workspace model-a core/model --batch SimpleIRITest SimpleBNodeTest`
- For nested classes, patterns or individual parameterized invocations, use a quoted Surefire selector and check individual reports.
  - `python3 .codex/skills/mvnf/scripts/mvnf.py core/model -- '-Dtest=SimpleIRITest,SimpleBNodeTest' -DskipITs`
- Run an integration test (Failsafe):
  - `python3 .codex/skills/mvnf/scripts/mvnf.py --it ShaclSailIT#testSomething`
- Run a focused test in an isolated named workspace:
  - `python3 .codex/skills/mvnf/scripts/mvnf.py --workspace shacl-a ShaclSailTest#testSomething`
- Run an isolated lifecycle build:
  - `python3 scripts/mvn-agent.py --workspace shacl-a -- -B -ntp -o -Pquick clean install`

## LMDB iteration

For exact offline unit selectors on Maven 3.10.0 and Java 27, try
`python3 .codex/skills/mvnf/scripts/mvnf.py --workspace local --focus core/sail/lmdb --batch LmdbGroupFeaturesTest LmdbGroupMasksTest`.
A single class or method also works. Select affected methods first for expensive posting and needle tests.

- `--focus` uses verified classes when available. Otherwise it compiles selected tests and helpers in `test-classes-focus` without JMH. Uncertain selection or a missing compile dependency falls back to ordinary verification. Rerun without `--focus` before sign-off. Build benchmarks with `-Pbenchmarks`.
- `--auto-forks` requests one test JVM for small selections and keeps the module default for larger or expensive batches. Included in `--focus`. Reactor threads are independent.
- Named LMDB reruns can vary `-Drdf4j.test.reportDisplacement=true` or `-Dorg.eclipse.rdf4j.sail.lmdb.directAdjacency.csfShardTargetPages=64` after `--` when independent of the Maven model. The runner tunes only the direct Maven launcher. Leave global JVM flags unchanged.

## What it does

Focused reruns use the same command as the first run. Keep the same workspace ID when editing or changing
a test selector. The launchers under `.agent` and `.claude` also use the runner under `.codex`.

Every request clears stale Surefire and Failsafe reports and runs Maven again. Test results are never cached.
The log explains the install decision. A successful offline run can leave a build receipt for the selected
module. On the next request the runner checks the toolchain, build flags, POMs, sources and resources,
local artifacts, and compiled output. It enumerates untracked sources too. Reuse assumes a local filesystem
with reliable file identities and change times and cooperative ownership of the checkout.

- For a recognized reactor model, the first focused run installs the upstream projects, then compiles the
  target in its verification lifecycle. Validated prerequisite installs omit unused upstream test compilation and retain test JAR producers. Java edits and conventional core resource edits trigger a clean
  rebuild of the affected projects. Changes under the selected module's `src/test` remove test outputs
  while preserving production classes.
- Switching between core modules with the standard offline command can reuse the last verified dependencies
  when the source tree and local repository still match and the earlier install covered every prerequisite
  of the new target. A switch always runs a clean verification of the new target. If the runner cannot
  establish coverage it installs dependencies first.
- A matching receipt skips installation. On Maven 3.10.0 and Java 27, eligible focused LMDB and standard
  core JAR tests can run the required test setup and Surefire directly. The prior verification must match
  the exact lifecycle for the module and workspace mode. Standard core JARs such as `core/model` inherit
  the root and core build without additional build settings, profiles or properties below `core`.
  Named direct reruns create the selected module's temporary directory and stage Mockito.
  Ordinary reruns also execute the active Spotless goals. LMDB retains its
  additional property and test directory setup. Direct execution requires an ordinary
  selector such as `LmdbShutdownProgressTest#asynchronousRefundsReportOnlyNewLowsOnTheClosingStore`, with
  no extra arguments except the LMDB runtime options above. The equivalent explicit module form also works, for example
  `python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb -- -DskipITs -Dtest=LmdbShutdownProgressTest`.
  The module form accepts `-DskipITs` or `-DskipITs=true` before or after a single `-Dtest=...`.
  The runner compares the fresh Surefire XML with the Maven summary. A different lifecycle, integration
  test, launcher or unsupported toolchain uses normal verification. The project's Java release target remains 25.
- An invalid or missing receipt, an unsupported input layout, a failed verification or a detected edit during
  verification cannot authorize a direct rerun. Use `--clean` for a clean integrated root install and normal
  verification. A supported clean focused run also validates its outputs for the next ordinary rerun.
  During a successful named build, unrelated edits or visible Java changes in the target can leave
  only the independently checked prerequisites reusable. Rerun for a clean target and fresh evidence.
  Keep the full CI checks for release qualification.
- A direct rerun that finishes with assertion failures still returns failure. When the exact Surefire
  failure, execution goals and fresh report counts agree, the earlier successful build remains eligible
  after all inputs and reused outputs are checked again. The next invocation always executes new tests.
  An interrupted process, test error, inconsistent report or missing setup cannot retain this proof.
- On a recognized unit test lifecycle, a confirmed zero-test result returns an error. Check the selector
  and filters. An all-skipped selection is reported separately. Neither outcome authorizes direct reruns.
- A failed normal verification of a recognized core module can retain independently checked prerequisites.
  The retry runs the full verification lifecycle. After a confirmed LMDB assertion failure on POSIX,
  both compilers can reuse unchanged output when the runner proves it predates test execution.
  If only tests change after a clean compilation failed an assertion, the runner also checks the
  full production source inventory and both compiler output manifests. A match permits a test-only
  rebuild. Uncertain production output requires cleaning the target.
  A failed verification never authorizes direct goals or a shared snapshot.
- An explicit JVM `-Duser.home` override disables reuse because it can
  redirect Maven settings and toolchains outside the checked directories. External JVM argument files,
  custom compiler executables and free-form compiler arguments in a POM also disable reuse. They can
  reference files outside the tracked sources and dependencies. A startup script such as `~/.mavenrc` can run commands
  and change the effective build settings. On POSIX, `mvnf` uses a clean build when it detects one.
  The fingerprint covers Maven's bin, boot, configuration and library directories. External boot
  overrides and plugin-specific resource filters disable reuse. Missing or unreadable inputs invalidate
  the proof, including entries deep in a source or output tree. A single `JDK_JAVA_OPTIONS` value of
  `-XX:ActiveProcessorCount=N` is supported. Changing it invalidates the prior toolchain receipt.
- Fresh named workspaces can borrow identical installed prerequisites from a verified local snapshot under
  `.mvnf`. Concurrent producers coordinate per build identity. The receiving workspace gets a private copy
  with independent writable files. Edits to the excluded target's own Java or resource files leave those
  upstream packages reusable. Sharing checks potentially active test JARs and rechecks inputs after
  copying. The runner checks the staged tree and each copied file's identity again immediately
  before publication or handoff. Reports, build directories and live stores stay private.

Without a workspace, install output goes to `maven-build.log`. Verification logs use
`logs/mvnf/*-verify.log`. Use `--retain-logs` to keep the successful verification log. A reused install
leaves the previous installation log intact. A workspace-less module-wide run without a selector retains
the ordinary root installation workflow.

## Isolated workspace mode

Workspace mode is opt-in through `--workspace <id>` or `MVNF_WORKSPACE=<id>`; an explicit CLI value takes precedence
over the environment. It requires Maven 3.9.10 or newer. Different workspace IDs may run concurrently, while the same
ID remains exclusive. A legacy workspace-less run conflicts with every live cooperative workspace run.

Before launching fresh offline workspaces, run `python3 .codex/skills/mvnf/scripts/mvnf_preflight.py ID`
once using an idle workspace with a successful offline receipt and the needed Central releases.
This pins release checksums in `.mvnf/central-releases-v1.json`. Keep the producer available.
Fresh core builds copy missing releases privately on a shared install miss. Existing workspaces are
untouched. If a release is missing, fetch it once with `--no-offline`, verify offline and refresh the index.

Workspace Maven reactors default to one thread. Use runner option `--threads <positive-integer>` to override that
default; do not forward Maven `-T`. The install and test phases share these isolation settings.

- Shared read-through repository tail: `.m2_repo/`
- Private writable repository head: `.mvnf/workspaces/<id>/repository/`
- Full-GAV build root: `.mvnf/workspaces/<id>/build/<groupId>/<artifactId>/<version>/`
- Surefire/Failsafe reports: the matching full-GAV build root's `surefire-reports/` and `failsafe-reports/`
- Per-run logs and metadata: `.mvnf/workspaces/<id>/logs/<run-id>/`
- Per-run, per-GAV temporary data: `.mvnf/workspaces/<id>/tmp/<run-id>/<groupId>/<artifactId>/<version>/`

For ordinary lifecycle work, use `scripts/mvn-agent.py --workspace <id> -- <Maven arguments>`. The wrapper validates
the forwarded command and applies the same repository, build, temp, log, and lock rules as `mvnf`.

For serialized manual root clean installs, keep full output in `maven-build.log` and print only errors plus the reactor summary:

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

For install without clean, replace `clean install` with `install`. For a module install, add `-pl <module> -am` before `-Pquick`. Keep the `2>&1 | tee maven-build.log | awk ...` tail on every install variant.

If a legacy test run fails, it prints the list of Surefire/Failsafe report files under the module's
`target/*-reports/` directories. For a handoff-ready block from retained reports, run
`python3 scripts/agent-evidence.py <module>/target/surefire-reports <module>/target/failsafe-reports`.

For workspace `<id>`, persist compact evidence as top-level `initial-evidence.<id>.txt`. Use the exact
`.mvnf/workspaces/<id>/logs/<run-id>/verify.log` and full-GAV report directories printed by `mvnf`; do not read or
summarize legacy `target/` reports or another workspace's reports.

## Options

- `--clean` requests a clean root install and normal verification.

- `--module <path>`: Force the module when the test class name exists in multiple modules.
- `--it`: Treat the selector as an integration test and pass it via `-Dit.test=...`.
- `--no-offline`: Run Maven commands without `-o` (useful if offline resolution fails).
- `--stream`: Stream verify output live for hang/no-progress debugging; install output is filtered to errors plus the reactor summary while the full install log is kept in `maven-build.log`.
- `--tail-on-success`: Print Maven output tails on successful phases too (old verbose behavior).
- `--retain-logs`: Keep verify logs on success.
- `--workspace <id>`: Use a validated named workspace. If absent, `MVNF_WORKSPACE` is consulted.
- `--threads <count>`: Set a positive workspace reactor thread count; workspace default is `1`.
- `--allow-concurrent`: Deprecated. Without a workspace it fails and directs the caller to `--workspace`; with a
  workspace it only prints a warning and never bypasses workspace ownership.
- `-- <maven args>`: Append extra Maven flags/profiles to the verify command while preserving selector behavior.

## Concurrency and cleanup limits

Run `python3 .codex/skills/mvnf/scripts/mvnf_audit.py LOG...` on retained single-run console logs.
It groups by run ID, excludes conflicting copies and separates prerequisite reuse from direct verification.
Check failures against intended red cases and original reports. Inspect drift before retrying a clean install.
Keep the same workspace and batch compatible selectors. Never bypass receipt checks.

The six-workspace result measures warm build throughput only. Two gave shorter median job times.
The global worker limit still applies.

Remeasure from a disposable, clean checkout with a seeded offline cache and fixed toolchain.
Run `python3 .codex/skills/mvnf/scripts/mvnf_concurrency.py OUT LmdbNumericWindowOrderTest LmdbLatePostingChainTest`
with a new output directory outside the checkout. Each round runs 12 identical batches per level across six private
workspaces in waves of 2, 4 and 6, reversing order in round two. Compare total wall time per level in `waves.csv`
and individual job times only after successful exit and matching test cases. Retain OUT and discard the disposable
checkout after review. Remeasure for cold builds, heavier selectors or different machine load.

- Raw `mvn` does not participate in the cooperative registry under `.mvnf/runs/`. Never overlap raw Maven with
  workspace commands; use `scripts/mvn-agent.py` for isolated lifecycle builds.
- Workspace mode isolates Maven outputs, not the source checkout. Use separate Git worktrees when concurrent edits
  need stable source snapshots.
- Formatting, release, deploy, and source-generator operations remain serialized outside workspace mode because they
  mutate shared source or release state. The workspace runners reject these routes and owned-path overrides.
- Only the runner can select the fixed setup and test goals for supported core modules. Forwarded plugin goals remain blocked. Even apparently read-only
  `help:*` or `dependency:*` invocations remain serialized outside workspace mode because plugins can perform
  arbitrary writes. Explicit arguments, inherited `MAVEN_ARGS`, and `.mvn/maven.config` are all validated before
  Maven starts.
- Workspace repositories, build trees, logs, and temporary data are not automatically deleted. Reusing an ID reuses
  its repository/build roots and creates new run-specific log/tmp directories. New reports are always produced by the selected test run.

## LMDB fixtures

For verified Truthy samples, see [the fixture guide](../../../scripts/lmdb_fixture.md).
It describes how to validate a closed seed, open a private APFS clone and verify a compatible checkpoint
on that same native pair. These fixtures have separate ownership and cleanup from Maven build receipts.
Ordinary lifecycle, recovery and mutation tests keep their fresh stores.

## LMDB regression speedup note

For LMDB theme regression/snapshot tests, enable persistent prepared stores to skip repeated dataset rebuilds:

- `-Drdf4j.lmdb.themeRegression.persistentStore.enabled=true`
- Optional root override: `-Drdf4j.lmdb.themeRegression.persistentStore.root=persistent-lmdb-theme-store`

Give each parallel worker a private store root. Pass extra Maven flags after `--`.

- `python3 .codex/skills/mvnf/scripts/mvnf.py --it --module core/sail/lmdb LmdbThemeQueryRegressionIT#trainFiveRetainsCorrelatedThreshold -- -Drdf4j.lmdb.themeRegression.persistentStore.enabled=true`

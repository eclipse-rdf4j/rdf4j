# Developer tooling and reproducible source maintenance

This guide covers changed repository workflows, generated-source maintenance,
and test/report helpers. It does not treat editor/agent configuration as
runtime behavior. The historical comparison is merge base
`4aec7e9a2223d873b1c1a7703aad4c87bf8354df` through inventory snapshot
`a869fe298dc4700ce956bcaf9fece3745c57fe05`.

## SPARQL AST patch workflow

The committed parser tree has a checked-in JavaCC grammar plus two ordered,
file-scoped patches applied to generated `SyntaxTreeBuilder` and
`SyntaxTreeBuilderTokenManager` source. The authoritative workflow is
[`manage-sparql-ast.py`](../../../scripts/manage-sparql-ast.py) and its
[maintenance guide](../../../core/queryparser/sparql/JavaCC/README.md).
The grammar is
[`sparql.jjt`](../../../core/queryparser/sparql/src/main/java/org/eclipse/rdf4j/query/parser/sparql/ast/sparql.jjt);
the checked-in Java sources remain customized generated output.

The manager pins JavaCC 7.0.12 by SHA-256, builds a temporary generation
baseline, applies formatting before patches, and checks exact replay against
the tracked generated files. `check` is a read-only drift check in the sense
that it restores its snapshots after replay; it refuses to proceed if it
cannot safely own a temporary `sparql.jj`. `regenerate` protects locally
modified outputs, and `record` rewrites patch files only when the replay
matches the current custom Java sources exactly. These safeguards keep the
grammar, checked-in generated files, and patches from drifting independently.
The pull-request workflow invokes `python3 scripts/manage-sparql-ast.py
check`. Parser semantics themselves are in
[SPARQL language changes](integration-sparql-language.md).

Changed workflow sources include
[`01-optimize-SyntaxTreeBuilder.diff`](../../../core/queryparser/sparql/JavaCC/patches/01-optimize-SyntaxTreeBuilder.diff),
[`02-optimize-SyntaxTreeBuilderTokenManager.diff`](../../../core/queryparser/sparql/JavaCC/patches/02-optimize-SyntaxTreeBuilderTokenManager.diff),
[`test_manage_sparql_ast.py`](../../../scripts/test_manage_sparql_ast.py),
and [PR verification](../../../.github/workflows/pr-verify.yml).

## Maven workspace isolation

[`mvn-agent.py`](../../scripts/mvn-agent.py) uses the shared
[`maven_workspace.py`](../../.codex/skills/mvnf/scripts/maven_workspace.py)
helpers also used by the Maven test-runner skill. It requires a workspace ID
(`--workspace` or `MVNF_WORKSPACE`) and a literal `--` separating runner
options from Maven arguments; it validates inherited and forwarded Maven
arguments, checks the Maven version and project config, creates workspace
output/log paths, records the run, and writes Maven output there. This is a
cooperative isolation scheme for multiple local worker runs, not a separate
Maven implementation or a promise that all external tools honor the same
workspace. It is integrated with the root
[`workspace-build-root` profile](../../pom.xml), whose output roots are
covered in [build and packaging](integration-build-and-packaging.md).

The source-level `test_maven_workspace_pom.py` protects the POM/profile
contract and the existence of the runner; `test_token_efficient_output.py`
protects output summarization behavior. These tests document regression
coverage; their presence is not a current test result.

## Rerunning focused tests

Run [`mvnf`](../../.codex/skills/mvnf/SKILL.md) from the checkout root. Keep the
same workspace ID for successive edits. Give concurrent workers distinct IDs.
Omit `--workspace` and `--threads` for the ordinary local build directory.

```sh
python3 .codex/skills/mvnf/scripts/mvnf.py --workspace mychecks --threads 4 LmdbSnapshotForkReuseTest --retain-logs
```

The runner records which installed dependencies and compiled outputs it verified.
Every request clears old reports and executes the selected tests again. Check
the install decision, Maven goals and new Surefire reports to distinguish
reuse from a skipped test. The direct path below applies to recognized unit
test lifecycles on Maven 3.10.0 and JDK 27, compiling for Java 25.

| Change since the last verified run | Expected work |
| --- | --- |
| Same inputs, same or different eligible method in the module | Run test setup and Surefire directly, with zero installation and compilation |
| Only the selected module's test sources changed | Keep production classes, regenerate test outputs and execute the tests |
| An LMDB assertion failed during normal verification | Run verification again and reuse compilation when output checks pass |
| A prerequisite changed | Reinstall the affected dependency chain and verify the target |
| Another named worker needs identical prerequisites | Copy a verified dependency snapshot into the worker's private repository |
| The runner cannot establish compatibility | Run the normal Maven lifecycle and rebuild any unverified inputs |

The test-only path rebuilds **all** test sources in the target. A deleted
test, a generated helper, or a backdated edit can otherwise leave stale
classes. Changes to another module's tests can affect an installed test JAR
or an inherited packaging step. Use `--clean` for a fresh integrated root
installation and verification. Keep the full CI checks for release qualification.

On POSIX, an LMDB assertion failure can leave reusable compiled classes in
the same workspace. The runner checks Maven's execution sequence, fresh
Surefire results and the compiler outputs, including whether any class
changed during the test. The failed run still returns a failure. It cannot
publish a dependency snapshot or authorize direct Surefire goals. If you
edit the test again, the runner checks the production classes independently
before deciding which outputs to regenerate.

### Sharing prerequisites between workers

Give each worker its own named workspace in the same checkout. A cold worker
can wait for a matching dependency build. It checks the inputs again after
waiting, then copies the verified artifacts into its private Maven repository.
It compiles its own target and runs its own tests. The installed dependencies
can be reused even if the workers select different tests in that target.

A test result describes the files Maven actually saw. An edit during a build
can make that result unsuitable for reuse even when the tests passed. The
runner checks both files and source directories so it can detect a temporary
resource that disappeared before the build finished. If the log says
`No install receipt saved`, rerun with the intended source tree in place.
The runner also takes the normal build path if it cannot verify a directory
or if an active Maven startup script can change the effective settings.

Keep the same checkout, toolchain, environment and thread count. Change the
selector within the same eligible module. A second worker can run this
alongside the `mychecks` command above.

```sh
python3 .codex/skills/mvnf/scripts/mvnf.py --workspace peer --threads 4 'LmdbSnapshotForkReuseTest#liveAllocationsStillBlockAdmission' --retain-logs
```

Only a workspace with empty build and repository directories can borrow.
Let the runner manage immutable snapshots in `.mvnf`. Preserve the run logs
and capture XML evidence before the next request replaces that worker's
reports. Separate checkouts isolate source edits and have separate caches.

### When an unchanged test triggers installation

Editing the runner's Python tests or guide alone preserves reuse. Replacing
one of the seven [runner files](../../.codex/skills/mvnf/scripts/mvnf_install.py)
can invalidate the receipt even when the bytes match. The runner checks file
identities and timestamps because changes can affect what a receipt proves.

An ordinary run with an older focused receipt then performs a root clean
install. A named worker on a recognized core module with default settings
can rebuild just the prerequisites and run a clean target verification.
Keep using that worker. Fresh workers cannot borrow the old snapshot.

An unrelated module's Java test edit can prevent borrowing. A worker with a
local receipt can skip installation if it proves the module is unrelated,
then run normal verification. Changes in toolchain, flags or workspace
outputs can also force a rebuild.

### Checking a rerun

The [focused verification walkthrough](../../scripts/mvnf-rebuilds.md) includes
the exact selectors for a broader run, two one-method reruns and a test-only
edit. A fresh direct run requires an initial clean class inventory. On POSIX,
the runner checks both sets of class files against the compiler's output lists
and verifies they predate completion of test compilation. If a class changed
during that first test, the next request verifies a clean target. Untracked
compiler paths or file-dependent profiles in Maven settings also preclude reuse.

Run the `mychecks` command twice. The second invocation should print
`Running fresh rdf4j-sail-lmdb setup and Surefire`. In a named workspace,
inspect the new run's `install.log` and `verify.log` under
`.mvnf/workspaces/mychecks/logs`. The first records the earlier install it
reused. The second should contain the Surefire test goal, a new test summary
and no compiler goals. Look for a fresh XML report with the selected cases.
An empty selection fails the check, and a skipped selection cannot establish
that tests executed.

An explicit `--clean` still requests a root clean install followed by module
verification. When the runner verifies the complete focused lifecycle, the
first ordinary rerun can use those outputs directly. For example, with
the runner from `d26a549f71`, both ordinary requests following a clean
`LmdbSnapshotForkReuseTest` ran three tests each. Neither invoked install or
the compiler. Separate test-only edits left all 3,701 production class files
unchanged, including their file identities and timestamps.

For a clean integrated install, let named workers finish. Record the revision,
local changes and fresh reports. This runs only the selected test class.

```sh
env -u MVNF_WORKSPACE python3 .codex/skills/mvnf/scripts/mvnf.py --clean --retain-logs LmdbSnapshotForkReuseTest
```

### Why the original build compiled LMDB twice

In a Maven 3.10.0 reproduction, the compiler reported a changed dependency
during module verification immediately after a root quick install.
Comparing the compiler's `dependencies.lst` files showed that 32 of 62 main
classpath entries and 51 of 132 test entries switched from reactor build
paths to local repository paths. Their JAR bytes, timestamps, sizes and
classpath positions matched. The 51 included all 32 main JARs plus 19
test-only entries, including the `rdf4j-queryrender` tests JAR. For example,
`rdf4j-sail-base` stayed at main position 4 and test position 19, counting
from one. Its path under the workspace changed from
`build/org.eclipse.rdf4j/` to `repository/org/eclipse/rdf4j/`. Recompiling
795 main sources changed the class directory stamp at test position 1. Maven
also recompiled 1,618 test sources. The next unchanged verification compiled
zero sources and ran both selected tests on that revision.

For a supported cold build, `mvnf` installs prerequisites with the target
excluded. Verification compiles the target once against those installed
paths. Subsequent runs check the build inputs, compiler and runtime settings,
installed artifacts and compiled files before reusing them.

LMDB data has a separate lifecycle. The [fixture guide](../../scripts/lmdb_fixture.md)
describes how to use verified seeds and check that a compatible adjacency
snapshot actually restored. Keep the same private native files across the
checkpoint save and reopen. Recovery and mutation tests still own their stores.

## Compliance and report helpers

[`check-lmdb-compliance-baseline.py`](../../../scripts/check-lmdb-compliance-baseline.py)
is a static report-to-baseline comparator. It requires complete expected
suite/case inventories and compares semantic test identities, outcomes,
duplicates, contradictions, and counts. It is distinct from the
[`manage-sparql-ast.py check`](../../../core/queryparser/sparql/JavaCC/README.md)
step wired in pull-request CI. Its test suite is
[`test_lmdb_compliance_baseline.py`](../../../scripts/test_lmdb_compliance_baseline.py);
the evidence meaning and historical-state caveat are documented in
[compliance and regression mapping](integration-compliance-and-regression-map.md).

[`three-tier-report.py`](../../../scripts/three-tier-report.py) reads JMH
tables and normalizes time/op units to milliseconds. For each query/parameter
cell and regime it builds a conservative low/high envelope across supplied
runs, and only classifies one regime as faster/slower when intervals do not
overlap; overlapping intervals stay inconclusive. It can flag wide-error
results as noisy. The paired test source is
[`test_three_tier_report.py`](../../../scripts/test_three_tier_report.py).
This report utility does not run a benchmark, determine why a planner chose a
strategy, or make an overlap equivalent to proof of parity. The associated
results belong to the [performance evidence guide](integration-performance-evidence.md).

[`lmdb-regret-scorer.py`](../../../scripts/lmdb-regret-scorer.py) and its
[`lmdb-regret-queries.txt`](../../../scripts/lmdb-regret-queries.txt) define a
developer scoring workflow comparing the default LMDB dispatch arm against
named flag-disabled alternatives on selected theme queries. Its conclusions
are tied to its configured arms, paired measurements, source fingerprint and
query corpus; the existence of a scorer does not prove a current default is
optimal. See the query guide on [dispatch and strategy selection](query-arbitration-and-explanation.md)
and the [benchmark methodology](integration-performance-evidence.md).

## Runner and agent skill surfaces

The `scripts/` changes also update
[`run-single-benchmark.sh`](../../../scripts/run-single-benchmark.sh), its
Docker wrapper, and their token-efficient output test. These wrappers select
one declared JMH benchmark and can capture a JFR recording; they are
operational entry points whose measurement limits are described in
[performance evidence](integration-performance-evidence.md). The standalone
bulk loader's launcher and arguments are covered in
[bulk loading](integration-bulk-loading.md).

The changed `.agent/` and `.codex/` files package repository-specific skills,
references, and helper scripts for Maven tests, performance evidence, plan
snapshots, debugging, and source review. Their intended workflows appear in
the relevant guides above, rather than duplicating every skill body here.
The `.claude/` portion of the changed-path inventory is classified by
pathname only; its instruction content is outside this developer-tooling
guide. Agent instructions and experimental plans are developer aids, not
production implementation evidence.

## Safe maintenance sequence

For parser work, read the JavaCC guide before touching grammar or generated
files; preserve the ordered patch replay contract and let `record` serialize
the patch instead of changing offsets by hand. For a benchmark change, make
the workload, timed region, baseline and evidence output explicit before
comparing numbers. For a compliance report change, preserve a complete
identity inventory and inspect provenance before updating any accepted
outcome. For concurrent Maven work, choose a distinct workspace ID and keep
its captured logs with its output root. This doc was authored without running
any of those commands.

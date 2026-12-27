# Verify focused LMDB test reuse

Use this check to distinguish a fresh test run from a fresh compilation.
The old root install compiled LMDB against reactor JARs. Module verification
then resolved identical JARs under repository paths. Maven Compiler 3.16.0
treated those path changes as dependency changes and compiled LMDB again.
The [classpath comparison](integration-developer-tooling.md#why-the-original-build-compiled-lmdb-twice)
accounts for 32 of 62 main entries and 51 of 132 test entries, including
those same 32. Focused builds now install prerequisites first and compile
LMDB against the installed paths during verification.

## Change the selection, then repeat it

Use a disposable checkout for the optional test edit below. From its root,
use Maven 3.10.0, JDK 27 (release 25) and a new workspace name. Keep that
name, the environment and the source tree stable for the first four runs.
If an offline dependency is missing, add `--no-offline` before `--` for that
request, then repeat the check offline. Run each selection separately so
you can inspect its reports before the next invocation replaces them.

```sh
run_lmdb_selection() (
    IFS=,
    python3 -B .codex/skills/mvnf/scripts/mvnf.py --workspace lmdb-rerun-check \
        --threads 4 core/sail/lmdb --retain-logs -- -DskipITs "-Dtest=$*"
)
focus='LmdbLexicalAccumulatorTest#selectiveFeatureSkipsUnrelatedPostingGroups'
posting='LmdbPostingSectionTest#existingPostingsRestoreSkipsNewOwnersAndPreservesCompanion'
posting="$posting+existingPostingsRestoreRequiresAuthenticatedCompanionAndKeepsSeal"
posting="$posting+existingPostingsRestoreCannotResetInterruptedImport"

run_lmdb_selection "$focus" \
    'LmdbSmallPredicateLearningTest#reusesCompletePositionsWithoutCharacterSummary' \
    'LmdbSmallPredicateLearningTest#usesFreshCompactPositions' \
    'LmdbNativeHashPostingTest#learnedPositionsScreenMergedObjectKeys' \
    LmdbNativeMergeCleanupTest 'LmdbValuesNeedlePayloadTest#probesOnlySelectedRequestsOnAMixedPlane' \
    "$posting" LmdbScalarPageProofTest

run_lmdb_selection LmdbSmallPredicateLearningTest LmdbLexicalAdmissionBoundaryTest \
    'LmdbNativeValueRunAggregateTest#mixedPageSummaryAvoidsResidualScans' \
    LmdbNativeHashPostingTest LmdbNativeMergeCleanupTest LmdbValuesNeedlePayloadTest \
    LmdbPostingSectionTest LmdbAdjacencySnapshotDefaultTest LmdbCanonicalIriFormatPolicyTest \
    "$focus+featurePublicationPreservesPinnedAndRefusedGroups" LmdbScalarPageProofTest

run_lmdb_selection "$focus"
run_lmdb_selection "$focus"
```

Observed on `d72192ce84` with a clean prerequisite build. A new workspace
can also borrow verified prerequisites. Counts vary with the checkout.

| Selection | Prerequisites | LMDB sources compiled (main / test) | Surefire passed |
| --- | --- | ---: | ---: |
| First | 64 projects built | 800 / 1,685 | 18/18 |
| Broader | Reused | 0 / 0 | 176/176 |
| One method | Reused | 0 / 0 | 1/1 |
| Same method again | Reused | 0 / 0 | 1/1 |

Check each run's `install.log` and `verify.log` under
`.mvnf/workspaces/lmdb-rerun-check/logs/<run-id>/`. The last three runs
executed setup and Surefire directly, with no compiler goals. All 3,711 main
and 5,545 test class files stayed unchanged across these runs. In the
`TEST-*.xml` files under the printed report directory, check the selected
cases, zero skips and the current run ID in `rdf4j.test.tmpRoot`. The two
one-method runs had different fork commands and fresh XML.

## Change only a test

In the same workspace, change `assertEquals(1536, seen)` to expect 1537
in the selected [method](../../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbLexicalAccumulatorTest.java).
Run `run_lmdb_selection "$focus"` and confirm the assertion fails. Restore
that one edit and confirm the same command passes. Both edits should rebuild
all LMDB test sources while preserving production classes. This matters even
if a file's modification time goes backwards. In a Maven control, a backdated
third method went undetected and the original two tests still passed.

Two earlier checks each followed a separate test-only edit. They passed
60/60 and 12/12 respectively. Each compiled 1,671 test sources and preserved
all 3,701 production class identities and bytes.

```sh
run_lmdb_selection LmdbSnapshotBudgetTest LmdbAdjacencySnapshotTest LmdbSnapshotForkReuseTest
run_lmdb_selection LmdbSnapshotDeferredRecoveryTest LmdbSnapshotBudgetTest LmdbSnapshotForkReuseTest
```

An unchanged assertion retry can run normal compiler goals that report
`Nothing to compile`. Count `Compiling … source files` lines separately
from goal invocations.

Also try starting a new workspace with the failing assertion already in
place. A failed test does not certify a successful verification. The runner
can still preserve the production classes if it verifies the clean build's
production sources, both compiler output inventories and the unchanged
dependencies. In an LMDB check the first run compiled 800 main and 1,675
test sources. Correcting the assertion compiled only the 1,675 test
sources. All 3,711 production class files kept their identities and bytes.
The next run executed the test again without either compiler.

Reuse covers verified build inputs and outputs. Every invocation runs tests
again. If the [runner](../../.codex/skills/mvnf/SKILL.md) cannot verify the
toolchain, inputs, outputs or lifecycle, expect normal verification and
possibly a new install. Use `--clean` for an integrated root install and
normal verification of the selection. Keep full CI for release qualification.

## Check two workspaces sharing prerequisites

Use a **separate disposable checkout** with no `.mvnf` directory. Start
with an offline `.m2_repo` containing external dependencies and plugins
but no RDF4J `6.2.0-SNAPSHOT` artifacts. Leave existing caches alone.
Use the same Maven and JDK versions as above. From the checkout root,
run both workers against the same source tree and wait for both to finish.

```sh
run_model_pair() (
    run_model_lane() {
        JDK_JAVA_OPTIONS=-XX:ActiveProcessorCount=1 \
            python3 -B .codex/skills/mvnf/scripts/mvnf.py --workspace "$1" \
                --threads 1 core/model --retain-logs -- -DskipITs -Dtest=SimpleIRITest
    }
    run_model_lane alpha604 &
    first=$!
    run_model_lane bravo604 &
    second=$!
    result=0
    wait "$first" || result=1
    wait "$second" || result=1
    exit "$result"
)
run_model_pair
```

Save each worker's printed Surefire reports before the next pair. In
`.mvnf/workspaces/<worker>/logs/<run-id>/install.log`, look for one
prerequisite install and one `Reusing verified install from shared snapshot`.
Either worker can install first. Both compile their own `core/model` target.

Now add this method to [SimpleIRITest](../../core/model/src/test/java/org/eclipse/rdf4j/model/impl/SimpleIRITest.java)
with a static import of `org.junit.jupiter.api.Assertions.assertEquals` and
an import of `org.junit.jupiter.api.Test`.

```java
@Test
void freshEditedModelIri() {
    assertEquals("urn:model604:new", iri("urn:model604:", "new").stringValue());
}
```

Run `run_model_pair` once with the edit, save the reports, then run
`run_model_pair` again without changing anything. Compare each worker's
`verify.log` and fresh XML. Both edited runs must include `freshEditedModelIri`.

| Observed on `cbec66e491` | Main / test sources compiled per worker | Surefire passed per worker |
| --- | ---: | ---: |
| Cold pair, one install of 11 projects | 50 / 37 | 5/5 |
| One test edited, no install | 0 / 37 | 6/6 |
| Same edit, direct Surefire, no install | 0 / 0 | 6/6 |

All 53 prerequisite files matched by SHA-256 across the snapshot and both
private repositories. The nine JARs had matching modification times and
distinct inodes. Each worker preserved all 92 main class files through both
reruns. All six XML reports were fresh.

## Check upstream invalidation

In one disposable workspace, add a test that reads `CoreDatatype.GEO.NAMESPACE`
both directly and through the vocabulary's `GEO.NS.getName()`. Change the
namespace suffix from `geosparql#` to `geosparqx#` without changing the file
size or modification time. Check both results and the installed bytecode.
Then edit a parser outside the model's dependency graph.

| Observed in a named `core/model` workspace | Installed projects | Main / test sources compiled |
| --- | ---: | ---: |
| First run | 11 | 50 / 37 |
| API edit | 7 | 50 / 37 |
| Same selection again | 0 | 0 / 0 |
| Unrelated parser edit | 0 | 0 / 0 |

The seven projects were the model API, model vocabulary and the common
exception, IO, order, iterator and text modules. After the unrelated
Turtle parser edit, Maven staged Mockito and ran Surefire directly. All
six tests ran again. Maven invoked neither compiler goal. All 53
prerequisite files and 175 class files kept their bytes, timestamps and
identities.

This shortcut applies when the runner can prove before the run that
the edited project lies outside the target's dependency graph. Changing
a local test at the same time still invokes test compilation. An edit
during verification can invalidate that run's proof. The runner checks
the inputs again before permitting another direct run.

### Why one test edit recompiles the test sources

In a separate three-class control, compiling just the edited source and
replacing only the files it emitted left an unchanged caller using an
inlined 7 after the constant became 8. Adding an `Integer` overload left
the caller selecting `Number`. Removing a nested class left its old class
file visible. A timestamp-only check also ran the previous method body
after a backdated edit, with a passing test count.

Normal `mvnf` verification handled all four cases, including edits with the
original source timestamp and size. All five methods passed in each of seven
runs. Keep the full test compilation on edits until a narrower build can
account for dependent callers, removed outputs and annotation processors
such as LMDB's JMH generator.

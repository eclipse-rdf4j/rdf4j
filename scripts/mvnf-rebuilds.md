# Verify focused LMDB test reuse

Use this check to distinguish a fresh test run from a fresh compilation.
The old root install compiled LMDB against reactor JARs. Module verification
then resolved identical JARs under repository paths. Maven Compiler 3.16.0
treated those path changes as dependency changes and compiled LMDB again.
The [classpath comparison](../docs/LMDB%20Native%20Query%20Engine%20and%20Adjacency%20Index/integration-developer-tooling.md#why-the-original-build-compiled-lmdb-twice)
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
in the selected [method](../core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/LmdbLexicalAccumulatorTest.java).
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

Reuse covers verified build inputs and outputs. Every invocation runs tests
again. If the [runner](../.codex/skills/mvnf/SKILL.md) cannot verify the
toolchain, inputs, outputs or lifecycle, expect normal verification and
possibly a new install. Use `--clean` for an integrated root install and
normal verification of the selection. Keep full CI for release qualification.

"""Regression coverage for keeping execution options out of artifact reuse."""
import os
from unittest.mock import patch
from pathlib import Path

import mvnf_runtime
import test_mvnf_lmdb as fixture
from maven_workspace import MavenWorkspaceError, validate_forwarded_arguments, validate_internal_profiles

REPORT = "-Drdf4j.test.reportDisplacement=true"
SHARD = "-Dorg.eclipse.rdf4j.sail.lmdb.directAdjacency.csfShardTargetPages=64"


class RuntimeTest(fixture.DirectFixture):
    def test_only_exact_test_properties_can_change_across_reruns(self):
        self.assertEqual("verify", self.invoke()[-1])
        for args in ([REPORT], [SHARD], [SHARD, REPORT], ["-Drdf4j.test.reportDisplacement=false"]):
            with self.subTest(args=args):
                last = self.invoke("--", *args)
                self.assertEqual(fixture.GOALS[-1], last[-1])
                for flag in args:
                    self.assertIn(flag, last)
                self.assertIn("TieredStopAtLevel=1", self.output)
        args = self.invoke("--", "-DskipITs", REPORT, "-Dtest=ExampleTest", selector=None)
        self.assertIn(REPORT, args)
        self.assertEqual(fixture.GOALS[-1], args[-1])

    def test_unknown_ambiguous_and_invalid_options_do_not_use_shortcut(self):
        for args in ([REPORT, REPORT], [REPORT, "-Dunknown=x"], [SHARD+"x"], [REPORT+"x"],
                     ["-Drdf4j.test.reportDisplacement"], ["-DforkCount=1"]):
            self.assertEqual((args, []), mvnf_runtime.split_options(args))

    def test_model_reference_forces_ordinary_verification(self):
        pom = self.module / "pom.xml"
        pom.write_text(pom.read_text().replace("</project>",
                       "<name>${rdf4j.test.reportDisplacement}</name></project>"))
        self.invoke()
        args = self.invoke("--", REPORT)
        self.assertEqual("verify", args[-1])
        self.assertIn(REPORT, args)

    def test_adaptive_fork_is_optional_and_launcher_is_direct_only(self):
        self.assertNotIn("-DforkCount=1", self.invoke())
        self.assertNotIn("TieredStopAtLevel=1", self.output)
        args = self.invoke("--auto-forks")
        self.assertIn("-DforkCount=1", args)
        self.assertEqual(fixture.GOALS[-1], args[-1])
        self.assertNotIn("-DforkCount=1", self.invoke())
        self.assertFalse(mvnf_runtime.single_fork("A1Test,A2Test,A3Test,A4Test,A5Test"))
        self.assertFalse(mvnf_runtime.single_fork("LmdbCorrelatedNeedleTest,LmdbPostingSectionTest"))
        self.assertFalse(mvnf_runtime.single_fork("*Test"))

    def test_real_antrun_setup_accepts_the_same_fork_count(self):
        root = Path(__file__).resolve().parents[4]
        with patch.dict(os.environ, {"HOME": str(self.root)}, clear=True):
            self.assertTrue(mvnf_runtime.independent(root, "", ["-DforkCount=1"]))

    def test_existing_jit_options_and_parent_environment_survive(self):
        env = {"MAVEN_OPTS": "-Xmx1G"}
        with patch.dict(os.environ, env):
            child = os.environ.copy()
            self.assertTrue(mvnf_runtime.quick_launcher(child))
            self.assertEqual("-Xmx1G", os.environ["MAVEN_OPTS"])
            self.assertFalse(mvnf_runtime.quick_launcher(child))
        self.assertFalse(mvnf_runtime.quick_launcher({"JAVA_TOOL_OPTIONS": "-XX:-TieredCompilation"}))

    def test_internal_flags_are_not_passthrough(self):
        for flag in ("-Prdf4j-lmdb-units", "-Pmvnf-prerequisites", "-Drdf4j.lmdb.testOutput=../../other",
                     "-Drdf4j.lmdb.testIncludes=*", "-Drdf4j.mvnf.skipTestCompile=true"):
            with self.assertRaises(MavenWorkspaceError):
                validate_forwarded_arguments([flag], workspace_mode=True, test_runner=True)

    def test_internal_profiles_must_not_be_inherited(self):
        with patch.dict(os.environ, {"HOME": str(self.root)}, clear=True):
            settings = self.root / ".m2/settings.xml"
            settings.parent.mkdir()
            for option in ("<activeProfile>rdf4j-lmdb-units</activeProfile>",
                           "<id>mvnf-prerequisites</id>", "<rdf4j.lmdb.testOutput>bad</rdf4j.lmdb.testOutput>"):
                settings.write_text("<settings>" + option + "</settings>")
                with self.assertRaises(MavenWorkspaceError):
                    validate_internal_profiles(self.root, "")
            settings.unlink()
            os.environ["MAVEN_OPTS"] = "-Drdf4j.lmdb.testIncludes=**/*.java"
            with self.assertRaises(MavenWorkspaceError):
                validate_internal_profiles(self.root, "")

    def test_partial_evidence_requires_its_own_directory_and_complete_setup(self):
        import mvnf_lmdb
        self.invoke()
        build = self.workspace / "build/org.eclipse.rdf4j/rdf4j-sail-lmdb/1"
        log = next((self.workspace / "logs").glob("*/verify.log"))
        profile = mvnf_lmdb.Lifecycle(self.artifact, mvnf_lmdb.GOALS, mvnf_lmdb._VERIFY, mvnf_lmdb._SETUP)

        def verified(focused):
            return mvnf_lmdb.verified_tests(log, build, profile, selector="ExampleTest",
                                            direct=False, named=True, focused=focused)

        self.assertEqual(1, verified(False))
        self.assertIsNone(verified(True))
        (build / "test-classes").rename(build / "test-classes-focus")
        self.assertIsNone(verified(False))
        self.assertEqual(1, verified(True))
        log.write_text(log.read_text().replace("prepare-test-fork-directories", "missing"))
        self.assertIsNone(verified(True))

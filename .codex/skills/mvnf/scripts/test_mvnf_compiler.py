from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from maven_workspace import MavenWorkspaceError
from mvnf_compiler import prepare_test_outputs


class PrepareTestOutputsTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "module").mkdir()
        (self.root / "module/pom.xml").write_text(
            "<project><groupId>org.example</groupId><artifactId>demo</artifactId><version>1</version></project>",
            encoding="utf-8",
        )
        self.build = self.root / ".mvnf/workspaces/one/build/org.example/demo/1"
        self.generated = (
            "test-classes/DeletedTest.class",
            "test-classes/META-INF/BenchmarkList",
            "test-classes/old-resource",
            "generated-test-sources/test-annotations/Old.java",
            "maven-status/maven-compiler-plugin/testCompile/default-testCompile/inputFiles.lst",
        )
        self.retained = (
            "classes/Production.class",
            "generated-sources/annotations/Production.java",
            "maven-status/maven-compiler-plugin/compile/default-compile/inputFiles.lst",
            "generated-test-sources/other/Retained.java",
            "surefire-reports/old-report",
        )
        for name in self.generated + self.retained:
            path = self.build / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()

    def test_only_changed_tests_clear_the_selected_test_outputs(self) -> None:
        prepare_test_outputs(self.root, "module", self.build, tests_changed=False)
        for name in self.generated + self.retained:
            self.assertTrue((self.build / name).is_file(), name)
        for _ in range(2):
            prepare_test_outputs(self.root, "module", self.build, tests_changed=True)
        for name in self.generated:
            self.assertFalse((self.build / name).exists(), name)
        for name in self.retained:
            self.assertTrue((self.build / name).is_file(), name)

    def test_focused_cleanup_leaves_ordinary_bytecode_untouched(self):
        partial = self.build / "test-classes-focus/Stale.class"
        partial.parent.mkdir()
        partial.touch()
        prepare_test_outputs(self.root, "module", self.build, tests_changed=True, focused=True)
        self.assertFalse(partial.exists())
        self.assertTrue((self.build / "test-classes/DeletedTest.class").exists())
        self.assertFalse((self.build / self.generated[-1]).exists())

    def test_refuses_mismatched_or_unowned_directory(self) -> None:
        for path in (self.build.with_name("2"), self.root / "module/target", self.root.parent):
            with self.subTest(path=path), self.assertRaises(MavenWorkspaceError):
                prepare_test_outputs(self.root, "module", path, tests_changed=True)

    def test_ordinary_mode_cannot_clean_a_workspace_or_another_module(self) -> None:
        for path in (self.build, self.root / "other/target", self.root.parent):
            with self.subTest(path=path), self.assertRaises(MavenWorkspaceError):
                prepare_test_outputs(self.root, "module", path, tests_changed=True, ordinary_target=True)
        for name in self.generated + self.retained:
            self.assertTrue((self.build / name).is_file(), name)

    def test_checks_all_paths_before_cleaning(self) -> None:
        parent = self.build / "maven-status"
        original = parent.rename(self.root / "other")
        parent.symlink_to(original, target_is_directory=True)
        with self.assertRaises(MavenWorkspaceError):
            prepare_test_outputs(self.root, "module", self.build, tests_changed=True)
        for name in self.generated + self.retained:
            self.assertTrue((self.build / name).is_file(), name)

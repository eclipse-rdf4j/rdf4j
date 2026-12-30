from __future__ import annotations

import os
import re
import tempfile
import unittest
from pathlib import Path

from mvnf_dependencies import read_reusable_model
from mvnf_focus import arguments


MODULE = Path("core/sail/lmdb")
PACKAGE = "org.eclipse.rdf4j.sail.lmdb"
LISTENER = "LmdbTestForkTemporaryDirectoryListener"
SETUP = "LmdbTestForkDirectories"


class FocusTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.module = self.root / MODULE
        self.module.mkdir(parents=True)
        for parent in self.module.parents[:3]:
            (parent / "pom.xml").write_text("<project/>")
        self.pom = self.module / "pom.xml"
        self.original = (Path(__file__).resolve().parents[4] / MODULE / "pom.xml").read_text()
        self.pom.write_text(self.original)
        self.descriptor = (self.module / "src/test/resources/META-INF/services/"
                           "org.junit.platform.launcher.LauncherSessionListener")
        self.descriptor.parent.mkdir(parents=True)
        self.descriptor.write_text(PACKAGE + "." + LISTENER + "\n")
        for name in (SETUP, LISTENER, "OtherTest", "UnusedBenchmark"):
            self.source(name)
        self.source("ExampleTest", "Helper h;")
        self.helper = self.source("Helper", "Shared s;")
        self.source("Shared", "Helper h;", PACKAGE + ".fixtures")

    def source(self, name: str, body: str = "", package: str = PACKAGE) -> Path:
        path = self.module / "src/test/java" / package.replace(".", "/") / (name + ".java")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"package {package};\nclass {name} {{ {body} }}\n")
        return path

    def selected(self, *items: str) -> set[str]:
        flags = arguments(self.root, list(items))
        self.assertIsNotNone(flags)
        self.assertEqual("-Prdf4j-lmdb-units", flags[0])
        prefix = "-Drdf4j.lmdb.testIncludes=%regex["
        self.assertTrue(flags[1].startswith(prefix) and flags[1].endswith("]"))
        pattern = re.compile(flags[1][len(prefix):-1])
        tree = self.module / "src/test/java"
        return {p.stem for p in tree.rglob("*.java") if pattern.fullmatch(p.relative_to(tree).as_posix())}

    def test_selects_transitive_helpers_and_setup_with_no_stale_selection(self) -> None:
        self.assertEqual({SETUP, LISTENER, "ExampleTest", "Helper", "Shared", "OtherTest"},
                         self.selected("ExampleTest#a", "ExampleTest#b", "OtherTest"))
        self.source("Helper")
        os.utime(self.helper, (1, 1))
        self.assertEqual({SETUP, LISTENER, "ExampleTest", "Helper"}, self.selected("ExampleTest"))
        self.assertEqual({SETUP, LISTENER, "OtherTest"}, self.selected("OtherTest"))

    def test_missing_ambiguous_and_unsupported_selectors_decline_focus(self) -> None:
        for invalid in ["MissingTest", "Example*", "Helper", "ExampleTest#one+two", "OtherIT", "../ExampleTest"]:
            with self.subTest(invalid=invalid):
                self.assertIsNone(arguments(self.root, ["ExampleTest", invalid]))
        self.source("ExampleTest", package=PACKAGE + ".other")
        self.assertIsNone(arguments(self.root, ["ExampleTest"]))

    def test_rejects_dynamic_discovery_in_transitive_helpers(self) -> None:
        for body in ["Class.forName(name);", "ServiceLoader.load(type);", "@Benchmark void run() {}",
                     "@MethodSource(key)", "new ClassGraph()", "Class.for" + r"\u004eame(name);"]:
            with self.subTest(body=body):
                self.source("Shared", body, PACKAGE + ".fixtures")
                self.assertIsNone(arguments(self.root, ["ExampleTest"]))

    def test_missing_setup_and_changed_service_providers_decline_focus(self) -> None:
        self.descriptor.write_text(PACKAGE + "." + LISTENER + "\n" + PACKAGE + ".Other\n")
        self.assertIsNone(arguments(self.root, ["ExampleTest"]))
        self.descriptor.write_text(PACKAGE + "." + LISTENER + "\n")
        self.source(SETUP).unlink()
        self.assertIsNone(arguments(self.root, ["ExampleTest"]))

    def test_rejects_output_overrides_and_new_processors(self) -> None:
        for old, new in [("test-classes-focus", "test-classes"),
                         ("<profile>", "<profile><activation><activeByDefault>true</activeByDefault></activation>"),
                         ("${project.build.directory}/${rdf4j.lmdb.testOutput}", "../classes"),
                         ("jmh-generator-annprocess", "other-processor")]:
            with self.subTest(old=old):
                self.pom.write_text(self.original.replace(old, new))
                self.assertIsNone(arguments(self.root, ["ExampleTest"]))
                with self.assertRaises(OSError):
                    read_reusable_model(self.pom)

    def test_rejects_inherited_test_processor_and_selection_changes(self) -> None:
        for setting in ("annotationProcessors", "testIncludes", "testExcludes"):
            with self.subTest(setting=setting):
                (self.root / "pom.xml").write_text(f"<project><build><{setting}/></build></project>")
                self.assertIsNone(arguments(self.root, ["ExampleTest"]))

    def test_default_verification_keeps_jmh_and_separate_output(self) -> None:
        model = read_reusable_model(self.pom)
        self.assertEqual("test-classes", model.findtext("properties/rdf4j.lmdb.testOutput"))
        self.assertIsNone(model.find("build//proc"))
        self.assertIsNone(model.find("build//testIncludes"))
        self.assertEqual("jmh-generator-annprocess", model.findtext("build//annotationProcessorPaths/path/artifactId"))
        self.assertEqual("**/*.java", model.findtext("profiles/profile/properties/rdf4j.lmdb.testIncludes"))

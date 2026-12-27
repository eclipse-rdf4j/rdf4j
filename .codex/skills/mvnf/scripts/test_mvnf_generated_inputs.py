from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

from maven_workspace import create_workspace_paths
from mvnf_install import choose_build, verify_install


class GeneratedInputsTest(unittest.TestCase):
    def fixture(self, module: str, *, named: bool):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name).resolve()
        (root / ".mvnf").mkdir()
        (root / ".m2_repo").mkdir()
        # The repository root aggregates the selected project. Its own directory
        # can change when installation creates a sibling output for the first time.
        artifact, packaging = {
            "tools/server-boot": ("rdf4j-server-boot", "jar"),
            "tools/workbench": ("rdf4j-http-workbench", "war"),
            "assembly": ("rdf4j-assembly", "pom"),
        }[module]
        (root / "pom.xml").write_text(
            "<project><groupId>g</groupId><artifactId>a</artifactId><version>1</version>"
            f"<packaging>pom</packaging><modules><module>{module}</module></modules></project>"
        )
        (root / module).mkdir(parents=True)
        (root / module / "pom.xml").write_text(
            f"<project><groupId>org.eclipse.rdf4j</groupId><artifactId>{artifact}</artifactId>"
            f"<version>1</version><packaging>{packaging}</packaging></project>"
        )
        paths = create_workspace_paths(root, "proof") if named else None
        if paths:
            (paths.repository / "dep.jar").write_bytes(b"good")
            build = paths.build_root / "org.eclipse.rdf4j" / artifact / "1"
        else:
            build = root / module / "target"
        (build / "classes").mkdir(parents=True)
        install = [sys.executable, "-o", "-Pquick", "install"]
        verify = [sys.executable, "-o", "-pl", module, "-Dtest=Test", "verify"]
        return root, paths, module, build, install, verify, "Apache Maven 3.10.0"

    def test_cross_module_outputs_are_verified_after_install(self) -> None:
        for module, named, relative in (
            ("tools/server-boot", False, "tools/workbench/target/frontend/scripts/main.js"),
            ("tools/server-boot", True, "tools/workbench/target/frontend/scripts/main.js"),
            ("tools/workbench", False, "tools/server/target/rdf4j-server.war"),
        ):
            with self.subTest(module=module, named=named):
                args = self.fixture(module, named=named)
                choice = choose_build(*args, clean=True)
                generated = args[0] / relative
                generated.parent.mkdir(parents=True)
                generated.write_bytes(b"good")
                verify_install(choice, *args, "first")
                same = choose_build(*args, clean=False)
                self.assertFalse(same.install)
                verify_install(same, *args, "same")
                generated.write_bytes(b"edit")
                os.utime(generated, (1, 1))
                changed = choose_build(*args, clean=False)
                self.assertTrue(changed.clean and changed.install, changed.reason)
                verify_install(changed, *args, "edited")
                generated.unlink()
                removed = choose_build(*args, clean=False)
                self.assertTrue(removed.clean and removed.install, removed.reason)

    def test_temporary_first_source_tree_in_selected_jar_prevents_receipt(self) -> None:
        args = self.fixture("tools/server-boot", named=True)
        choice = choose_build(*args, clean=True)
        source = args[0] / "tools/server-boot/src/main/java/Temporary.java"
        source.parent.mkdir(parents=True)
        source.write_text("class Temporary {}")
        source.unlink()
        for directory in source.parents[:3]:
            directory.rmdir()
        verify_install(choice, *args, "first")
        self.assertTrue(choose_build(*args, clean=False).install)

    def test_assembly_copies_the_repository_about_file(self) -> None:
        args = self.fixture("assembly", named=False)
        verify_install(choose_build(*args, clean=True), *args, "first")
        (args[0] / "about.md").write_bytes(b"added")
        self.assertTrue(choose_build(*args, clean=False).clean)

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from maven_workspace import create_workspace_paths
from mvnf_install import choose_build, verify_install


class InstallDriftTest(unittest.TestCase):
    def fixture(self, named: bool):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name).resolve()
        (root / ".mvnf").mkdir()
        (root / ".m2_repo").mkdir()
        (root / "pom.xml").write_text(
            "<project><groupId>g</groupId><artifactId>app</artifactId><version>1</version></project>"
        )
        paths = create_workspace_paths(root, "proof") if named else None
        repo = paths.repository if named else root / ".m2_repo"
        build = paths.build_root / "g/app/1" if named else root / "app/target"
        outputs = [repo / "api.jar", build / "classes/Main.class", build / "test-classes/Test.class"]
        for output in outputs:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(b"v1")
        common = [sys.executable, "-o", "-Dmaven.repo.local=.m2_repo"]
        install = common + ["-Pquick", "install"]
        verify = common + ["-pl", "app", "-Dtest=Test", "verify"]
        return (root, paths, "app", build, install, verify, "Apache Maven 3.10.0"), outputs

    def test_reuse_cannot_certify_dependency_or_bytecode_changed_during_verify(self) -> None:
        for named in (False, True):
            for index in range(3):
                with self.subTest(named=named, index=index):
                    args, outputs = self.fixture(named)
                    verify_install(choose_build(*args, clean=True), *args, "first")
                    hit = choose_build(*args, clean=False)
                    self.assertFalse(hit.install)
                    file = outputs[index]
                    info = file.stat()
                    file.write_bytes(b"v2")
                    os.utime(file, ns=(info.st_atime_ns, info.st_mtime_ns))
                    verify_install(hit, *args, "second")
                    self.assertTrue(choose_build(*args, clean=False).install)

    def test_resource_recopy_only_preserves_reuse_for_identical_paths_and_bytes(self) -> None:
        for named in (False, True):
            for tree in ("classes", "test-classes"):
                for change in ("recopy", "rewrite", "rename", "remove"):
                    with self.subTest(named=named, tree=tree, change=change):
                        args, _ = self.fixture(named)
                        file = args[3] / tree / "example.properties"
                        file.write_bytes(b"v1")
                        verify_install(choose_build(*args, clean=True), *args, "first")
                        hit = choose_build(*args, clean=False)
                        self.assertFalse(hit.install)
                        if change in ("recopy", "rewrite"):
                            info = file.stat()
                            replacement = file.with_suffix(".tmp")
                            replacement.write_bytes(b"v2" if change == "rewrite" else b"v1")
                            os.utime(replacement, ns=(info.st_atime_ns, info.st_mtime_ns))
                            replacement.replace(file)
                        elif change == "rename":
                            file.rename(file.with_name("other.properties"))
                        else:
                            file.unlink()
                        verify_install(hit, *args, "second")
                        self.assertEqual(change != "recopy", choose_build(*args, clean=False).install)

    def test_normal_generated_metadata_does_not_discard_reuse(self) -> None:
        args, _ = self.fixture(True)
        verify_install(choose_build(*args, clean=True), *args, "first")
        hit = choose_build(*args, clean=False)
        (args[3] / "classes/maven-config.properties").write_text("generated")
        verify_install(hit, *args, "second")
        self.assertFalse(choose_build(*args, clean=False).install)

    def test_default_build_cannot_certify_an_uninspected_repository_or_target(self) -> None:
        for key in ("maven.repo.local", "maven.repo.local.head", "maven.repo.local.tail", "rdf4j.build.root"):
            with self.subTest(key=key):
                args, _ = self.fixture(False)
                args[5].insert(-1, f"-D{key}={args[0] / 'other'}")
                verify_install(choose_build(*args, clean=True), *args, "first")
                self.assertTrue(choose_build(*args, clean=False).install)
        args, _ = self.fixture(False)
        with patch.dict(os.environ, {"MAVEN_OPTS": "-Dmaven.repo.local.head=/other"}):
            verify_install(choose_build(*args, clean=True), *args, "first")
            self.assertTrue(choose_build(*args, clean=False).install)

    def test_named_workspace_cannot_certify_an_additional_maven_tail(self) -> None:
        args, _ = self.fixture(True)
        args[5].insert(-1, "-Dmaven.repo.local.tail=/untracked")
        verify_install(choose_build(*args, clean=True), *args, "first")
        self.assertTrue(choose_build(*args, clean=False).install)

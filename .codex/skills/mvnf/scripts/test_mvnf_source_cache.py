from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import mvnf_install
from maven_workspace import create_workspace_paths, install_receipt


@unittest.skipUnless(os.name == "posix", "change times must describe inode modifications")
class SourceCacheTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        env = patch.dict(os.environ, {"HOME": str(self.root / "home")}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        model = "<project><groupId>g</groupId><artifactId>{}</artifactId><version>1</version>{}</project>"
        self.write("pom.xml", model.format("parent", "<modules><module>module</module></modules>"))
        self.write("module/pom.xml", model.format("module", ""))
        self.main = self.write("module/src/main/java/A.java", "class A {}")
        self.test = self.write("module/src/test/java/T.java", "class T {}")
        self.extra = self.write("tools/workbench/package.json", "{}")
        self.paths = create_workspace_paths(self.root, "source")
        self.receipt = install_receipt(self.paths)
        self.build = self.paths.build_root / "g/module/1"
        (self.build / "classes").mkdir(parents=True)
        (self.build / "classes/A.class").write_bytes(b"A")
        (self.paths.repository / "lib.jar").write_bytes(b"dependency")
        self.args = (self.root, self.paths, "module", self.build, [sys.executable, "-o", "-Pquick", "install"],
                     [sys.executable, "-o", "-pl", "module", "verify"], "version")
        # Model an older, settled source tree without sleeping or altering the inode.
        self.later = time.time_ns() + 10_000_000_000
        clock = patch("time.time_ns", return_value=self.later)
        self.now = clock.start()
        self.addCleanup(clock.stop)

    def write(self, name: str, contents: str) -> Path:
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(contents, encoding="utf-8")
        return file

    def prime(self) -> None:
        first = mvnf_install.choose_build(*self.args, clean=True)
        mvnf_install.verify_install(first, *self.args, "first")
        self.assertTrue(self.receipt.exists())

    def test_unchanged_sources_do_not_reopen_payloads(self) -> None:
        self.prime()
        with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as reads:
            choice = mvnf_install.choose_build(*self.args, clean=False)
            self.assertFalse(choice.install)
            mvnf_install.verify_install(choice, *self.args, "second")
        self.assertEqual("second", json.loads(self.receipt.read_text())["run"])
        self.assertEqual(0, reads.call_count)

    def test_backdated_same_size_edit_rechecks_only_changed_test(self) -> None:
        self.prime()
        before = self.test.stat()
        self.test.write_text("class X {}", encoding="utf-8")
        os.utime(self.test, ns=(before.st_atime_ns, before.st_mtime_ns))
        with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as reads:
            choice = mvnf_install.choose_build(*self.args, clean=False)
        self.assertEqual("selected tests changed", choice.reason)
        self.assertEqual(1, reads.call_count)

    def test_replaced_source_and_untracked_file_do_not_reuse_old_proof(self) -> None:
        self.prime()
        before = self.main.stat()
        replacement = self.write("swap", "class X {}")
        os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
        replacement.replace(self.main)
        untracked = self.write("module/src/main/java/Other.java", "class O {}")
        choice = mvnf_install.choose_build(*self.args, clean=False)
        self.assertIn("clean", choice.verify_flags)
        self.assertEqual(mvnf_install._sources(self.root), choice.sources)
        mvnf_install.verify_install(choice, *self.args, "changed")
        untracked.unlink()
        self.assertIn("clean", mvnf_install.choose_build(*self.args, clean=False).verify_flags)

    def test_supplementary_input_is_checked_even_with_an_old_mtime(self) -> None:
        self.prime()
        before = self.extra.stat()
        self.extra.write_text("[]", encoding="utf-8")
        os.utime(self.extra, ns=(before.st_atime_ns, before.st_mtime_ns))
        choice = mvnf_install.choose_build(*self.args, clean=False)
        self.assertEqual(mvnf_install._sources(self.root), choice.sources)
        self.assertFalse(choice.previous and choice.reason == "verified inputs unchanged")

    def test_racy_sources_are_rehashed_even_after_time_has_passed(self) -> None:
        self.now.return_value = self.main.stat().st_ctime_ns + 1
        self.prime()
        self.now.return_value = self.later
        with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as reads:
            choice = mvnf_install.choose_build(*self.args, clean=False)
        self.assertFalse(choice.install)
        self.assertEqual(5, reads.call_count)

    def test_changed_during_hash_cannot_be_certified(self) -> None:
        self.prime()
        self.main.write_text("class X {}", encoding="utf-8")
        read = hashlib.file_digest

        def change(file, algorithm):
            result = read(file, algorithm)
            if Path(file.name) == self.main:
                self.main.write_text("class Y { int value; }", encoding="utf-8")
            return result

        with patch.object(hashlib, "file_digest", side_effect=change):
            choice = mvnf_install.choose_build(*self.args, clean=False)
        self.assertTrue(choice.install and choice.clean)
        self.assertIsNone(choice.sources)
        self.assertFalse(self.receipt.exists())

    def test_edit_and_revert_while_building_prevents_new_receipt(self) -> None:
        self.prime()
        choice = mvnf_install.choose_build(*self.args, clean=False)
        old = self.main.read_bytes()
        self.main.write_bytes(b"temporary")
        self.main.write_bytes(old)
        mvnf_install.verify_install(choice, *self.args, "mutated")
        self.assertFalse(self.receipt.exists())

    def test_damaged_proof_or_rebound_digest_is_never_an_install_hit(self) -> None:
        for field in ("sources", "sourceKeys"):
            with self.subTest(field=field):
                self.prime()
                data = json.loads(self.receipt.read_text())
                data[field]["module/src/main/java/A.java"] = "0" * 64
                self.receipt.write_text(json.dumps(data))
                choice = mvnf_install.choose_build(*self.args, clean=False)
                self.assertTrue(choice.install and choice.clean)
                self.assertEqual(mvnf_install._sources(self.root), choice.sources)

    def test_misplaced_valid_hint_forces_a_new_digest_even_with_matching_checksum(self) -> None:
        self.prime()
        data = json.loads(self.receipt.read_text())
        keys = data["sourceKeys"]
        keys["module/src/main/java/A.java"] = keys["module/src/test/java/T.java"]
        del data["checksum"]
        data["checksum"] = mvnf_install._digest(data)
        self.receipt.write_text(json.dumps(data))
        with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as reads:
            choice = mvnf_install.choose_build(*self.args, clean=False)
        self.assertEqual(1, reads.call_count)
        self.assertEqual(mvnf_install._sources(self.root), choice.sources)

    def test_source_symlink_cannot_reuse_a_digest(self) -> None:
        self.prime()
        self.main.unlink()
        self.main.symlink_to(self.test)
        choice = mvnf_install.choose_build(*self.args, clean=False)
        self.assertTrue(choice.install and choice.clean)
        self.assertIsNone(choice.sources)

    def test_changed_dependency_still_requires_install(self) -> None:
        self.prime()
        dependency = self.paths.repository / "lib.jar"
        before = dependency.stat()
        dependency.write_bytes(b"Dependency")
        os.utime(dependency, ns=(before.st_atime_ns, before.st_mtime_ns))
        choice = mvnf_install.choose_build(*self.args, clean=False)
        self.assertTrue(choice.install and choice.clean)


if __name__ == "__main__":
    unittest.main()

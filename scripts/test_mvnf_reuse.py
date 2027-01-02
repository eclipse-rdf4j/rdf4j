#!/usr/bin/env python3
"""Black-box checks for focused mvnf runs using ordinary module targets."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from textwrap import dedent
from unittest.mock import patch


RUNNER = Path(__file__).resolve().parents[1] / ".codex/skills/mvnf/scripts/mvnf.py"


class FocusedRerunTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        (self.root / ".git").mkdir()
        self.module = self.root / "sample"
        source = self.module / "src/test/java/ExampleTest.java"
        source.parent.mkdir(parents=True)
        source.write_text("class ExampleTest {}")
        self.source = source
        self.target = self.module / "target"
        self.repo = self.root / ".m2_repo"
        self.repo.mkdir()
        self.dependency = self.repo / "dependency.jar"
        self.dependency.write_bytes(b"old")
        for directory, name, modules in [
            (self.root, "parent", "<packaging>pom</packaging><modules><module>sample</module></modules>"),
            (self.module, "sample", ""),
        ]:
            (directory / "pom.xml").write_text(
                f"<project><modelVersion>4.0.0</modelVersion><groupId>example</groupId>"
                f"<artifactId>{name}</artifactId><version>1</version>{modules}</project>"
            )
        self.calls = self.root / "calls.jsonl"
        self.maven = self.root / "mvn"
        self.maven.write_text(f"#!{sys.executable}\n" + dedent("""\
            import json, sys
            from pathlib import Path
            args = sys.argv[1:]
            if "--version" in args:
                print("Apache Maven 3.9.11")
                print("Java version: 27, runtime: /jdk")
                sys.exit()
            target = Path("sample/target")
            classes = target / "classes/Production.class"
            tests = target / "test-classes/ExampleTest.class"
            report = target / "surefire-reports/TEST-ExampleTest.xml"
            with Path("calls.jsonl").open("a") as log:
                print(json.dumps(dict(args=args, main=classes.exists(), tests=tests.exists(),
                                      old_report=report.exists())), file=log)
            if "install" in args:
                Path(".m2_repo/example.jar").write_bytes(b"installed")
            if "verify" in args:
                for output in (classes, tests):
                    output.parent.mkdir(parents=True, exist_ok=True)
                    if not output.exists():
                        output.write_bytes(b"compiled")
                report.parent.mkdir(parents=True, exist_ok=True)
                report.write_text('<testsuite name="ExampleTest" tests="1" errors="0" failures="0"/>')
                if Path("fail").exists():
                    sys.exit(3)
            print("[INFO] BUILD SUCCESS")
        """))
        self.maven.chmod(0o755)

    def invoke(self, *extra, selector="ExampleTest#one", expected=0, by_module=False, runner=RUNNER):
        environment = {k: v for k, v in os.environ.items() if k not in ("MVNF_WORKSPACE", "MAVEN_ARGS")}
        environment["PATH"] = str(self.root) + os.pathsep + environment["PATH"]
        previous = self.calls.read_text().splitlines() if self.calls.exists() else []
        args = ["sample", "--retain-logs", "--", "-Dtest=" + selector] if by_module else [
            selector, "--retain-logs", *extra,
        ]
        result = subprocess.run(
            [sys.executable, "-B", str(runner), *args],
            cwd=self.root, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, timeout=30,
        )
        self.assertEqual(result.returncode, expected, result.stdout)
        calls = [json.loads(line) for line in self.calls.read_text().splitlines()[len(previous):]]
        verifies = [c for c in calls if "verify" in c["args"]]
        self.assertEqual(len(verifies), 1, result.stdout)
        self.assertFalse(verifies[0]["old_report"])
        self.assertIn("-Dtest=" + selector, verifies[0]["args"])
        self.assertTrue((self.target / "surefire-reports/TEST-ExampleTest.xml").is_file())
        return calls

    def test_install_prerequisites_only_on_first_use(self):
        upstream = self.root / "api"
        upstream.mkdir()
        (upstream / "pom.xml").write_text(
            "<project><groupId>example</groupId><artifactId>api</artifactId><version>1</version></project>"
        )
        parent = self.root / "pom.xml"
        parent.write_text(parent.read_text().replace("<modules>", "<modules><module>api</module>"))
        pom = self.module / "pom.xml"
        pom.write_text(pom.read_text().replace(
            "</project>", "<dependencies><dependency><groupId>example</groupId>"
            "<artifactId>api</artifactId><version>1</version></dependency></dependencies></project>"
        ))
        install, verify = self.invoke()
        selected = install["args"][install["args"].index("-pl") + 1].split(",")
        self.assertTrue("api" in selected or "!sample" in selected)
        self.assertNotIn("-am", verify["args"])
        self.assertEqual(len(self.invoke()), 1)

    def test_unchanged_selector_reruns_tests_without_installing(self):
        self.invoke()
        actions = self.invoke()
        self.assertEqual([c["args"][-1] for c in actions], ["verify"])
        self.assertTrue(actions[0]["main"] and actions[0]["tests"])
        self.assertNotIn("clean", actions[0]["args"])
        self.assertEqual(len(self.invoke(selector="ExampleTest#another")), 1)

    def test_invocation_identity_is_not_a_build_setting(self):
        with patch.dict(os.environ, CODEX_TOOL_CALL_ID="first", CODEX_THREAD_ID="main"):
            self.invoke()
        with patch.dict(os.environ, CODEX_TOOL_CALL_ID="second", CODEX_THREAD_ID="agent"):
            self.assertEqual(len(self.invoke()), 1)
            with patch.dict(os.environ, JDK_JAVAC_OPTIONS="-g:none"):
                self.assertIn("install", self.invoke()[0]["args"])

    def test_explicit_module_with_test_selector_also_reuses_verified_classes(self):
        self.invoke(by_module=True)
        self.assertEqual(len(self.invoke(by_module=True)), 1)

    def test_skill_entry_points_share_the_same_prerequisites(self):
        self.invoke()
        for directory in (".agent", ".claude"):
            with self.subTest(directory=directory):
                runner = RUNNER.parents[4] / directory / "skills/mvnf/scripts/mvnf.py"
                actions = self.invoke(runner=runner, selector="ExampleTest#another")
                self.assertEqual([c["args"][-1] for c in actions], ["verify"])

    def test_alternate_reactor_file_never_certifies_default_outputs(self):
        overrides = (("-f", "other.xml"), ("-fother.xml",), ("--file=other.xml",))
        for flags in overrides:
            with self.subTest(flags=flags):
                self.invoke("--", *flags)
                self.assertIn("install", self.invoke("--", *flags)[0]["args"])

    def test_unrelated_edit_does_not_clean_selected_output(self):
        parent = self.root / "pom.xml"
        parent.write_text(parent.read_text().replace("<modules>", "<modules><module>unrelated</module>"))
        other = self.root / "unrelated"
        java = other / "src/main/java/Unrelated.java"
        java.parent.mkdir(parents=True)
        (other / "pom.xml").write_text(
            "<project><groupId>example</groupId><artifactId>unrelated</artifactId><version>1</version></project>"
        )
        self.invoke()
        java.write_text("class Unrelated {}")
        actions = self.invoke()
        self.assertEqual(len(actions), 1)
        self.assertNotIn("clean", actions[0]["args"])

    def test_backdated_test_only_change_clears_only_test_outputs(self):
        self.invoke()
        old = self.source.stat()
        self.source.write_text("class ExampleTest { int x; }")
        os.utime(self.source, ns=(old.st_atime_ns, old.st_mtime_ns))
        calls = self.invoke()
        self.assertEqual(len(calls), 1)
        self.assertTrue(calls[0]["main"])
        self.assertFalse(calls[0]["tests"])
        self.assertNotIn("clean", calls[0]["args"])

    def test_invalidated_dependency_clean_and_failed_run(self):
        self.invoke()
        self.assertEqual(len(self.invoke()), 1)
        original = self.dependency.stat()
        self.dependency.write_bytes(b"new")
        os.utime(self.dependency, ns=(original.st_atime_ns, original.st_mtime_ns))
        changed = self.invoke()
        self.assertIn("install", changed[0]["args"])
        self.assertTrue(any("clean" in c["args"] for c in changed))
        self.assertEqual(len(self.invoke()), 1)
        clean = self.invoke("--clean")
        self.assertIn("clean", clean[0]["args"])
        self.assertIn("install", clean[0]["args"])
        failure = self.root / "fail"
        failure.touch()
        self.invoke(expected=3)
        failure.unlink()
        self.assertIn("install", self.invoke()[0]["args"])


if __name__ == "__main__":
    unittest.main()

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import mvnf
import mvnf_install
import mvnf_preflight as pre
from maven_workspace import MavenWorkspaceError


class PreflightTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.cold = self.root / ".mvnf/workspaces/cold/repository"
        self.cold.mkdir(parents=True)
        self.repo = self.cold.parents[1] / "warm/repository"
        self.jar = self.repo / "com/example/library/1.0/library-1.0.jar"
        self.jar.parent.mkdir(parents=True)
        self.jar.write_bytes(b"fresh")
        self.jar.with_suffix(".jar.sha1").write_text(hashlib.sha1(b"fresh").hexdigest())
        self.marker = self.jar.with_name("_remote.repositories")
        self.marker.write_text("library-1.0.jar>central=\n")
        self.receipt()

    def receipt(self, **kw):
        rec = dict(repository=mvnf_install._repository_digest(self.repo), **kw)
        rec["checksum"] = mvnf_install._digest(rec)
        (self.repo.parent / "verified-install.json").write_text(json.dumps(rec))

    def test_private_seed_and_nonempty_consumer(self):
        self.assertEqual(3, pre.publish(self.root, "warm"))
        self.assertEqual(3, pre.seed(self.root, self.cold))
        local = self.cold / self.jar.relative_to(self.repo)
        self.assertEqual(b"fresh", local.read_bytes())
        local.write_bytes(b"changed")
        self.assertEqual(0, pre.seed(self.root, self.cold))
        self.assertEqual(b"fresh", self.jar.read_bytes())
        self.assertEqual(b"changed", local.read_bytes())

    def test_updated_base_takes_precedence(self):
        pre.publish(self.root, "warm")
        (self.root / ".m2_repo" / self.jar.relative_to(self.repo).parent).mkdir(parents=True)
        self.assertEqual(0, pre.seed(self.root, self.cold))
        self.assertFalse(list(self.cold.iterdir()))

    def test_changed_producer_and_bad_checksum(self):
        pre.publish(self.root, "warm")
        self.jar.write_bytes(b"other")
        with self.assertRaises(ValueError):
            pre.publish(self.root, "warm")
        self.receipt()
        with self.assertRaises(ValueError):
            pre.publish(self.root, "warm")
        self.jar.with_suffix(".jar.sha1").write_text(hashlib.sha1(b"other").hexdigest())
        with self.assertRaises(ValueError):
            pre.seed(self.root, self.cold)
        self.assertFalse(list(self.cold.iterdir()))

    def test_reject_retries_local_installs_and_links(self):
        self.receipt(retry="prerequisites")
        with self.assertRaises(ValueError):
            pre.publish(self.root, "warm")
        self.marker.write_text("library-1.0.jar>=\n")
        self.receipt()
        with self.assertRaises(ValueError):
            pre.publish(self.root, "warm")
        self.marker.write_text("library-1.0.jar>central=\n")
        self.receipt()
        pre.publish(self.root, "warm")
        self.jar.unlink()
        self.jar.symlink_to(self.marker)
        with self.assertRaises(MavenWorkspaceError):
            pre.seed(self.root, self.cold)
        self.assertFalse(list(self.cold.iterdir()))

    def test_reject_mutable_and_escaping_paths(self):
        for path in ("../a/b/1", "g/a/1-SNAPSHOT", "/tmp/release/1", "org/eclipse/rdf4j/x/1"):
            self.assertFalse(pre._release(Path(path) / "_remote.repositories"))


class BatchTest(unittest.TestCase):
    def test_selector_boundary(self):
        self.assertEqual("A,B#one", mvnf._batch_selector(["A", "B#one", "A"]))
        for values in (["A"], ["A", "B*"], ["A", "-DskipTests"], ["A", "B,C"]):
            with self.assertRaises(MavenWorkspaceError):
                mvnf._batch_selector(values)

    def test_require_every_selector(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp)
            report = build / "surefire-reports/TEST-A.xml"
            report.parent.mkdir()
            report.write_text('<testsuite><testcase classname="org.B" name="one"/>'
                              '<testcase classname="C" name="skip"><skipped/></testcase>'
                              '<testcase classname="A" name="two"/></testsuite>')
            mvnf._check_batch(build, ["A", "B#one"])
            for missing in ("C", "B#two", "D"):
                with self.assertRaises(MavenWorkspaceError):
                    mvnf._check_batch(build, ["A", missing])

    def test_batch_surefire_method_signatures(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp)
            report = build / "surefire-reports/TEST-A.xml"
            report.parent.mkdir()
            for suffix in ("()", "(File)", "(int, boolean)[1]", "(java.io.File, String[])", "(Outer$Inner, int...)"):
                with self.subTest(suffix=suffix):
                    report.write_text(f'<testsuite><testcase classname="org.B" name="one{suffix}"/>'
                                      '<testcase classname="A" name="two"/></testsuite>')
                    mvnf._check_batch(build, ["A", "B#one"])
            for name, status in (("one(File)", "<skipped/>"), ("one(File)", "<error/>"),
                                 ("one(File)", "<failure/>"), ("oneMore(File)", ""),
                                 ("one(File)[x]", ""), ("one[1]", ""), ("one(File) trailing", ""),
                                 ("one(File", ""), ("one(,)", ""), ("one(display name)", "")):
                with self.subTest(name=name, status=status):
                    report.write_text(f'<testsuite><testcase classname="org.B" name="{name}">{status}</testcase>'
                                      '<testcase classname="A" name="one(File)"/></testsuite>')
                    with self.assertRaisesRegex(MavenWorkspaceError, "B#one"):
                        mvnf._check_batch(build, ["A", "B#one"])

# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Run with python3 -B -m unittest discover -s assembly/src/test/python -v on Windows and POSIX with JDK 25."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

DIST = Path(__file__).resolve().parents[2] / "main" / "dist"
MAINS = {
    "console": "org.eclipse.rdf4j.console.Console",
    "lmdb-bulk-load": "org.eclipse.rdf4j.tools.lmdb.bulk.LmdbBulkLoad",
}
VECTOR = "jdk.incubator.vector"
WINDOWS = os.name == "nt"


class LauncherTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="rdf4j launcher ")
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        cls.bin = cls.root / "bin"
        cls.bin.mkdir()
        lib = cls.root / "lib"
        lib.mkdir()
        cls.env = os.environ.copy()
        for key in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS"):
            cls.env.pop(key, None)
        cls.env["JAVA"] = "invalid-inherited-java"
        cls.env["JDK_JAVA_OPTIONS"] = "-XX:ActiveProcessorCount=2"
        home = cls.env.get("JAVA_HOME")
        cls.jdk = Path(home) if home else Path(shutil.which("javac")).resolve().parents[1]
        java = cls.jdk / "bin" / ("java.exe" if WINDOWS else "java")
        subprocess.run([java, "--describe-module", VECTOR], check=True, env=cls.env, stdout=subprocess.PIPE)
        sources = []
        for launcher, main in MAINS.items():
            file = launcher + (".bat" if WINDOWS else ".sh")
            shutil.copyfile(DIST / file, cls.bin / file)
            package, name = main.rsplit(".", 1)
            source = cls.root / (name + ".java")
            source.write_text(f"""
                package {package};
                public class {name} {{
                    public static void main(String[] args) {{
                        System.out.println("{name}");
                        System.out.println(ModuleLayer.boot().findModule("{VECTOR}").isPresent());
                        System.out.println({name}.class.getModule().isNativeAccessEnabled());
                        for (String arg : args) System.out.println("arg=" + arg);
                        System.exit(17);
                    }}
                }}
            """, encoding="utf-8")
            sources.append(source)
        javac = cls.jdk / "bin" / ("javac.exe" if WINDOWS else "javac")
        subprocess.run([javac, "-J-XX:ActiveProcessorCount=2", "-proc:none",
                        "-d", cls.root, *sources], check=True, env=cls.env)
        with ZipFile(lib / "test.jar", "w") as jar:
            for main in MAINS.values():
                entry = main.replace(".", "/") + ".class"
                jar.write(cls.root / entry, entry)

    def test_installed_launchers(self):
        for launcher, main in MAINS.items():
            for vector in (True, False):
                for args in ([], ["--input", "file with spaces.nt", "value!"]):
                    with self.subTest(launcher=launcher, vector=vector, args=args):
                        env = self.env.copy()
                        env["PATH"] = str(self.jdk / "bin") + os.pathsep + env["PATH"]
                        env["JAVA_HOME"] = str(self.jdk if args else self.root / "invalid home")
                        if not vector:
                            env["JDK_JAVA_OPTIONS"] += " --limit-modules=java.base"
                        if WINDOWS:
                            cmd = [env["COMSPEC"], "/d", "/v:off", "/c", f"bin\\{launcher}.bat", *args]
                        else:
                            cmd = ["sh", self.bin / (launcher + ".sh"), *args]
                        run = subprocess.run(cmd, cwd=self.root, env=env, capture_output=True, text=True, timeout=30)
                        self.assertEqual(run.returncode, 17, run.stderr)
                        expected = args or (["--interactive"] if launcher == "lmdb-bulk-load" else [])
                        self.assertEqual(run.stdout.splitlines(), [
                            main.split(".")[-1], str(vector).lower(), str(launcher == "lmdb-bulk-load").lower(),
                            *["arg=" + arg for arg in expected]
                        ])

    def test_batch_launchers_gate_the_option(self):
        for launcher, main in MAINS.items():
            with self.subTest(launcher=launcher):
                script = (DIST / (launcher + ".bat")).read_text()
                self.assertIn('"%JAVA%" --describe-module jdk.incubator.vector', script)
                self.assertIn('&& set "VECTOR_OPTION=--add-modules=jdk.incubator.vector"', script)
                calls = [line for line in script.splitlines() if main in line]
                self.assertTrue(calls)
                for line in calls:
                    self.assertIn("%VECTOR_OPTION%", line)
                    self.assertIn('"%LIB_DIR%\\*"', line)
                    if launcher == "lmdb-bulk-load":
                        self.assertIn("--enable-native-access=ALL-UNNAMED", line)

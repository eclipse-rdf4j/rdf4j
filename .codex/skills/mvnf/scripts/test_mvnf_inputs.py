from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mvnf_install import _context, _sources


class InstallInputsTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        env = patch.dict(os.environ, {"HOME": str(self.root / "home")}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.write("pom.xml", "<project><groupId>g</groupId><artifactId>a</artifactId><version>1</version></project>")

    def write(self, name: str, text: str = "changed") -> Path:
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        return file

    def context(self, *args: str, named: bool = True) -> str:
        version = (f"Apache Maven 3.10.0\nMaven home: {self.root}/maven\n"
                   f"Java version: 27, vendor: Azul, runtime: {self.root}/jdk")
        return _context(self.root, "module", [sys.executable, "-o"], list(args), version, named=named)

    @unittest.skipUnless(os.name == "posix", "POSIX shell depth")
    def test_shell_nesting_keeps_compiler_profile_and_toolchain_checks(self) -> None:
        with patch.dict(os.environ, SHLVL="1"):
            before = self.context()
        with patch.dict(os.environ, SHLVL="2"):
            self.assertEqual(before, self.context())
            self.assertNotEqual(before, self.context("-Dmaven.compiler.release=26"))
            self.assertNotEqual(before, self.context("-Pother"))
            for key in ("JAVA_HOME", "MAVEN_OPTS", "JDK_JAVA_OPTIONS", "SHLVL_CONFIG"):
                with self.subTest(key=key), patch.dict(os.environ, {key: str(self.root / "changed")}):
                    self.assertNotEqual(before, self.context())

    def test_out_of_tree_inputs_change_the_build_proof(self) -> None:
        for name in (
            "edl-v1.0.txt", "tools/runtime-osgi/build.xml", "tools/workbench/package-lock.json",
            "tools/workbench/tsconfig.classic.json", "tools/workbench/vite.config.mts",
            "tools/workbench/scripts/license-bundle-inventory.mjs",
            "core/queryparser/sparql/JavaCC/patches/04-new.diff",
        ):
            with self.subTest(name=name):
                before = _sources(self.root)
                file = self.write(name)
                os.utime(file, (1, 1))
                self.assertNotEqual(before, _sources(self.root))
        before = _sources(self.root)
        self.write("tools/workbench/node_modules/vendor/generated.js")
        self.write("logs/notes.txt")
        self.assertEqual(before, _sources(self.root))

    def test_external_input_symlinks_fail_closed(self) -> None:
        file = self.write("tools/workbench/vite.config.mts")
        file.unlink()
        file.symlink_to(self.root / "pom.xml")
        with self.assertRaises(OSError):
            _sources(self.root)

    def test_maven_runtime_and_toolchain_inputs_are_independent_of_java_home(self) -> None:
        self.write("home/.m2/toolchains.xml", "<toolchains><toolchain><configuration>"
                   f"<jdkHome>{self.root}/other</jdkHome></configuration></toolchain></toolchains>")
        javac = "jdk/bin/javac.exe" if os.name == "nt" else "jdk/bin/javac"
        for name in (javac, "jdk/lib/ct.sym", "jdk/lib/modules", "other/lib/ct.sym"):
            with self.subTest(name=name):
                file = self.write(name, "initial")
                before = self.context()
                file.write_text("updated", encoding="utf-8")
                os.utime(file, (1, 1))
                self.assertNotEqual(before, self.context())
        before = self.context()
        (self.root / "jdk/legal/jdk.incubator.vector").mkdir(parents=True)
        self.assertNotEqual(before, self.context())

    def test_maven_distribution_matches_the_launcher_and_extensions(self) -> None:
        for name in ("bin/mvn", "bin/m2.conf", "boot/plexus-classworlds.jar", "lib/maven-core.jar",
                     "lib/ext/listener.jar", "lib/ext/hazelcast/adapter.jar", "conf/logging/filter.properties"):
            with self.subTest(file=name):
                (self.root / "maven" / name).parent.mkdir(parents=True, exist_ok=True)
                original = self.context()
                file = self.write("maven/" + name, "first")
                os.utime(file, (1, 1))
                added = self.context()
                self.assertNotEqual(original, added)
                self.assertEqual(added, self.context())
                file.write_text("other", encoding="utf-8")
                os.utime(file, (1, 1))
                self.assertNotEqual(added, self.context())
                file.unlink()
                self.assertEqual(original, self.context())

    def test_external_maven_extension_configuration_declines(self) -> None:
        with self.assertRaises(OSError):
            self.context("-Dmaven.ext.class.path=/external/listener.jar")
        for env in ({"MAVEN_OPTS": "-Dmaven.ext.class.path=/external/listener.jar"},
                    {"MAVEN_ARGS": "-Dmaven.conf=/external/conf"},
                    {"MAVEN_BASEDIR": "/external/project"}):
            with self.subTest(key=next(iter(env))), patch.dict(os.environ, env), self.assertRaises(OSError):
                self.context()
        self.write(".mvn/jvm.config", "-Dmaven.ext.class.path=/external/listener.jar")
        with self.assertRaises(OSError):
            self.context()

    def test_unresolved_toolchain_and_external_compiler_decline(self) -> None:
        with self.assertRaises(OSError):
            self.context("-Dmaven.compiler.executable=/other/javac")
        self.write("maven/conf/toolchains.xml", "<toolchains><toolchain><configuration>"
                   "<jdkHome>${env.OTHER}</jdkHome></configuration></toolchain></toolchains>")
        with self.assertRaises(OSError):
            self.context()

    def test_settings_profiles_cannot_import_untracked_compiler_inputs(self) -> None:
        for path in ("home/.m2/settings.xml", "maven/conf/settings.xml"):
            for item in ("<activation><file><missing>/external/flag</missing></file></activation>",
                         "<activation><property><name>!it.test</name></property></activation>",
                         "<properties><maven.compiler.executable>/external/javac</maven.compiler.executable>"
                         "</properties>"):
                settings = self.write(path, "<settings><profiles><profile><id>local</id>" + item
                                      + "</profile></profiles></settings>")
                with self.subTest(path=path, value=item), self.assertRaises(OSError):
                    self.context()
                settings.unlink()

    def test_workspace_arguments_are_volatile_only_when_runner_owned(self) -> None:
        for option in ("-Dmaven.repo.local.head=", "-Drdf4j.build.root="):
            self.assertNotEqual(self.context(named=False), self.context(option + "/other", named=False))
            self.assertEqual(self.context(), self.context(option + "/other"))

    def test_indirect_java_compiler_options_cannot_authorize_build_reuse(self) -> None:
        options = self.write("compiler.args", "-Dmaven.compiler.release=25")
        for key in ("MAVEN_OPTS", "JDK_JAVA_OPTIONS"):
            with self.subTest(key=key), patch.dict(os.environ, {key: f"-Xmx1g @{options}"}):
                with self.assertRaises(OSError):
                    self.context()
        self.write(".mvn/jvm.config", f"@{options}\n")
        with self.assertRaises(OSError):
            self.context()

    def test_external_compiler_property_from_jvm_configuration_declines(self) -> None:
        with patch.dict(os.environ, {"MAVEN_OPTS": "-Dmaven.compiler.executable=/other/javac"}):
            with self.assertRaises(OSError):
                self.context()
        self.write(".mvn/jvm.config", "-Dmaven.compiler.executable=/other/javac")
        with self.assertRaises(OSError):
            self.context()

    def test_redirected_maven_user_home_declines_untracked_settings(self) -> None:
        redirect = f"-Duser.home={self.root}/other"
        self.write("other/.m2/settings.xml", "<settings/>")
        for variable in ("MAVEN_OPTS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS", "MAVEN_ARGS"):
            with self.subTest(variable=variable), patch.dict(os.environ, {variable: f"-Dfile.encoding=UTF-8 {redirect}"}):
                with self.assertRaises(OSError):
                    self.context()
        with self.assertRaises(OSError):
            self.context(redirect, named=False)
        self.write(".mvn/jvm.config", redirect)
        with self.assertRaises(OSError):
            self.context()

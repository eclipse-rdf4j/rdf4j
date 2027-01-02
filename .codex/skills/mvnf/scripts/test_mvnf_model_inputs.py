from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

from maven_workspace import create_workspace_paths
from mvnf_install import _outputs, _sources, choose_build, verify_install


class ModelInputsTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.pom("", "<modules><module>app</module></modules>")

    def pom(self, module: str, content: str) -> None:
        directory = self.root / module
        directory.mkdir(exist_ok=True, parents=True)
        (directory / "pom.xml").write_text(
            '<project xmlns="http://maven.apache.org/POM/4.0.0"><groupId>g</groupId>'
            f'<artifactId>{module or "root"}</artifactId><version>1</version>{content}</project>'
        )

    def test_unknown_build_roots_decline_even_in_profiles(self) -> None:
        for body in (
            "<resources><resource><directory>extras</directory></resource></resources>",
            "<resources><resource><directory>src/main/../../outside</directory></resource></resources>",
            "<resources><resource><directory>${maven.multiModuleProjectDirectory}</directory></resource></resources>",
            "<testResources><testResource><directory>fixtures</directory></testResource></testResources>",
            "<sourceDirectory>${external.sources}</sourceDirectory>",
            "<outputDirectory>somewhere</outputDirectory>",
            "<filters><filter>custom.properties</filter></filters>",
        ):
            with self.subTest(body=body):
                self.pom("app", f"<profiles><profile><id>opt</id><build>{body}</build></profile></profiles>")
                with self.assertRaises(OSError):
                    _sources(self.root)

    def test_untracked_activation_is_not_a_cache_input(self) -> None:
        for trigger in (
            "<file><exists>enabled.txt</exists></file>",
            "<file><missing>generated/input</missing></file>",
            "<property><name>test</name></property>",
        ):
            with self.subTest(trigger=trigger):
                self.pom("app", f"<profiles><profile><id>opt</id><activation>{trigger}</activation></profile></profiles>")
                with self.assertRaises(OSError):
                    _sources(self.root)

    def test_standard_inputs_stay_eligible(self) -> None:
        self.pom("app", "<build><resources><resource><directory>${project.basedir}/src/main/resources</directory>"
                 "</resource></resources></build>")
        self.assertIn("app/pom.xml", _sources(self.root))

    def test_aliased_pom_does_not_hide_the_module_source_tree(self) -> None:
        self.pom("elsewhere", "")
        (self.root / "app").mkdir()
        (self.root / "app/pom.xml").symlink_to(self.root / "elsewhere/pom.xml")
        with self.assertRaises(OSError):
            _sources(self.root)


    def test_workbench_install_marker_affects_client_receipt_only(self) -> None:
        (self.root / ".m2_repo").mkdir()
        boot = self.root / "tools/server-boot/target"
        core = self.root / "core/module/target"
        boot.mkdir(parents=True)
        core.mkdir(parents=True)
        server_before = _outputs(self.root, None, boot)
        core_before = _outputs(self.root, None, core)
        (self.root / "tools/workbench/node_modules").mkdir(parents=True)
        self.assertNotEqual(server_before, _outputs(self.root, None, boot))
        self.assertEqual(core_before, _outputs(self.root, None, core))

    def test_generated_input_drift_cannot_reuse_a_clean_install(self) -> None:
        self.pom("app", """
            <build><plugins><plugin>
              <groupId>org.codehaus.mojo</groupId><artifactId>build-helper-maven-plugin</artifactId>
              <executions><execution><goals><goal>add-source</goal></goals>
                <configuration><sources><source>external</source></sources></configuration>
              </execution></executions>
            </plugin></plugins></build>""")
        external = self.root / "app/external/Generated.java"
        external.parent.mkdir()
        external.write_text("class A {}")
        paths = create_workspace_paths(self.root, "test")
        build = paths.build_root / "g/app/1"
        (build / "classes").mkdir(parents=True)
        (build / "classes/A.class").write_bytes(b"old")
        (paths.repository / "installed.jar").write_bytes(b"installed")
        args = (self.root, paths, "app", build, [sys.executable, "-o", "-Pquick", "install"],
                [sys.executable, "-o", "-pl", "app", "-Dtest=AppTest", "verify"], "version")
        verify_install(choose_build(*args, clean=True), *args, "first")
        original = external.stat()
        external.write_text("class B {}")
        os.utime(external, ns=(original.st_atime_ns, original.st_mtime_ns))
        repeat = choose_build(*args, clean=False)
        self.assertTrue(repeat.install and repeat.clean, repeat.reason)
        self.assertIsNone(repeat.sources)

    def test_untracked_generators_and_libraries_decline_even_in_profiles(self) -> None:
        for plugin in (
            "<artifactId>protobuf-maven-plugin</artifactId>",
            "<artifactId>build-helper-maven-plugin</artifactId><executions><execution>"
            "<goals><goal>add-resource</goal></goals></execution></executions>",
            "<artifactId>maven-compiler-plugin</artifactId><configuration>"
            "<generatedSourcesDirectory>outside</generatedSourcesDirectory></configuration>",
            "<artifactId>exec-maven-plugin</artifactId><executions><execution>"
            "<phase>generate-test-sources</phase></execution></executions>",
            "<artifactId>build-helper-maven-plugin</artifactId><executions><execution>"
            "<goals><goal>add-test-source</goal></goals></execution></executions>",
            "<artifactId>maven-compiler-plugin</artifactId><configuration>"
            "<annotationProcessorPaths><path><groupId>sample</groupId><artifactId>api</artifactId>"
            "</path></annotationProcessorPaths></configuration>",
        ):
            with self.subTest(plugin=plugin):
                self.pom("app", "<profiles><profile><id>opt</id><build><pluginManagement><plugins>"
                         f"<plugin>{plugin}</plugin></plugins></pluginManagement></build></profile></profiles>")
                with self.assertRaises(OSError):
                    _sources(self.root)
        self.pom("app", "<dependencies><dependency><scope>system</scope>"
                 "<systemPath>${basedir}/custom.jar</systemPath></dependency></dependencies>")
        with self.assertRaises(OSError):
            _sources(self.root)

    def test_standard_jmh_processor_can_still_be_verified(self) -> None:
        self.pom("app", "<build><plugins><plugin><artifactId>maven-compiler-plugin</artifactId>"
                 "<configuration><annotationProcessorPaths><path><groupId>org.openjdk.jmh</groupId>"
                 "<artifactId>jmh-generator-annprocess</artifactId><version>${jmhVersion}</version>"
                 "</path></annotationProcessorPaths></configuration></plugin></plugins></build>")
        self.assertIn("app/pom.xml", _sources(self.root))

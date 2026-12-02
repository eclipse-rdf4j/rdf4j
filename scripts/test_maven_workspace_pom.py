#!/usr/bin/env python3

from __future__ import annotations

import re
import subprocess
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
POM = REPOSITORY_ROOT / "pom.xml"
ASSEMBLY_POM = REPOSITORY_ROOT / "assembly" / "pom.xml"
WORKBENCH_POM = REPOSITORY_ROOT / "tools" / "workbench" / "pom.xml"
SDK_DESCRIPTOR = REPOSITORY_ROOT / "assembly" / "src" / "main" / "assembly" / "sdk.xml"
MAVEN_NAMESPACE = {"m": "http://maven.apache.org/POM/4.0.0"}
PROPERTY_PATTERN = re.compile(r"\$\{([^}]+)}")
TMPDIR_ARG_LINE_PROPERTY = "rdf4j.test.tmpdirArgLine"


def _text(element: ET.Element, path: str) -> str | None:
    child = element.find(path, MAVEN_NAMESPACE)
    return child.text.strip() if child is not None and child.text else None


def _expand(template: str, properties: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in properties:
            raise AssertionError(f"unresolved Maven model property: {name}")
        return properties[name]

    return PROPERTY_PATTERN.sub(replace, template)


class MavenWorkspacePomModelTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.project = ET.parse(POM).getroot()
        cls.assembly_project = ET.parse(ASSEMBLY_POM).getroot()
        cls.workbench_project = ET.parse(WORKBENCH_POM).getroot()
        cls.sdk_descriptor = ET.parse(SDK_DESCRIPTOR).getroot()

    def _workspace_profile(self) -> ET.Element:
        for profile in self.project.findall("m:profiles/m:profile", MAVEN_NAMESPACE):
            if _text(profile, "m:id") == "workspace-build-root":
                return profile
        self.fail("root pom.xml must declare the workspace-build-root profile")

    def test_workspace_build_root_profile_is_inactive_without_user_property(self) -> None:
        profile = self._workspace_profile()

        self.assertEqual(
            _text(profile, "m:activation/m:property/m:name"),
            "rdf4j.build.root",
            "workspace output redirection must require the explicit rdf4j.build.root user property",
        )
        self.assertIsNone(
            _text(profile, "m:activation/m:property/m:value"),
            "any supplied rdf4j.build.root path should activate the profile",
        )
        self.assertIsNone(
            _text(profile, "m:activation/m:activeByDefault"),
            "ordinary Maven builds must not activate workspace output redirection",
        )
        self.assertIsNone(
            _text(self.project, "m:build/m:directory"),
            "the base model must retain Maven's module-local target default",
        )

    def test_normal_and_workspace_models_resolve_disjoint_build_and_test_paths(self) -> None:
        profile = self._workspace_profile()
        build_template = _text(profile, "m:build/m:directory")
        self.assertEqual(
            build_template,
            "${rdf4j.build.root}/${project.groupId}/${project.artifactId}/${project.version}",
        )
        test_output_template = _text(self.project, "m:properties/m:rdf4j.test.outputDirectory")
        self.assertEqual(test_output_template, "${project.build.directory}")

        module_directory = REPOSITORY_ROOT / "core" / "queryalgebra" / "evaluation"
        normal_build = module_directory / "target"
        workspace_root = REPOSITORY_ROOT / ".mvnf" / "workspaces" / "model-test" / "build"
        workspace_build = Path(
            _expand(
                build_template,
                {
                    "rdf4j.build.root": str(workspace_root),
                    "project.groupId": "org.eclipse.rdf4j",
                    "project.artifactId": "rdf4j-queryalgebra-evaluation",
                    "project.version": "6.1.0-SNAPSHOT",
                },
            )
        )
        normal_test_output = Path(
            _expand(test_output_template, {"project.build.directory": str(normal_build)})
        )
        workspace_test_output = Path(
            _expand(test_output_template, {"project.build.directory": str(workspace_build)})
        )

        self.assertEqual(normal_build, module_directory / "target")
        self.assertEqual(normal_test_output, normal_build)
        self.assertEqual(
            workspace_build,
            workspace_root
            / "org.eclipse.rdf4j"
            / "rdf4j-queryalgebra-evaluation"
            / "6.1.0-SNAPSHOT",
        )
        self.assertEqual(workspace_test_output, workspace_build)
        self.assertFalse(workspace_build.is_relative_to(module_directory))

    def test_workspace_stages_mockito_javaagent_under_isolated_build_directory(self) -> None:
        profile = self._workspace_profile()
        expected_agent = (
            "-javaagent:${project.build.directory}/test-agents/"
            "mockito-core-${mockito.version}.jar"
        )

        with self.subTest(contract="workspace agent path"):
            self.assertEqual(
                _text(profile, "m:properties/m:mockito.javaagent"),
                expected_agent,
                "workspace tests must not address either repository layer directly",
            )
        with self.subTest(contract="normal build compatibility"):
            self.assertEqual(
                _text(self.project, "m:properties/m:mockito.javaagent"),
                "-javaagent:${settings.localRepository}/org/mockito/mockito-core/"
                "${mockito.version}/mockito-core-${mockito.version}.jar",
            )
        with self.subTest(contract="quick-build skip default"):
            self.assertEqual(_text(self.project, "m:properties/m:skipTests"), "false")
            quick_profile = next(
                candidate
                for candidate in self.project.findall("m:profiles/m:profile", MAVEN_NAMESPACE)
                if _text(candidate, "m:id") == "quick"
            )
            self.assertEqual(_text(quick_profile, "m:properties/m:skipTests"), "true")

        dependency_plugins = [
            plugin
            for plugin in profile.findall("m:build/m:plugins/m:plugin", MAVEN_NAMESPACE)
            if _text(plugin, "m:artifactId") == "maven-dependency-plugin"
        ]
        with self.subTest(contract="workspace resolver staging"):
            self.assertEqual(
                len(dependency_plugins),
                1,
                "the workspace profile must resolve and stage the agent through Maven",
            )
        if len(dependency_plugins) != 1:
            return

        plugin = dependency_plugins[0]
        execution = next(
            (
                candidate
                for candidate in plugin.findall("m:executions/m:execution", MAVEN_NAMESPACE)
                if _text(candidate, "m:id") == "stage-workspace-mockito-javaagent"
            ),
            None,
        )
        self.assertIsNotNone(execution)
        if execution is None:
            return

        self.assertIsNone(_text(plugin, "m:version"), "reuse the root's managed plugin version")
        self.assertNotEqual(_text(plugin, "m:inherited"), "false")
        self.assertEqual(_text(execution, "m:phase"), "process-test-classes")
        self.assertEqual(
            [goal.text.strip() for goal in execution.findall("m:goals/m:goal", MAVEN_NAMESPACE)],
            ["copy"],
        )
        configuration = execution.find("m:configuration", MAVEN_NAMESPACE)
        self.assertIsNotNone(configuration)
        if configuration is None:
            return
        self.assertEqual(_text(configuration, "m:skip"), "${skipTests}")
        self.assertEqual(
            _text(configuration, "m:outputDirectory"),
            "${project.build.directory}/test-agents",
        )
        artifact = configuration.find("m:artifactItems/m:artifactItem", MAVEN_NAMESPACE)
        self.assertIsNotNone(artifact)
        if artifact is None:
            return
        self.assertEqual(_text(artifact, "m:groupId"), "org.mockito")
        self.assertEqual(_text(artifact, "m:artifactId"), "mockito-core")
        self.assertEqual(_text(artifact, "m:version"), "${mockito.version}")
        self.assertEqual(_text(artifact, "m:type"), "jar")

    def test_workspace_disables_legacy_local_obr_index_writes(self) -> None:
        profile = self._workspace_profile()
        bundle_plugins = [
            plugin
            for plugin in profile.findall("m:build/m:plugins/m:plugin", MAVEN_NAMESPACE)
            if _text(plugin, "m:artifactId") == "maven-bundle-plugin"
        ]

        self.assertEqual(len(bundle_plugins), 1)
        self.assertEqual(
            _text(bundle_plugins[0], "m:configuration/m:obrRepository"),
            "NONE",
            "workspace installs must not rewrite the shared local repository's OBR index",
        )

    def test_shade_uses_unique_dependency_reduced_pom_names(self) -> None:
        shade_plugins = [
            plugin
            for plugin in self.project.findall(
                "m:build/m:pluginManagement/m:plugins/m:plugin", MAVEN_NAMESPACE
            )
            if _text(plugin, "m:artifactId") == "maven-shade-plugin"
        ]

        self.assertEqual(len(shade_plugins), 1)
        self.assertEqual(
            _text(shade_plugins[0], "m:configuration/m:generateUniqueDependencyReducedPom"),
            "true",
            "parallel Shade executions must never overwrite dependency-reduced-pom.xml",
        )

    def test_normal_and_workspace_models_resolve_disjoint_test_temporary_directories(self) -> None:
        profile = self._workspace_profile()
        normal_template = _text(self.project, "m:properties/m:rdf4j.test.tmpDirectory")
        workspace_template = _text(profile, "m:properties/m:rdf4j.test.tmpDirectory")

        self.assertEqual(normal_template, "${project.build.directory}/tmp")
        self.assertIsNone(
            _text(self.project, "m:properties/m:rdf4j.test.tmpRoot"),
            "rdf4j.test.tmpRoot is runner-owned and must only exist as a workspace user property",
        )
        self.assertEqual(
            workspace_template,
            "${rdf4j.test.tmpRoot}/${project.groupId}/${project.artifactId}/${project.version}",
        )

        normal_build_directory = "/checkout/core/queryrender/target"
        workspace_tmp_root = "/tmp/rdf4j-workspaces/model-test/tmp/run-123"
        normal_tmp = _expand(normal_template, {"project.build.directory": normal_build_directory})
        workspace_tmp = _expand(
            workspace_template,
            {
                "rdf4j.test.tmpRoot": workspace_tmp_root,
                "project.groupId": "org.eclipse.rdf4j",
                "project.artifactId": "rdf4j-queryalgebra-evaluation",
                "project.version": "6.1.0-SNAPSHOT",
            },
        )

        self.assertEqual(normal_tmp, normal_build_directory + "/tmp")
        self.assertEqual(
            workspace_tmp,
            workspace_tmp_root
            + "/org.eclipse.rdf4j/rdf4j-queryalgebra-evaluation/6.1.0-SNAPSHOT",
        )

    def test_surefire_and_failsafe_preserve_normal_tmp_and_isolate_workspace_tmp(self) -> None:
        plugins = {
            _text(plugin, "m:artifactId"): plugin
            for plugin in self.project.findall(
                "m:build/m:pluginManagement/m:plugins/m:plugin", MAVEN_NAMESPACE
            )
        }
        workspace_plugins = {
            _text(plugin, "m:artifactId"): plugin
            for plugin in self._workspace_profile().findall(
                "m:build/m:plugins/m:plugin", MAVEN_NAMESPACE
            )
        }

        for artifact_id in ("maven-surefire-plugin", "maven-failsafe-plugin"):
            with self.subTest(plugin=artifact_id):
                plugin = plugins[artifact_id]
                self.assertEqual(
                    _text(
                        plugin,
                        "m:configuration/m:systemPropertyVariables/m:rdf4j.test.outputDirectory",
                    ),
                    "${project.build.directory}",
                )
                self.assertEqual(
                    _text(
                        plugin,
                        "m:configuration/m:systemPropertyVariables/m:rdf4j.test.tmpDirectory",
                    ),
                    "${rdf4j.test.tmpDirectory}",
                )
                self.assertIsNone(
                    _text(plugin, "m:configuration/m:systemPropertyVariables/m:java.io.tmpdir"),
                    "normal Maven test forks must retain their existing java.io.tmpdir",
                )
                self.assertEqual(
                    _text(
                        workspace_plugins[artifact_id],
                        "m:configuration/m:systemPropertyVariables/m:java.io.tmpdir",
                    ),
                    "${rdf4j.test.tmpDirectory}",
                    "workspace test forks must use the run-local temporary directory",
                )

    def test_workspace_test_forks_start_with_redirected_java_io_tmpdir(self) -> None:
        # JDK 17+ captures the default temporary directory when the JVM starts, so Files.createTempFile and
        # Files.createTempDirectory ignore a java.io.tmpdir system property applied after the fork has started.
        profile = self._workspace_profile()
        plugins = {
            _text(plugin, "m:artifactId"): plugin
            for plugin in self.project.findall(
                "m:build/m:pluginManagement/m:plugins/m:plugin", MAVEN_NAMESPACE
            )
        }
        workspace_plugins = {
            _text(plugin, "m:artifactId"): plugin
            for plugin in profile.findall("m:build/m:plugins/m:plugin", MAVEN_NAMESPACE)
        }
        normal_fragment = self.project.find(f"m:properties/m:{TMPDIR_ARG_LINE_PROPERTY}", MAVEN_NAMESPACE)
        workspace_fragment = _text(profile, f"m:properties/m:{TMPDIR_ARG_LINE_PROPERTY}")

        self.assertIsNotNone(normal_fragment, "the base model must declare the tmpdir argLine fragment")
        if normal_fragment is None:
            return
        self.assertFalse(
            (normal_fragment.text or "").strip(),
            "normal Maven test forks must not receive a java.io.tmpdir JVM argument",
        )
        self.assertEqual(workspace_fragment, "-Djava.io.tmpdir=${rdf4j.test.tmpDirectory}")
        if workspace_fragment is None:
            return

        workspace_tmp = "/checkout/.mvnf/workspaces/model-test/tmp/run-123/org.eclipse.rdf4j/rdf4j-x/6.1.0-SNAPSHOT"
        for artifact_id in ("maven-surefire-plugin", "maven-failsafe-plugin"):
            with self.subTest(plugin=artifact_id):
                template = _text(plugins[artifact_id], "m:configuration/m:argLine")
                self.assertEqual(
                    template,
                    "@{argLine} ${mockito.javaagent} -Xmx16G -Djava.awt.headless=true ${"
                    + TMPDIR_ARG_LINE_PROPERTY
                    + "}",
                )
                self.assertIsNone(
                    _text(workspace_plugins[artifact_id], "m:configuration/m:argLine"),
                    "the workspace profile fills the fragment instead of replacing the shared argLine",
                )
                if template is None:
                    continue
                normal = _expand(
                    template,
                    {"mockito.javaagent": "-javaagent:/agent.jar", TMPDIR_ARG_LINE_PROPERTY: ""},
                )
                workspace = _expand(
                    template,
                    {
                        "mockito.javaagent": "-javaagent:/agent.jar",
                        TMPDIR_ARG_LINE_PROPERTY: _expand(
                            workspace_fragment, {"rdf4j.test.tmpDirectory": workspace_tmp}
                        ),
                    },
                )
                self.assertNotIn("java.io.tmpdir", normal)
                self.assertEqual(
                    normal.split(),
                    ["@{argLine}", "-javaagent:/agent.jar", "-Xmx16G", "-Djava.awt.headless=true"],
                )
                self.assertEqual(
                    workspace.split(),
                    [
                        "@{argLine}",
                        "-javaagent:/agent.jar",
                        "-Xmx16G",
                        "-Djava.awt.headless=true",
                        "-Djava.io.tmpdir=" + workspace_tmp,
                    ],
                )

    def test_every_test_fork_arg_line_carries_the_tmpdir_fragment(self) -> None:
        tracked_poms = subprocess.run(
            ["git", "ls-files", "--", "pom.xml", "*/pom.xml"],
            cwd=REPOSITORY_ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.split()
        arg_lines: list[tuple[str, str]] = []
        for relative_pom in tracked_poms:
            for element in ET.parse(REPOSITORY_ROOT / relative_pom).getroot().iter(
                f"{{{MAVEN_NAMESPACE['m']}}}argLine"
            ):
                if element.text and element.text.strip():
                    arg_lines.append((relative_pom, element.text.strip()))

        self.assertGreaterEqual(len(arg_lines), 3, "root Surefire, root Failsafe and the LMDB vector execution")
        for relative_pom, arg_line in arg_lines:
            with self.subTest(pom=relative_pom, argLine=arg_line):
                self.assertTrue(arg_line.startswith("@{argLine} "), "keep JaCoCo's late-bound argLine first")
                self.assertIn("${" + TMPDIR_ARG_LINE_PROPERTY + "}", arg_line.split())

    def test_unique_shade_state_is_ignored(self) -> None:
        ignore_lines = {
            line.strip()
            for line in (REPOSITORY_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        }
        formatting_profile = next(
            profile
            for profile in self.project.findall("m:profiles/m:profile", MAVEN_NAMESPACE)
            if _text(profile, "m:id") == "formatting"
        )
        spotless = next(
            plugin
            for plugin in formatting_profile.findall("m:build/m:plugins/m:plugin", MAVEN_NAMESPACE)
            if _text(plugin, "m:artifactId") == "spotless-maven-plugin"
        )
        spotless_excludes = {
            exclude.text.strip()
            for exclude in spotless.findall(
                "m:configuration/m:formats/m:format/m:excludes/m:exclude", MAVEN_NAMESPACE
            )
            if exclude.text
        }

        self.assertIn(
            "dependency-reduced-pom-*.xml",
            ignore_lines,
            "Shade 3.5.1 unique dependency-reduced POMs must not pollute module source directories",
        )
        self.assertNotIn(
            "drp-*.pom",
            ignore_lines,
            "Shade does not use the historical drp-*.pom filename pattern",
        )
        self.assertIn(
            "**/dependency-reduced-pom-*.xml",
            spotless_excludes,
            "Spotless must not mutate generated per-workspace Shade state",
        )

    def test_assembly_shade_output_follows_project_build_directory(self) -> None:
        assembly_plugins = {
            _text(plugin, "m:artifactId"): plugin
            for plugin in self.assembly_project.findall("m:build/m:plugins/m:plugin", MAVEN_NAMESPACE)
        }
        shade = assembly_plugins["maven-shade-plugin"]
        self.assertEqual(
            _text(shade, "m:configuration/m:outputFile"),
            "${project.build.directory}/eclipse-rdf4j-${project.version}-onejar.jar",
            "the one-jar must follow the assembly module's isolated build directory",
        )

    def test_workbench_consumes_named_server_war_path(self) -> None:
        workbench_plugins = {
            _text(plugin, "m:artifactId"): plugin
            for plugin in self.workbench_project.findall(
                "m:build/m:plugins/m:plugin", MAVEN_NAMESPACE
            )
        }
        jetty = workbench_plugins["jetty-ee11-maven-plugin"]
        self.assertEqual(
            _text(
                jetty,
                "m:configuration/m:contextHandlers/m:contextHandler/m:war",
            ),
            "${rdf4j.server.war}",
            "the workbench must consume the root model's named server-WAR producer path",
        )

    def test_sdk_descriptor_consumes_named_producer_paths(self) -> None:
        file_set_directories = [
            element.text.strip()
            for element in self.sdk_descriptor.findall("fileSets/fileSet/directory")
            if element.text
        ]
        file_sources = [
            element.text.strip()
            for element in self.sdk_descriptor.findall("files/file/source")
            if element.text
        ]

        self.assertEqual(
            (file_set_directories, file_sources[:2]),
            (
                ["..", "${rdf4j.apidocs.directory}"],
                ["${rdf4j.server.war}", "${rdf4j.workbench.war}"],
            ),
        )
        self.assertNotIn("../target/site/apidocs", file_set_directories)
        self.assertNotIn("../tools/server/target/rdf4j-server.war", file_sources)
        self.assertNotIn("../tools/workbench/target/rdf4j-workbench.war", file_sources)

    def test_normal_and_workspace_producer_paths_preserve_targets_and_full_gavs(self) -> None:
        profile = self._workspace_profile()
        property_names = (
            "rdf4j.apidocs.directory",
            "rdf4j.server.war",
            "rdf4j.workbench.war",
        )
        normal_templates = {
            name: _text(self.project, f"m:properties/m:{name}") for name in property_names
        }
        workspace_templates = {
            name: _text(profile, f"m:properties/m:{name}") for name in property_names
        }

        for name in property_names:
            with self.subTest(model="normal", property=name):
                self.assertIsNotNone(normal_templates[name])
            with self.subTest(model="workspace", property=name):
                self.assertIsNotNone(workspace_templates[name])

        if any(template is None for template in (*normal_templates.values(), *workspace_templates.values())):
            return

        normal_values = {
            name: Path(
                _expand(
                    normal_templates[name],
                    {
                        "maven.multiModuleProjectDirectory": str(REPOSITORY_ROOT),
                        "project.groupId": "org.eclipse.rdf4j",
                        "project.version": "6.1.0-SNAPSHOT",
                    },
                )
            )
            for name in property_names
        }
        workspace_root = REPOSITORY_ROOT / ".mvnf" / "workspaces" / "model-test" / "build"
        workspace_values = {
            name: Path(
                _expand(
                    workspace_templates[name],
                    {
                        "rdf4j.build.root": str(workspace_root),
                        "project.groupId": "org.eclipse.rdf4j",
                        "project.version": "6.1.0-SNAPSHOT",
                    },
                )
            )
            for name in property_names
        }

        self.assertEqual(normal_values["rdf4j.apidocs.directory"], REPOSITORY_ROOT / "target/site/apidocs")
        self.assertEqual(
            normal_values["rdf4j.server.war"],
            REPOSITORY_ROOT / "tools/server/target/rdf4j-server.war",
        )
        self.assertEqual(
            normal_values["rdf4j.workbench.war"],
            REPOSITORY_ROOT / "tools/workbench/target/rdf4j-workbench.war",
        )
        self.assertEqual(
            workspace_values["rdf4j.apidocs.directory"],
            workspace_root / "org.eclipse.rdf4j/rdf4j/6.1.0-SNAPSHOT/site/apidocs",
        )
        self.assertEqual(
            workspace_values["rdf4j.server.war"],
            workspace_root
            / "org.eclipse.rdf4j/rdf4j-http-server/6.1.0-SNAPSHOT/rdf4j-server.war",
        )
        self.assertEqual(
            workspace_values["rdf4j.workbench.war"],
            workspace_root
            / "org.eclipse.rdf4j/rdf4j-http-workbench/6.1.0-SNAPSHOT/rdf4j-workbench.war",
        )


def text(element: ET.Element, path: str) -> str | None:
    child = element.find(path, MAVEN_NAMESPACE)
    return child.text.strip() if child is not None and child.text else None


def plugin(element: ET.Element, path: str, artifact_id: str) -> ET.Element:
    match = next(
        (
            candidate
            for candidate in element.findall(path, MAVEN_NAMESPACE)
            if text(candidate, "m:artifactId") == artifact_id
        ),
        None,
    )
    if match is None:
        raise AssertionError(f"missing Maven plugin {artifact_id}")
    return match


class MavenWorkspacePomTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = ET.parse(REPOSITORY_ROOT / "pom.xml").getroot()
        cls.assembly = ET.parse(REPOSITORY_ROOT / "assembly" / "pom.xml").getroot()
        cls.workbench = ET.parse(REPOSITORY_ROOT / "tools" / "workbench" / "pom.xml").getroot()
        cls.sdk = ET.parse(
            REPOSITORY_ROOT / "assembly" / "src" / "main" / "assembly" / "sdk.xml"
        ).getroot()

    def workspace_profile(self) -> ET.Element:
        profile = next(
            (
                candidate
                for candidate in self.root.findall("m:profiles/m:profile", MAVEN_NAMESPACE)
                if text(candidate, "m:id") == "workspace-build-root"
            ),
            None,
        )
        self.assertIsNotNone(profile, "root pom.xml must declare workspace-build-root")
        assert profile is not None
        return profile

    def test_workspace_profile_routes_full_gav_outputs(self) -> None:
        profile = self.workspace_profile()
        self.assertEqual(text(profile, "m:activation/m:property/m:name"), "rdf4j.build.root")
        self.assertIsNone(text(profile, "m:activation/m:activeByDefault"))
        self.assertIsNone(text(self.root, "m:build/m:directory"))
        self.assertEqual(
            text(profile, "m:build/m:directory"),
            "${rdf4j.build.root}/${project.groupId}/${project.artifactId}/${project.version}",
        )
        self.assertEqual(
            text(self.root, "m:properties/m:rdf4j.test.outputDirectory"),
            "${project.build.directory}",
        )
        self.assertEqual(
            text(self.root, "m:properties/m:rdf4j.test.tmpDirectory"),
            "${project.build.directory}/tmp",
        )
        self.assertEqual(
            text(profile, "m:properties/m:rdf4j.test.tmpDirectory"),
            "${rdf4j.test.tmpRoot}/${project.groupId}/${project.artifactId}/${project.version}",
        )

    def test_workspace_profile_isolates_agent_and_plugin_writes(self) -> None:
        profile = self.workspace_profile()
        self.assertEqual(
            text(profile, "m:properties/m:mockito.javaagent"),
            "-javaagent:${project.build.directory}/test-agents/mockito-core-${mockito.version}.jar",
        )
        self.assertEqual(
            text(
                plugin(profile, "m:build/m:plugins/m:plugin", "maven-bundle-plugin"),
                "m:configuration/m:obrRepository",
            ),
            "NONE",
        )
        dependency = plugin(profile, "m:build/m:plugins/m:plugin", "maven-dependency-plugin")
        execution = next(
            (
                candidate
                for candidate in dependency.findall("m:executions/m:execution", MAVEN_NAMESPACE)
                if text(candidate, "m:id") == "stage-workspace-mockito-javaagent"
            ),
            None,
        )
        self.assertIsNotNone(execution)
        assert execution is not None
        self.assertEqual(text(execution, "m:phase"), "process-test-classes")
        self.assertEqual(text(execution, "m:configuration/m:skip"), "${skipTests}")
        self.assertEqual(
            text(execution, "m:configuration/m:outputDirectory"),
            "${project.build.directory}/test-agents",
        )

    def test_test_plugins_route_reports_and_temporary_files(self) -> None:
        profile = self.workspace_profile()
        for artifact_id in ("maven-surefire-plugin", "maven-failsafe-plugin"):
            with self.subTest(plugin=artifact_id):
                managed = plugin(
                    self.root,
                    "m:build/m:pluginManagement/m:plugins/m:plugin",
                    artifact_id,
                )
                workspace = plugin(profile, "m:build/m:plugins/m:plugin", artifact_id)
                self.assertEqual(
                    text(
                        managed,
                        "m:configuration/m:systemPropertyVariables/m:rdf4j.test.outputDirectory",
                    ),
                    "${project.build.directory}",
                )
                self.assertEqual(
                    text(
                        managed,
                        "m:configuration/m:systemPropertyVariables/m:rdf4j.test.tmpDirectory",
                    ),
                    "${rdf4j.test.tmpDirectory}",
                )
                self.assertIsNone(
                    text(managed, "m:configuration/m:systemPropertyVariables/m:java.io.tmpdir")
                )
                self.assertEqual(
                    text(workspace, "m:configuration/m:systemPropertyVariables/m:java.io.tmpdir"),
                    "${rdf4j.test.tmpDirectory}",
                )

    def test_parallel_shade_state_is_unique_and_ignored(self) -> None:
        shade = plugin(
            self.root,
            "m:build/m:pluginManagement/m:plugins/m:plugin",
            "maven-shade-plugin",
        )
        self.assertEqual(
            text(shade, "m:configuration/m:generateUniqueDependencyReducedPom"), "true"
        )
        ignored = (REPOSITORY_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn("dependency-reduced-pom-*.xml", ignored)
        formatting = next(
            candidate
            for candidate in self.root.findall("m:profiles/m:profile", MAVEN_NAMESPACE)
            if text(candidate, "m:id") == "formatting"
        )
        spotless = plugin(formatting, "m:build/m:plugins/m:plugin", "spotless-maven-plugin")
        excludes = {
            exclude.text.strip()
            for exclude in spotless.findall(
                "m:configuration/m:formats/m:format/m:excludes/m:exclude", MAVEN_NAMESPACE
            )
            if exclude.text
        }
        self.assertIn("**/dependency-reduced-pom-*.xml", excludes)

    def test_cross_module_paths_follow_workspace_producers(self) -> None:
        profile = self.workspace_profile()
        expected = {
            "rdf4j.apidocs.directory": (
                "${maven.multiModuleProjectDirectory}/target/site/apidocs",
                "${rdf4j.build.root}/org.eclipse.rdf4j/rdf4j/${project.version}/site/apidocs",
            ),
            "rdf4j.server.war": (
                "${maven.multiModuleProjectDirectory}/tools/server/target/rdf4j-server.war",
                "${rdf4j.build.root}/org.eclipse.rdf4j/rdf4j-http-server/${project.version}/rdf4j-server.war",
            ),
            "rdf4j.workbench.war": (
                "${maven.multiModuleProjectDirectory}/tools/workbench/target/rdf4j-workbench.war",
                "${rdf4j.build.root}/org.eclipse.rdf4j/rdf4j-http-workbench/${project.version}/rdf4j-workbench.war",
            ),
        }
        for name, (normal, workspace) in expected.items():
            with self.subTest(property=name):
                self.assertEqual(text(self.root, f"m:properties/m:{name}"), normal)
                self.assertEqual(text(profile, f"m:properties/m:{name}"), workspace)

        assembly_shade = plugin(
            self.assembly, "m:build/m:plugins/m:plugin", "maven-shade-plugin"
        )
        self.assertEqual(
            text(assembly_shade, "m:configuration/m:outputFile"),
            "${project.build.directory}/eclipse-rdf4j-${project.version}-onejar.jar",
        )
        workbench_jetty = plugin(
            self.workbench, "m:build/m:plugins/m:plugin", "jetty-ee11-maven-plugin"
        )
        self.assertEqual(
            text(
                workbench_jetty,
                "m:configuration/m:contextHandlers/m:contextHandler/m:war",
            ),
            "${rdf4j.server.war}",
        )
        sdk_directories = [
            item.text.strip()
            for item in self.sdk.findall("fileSets/fileSet/directory")
            if item.text
        ]
        sdk_sources = [
            item.text.strip() for item in self.sdk.findall("files/file/source") if item.text
        ]
        self.assertEqual(sdk_directories, ["..", "${rdf4j.apidocs.directory}"])
        self.assertEqual(
            sdk_sources[:2], ["${rdf4j.server.war}", "${rdf4j.workbench.war}"]
        )

    def test_sdk_waits_for_both_wars_without_adding_them_to_runtime_libs(self) -> None:
        dependencies = {
            text(dep, "m:artifactId"): dep
            for dep in self.assembly.findall("m:dependencies/m:dependency", MAVEN_NAMESPACE)
        }
        for artifact_id in ("rdf4j-http-server", "rdf4j-http-workbench"):
            with self.subTest(artifact_id=artifact_id):
                dep = dependencies[artifact_id]
                self.assertEqual(text(dep, "m:groupId"), "org.eclipse.rdf4j")
                self.assertEqual(text(dep, "m:version"), "${project.version}")
                self.assertEqual(text(dep, "m:type"), "war")
                self.assertEqual(text(dep, "m:scope"), "provided")
                self.assertEqual(text(dep, "m:exclusions/m:exclusion/m:groupId"), "*")
                self.assertEqual(text(dep, "m:exclusions/m:exclusion/m:artifactId"), "*")

    def test_workspace_lifecycle_runner_is_available(self) -> None:
        self.assertTrue((REPOSITORY_ROOT / "scripts" / "mvn-agent.py").is_file())


if __name__ == "__main__":
    unittest.main()

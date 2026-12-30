"""Prepare test-only edits in a locked, fingerprint-verified Maven workspace."""

from __future__ import annotations

import shutil
from pathlib import Path

from maven_workspace import (
    MavenWorkspaceError,
    load_project_gav,
    validate_workspace_id,
    validate_workspace_owned_path,
)


def prepare_test_outputs(
    repo_root: Path, module: str, module_build: Path, *, tests_changed: bool, ordinary_target: bool = False,
    focused: bool = False,
) -> None:
    """Force fresh test compilation after edits, including deletions and backdated files."""
    if not tests_changed:
        return

    root = repo_root.resolve()
    pom = validate_workspace_owned_path(root / module / "pom.xml", root)
    build = validate_workspace_owned_path(module_build, root)
    if ordinary_target:
        if build != pom.parent / "target":
            raise MavenWorkspaceError(f"Expected the selected module's target directory, got {build}")
    else:
        workspaces = root / ".mvnf/workspaces"
        gav = load_project_gav(pom)
        if not build.is_relative_to(workspaces):
            raise MavenWorkspaceError(f"Not a workspace directory: {build}")
        parts = build.relative_to(workspaces).parts
        if len(parts) != 5 or build != workspaces / validate_workspace_id(parts[0]) / "build" / gav.relative_path():
            raise MavenWorkspaceError(f"Expected the selected module's workspace build directory, got {build}")

    # Drop stale resources, JMH outputs and test annotation sources together. Leave
    # production outputs intact and let Maven run both normal compiler checks.
    outputs = (
        build / ("test-classes-focus" if focused else "test-classes"),
        build / "generated-test-sources/test-annotations",
        build / "maven-status/maven-compiler-plugin/testCompile",
    )
    for output in outputs:
        validate_workspace_owned_path(output, build)
        if output.exists() and not output.is_dir():
            raise MavenWorkspaceError(f"Expected a test output directory, got {output}")
    for output in outputs:
        if output.is_dir():
            shutil.rmtree(output)

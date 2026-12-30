"""Narrow execution-only options for the pinned offline LMDB test lifecycle."""
from __future__ import annotations

import os
from pathlib import Path
import re

from maven_workspace import MavenWorkspaceError, reactor_poms

_REPORT = "rdf4j.test.reportDisplacement"
_SHARD = "org.eclipse.rdf4j.sail.lmdb.directAdjacency.csfShardTargetPages"
_FLAGS = {_REPORT: r"true|false", _SHARD: r"[1-9][0-9]{0,8}"}
_JVM = ("MAVEN_OPTS", "_JAVA_OPTIONS", "JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS")


def split_options(args: list[str]) -> tuple[list[str], list[str]]:
    """Only exact, unambiguous properties. Leave every other argument in place."""
    other, runtime = [], []
    seen = set()
    for arg in args:
        key, _, value = arg.removeprefix("-D").partition("=")
        if arg.startswith("-D") and key in _FLAGS and re.fullmatch(_FLAGS[key], value):
            if key in seen:
                return args, []
            seen.add(key)
            runtime.append(arg)
        else:
            other.append(arg)
    if other and not (len(other) == 2 and sorted(other)[0] in ("-DskipITs", "-DskipITs=true")
                      and sorted(other)[1].startswith("-Dtest=") and sorted(other)[1][7:]):
        return args, []
    return other, runtime


def independent(root: Path, version: str, flags: list[str]) -> bool:
    """Do not remove model-dependent properties from the ordinary build identity."""
    keys = {flag[2:].partition("=")[0] for flag in flags}
    settings = [Path.home() / ".m2/settings.xml"]
    settings.extend(Path(line[12:]) / "conf/settings.xml" for line in version.splitlines()
                    if line.startswith("Maven home: "))
    try:
        for path in [*reactor_poms(root), *(s for s in settings if s.exists())]:
            text = path.read_text(encoding="utf-8")
            if any(k in text for k in keys - {"forkCount"}):
                return False
            if "forkCount" in keys:
                if path == root / "core/sail/lmdb/pom.xml":
                    text = text.replace("<forkCount>${forkCount}</forkCount>", "").replace(
                        '<arg value="${forkCount}" />', "").replace(
                        "<rdf4j.lmdb.test.forkCount>${forkCount}</rdf4j.lmdb.test.forkCount>", "")
                if "${forkCount}" in text or re.search(r"<(?:\w+:)?name>\s*!?forkCount\s*<", text):
                    return False
        return not any("-D" + key in os.environ.get(var, "") for key in keys for var in _JVM)
    except (OSError, ValueError, MavenWorkspaceError):
        return False


def single_fork(selector: str) -> bool:
    items = selector.split(",")
    return (1 <= len(items) <= 4 and all(re.fullmatch(r"[a-zA-Z_]\w*Test(?:#\w+)?", x) for x in items)
            and not any("Needle" in x or "PostingSection" in x for x in items))


def quick_launcher(env: dict[str, str] | None) -> bool:
    """Modify only the child Maven launcher. Never inject options into forked test JVMs."""
    if env is None or any(re.search(r"Tiered|(?:^|\s)-X(?:int|comp)|-XX:.*(?:Compiler|JVMCI)", env.get(k, ""))
                          for k in _JVM):
        return False
    env["MAVEN_OPTS"] = (env.get("MAVEN_OPTS", "") + " -XX:TieredStopAtLevel=1").strip()
    return True

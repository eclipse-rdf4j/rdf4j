"""Plan a disposable LMDB unit-test compilation, or decline to narrow it."""
from __future__ import annotations

import re
from pathlib import Path

from mvnf_dependencies import isolated_lmdb_tests, read_reusable_model


_PACKAGE = "org.eclipse.rdf4j.sail.lmdb"
_LISTENER = "LmdbTestForkTemporaryDirectoryListener"
_SETUP = "LmdbTestForkDirectories"
_SERVICE = "org.junit.platform.launcher.LauncherSessionListener"
# Class names assembled at runtime, JUnit discovery and benchmark metadata need the full tree.
_DYNAMIC = re.compile(
    r"\b(?:forName|loadClass|findClass|getClassLoader|ClassLoader|ServiceLoader|ClassGraph|ClassPath|"
    r"getDeclared\w+|getMethod|getResource\w*|reflect|MethodSource|FieldSource|TestFactory|Suite|"
    r"Select\w+|Benchmark|jmh|jmh_generated)\b"
    r"|test-classes|\\u+00[2-7][0-9a-fA-F]"
)


def _supported(module: Path) -> bool:
    # Do not suppress a new processor or override inherited test selection.
    for parent in module.parents[:3]:
        inherited = read_reusable_model(parent / "pom.xml")
        if any(inherited.find(".//" + name) is not None for name in (
            "annotationProcessors", "annotationProcessorPaths", "proc", "maven.compiler.proc",
            "testIncludes", "testExcludes",
        )):
            return False
    model = read_reusable_model(module / "pom.xml")
    configuration = model.find("profiles/profile/build/plugins/plugin[artifactId='maven-compiler-plugin']/"
                               "executions/execution[id='default-testCompile']/configuration")
    if (not isolated_lmdb_tests(model) or configuration is None
            or configuration.findtext("proc") != "none"
            or configuration.findtext("testIncludes/testInclude") != "${rdf4j.lmdb.testIncludes}"
            or len(model.findall(".//annotationProcessorPaths/path")) != 1
            or model.findtext(".//annotationProcessorPaths/path/groupId") != "org.openjdk.jmh"
            or model.findtext(".//annotationProcessorPaths/path/artifactId") != "jmh-generator-annprocess"
            or len(model.findall(".//testIncludes/testInclude")) != 1
            or model.find(".//testExcludes") is not None
            or model.find(".//annotationProcessors") is not None):
        return False
    services = module / "src/test/resources/META-INF/services"
    descriptor = services / _SERVICE
    return (list(services.iterdir()) == [descriptor]
            and descriptor.read_text(encoding="utf-8").strip() == _PACKAGE + "." + _LISTENER)


def arguments(root: Path, items: list[str]) -> list[str] | None:
    """Return internal verify flags only. The caller owns cleanup, reports and fallback."""
    if not items or any(not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*Test(?:#[A-Za-z_]\w*)?", i) for i in items):
        return None
    module = root / "core/sail/lmdb"
    source = module / "src/test/java"
    try:
        if not _supported(module):
            return None
        files = {}
        for path in source.rglob("*.java"):
            if path.stem in files or path.is_symlink() or path.name == "module-info.java":
                return None
            files[path.stem] = path
        # Over-approximate references by simple filename, including imports and strings.
        # javac still has its normal source path. A missed helper causing a compilation
        # error must trigger ordinary verification, never a reusable partial result.
        pending = {i.partition("#")[0] for i in items} | {_SETUP, _LISTENER}
        selected = set()
        while pending:
            name = pending.pop()
            path = files.get(name)
            if path is None:
                return None
            relative = path.relative_to(source).with_suffix("").as_posix()
            if not re.fullmatch(r"(?:[a-zA-Z_]\w*/)+[a-zA-Z_]\w*", relative):
                return None
            package = relative.rsplit("/", 1)[0].replace("/", ".")
            text = path.read_text(encoding="utf-8")
            if (f"package {package};" not in text or _DYNAMIC.search(text)
                    or (name in (_SETUP, _LISTENER) and package != _PACKAGE)):
                return None
            selected.add(name)
            pending.update(word for word in re.findall(r"\b\w+\b", text) if word in files and word not in selected)
        paths = sorted(files[name].relative_to(source).with_suffix("").as_posix() for name in selected)
        # One Plexus include avoids binding a comma-separated property to a singleton Set.
        pattern = "%regex[(?:" + "|".join(paths) + ")[.]java]"
        if len(pattern) > 16384:
            return None
        return ["-Prdf4j-lmdb-units", "-Drdf4j.lmdb.testIncludes=" + pattern]
    except (OSError, ValueError):
        return None

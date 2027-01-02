"""Offline reuse proof for a single, exclusively owned mvnf workspace."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shlex
import shutil
import stat
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from maven_workspace import (
    MavenWorkspaceError, WorkspacePaths, install_receipt, project_build_directory, reactor_projects,
    validate_workspace_owned_path,
)
from mvnf_compiler import prepare_test_outputs
from mvnf_dependencies import (
    covers_prerequisites,
    initial_install_flags,
    read_reusable_model,
    required_test_jars,
    selective_install_flags,
    test_jar_path,
)
from mvnf_shared import prepare_shared_install, prerequisite_producer, publish_shared_install


_REPORTS = frozenset({"surefire", "surefire-reports", "failsafe", "failsafe-reports"})


def _digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _directory_stamp(directory: str) -> tuple[int, ...]:
    info = os.lstat(directory)
    if not stat.S_ISDIR(info.st_mode):
        raise OSError(f"Unverified build directory: {directory}")
    return info.st_dev, info.st_ino, info.st_mtime_ns, info.st_ctime_ns


def _files(root: Path, exclude: frozenset[Path] = frozenset(), *, directories: dict | None = None):
    """Walk actual files, including untracked and ignored sources. Never follow a substituted tree."""
    excluded = {os.path.normcase(str(path)) for path in exclude}

    def children(directory: str):
        stamp = _directory_stamp(directory)
        if directories is not None:
            directories[directory] = stamp
        with os.scandir(directory) as entries:
            return iter(sorted(entries, key=lambda entry: entry.name))

    # Keep the same depth-first digest order without a generator and an open
    # directory handle per ancestor. Recheck each directory at descent.
    stack = [children(str(root))]
    while stack:
        entry = next(stack[-1], None)
        if entry is None:
            stack.pop()
        elif entry.is_dir(follow_symlinks=False):
            if os.path.normcase(entry.path) not in excluded:
                stack.append(children(entry.path))
        elif entry.is_file(follow_symlinks=False):
            yield entry
        else:
            raise OSError(f"Unsupported build input: {entry.path}")


def _stamp(path: Path | os.DirEntry) -> tuple[int, ...]:
    info = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(info.st_mode):
        raise OSError("Unverified file type")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _records(directory: Path, exclude: frozenset[Path]):
    # Local output and repository identity includes change time, even when a copy preserves mtime.
    prefix = len(str(directory))
    for entry in _files(directory, exclude):
        yield entry.path, os.fsencode(entry.path[prefix:]) + str(_stamp(entry)).encode()


def _tree(directory: Path, exclude: frozenset[Path] = frozenset()) -> str:
    digest = hashlib.sha256()
    for _, record in _records(directory, exclude):
        digest.update(record)
    return digest.hexdigest()


def _source_digest(path: Path | os.DirEntry) -> str:
    stamp = _stamp(path)
    with open(path, "rb") as source:
        digest = hashlib.file_digest(source, "sha256").hexdigest()
    # DirEntry caches stat, so check the actual path a second time.
    if _stamp(Path(path)) != stamp:
        raise OSError("Source changed during inspection")
    return digest


def _sources(root: Path, *, previous: dict | None = None, keys: dict[str, str] | None = None,
             started_ns: int = 0, directories: dict | None = None) -> dict[str, str]:
    # Always enumerate the real directory trees. A Git index misses ignored and
    # untracked files and is unavailable in an exported source archive.
    result = {}
    previous = previous or {}
    before = previous.get("sources", {})
    old_keys = previous.get("sourceKeys", {})
    # An edit can leave the same stat data within a filesystem clock tick.
    # Both observations must be clear of that window. On Windows ctime is a
    # creation time and cannot protect a same-size edit with restored mtime.
    cutoff = min(started_ns, previous.get("sourceStart", 0)) - 2_000_000_000

    def record(name: str, path: Path | os.DirEntry) -> None:
        if keys is None:
            result[name] = _source_digest(path)
            return
        stamp = _stamp(path)
        device, inode, _, modified, changed = stamp
        prior = before.get(name)
        if (os.name == "posix" and device and inode and 0 < changed < cutoff and modified < cutoff
                and changed % 1_000_000_000 and isinstance(prior, str) and len(prior) == 64
                and old_keys.get(name) == _digest([name, stamp, prior])):
            result[name] = prior
            keys[name] = old_keys[name]
        else:
            result[name] = _source_digest(path)
            keys[name] = _digest([name, stamp, result[name]])

    for project in reactor_projects(root):
        directory = project.module_dir
        directory.relative_to(root)
        pom = directory / "pom.xml"
        model = _check_model_inputs(root, pom)
        record(pom.relative_to(root).as_posix(), pom)
        sources = directory / "src"
        if sources.exists() or sources.is_symlink():
            for entry in _files(sources, directories=directories):
                record(entry.path[len(str(root)) + 1 :].replace(os.sep, "/"), entry)
        elif directories is not None and model.findtext("packaging", "jar").strip() != "pom":
            # Even the whole src tree may appear and disappear while Maven runs.
            directories[str(sources)] = _directory_stamp(str(directory))
    # These repository inputs are outside Maven's conventional src trees. Keep
    # the list narrow so generated assets, node_modules and logs stay out.
    patches = "core/queryparser/sparql/JavaCC/patches"
    extra = (
        "edl-v1.0.txt", "tools/runtime-osgi/build.xml",
        "tools/workbench/package.json", "tools/workbench/package-lock.json", "tools/workbench/npm-shrinkwrap.json",
        "tools/workbench/tsconfig.json", "tools/workbench/tsconfig.classic.json",
        "tools/workbench/frontend-vendor-dependencies.json", "tools/workbench/scripts/license-bundle-inventory.mjs",
        "scripts/generate-third-party-notices.py", "scripts/third-party-notices.manual.json",
        "scripts/manage-sparql-ast.py", "core/queryparser/sparql/JavaCC/generated-sources.json",
        patches,
        *(f"tools/workbench/vite.config.{ext}" for ext in ("js", "mjs", "ts", "cjs", "mts", "cts")),
    )
    for name in extra:
        path = root / name
        if any((root / parent).is_symlink() for parent in Path(name).parents):
            raise OSError(f"Symlink in build inputs: {name}")
        if name == patches and (path.exists() or path.is_symlink()):
            for entry in _files(path, directories=directories):
                record(Path(entry).relative_to(root).as_posix(), entry)
        elif path.exists() or path.is_symlink():
            record(name, path)
    return result


def _check_activation_inputs(model: ET.Element, path: Path, project: str | None = None) -> None:
    for marker in model.findall(".//activation/file/*"):
        # The JDK vector marker and Workbench's npm state are tracked separately.
        if (project, (marker.text or "").strip()) not in {
            (".", "${java.home}/legal/jdk.incubator.vector"),
            ("tools/workbench", "${basedir}/node_modules"),
        }:
            raise OSError(f"Unverified file activation in {path}")
    for name in model.findall(".//activation/property/name"):
        if (name.text or "").strip().lstrip("!") in {
                "test", "it.test", "rdf4j.test.tmpRoot", "rdf4j.lmdb.testIncludes", "rdf4j.lmdb.testOutput",
                "rdf4j.mvnf.skipTestCompile"}:
            raise OSError(f"Selector-dependent activation in {path}")


def _check_model_inputs(root: Path, pom: Path) -> ET.Element:
    """Decline reuse if Maven can select inputs outside the fingerprinted model."""
    project = pom.parent.relative_to(root).as_posix()
    model = read_reusable_model(pom)
    for child in model.findall(".//modules/module"):
        name = (child.text or "").strip()
        child_pom = pom.parent / name / "pom.xml"
        if "$" in name or not child_pom.is_relative_to(root) or child_pom.resolve() != child_pom:
            raise OSError(f"Unverified module path in {pom}")
    _check_activation_inputs(model, pom, project)

    for resource in (*model.iter("resource"), *model.iter("testResource")):
        if resource.find("directory") is None:
            continue
        path = resource.findtext("directory", "").strip()
        local = path.removeprefix("${project.basedir}/").removeprefix("${basedir}/")
        source = "src/test/" if resource.tag == "testResource" else "src/main/"
        if local.startswith(source) and "$" not in local and ".." not in Path(local).parts:
            continue
        if path == "${maven.multiModuleProjectDirectory}":
            names = {(node.text or "").strip() for node in resource.findall("includes/include")}
            if names and names <= {"LICENSE", "NOTICE.md", "edl-v1.0.txt"}:
                continue
        if project == "tools/server-boot" and local in {
            "../server/src/main/webapp", "../workbench/src/main/webapp", "../workbench/target/frontend",
        }:
            continue
        if project == "tools/workbench" and path == "${project.build.directory}/frontend":
            continue
        raise OSError(f"Unverified resource directory in {pom}")
    return model


def _toolchain_homes(config: Path) -> set[Path]:
    if not config.exists():
        return set()
    if config.is_symlink():
        raise OSError("Symlinked Maven toolchains")
    try:
        model = ET.parse(config)
    except ET.ParseError as exc:
        raise OSError("Malformed Maven toolchains") from exc
    homes = set()
    for node in model.iter():
        if node.tag.rsplit("}", 1)[-1] == "jdkHome":
            value = (node.text or "").strip()
            if "$" in value or not Path(value).is_absolute():
                raise OSError("Unresolved Maven toolchain")
            homes.add(Path(value).resolve())
    return homes


def _external_layout(args: list[str]) -> bool:
    # A different repository head, tail or build root is outside the receipt.
    return any(("maven.repo.local" in arg or "rdf4j.build.root" in arg)
               and arg != "-Dmaven.repo.local=.m2_repo" for arg in args)


def maven_environment() -> dict[str, str] | None:
    # Shell launchers can increment SHLVL and Maven can read env.SHLVL.
    # Start every probe and build at the same depth used for the receipt.
    if os.name != "posix":
        return None
    environment = os.environ.copy()
    environment.pop("SHLVL", None)
    return environment


def _context(root: Path, module: str, install: list[str], verify: list[str], version: str, *, named: bool) -> str:
    # Never persist raw environment values, Maven settings or credentials in the receipt.
    # These identify a shell invocation or a workspace, including each CLI
    # request from an editor. They are not compiler or reactor settings.
    volatile = {"_", "MVNF_WORKSPACE", "CODEX_TOOL_CALL_ID", "CODEX_THREAD_ID"}
    environment = maven_environment()
    if environment is None:
        environment = os.environ.copy()
    for key in volatile:
        environment.pop(key, None)
    ignored = ("-Dtest=", "-Dit.test=")
    if named:
        ignored += ("-Drdf4j.test.tmpRoot=", "-Dmaven.repo.local.head=", "-Drdf4j.build.root=")
    arguments = [a for a in install + verify if not a.startswith(ignored)]
    config = root / ".mvn/maven.config"
    inherited = shlex.split(os.environ.get("MAVEN_ARGS", ""))
    if config.exists():
        inherited += shlex.split(config.read_text(encoding="utf-8"), comments=True)
    jvm_config = root / ".mvn/jvm.config"
    jvm_keys = ("MAVEN_OPTS", "JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS", "JDK_JAVA_OPTIONS")
    jvm_args = [environment.get(k, "") for k in jvm_keys]
    if jvm_config.exists():
        jvm_args.append(jvm_config.read_text(encoding="utf-8"))
    # The Java launcher expands @files after Maven's options are assembled.
    # Their contents can override compiler settings without changing --version.
    if any(token.lstrip("'\"").startswith("@") for value in jvm_args for token in value.split()):
        raise OSError("External JVM argument file")
    if _external_layout(inherited + jvm_args) or any("maven.repo.local.tail" in arg for arg in arguments):
        raise OSError("External Maven layout")
    # Maven resolves settings and toolchains relative to the JVM home property.
    # A stable override can hide subsequent edits from the Path.home() checks below.
    if any("-Duser.home" in arg for arg in arguments + inherited + jvm_args):
        raise OSError("Redirected Maven user.home")
    # A fixed extension path or redirected distribution configuration can select
    # different code without changing the launcher, its arguments or --version.
    if environment.get("MAVEN_BASEDIR") or any(
            "maven.ext.class.path" in arg or "-Dmaven.conf=" in arg for arg in arguments + inherited + jvm_args):
        raise OSError("External Maven boot configuration")
    if any("maven.compiler.executable" in arg for arg in arguments + inherited + jvm_args):
        raise OSError("External Java compiler")
    if any(a.startswith(("-s", "-gs", "-t", "-gt", "--settings", "--global-settings",
                         "--toolchains", "--global-toolchains", "--file", "-f"))
           for a in arguments + inherited):
        raise OSError("External Maven configuration")
    command = shutil.which(install[0])
    if command is None:
        raise OSError("Unresolved Maven executable")
    # The POSIX Maven launcher sources shell code after the environment is captured.
    # Hashing an rc file alone cannot account for the commands or files it consults.
    if os.name == "posix" and Path(command).name == "mvn" and not environment.get("MAVEN_SKIP_RC"):
        startup = (Path.home() / ".mavenrc", Path("/etc/mavenrc"), Path("/usr/local/etc/mavenrc"),
                   Path("/opt/homebrew/etc/mavenrc"))
        if any(path.is_file() for path in startup):
            raise OSError("Active Maven startup script")
    files = [root / "LICENSE", root / "NOTICE.md", root / "mvnw", Path(command).resolve()]
    if module == "assembly":
        files.append(root / "about.md")
    for name in ("settings.xml", "settings-security.xml", "toolchains.xml"):
        files.append(Path.home() / ".m2" / name)
    homes = set()
    directories = [root / ".mvn", root / "eclipse-settings"]
    for line in version.splitlines():
        if line.startswith("Maven home: "):
            # The PATH command can be a wrapper. Maven loads Classworlds from boot,
            # then bin/m2.conf selects the core jars and optional lib/ext providers.
            home = Path(line.partition(": ")[2])
            if not home.is_absolute():
                raise OSError("Unresolved Maven home")
            directories.extend(home / name for name in ("bin", "boot", "conf", "lib"))
            files.extend(home / "conf" / name for name in ("settings.xml", "toolchains.xml"))
        elif line.startswith("Java version: ") and ", runtime: " in line:
            homes.add(Path(line.partition(", runtime: ")[2]).resolve())
    if os.environ.get("JAVA_HOME"):
        homes.add(Path(os.environ["JAVA_HOME"]).resolve())
    for file in files:
        if file.name == "toolchains.xml":
            homes.update(_toolchain_homes(file))
        elif file.name == "settings.xml" and file.exists():
            # Settings profiles can change compiler inputs without changing
            # any POM, command, environment variable or settings file.
            _check_activation_inputs(read_reusable_model(file), file)
    # A JDK can be replaced in place without changing its version string.
    # javac --release reads ct.sym, and the root vector profile tests existence.
    profiles = []
    suffix = ".exe" if os.name == "nt" else ""
    jdk_files = (f"bin/java{suffix}", f"bin/javac{suffix}", "lib/modules", "lib/ct.sym", "release")
    for home in sorted(homes):
        files.extend(home / n for n in jdk_files)
        profiles.append((str(home), (home / "legal/jdk.incubator.vector").exists()))
    for name in ("mvnf.py", "maven_workspace.py", "mvnf_install.py", "mvnf_compiler.py",
                 "mvnf_dependencies.py", "mvnf_shared.py", "mvnf_lmdb.py", "mvnf_preflight.py",
                 "mvnf_focus.py", "mvnf_runtime.py"):
        files.append(Path(__file__).with_name(name))
    inputs = [(str(p), _stamp(p)) for p in files if p.exists() or p.is_symlink()]
    # A named run reads the base repository and writes its own head. An ordinary
    # install writes to the base itself, whose outputs we verify separately.
    if named:
        directories.append(root / ".m2_repo")
    # npm emits a new log below the shared Maven cache on every quick build.
    debug_logs = frozenset({root / ".m2_repo/npm-cache/_logs"})
    trees = [(str(d), _tree(d, debug_logs)) for d in directories if d.exists() or d.is_symlink()]
    return _digest([str(root), module, arguments, environment, version, profiles, inputs, trees])


def _default_model(root: Path, verify: list[str]) -> bool:
    config = root / ".mvn/maven.config"
    if os.environ.get("MAVEN_ARGS") or (config.exists() and config.read_text(encoding="utf-8").strip() not in {"", "-V"}):
        return False
    # Do not infer a reactor graph for additional profiles, properties or a custom model.
    return all(a.startswith(("-Dtest=", "-DskipITs", "-DforkCount=", "-Drdf4j.test.tmpRoot=",
                             "-Dmaven.repo.local=", "-Dmaven.repo.local.head=", "-Drdf4j.build.root=",
                             "-Dformatter.skip=")) or a in {"-T", "-o", "-pl"}
               for a in verify if a.startswith("-"))


@dataclass
class BuildChoice:
    install: bool = True
    clean: bool = False
    reason: str = "no verified install"
    install_flags: tuple[str, ...] = ()
    verify_flags: tuple[str, ...] = ()
    context: str = ""
    sources: dict[str, str] | None = None
    previous: str = ""
    pristine: bool = False
    direct_verified: str = ""
    lmdb_export: dict | None = None
    compiled_retry: bool = False
    test_only: bool = False
    reused_outputs: dict[str, str] | None = None
    source_keys: dict[str, str] | None = None
    source_start: int = 0
    source_directories: dict[str, tuple[int, ...]] | None = None

    @property
    def publish(self) -> bool:
        return self.pristine and self.install

    def check_test_jars(self, root: Path, paths: WorkspacePaths | None, module: str) -> None:
        # An empty fixture directory can skip test-jar packaging. A successful clean install
        # then leaves an old attachment in the head or silently resolves it from the tail.
        if self.sources is None:
            return
        flags = self.install_flags
        selected = set(flags[1].split(",")) if flags and "-am" not in flags else None
        repository = paths.repository if paths else root / ".m2_repo"
        for gav in required_test_jars(root, module):
            # Selective installs retain the previously verified, unchanged producers.
            if selected is not None and gav.module_dir.relative_to(root).as_posix() not in selected:
                continue
            installed = validate_workspace_owned_path(repository / test_jar_path(gav), repository)
            output = (project_build_directory(paths, gav) if paths else
                      validate_workspace_owned_path(gav.module_dir / "target", root))
            try:
                if installed.is_file():
                    expected = _source_digest(installed)
                    if any(_source_digest(jar) == expected for jar in output.glob("*-tests.jar")):
                        continue
            except OSError as exc:
                raise MavenWorkspaceError(f"Cannot verify reactor test JAR {installed}: {exc}") from exc
            raise MavenWorkspaceError(f"Required reactor test JAR was not freshly built and installed: {installed}")

    def protect_dependencies(self, repository: Path) -> None:
        """Verify cannot certify changes to the new install or a private snapshot copy."""
        if self.sources is None or self.reused_outputs is not None:
            return
        try:
            if any(repository.iterdir()):
                self.reused_outputs = {"repository": _repository_digest(repository)}
            else:
                self.pristine = False
        except OSError as exc:
            self.sources = None
            print(f"[mvnf] Could not check dependencies before verify ({exc}). No install receipt will be saved.")


def _repository_digest(repository: Path) -> str:
    return _tree(repository, frozenset({repository / "npm-cache/_logs"}))


def _prerequisite_identity(choice: BuildChoice, module: str) -> str:
    inputs = choice.sources
    if inputs and choice.install_flags and module.startswith("core/"):
        # The prerequisite selector excludes the target. Its ordinary source
        # files affect the private verify, not the upstream artifacts. Keep
        # every POM and all other inputs, including upstream test fixtures.
        local = tuple(f"{module}/src/{scope}/{tree}/"
                      for scope in ("main", "test") for tree in ("java", "resources"))
        inputs = {name: digest for name, digest in inputs.items()
                  if not name.startswith(local) or name.endswith("/pom.xml")}
    return _digest([choice.context, inputs, choice.install_flags])


def _receipt(root: Path, paths: WorkspacePaths | None) -> Path:
    if paths is None:
        return validate_workspace_owned_path(root / ".mvnf/legacy-install.json", root)
    return install_receipt(paths)


def _core_resources_match(root: Path, module: str, build: Path, sources: dict[str, str],
                          resources: dict[str, str], *, main_only: bool) -> bool:
    # Ordinary core JARs inherit unfiltered resource copies from the root POM.
    # A passing test can still have consumed or overwritten the output copy.
    expected = {}
    for name in ("LICENSE", "NOTICE.md"):
        if (root / name).is_file():
            expected[str(build / "classes/META-INF" / name)] = _source_digest(root / name)
    for scope, target in (("main", "classes"), ("test", "test-classes")):
        if scope == "test" and main_only:
            continue
        prefix = f"{module}/src/{scope}/resources/"
        for name, digest in sources.items():
            if name.startswith(prefix):
                expected[str(build / target / name[len(prefix):])] = digest
    if module == "core/sail/lmdb" and not main_only:
        # JMH generates two test resources. Exempt only outputs the compiler
        # recorded, and require both their presence and no source collision.
        # The existing classpath digests still protect them on every reuse.
        manifest = build / "maven-status/maven-compiler-plugin/testCompile/default-testCompile/createdFiles.lst"
        if manifest.is_file():
            with manifest.open("rb") as lines:
                for line in lines:
                    name = line.rstrip().replace(b"\\", b"/")
                    if name in (b"META-INF/BenchmarkList", b"META-INF/CompilerHints"):
                        if resources.pop(str(build / "test-classes" / name.decode("ascii")), None) is None:
                            return False
    return resources == expected


def _compiler_outputs_match(build: Path) -> bool:
    """A first successful test may itself have changed what would be certified."""
    if os.name != "posix":
        return False
    status = build / "maven-status/maven-compiler-plugin"
    completed = status / "testCompile/default-testCompile/createdFiles.lst"
    try:
        before = _stamp(completed)
        for goal, target in (("compile", "classes"), ("testCompile", "test-classes")):
            manifest = status / goal / f"default-{goal}" / "createdFiles.lst"
            expected = {name for name in manifest.read_text(encoding="utf-8").splitlines() if name.endswith(".class")}
            folder = build / target
            prefix = len(str(folder)) + 1
            for entry in _files(folder):
                if not entry.name.endswith(".class"):
                    continue
                name = entry.path[prefix:].replace(os.sep, "/")
                stamp = _stamp(entry)
                if name not in expected or stamp[0] != before[0] or stamp[-1] >= before[-1]:
                    return False
                expected.remove(name)
            if expected:
                return False
        return _stamp(completed) == before
    except (OSError, UnicodeError):
        return False


def _compiled_main_matches(root: Path, module: str, build: Path, sources: dict[str, str]) -> bool:
    """Check the compiler's full production inventory before discarding only failed tests."""
    manifest = build / "maven-status/maven-compiler-plugin/compile/default-compile/inputFiles.lst"
    try:
        recorded = manifest.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return False
    expected = {str(root / name) for name in sources
                if name.startswith(module + "/src/main/java/") and name.endswith(".java")}
    return (bool(expected) and len(recorded) == len(expected) and set(recorded) == expected
            and _compiler_outputs_match(build))


def _outputs(root: Path, paths: WorkspacePaths | None, module_build: Path, *,
             resources: dict[str, str] | None = None) -> dict[str, str]:
    repository = paths.repository if paths else root / ".m2_repo"
    tree = paths.build_root if paths else module_build
    # Only LMDB regenerates project properties during direct execution.
    # Everywhere else pin this resource too when accepting an unchanged rerun.
    build = hashlib.sha256()
    resource_stamps = hashlib.sha256()
    classes = {"classes": hashlib.sha256(), "test-classes": hashlib.sha256()}
    prefixes = {str(module_build / name) + os.sep: digest for name, digest in classes.items()}
    properties = str(module_build / "classes/maven-config.properties")
    agents = str(module_build / "test-agents") + os.sep
    lmdb = (module_build == root / "core/sail/lmdb/target" or
            (paths is not None and module_build.parent.name == "rdf4j-sail-lmdb"))
    for path, record in _records(tree, frozenset(module_build / d for d in _REPORTS)):
        build.update(record)
        # Named direct runs stage Mockito, but Maven may keep an existing agent.
        # Its identity must still match the one verified before running the tests.
        if (path == properties and not lmdb) or (paths is not None and path.startswith(agents)):
            resource_stamps.update(record)
        if path == properties and not lmdb and resources is not None:
            resources[path] = _source_digest(Path(path))
        if path != properties:
            for prefix, digest in prefixes.items():
                if path.startswith(prefix):
                    if path.endswith(".class"):
                        digest.update(record)
                    else:
                        # Maven can recopy identical resources during verify. Direct
                        # runs omit that phase, so also protect the file identities.
                        resource_stamps.update(record)
                        content = _source_digest(Path(path))
                        if resources is not None:
                            resources[path] = content
                        digest.update(os.fsencode(path) + b"\0" + bytes.fromhex(content))
    outputs = {
        "resourceStamps": resource_stamps.hexdigest(),
        "repository": _repository_digest(repository),
        "build": build.hexdigest(),
        **{name: digest.hexdigest() for name, digest in classes.items()},
    }
    # Server Boot copies the npm build directly, even in a named workspace.
    # Jetty in a regular Workbench build uses the sibling WAR. Track them
    # after install, since installing prerequisites creates these files.
    if module_build == root / "tools/server-boot/target" or (
        paths and module_build.parent.name in {"rdf4j-server-boot", "rdf4j-http-workbench"}
    ):
        generated = root / "tools/workbench/target/frontend"
    elif module_build == root / "tools/workbench/target":
        generated = root / "tools/server/target/rdf4j-server.war"
    else:
        return outputs
    outputs["frontendInstalled"] = str((root / "tools/workbench/node_modules").exists())
    if any((root / part).is_symlink() for part in generated.relative_to(root).parents):
        raise OSError("Symlink in sibling build outputs")
    if generated.exists() or generated.is_symlink():
        outputs["sibling"] = _tree(generated) if generated.is_dir() else _digest(_stamp(generated))
    else:
        outputs["sibling"] = "absent"
    return outputs


def choose_build(repo_root: Path, paths: WorkspacePaths | None, module: str, module_build: Path, install_cmd: list[str],
                 verify_cmd: list[str], version_output: str, *, clean: bool,
                 admission: contextlib.ExitStack | None = None) -> BuildChoice:
    # Consume the receipt *before* running either phase. Failed or interrupted builds cannot leave it valid.
    receipt = _receipt(repo_root, paths)
    previous = None
    try:
        if receipt.is_file():
            try:
                previous = json.loads(receipt.read_text(encoding="utf-8"))
            except (ValueError, OSError):
                pass
    finally:
        receipt.unlink(missing_ok=True)
    if paths is None and _external_layout(install_cmd + verify_cmd):
        return BuildChoice(clean=True, reason="external Maven layout")
    if "-o" not in install_cmd:
        return BuildChoice(clean=True, reason="online build")
    try:
        context = _context(repo_root, module, install_cmd, verify_cmd, version_output, named=paths is not None)
        if isinstance(previous, dict):
            # The checksum guards the whole local receipt, including the association
            # between inputs and outputs. It is not a trust boundary for foreign files.
            if (previous.pop("checksum", None) != _digest(previous)
                    or not isinstance(previous.get("sources"), dict)
                    or not isinstance(previous.get("sourceKeys"), dict)
                    or not isinstance(previous.get("sourceStart"), int)):
                previous = None
        hints = previous if not clean and isinstance(previous, dict) and previous.get("context") == context else None
        keys = {}
        started = time.time_ns()
        # Only compare directory stamps across this run. They do not identify
        # artifacts or prevent sharing between checkout-equivalent workspaces.
        directories = {}
        sources = _sources(repo_root, previous=hints, keys=keys, started_ns=started, directories=directories)
        choice = BuildChoice(clean=clean, context=context, sources=sources, source_keys=keys, source_start=started,
                             source_directories=directories)
        choice.pristine = paths is not None and not any(paths.repository.iterdir()) and not any(paths.build_root.iterdir())
        if clean:
            choice.reason = "explicit clean"
            return choice

        def rebuild(reason: str) -> BuildChoice:
            # No artifact reuse. Rebuild the complete known prerequisite set,
            # then clean and compile the selected target in verify only.
            if paths and module.startswith("core/") and _default_model(repo_root, verify_cmd):
                flags = initial_install_flags(repo_root, module)
                if flags:
                    choice.install_flags = flags
                    choice.verify_flags = ("clean",)
                    choice.reason = reason + ", clean prerequisite install"
                    return choice
            choice.clean = True
            choice.reason = reason
            return choice

        if not isinstance(previous, dict):
            # Ordinary targets and installed jars may predate this invocation.
            # Build the entire prerequisite closure cleanly and compile the
            # selected module only in its own verification lifecycle.
            if paths is None and _default_model(repo_root, verify_cmd):
                flags = initial_install_flags(repo_root, module)
                if flags:
                    choice.install_flags = flags
                    choice.verify_flags = ("clean",)
                    choice.reason = "initial prerequisite install"
                    return choice
            if not choice.pristine:
                return rebuild("unverified existing workspace")
            if _default_model(repo_root, verify_cmd):
                flags = initial_install_flags(repo_root, module)
                if flags is not None:
                    choice.install = bool(flags)
                    choice.install_flags = flags
                    choice.reason = "initial prerequisite install" if flags else "no reactor prerequisites"
            identity = _prerequisite_identity(choice, module)
            inputs_changed = False

            def current_inputs() -> bool:
                nonlocal inputs_changed
                try:
                    now = _context(repo_root, module, install_cmd, verify_cmd, version_output, named=True)
                    # The first scan in this invocation already hashed the sources.
                    # Rewalk the tree with the existing source digest validity checks.
                    observed = dict(sources=sources, sourceKeys=keys, sourceStart=started)
                    current_directories = {}
                    inputs_changed = context != now or sources != _sources(
                        repo_root, previous=observed, keys={}, started_ns=time.time_ns(),
                        directories=current_directories,
                    )
                    if not inputs_changed:
                        # No compilation has started here. Do not attribute transient files
                        # from the wait to this worker's subsequent private build.
                        choice.source_directories = current_directories
                except (OSError, ValueError):
                    # An unverified prerequisite selection requires a full install too.
                    inputs_changed = True
                return not inputs_changed

            if admission is not None and choice.install_flags and module.startswith("core/"):
                waited = admission.enter_context(prerequisite_producer(repo_root, paths, identity))
                if waited:
                    current_inputs()
            if not inputs_changed and choice.install and prepare_shared_install(
                    repo_root, paths, module, identity, choice.install_flags, source_current=current_inputs):
                if admission is not None:
                    admission.close()  # Each borrower can run its own verify concurrently.
                # Only the repository was copied. The local build is still pristine.
                choice.install = False
                choice.previous = "shared snapshot"
                choice.reason = "restored dependencies into pristine workspace"
            if inputs_changed:
                if admission is not None:
                    admission.close()
                return BuildChoice(clean=True, reason="inputs changed while waiting for prerequisites")
            return choice
        if previous.get("context") != context:
            old = previous.get("module")
            if (isinstance(old, str) and old != module and old.startswith("core/") and module.startswith("core/")
                    and not previous.get("retry") and previous["sources"] == sources and verify_cmd[:1] == ["mvn"]
                    and isinstance(previous.get("run"), str)
                    and _default_model(repo_root, verify_cmd) and verify_cmd.count("-pl") == 1):
                # Reproduce the exact previous context, changing only the target. A switch
                # never trusts an existing target build or a previous direct-test proof.
                prior_cmd = verify_cmd.copy()
                prior_cmd[prior_cmd.index("-pl") + 1] = old
                prior = _context(repo_root, old, install_cmd, prior_cmd, version_output, named=paths is not None)
                repository = paths.repository if paths else repo_root / ".m2_repo"
                if (previous.get("context") == prior and previous.get("repository") == _repository_digest(repository)
                        and covers_prerequisites(repo_root, old, module)):
                    choice.install = False
                    choice.verify_flags = ("clean",)
                    choice.reason = "switched target with verified prerequisites"
                    choice.previous = previous["run"]
                    choice.reused_outputs = {"repository": previous["repository"]}
                    return choice
            return rebuild("build context changed")
        if any(previous.get(k) != v for k, v in _outputs(repo_root, paths, module_build).items()):
            return rebuild("workspace outputs changed")
        before = previous.get("sources")
        if not isinstance(before, dict) or not isinstance(previous.get("run"), str):
            return rebuild("incomplete receipt")
        changed = frozenset(name for name in before.keys() | sources.keys() if before.get(name) != sources.get(name))
        choice.previous = previous["run"]
        retry = previous.get("retry")
        test_changes = {name for name in changed if name.startswith(module + "/src/test/")}
        if changed != test_changes:
            flags = (selective_install_flags(repo_root, module, changed - test_changes)
                     if _default_model(repo_root, verify_cmd) else None)
            if flags is None:
                choice.reason = "reactor sources changed"
                choice.clean = True
                return choice
            if flags or any(name.startswith(module + "/") for name in changed - test_changes):
                choice.install = bool(flags)
                choice.install_flags = flags
                choice.verify_flags = ("clean",)
                choice.reason = "rebuild affected dependencies" if flags else "recheck local sources"
                return choice
            # Every change outside selected tests is in a proven unrelated module.
        # The target and all of its prerequisites are unchanged. A local test edit
        # still needs compilation, but it can retain the existing main build proof.
        if not retry and module.startswith("core/") and isinstance(previous.get("direct_verified"), str):
            if not test_changes:
                choice.direct_verified = previous["direct_verified"]
            if (paths and module == previous.get("module") == "core/sail/lmdb"
                    and previous["direct_verified"] and isinstance(previous.get("lmdbExport"), dict)):
                choice.lmdb_export = previous["lmdbExport"]
        choice.install = False
        # Re-run the entire verification lifecycle on unchanged assertion retries.
        # Both compilers can check their existing outputs. No direct goals or sharing.
        choice.compiled_retry = (retry in ("compiled", "compiled-tests") and not changed and module == "core/sail/lmdb"
                                 and previous["sourceKeys"] == keys)
        verified_main = retry in ("main", "compiled-tests")
        if retry == "compiled" and module == "core/sail/lmdb" and test_changes and changed == test_changes:
            # A clean compilation ended at Surefire. After an actual test correction
            # retain only the witnessed main output, never the failed tests or a
            # direct-execution proof. Reject even reverted changes outside the edit.
            old_keys = previous["sourceKeys"]
            verified_main = (all(old_keys.get(p) == keys.get(p) for p in keys.keys() - test_changes)
                             and _compiled_main_matches(repo_root, module, module_build, sources))
        if retry and not verified_main and not choice.compiled_retry:
            choice.verify_flags = ("clean",)
            choice.reason = "retry target with verified prerequisites"
            return choice
        # A failed refresh can keep both the previously verified production classes
        # and its fresh test compilation. A subsequent test edit invalidates only the latter.
        choice.test_only = bool(test_changes) or verified_main
        refresh_tests = choice.test_only and not choice.compiled_retry
        choice.reason = "selected tests changed" if refresh_tests else "verified inputs unchanged"
        if choice.compiled_retry:
            choice.reason = "retry assertions with unchanged compiled outputs"
        protected = ("repository", "classes") if refresh_tests else ("repository", "classes", "test-classes")
        choice.reused_outputs = {name: previous[name] for name in protected}
        if choice.direct_verified:
            choice.reused_outputs["resourceStamps"] = previous["resourceStamps"]
        prepare_test_outputs(
            repo_root, module, module_build, tests_changed=refresh_tests, ordinary_target=paths is None,
        )
        return choice
    except (OSError, ValueError) as exc:
        return BuildChoice(clean=True, reason=f"cannot verify inputs ({exc})")


def _independent_install(choice: BuildChoice, root: Path, paths: WorkspacePaths | None,
                         module: str, verify: list[str], retry: bool) -> bool:
    # A successful named lifecycle can retain its independently checked dependencies.
    # Never relax the guards on a failed run, a direct test or a full reactor install.
    outputs = choice.reused_outputs or {}
    return (paths is not None and not retry and not choice.clean and module.startswith("core/")
            and "repository" in outputs and "resourceStamps" not in outputs
            and (not choice.install or bool(choice.install_flags)) and _default_model(root, verify))


def _compiled_before_tests(root: Path, paths: WorkspacePaths | None, build: Path) -> bool:
    """Only the pinned LMDB lifecycle writes this Ant file between javac and Surefire."""
    if os.name != "posix":
        return False
    try:
        marker = build / "antrun/build-main.xml"
        device, _, _, _, boundary = _stamp(marker)
        manifest = build / "maven-status/maven-compiler-plugin/testCompile/default-testCompile/createdFiles.lst"
        compiled = _stamp(manifest)[-1]
        if compiled >= boundary:
            return False
        # Check inode change times, including directories for removed files. A
        # backdated edit or an ambiguous timestamp must not survive the retry.
        for name in ("classes", "test-classes", "maven-status/maven-compiler-plugin",
                     "generated-sources", "generated-test-sources"):
            folder = build / name
            directories = {}
            cutoff = boundary if name.startswith("maven-status/") else compiled
            for item in _files(folder, directories=directories):
                stamp = _stamp(item)
                # Both compilers and JMH must have finished before testCompile
                # recorded its outputs, even if a test touched the Ant file.
                generated = item.name.endswith(".class") or item.name in {"CompilerHints", "BenchmarkList"}
                if stamp[0] != device or stamp[-1] >= (compiled if generated else boundary):
                    return False
            if any(stamp[0] != device or stamp[-1] >= cutoff for stamp in directories.values()):
                return False
        if paths:
            # Mockito is staged after Ant. Check the copy against the protected dependency.
            agent, = (build / "test-agents").glob("mockito-core-*.jar")
            version = agent.stem.removeprefix("mockito-core-")
            jar = Path("org/mockito/mockito-core") / version / agent.name
            origin = paths.repository / jar
            if _source_digest(agent) != _source_digest(origin if origin.exists() else root / ".m2_repo" / jar):
                return False
        return _stamp(marker)[-1] == boundary
    except (OSError, ValueError):
        return False


def _log_stamp(logs: Path) -> str:
    return _digest([_stamp(logs / name) for name in ("invocation.json", "verify.log", "maven-version.log")])


def _lmdb_export(choice: BuildChoice, paths: WorkspacePaths, build: Path) -> dict | None:
    """Retain the compile and package witnesses separately from the latest test verification."""
    prior = choice.lmdb_export
    if choice.direct_verified != paths.run_id:
        return prior
    jar = build / f"{build.parent.name}-{build.name}.jar"
    if not jar.is_file() or choice.compiled_retry or (choice.test_only and not prior):
        return None
    current = [paths.run_id, _log_stamp(paths.log_dir)]
    stamp = _digest(_stamp(jar))
    # A refresh can legitimately repackage the verified classes or leave the JAR untouched.
    # Never recapture stamps of previous logs during a later invocation.
    return dict(compile=prior.get("compile") if prior else current, verify=current, jar=stamp,
                package=prior.get("package") if prior and prior.get("jar") == stamp else current)


def verify_install(choice: BuildChoice, root: Path, paths: WorkspacePaths | None, module: str, module_build: Path,
                   install: list[str], verify: list[str], version: str, run_id: str, *, retry: bool = False,
                   assertions: bool = False) -> None:
    if choice.sources is None:
        return
    try:
        if retry and (choice.clean or not module.startswith("core/") or not _default_model(root, verify)
                      or not choice.reused_outputs or "repository" not in choice.reused_outputs
                      or (choice.install and not choice.install_flags)):
            return
        if (not retry and not (module_build / "classes").is_dir()) or (paths and not any(paths.repository.iterdir())):
            print("[mvnf] Missing workspace outputs. No install receipt saved.")
            return
        keys = {}
        started = time.time_ns()
        observed = dict(sources=choice.sources, sourceKeys=choice.source_keys or {}, sourceStart=choice.source_start)
        if choice.context != _context(root, module, install, verify, version, named=paths is not None):
            print("[mvnf] Build inputs changed during this run. No install receipt saved.")
            return
        directories = {}
        sources = _sources(root, previous=observed, keys=keys, started_ns=started, directories=directories)
        prior_dirs = choice.source_directories or {}
        changed_inputs = choice.sources != sources or choice.source_keys != keys or prior_dirs != directories
        if changed_inputs:
            # Include reverted edits. A changed target or prerequisite could have
            # supplied intermediate bytes even when final contents match.
            before = choice.source_keys or {}
            changed = frozenset(name for name in before.keys() | keys.keys() if before.get(name) != keys.get(name))
            # A resource or class added and removed during install leaves no
            # file stamp. Only tolerate directory changes explained by visible
            # edits that cannot affect the installed dependency closure.
            parents = {str(parent) for name in changed for parent in (root / name).parents}
            unseen = any(prior_dirs.get(d) != directories.get(d)
                         for d in (prior_dirs.keys() | directories.keys()) - parents)
            # The normal offline prerequisite install excludes the selected module.
            # A visible Java edit there can invalidate its entire target without
            # invalidating upstream JARs. Reverted edits remain ambiguous.
            local = (name for name in changed if name.startswith(module + "/"))
            java = (module + "/src/main/java/", module + "/src/test/java/")
            if (unseen or not changed or not _independent_install(choice, root, paths, module, verify, retry)
                    or any(verify[:1] != ["mvn"] or not name.startswith(java) or not name.endswith(".java")
                           or choice.sources.get(name) == sources.get(name) for name in local)
                    or selective_install_flags(root, module, changed) != ()):
                print("[mvnf] Build inputs changed during this run. No install receipt saved.")
                return
        # Check a new direct proof before trusting its first set of outputs.
        # A pristine named worker begins with an empty build. A later worker
        # needs the observed clean goal or an unchanged guarded local retry.
        compiled = (retry and assertions and module == "core/sail/lmdb"
                    and (choice.verify_flags == ("clean",) or choice.compiled_retry
                         or choice.test_only or choice.pristine))
        check_copies = module.startswith("core/") and (
            compiled or choice.direct_verified == run_id or (retry and "classes" in choice.reused_outputs))
        resources = {} if check_copies else None
        data = dict(context=choice.context, module=module, sources=sources, run=run_id, sourceKeys=keys,
                    sourceStart=started, **_outputs(root, paths, module_build, resources=resources))
        if retry and not compiled and resources is not None:
            prefix = str(module_build / "classes") + os.sep
            resources = {p: digest for p, digest in resources.items() if p.startswith(prefix)}
        protected = choice.reused_outputs or {}
        changed_outputs = {key for key, value in protected.items() if data[key] != value}
        if changed_outputs and not (changed_outputs == {"classes"} and protected.keys() == {"repository", "classes"}
                                    and _independent_install(choice, root, paths, module, verify, retry)):
            print("[mvnf] Reused artifacts changed during verify. No install receipt saved.")
            return
        if changed_inputs or changed_outputs:
            # Even a test-only edit can trigger javac when main source timestamps advanced.
            # Treat all target outputs as unverified and never publish this run to peers.
            print("[mvnf] Keeping verified prerequisites only. Rechecking the clean target next time.")
            data["retry"] = "prerequisites"
        elif resources is not None and not _core_resources_match(
                root, module, module_build, sources, resources, main_only=retry and not compiled):
            print("[mvnf] Resource copies diverged. Rechecking the clean target next time.")
            data["retry"] = "prerequisites"
        elif choice.direct_verified == run_id and not _compiler_outputs_match(module_build):
            print("[mvnf] Compiler outputs diverged. Rechecking the clean target next time.")
            data["retry"] = "prerequisites"
        elif compiled and _compiled_before_tests(root, paths, module_build):
            data["retry"] = "compiled-tests" if choice.test_only else "compiled"
        elif retry:
            data["retry"] = ("main" if (choice.test_only or not choice.compiled_retry)
                             and "classes" in choice.reused_outputs else "prerequisites")
        elif choice.direct_verified:
            data["direct_verified"] = choice.direct_verified
            if paths and module == "core/sail/lmdb":
                proof = _lmdb_export(choice, paths, module_build)
                if proof:
                    data["lmdbExport"] = proof
        data["checksum"] = _digest(data)
        receipt = _receipt(root, paths)
        temporary = receipt.with_name(f".{run_id}.tmp")
        with temporary.open("x", encoding="utf-8") as out:
            json.dump(data, out, sort_keys=True, separators=(",", ":"))
        temporary.replace(receipt)
        if paths and choice.publish and "retry" not in data:
            publish_shared_install(
                root, paths, module,
                _prerequisite_identity(choice, module), choice.install_flags,
                source_current=lambda: _repository_digest(paths.repository) == data["repository"],
            )
    except (OSError, ValueError) as exc:
        print(f"[mvnf] Could not establish reusable install ({exc}).")

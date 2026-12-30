#!/usr/bin/env python3
"""Pin locally verified Central release files for offline, private named builds."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from maven_workspace import (MavenWorkspaceError, find_repo_root, registered_run,
                             validate_workspace_id, validate_workspace_owned_path)

_INDEX = ".mvnf/central-releases-v1.json"
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*")
_LIMIT = 128 * 1024 * 1024


def _read(root: Path, file: Path, limit: int = _LIMIT) -> bytes:
    validate_workspace_owned_path(file, root)
    stamp = file.lstat()
    if not stat.S_ISREG(stamp.st_mode) or stamp.st_nlink != 1 or stamp.st_size > limit:
        raise ValueError(f"Unsupported dependency input {file}")
    data = file.read_bytes()
    if len(data) != stamp.st_size or file.lstat().st_ctime_ns != stamp.st_ctime_ns:
        raise ValueError(f"Changing dependency input {file}")
    return data


def _release(path: Path) -> bool:
    # Exclude reactor outputs and mutable/locally installed versions.
    parts = path.parts
    return (len(parts) >= 4 and all(_NAME.fullmatch(p) for p in parts)
            and "SNAPSHOT" not in parts[-2].upper()
            and parts[:3] != ("org", "eclipse", "rdf4j")
            and parts[-1] == "_remote.repositories")


def _entries(root: Path, repo: Path, path: Path):
    if not _release(path):
        raise ValueError("Invalid release path")
    marker = _read(root, repo / path, 16384)
    folder = path.parent
    base = folder.parent.name + "-" + folder.name
    records = [line for line in marker.decode("ascii").splitlines() if line and not line.startswith("#")]
    if not records:
        return
    artifacts = {}
    for line in records:
        name, _, source = line.partition(">")
        if (not re.fullmatch(r"central(?:-[a-f0-9]+)?=", source)
                or name not in (base + ".jar", base + ".pom")):
            return
        file = repo / folder / name
        data = _read(root, file)
        checksum = _read(root, file.with_name(name + ".sha1"), 128)
        if hashlib.sha1(data).hexdigest() != checksum.strip().decode("ascii").lower():
            raise ValueError(f"Checksum mismatch: {file}")
        artifacts[folder / name] = data
        artifacts[folder / (name + ".sha1")] = checksum
    artifacts[path] = marker
    return artifacts


def collect(root: Path, workspace: str):
    from mvnf_install import _digest, _repository_digest

    source = root / ".mvnf/workspaces" / validate_workspace_id(workspace)
    repo = source / "repository"
    receipt = source / "verified-install.json"
    raw = _read(root, receipt)
    proof = json.loads(raw)
    if not isinstance(proof, dict):
        raise ValueError("Malformed producer receipt")
    validate_workspace_owned_path(repo, root)
    if (proof.pop("checksum", None) != _digest(proof) or "retry" in proof
            or proof.get("repository") != _repository_digest(repo)):
        raise ValueError("Need a successful unchanged workspace repository")
    files = {}
    for marker in sorted(repo.rglob("_remote.repositories")):
        rel = marker.relative_to(repo)
        if not _release(rel):
            continue
        for path, data in (_entries(root, repo, rel) or {}).items():
            files[path.as_posix()] = hashlib.sha256(data).hexdigest()
    if not files or proof["repository"] != _repository_digest(repo) or raw != _read(root, receipt):
        raise ValueError("No eligible releases or producer changed")
    return {"workspace": workspace, "files": files}


def publish(root: Path, workspace: str):
    with registered_run(root, workspace, ["mvnf_preflight.py", workspace]):
        index = collect(root, workspace)
        target = validate_workspace_owned_path(root / _INDEX, root)
        with tempfile.NamedTemporaryFile(dir=target.parent, mode="w", delete=False) as output:
            json.dump(index, output, sort_keys=True)
        try:
            os.replace(output.name, target)
        finally:
            Path(output.name).unlink(missing_ok=True)
    return len(index["files"])


def seed(root: Path, repository: Path) -> int:
    """Called under the destination lock, only on cold offline prerequisite misses."""
    index = root / _INDEX
    if not index.is_file() or os.name != "posix":
        return 0
    validate_workspace_owned_path(repository, root)
    if any(repository.iterdir()):
        return 0
    manifest = json.loads(_read(root, index, 4 << 20))
    producer = root / ".mvnf/workspaces" / validate_workspace_id(manifest["workspace"]) / "repository"
    files = manifest["files"]
    if not isinstance(files, dict) or not files or len(files) > 8192:
        raise ValueError("Invalid release list")
    total = 0
    copied = {}
    staged = 0
    with tempfile.TemporaryDirectory(dir=repository.parent) as tmp:
        stage = Path(tmp) / "repository"
        stage.mkdir(mode=0o700)
        for key in sorted(files):
            if not key.endswith("/_remote.repositories"):
                continue
            # A later base update must take precedence over the seed.
            entries = _entries(root, producer, Path(key)) or {}
            supplied = (root / ".m2_repo" / Path(key).parent).exists()
            for path, data in entries.items():
                total += len(data)
                digest = hashlib.sha256(data).hexdigest()
                if total > (512 << 20) or files.get(path.as_posix()) != digest:
                    raise ValueError("Dependency changed since preflight")
                if supplied:
                    copied[path.as_posix()] = digest
                    continue
                staged += 1
                dest = stage / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with dest.open("xb") as out:
                    out.write(data)
                copied[path.as_posix()] = hashlib.sha256(_read(stage, dest)).hexdigest()
        if copied != files:
            raise ValueError("Incomplete release seed")
        validate_workspace_owned_path(repository, root)
        stage.replace(repository)  # Atomic and fails if the destination became nonempty.
    return staged


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", help="Successful offline producer workspace ID")
    args = parser.parse_args()
    try:
        count = publish(find_repo_root(Path.cwd()), args.workspace)
    except (MavenWorkspaceError, OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(f"[mvnf] Pinned {count} verified release files from {args.workspace}.")

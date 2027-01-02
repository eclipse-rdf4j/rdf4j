# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
"""Narrow transfer of a named mvnf compile into the disposable sample classpath."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

import seed_cache as seeds
from truthy_samples import require

_ROOT = Path(__file__).resolve().parents[6]
_PACKAGE = 'org/eclipse/rdf4j/sail/lmdb/'
_MANIFEST = 'META-INF/MANIFEST.MF'
_PROPERTIES = 'maven-config.properties'
_JAVA = 'core/sail/lmdb/src/main/java/'
_TEST = 'core/sail/lmdb/src/test/'
_SELECTORS = dict(workspace=r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', run=r'[0-9]{8}T[0-9]{6}\.[0-9]{6}Z-[0-9]+-[a-f0-9]{8}',
                  commit='[a-f0-9]{40}', bootCommit='[a-f0-9]{40}')


def _matches(data, patterns):
    return (isinstance(data, dict) and data.keys() == patterns.keys()
            and all(isinstance(data[k], str) and re.fullmatch(pattern, data[k]) for k, pattern in patterns.items()))


def profile(plan):
    pins = plan.get('verifiedLmdb')
    patterns = dict(_SELECTORS, receiptSha256='[a-f0-9]{64}', classesSha256='[a-f0-9]{64}')
    require(type(plan.get('schema')) is int and plan['schema'] == 2 and _matches(pins, patterns),
            'invalid verifiedLmdb profile')
    return pins


def _reviewed(path):
    return (path.startswith((_JAVA, _TEST, 'docs/', '.codex/skills/mvnf/'))
            or path in ('.agent/skills/mvnf/SKILL.md', '.claude/skills/mvnf/SKILL.md', '.github/workflows/lmdb-fixtures.yml')
            or bool(re.fullmatch(r'scripts/(test_)?lmdb_(retained_)?fixture\.(py|md)', path)))


def _source_names(tree, sources):
    # mvnf already binds the exact tested source set to the receipt. Java tests are
    # absent from the exported reader, including when a test was renamed or removed.
    def test_java(path):
        return path.startswith(_TEST + 'java/') and path.endswith('.java')

    require({k for k in sources if k.startswith(_JAVA)} == {k for k in tree if k.startswith(_JAVA)},
            'unexpected production sources')
    names = sorted(k for k in sources if not test_java(k))
    require(all(k in tree for k in names), 'untracked build input')
    # A missing tracked source leaves no fingerprint in the current reactor census.
    projects = {k[:-8] for k in sources if k.endswith('/pom.xml')}
    for path in tree:
        project, marker, _ = path.partition('/src/')
        if marker and project in projects and not test_java(path):
            require(path in sources, 'missing tracked source')
    return names


def _git_inputs(root, pins, sources):
    # Never compare via mtime or an index stat cache. Bind the verified source digests to Git blobs.
    command = ['git', '--no-optional-locks', '--no-replace-objects', '-C', str(root)]

    def git(*args):
        return subprocess.check_output([*command, *args]).decode()

    revision = pins['commit']
    require(Path(git('rev-parse', '--show-toplevel').strip()) == root
            and git('rev-parse', 'HEAD').strip() == revision, 'wrong reader revision')
    git('merge-base', '--is-ancestor', pins['bootCommit'], revision)
    for base, tip in ((pins['bootCommit'], [revision]), (revision, [])):
        changed = git('diff', '--no-ext-diff', '--no-textconv', '--name-only', '--no-renames', '-z', base, *tip, '--')
        require(all(_reviewed(name) for name in changed.split('\0') if name), 'unreviewed dependency or recipe drift')
    tree = {}
    for line in git('ls-tree', '-rz', revision).split('\0')[:-1]:
        meta, name = line.split('\t', 1)
        if meta.startswith(('100644 blob ', '100755 blob ')):
            tree[name] = meta.split()[-1]
    names = _source_names(tree, sources)
    with tempfile.TemporaryFile() as ids:
        ids.writelines((tree[k] + '\n').encode() for k in names)
        ids.seek(0)
        with subprocess.Popen([*command, 'cat-file', '--batch'], stdin=ids, stdout=subprocess.PIPE) as proc:
            try:
                for name in names:
                    oid, kind, size = proc.stdout.readline().split()
                    require(oid.decode() == tree[name] and kind == b'blob', 'wrong Git input')
                    blob = proc.stdout.read(int(size))
                    require(len(blob) == int(size) and proc.stdout.read(1) == b'\n', 'incomplete Git input')
                    if name.endswith('.bat'):  # .gitattributes checks out DOS scripts with CRLF.
                        blob = blob.replace(b'\n', b'\r\n')
                    require(hashlib.sha256(blob).hexdigest() == sources[name], 'source disagrees with commit')
                require(proc.wait() == 0, 'Git input census failed')
            finally:
                proc.stdout.close()


def _files(path):
    with zipfile.ZipFile(path) as module:
        names = module.namelist()
        require(len(set(names)) == len(names), 'duplicate module entry')
        for item in module.infolist():
            name = item.filename
            require(name == item.orig_filename and '\\' not in name and not name.startswith('/')
                    and not {'', '.', '..'}.intersection(name.rstrip('/').split('/'))
                    and not re.match(r'META-INF/(versions/|[^/]+\.(SF|DSA|RSA|EC)$)', name, re.I),
                    'unsafe, signed or versioned module')
        resources = {name: module.read(name) for name in names if not name.endswith(('.class', '/'))}
        classes = {name: module.read(name) for name in names if name.endswith('.class')}
    manifest = resources.get(_MANIFEST, b'')
    require(classes and _PROPERTIES in resources and b'Java-Version: 25' in manifest
            and b'Build-Jdk-Spec: 27' in manifest and not re.search(
                rb'(?im)^(Class-Path|Sealed|Multi-Release):', manifest), 'unsupported module manifest')
    return resources, classes


def _inventory(path):
    lines = path.read_text(encoding='utf-8').splitlines()
    require(lines and len(lines) == len(set(lines)), 'missing or duplicate compiler entries')
    return set(lines)


def checked_classes(root, build, sources, base, digest):
    """Runs under the mvnf registration. Only the class map leaves this function."""
    before, _ = _files(base)
    after, classes = _files(build / base.name)
    require(before.keys() == after.keys(), 'module resource set changed')
    require(b'gpg.passphrase=' not in before[_PROPERTIES], 'unsuitable base metadata')
    for name in before:
        if name == _MANIFEST:
            stamp = rb'(?m)^Implementation-Build-Date: [^\r\n]+'
            require(re.sub(stamp, b'', before[name]) == re.sub(stamp, b'', after[name]), 'manifest changed')
        elif name != _PROPERTIES:
            require(before[name] == after[name], 'module resource changed')
    require(_class_digest(root, build, sources, classes) == digest, 'wrong class list digest')
    return classes


def _class_digest(root, build, sources, classes):
    compiler = build / 'maven-status/maven-compiler-plugin/compile/default-compile'
    inputs = {str(root / k) for k in sources if k.startswith(_JAVA) and k.endswith('.java')}
    require(_inventory(compiler / 'inputFiles.lst') == inputs, 'compiler source list mismatch')
    files = build / 'classes'
    require(_inventory(compiler / 'createdFiles.lst') == classes.keys() ==
            {p.relative_to(files).as_posix() for p in files.rglob('*.class')}, 'stale compiled classes')
    listing = hashlib.sha256()
    for name, data in sorted(classes.items()):
        require(name.startswith(_PACKAGE) and data.startswith(bytes.fromhex('cafebabe00000045'))
                and _PROPERTIES.encode() not in data, 'unsupported production class')
        require((files / name).read_bytes() == data, 'compiled bytes differ from JAR')
        listing.update(f'{hashlib.sha256(data).hexdigest()}  {name}\n'.encode())
    return listing.hexdigest()


def _export(pins, jdk, inspect):
    scripts = _ROOT / '.codex/skills/mvnf/scripts'
    sys.path.insert(0, str(scripts))
    try:
        import mvnf_export
        require(Path(mvnf_export.__file__).resolve() == scripts / 'mvnf_export.py', 'unexpected mvnf helper')
    finally:
        sys.path.pop(0)

    def validate(build, sources):
        _git_inputs(_ROOT, pins, sources)
        return inspect(build, sources)

    classes = mvnf_export.export_verified_lmdb(
        _ROOT, workspace=pins['workspace'], run=pins['run'], receipt_sha256=pins['receiptSha256'],
        java_home=jdk, validate=validate)
    head = subprocess.check_output(['git', '--no-optional-locks', '-C', str(_ROOT), 'rev-parse', 'HEAD'])
    require(head.decode().strip() == pins['commit'], 'reader revision changed')
    return classes


def from_workspace(base, plan):
    pins = profile(plan)

    def inspect(build, sources):
        return checked_classes(_ROOT, build, sources, base, pins['classesSha256'])

    return _export(pins, Path(plan['jdk']), inspect)


def replace(jars, base, replacement, baseline):
    """Replace the sole extracted slot. No workspace resource is ever written."""
    require(seeds.sha(base) == baseline, 'base changed before validation')
    classes = replacement(base)
    for path in jars:
        if path != base:
            with zipfile.ZipFile(path) as other:
                require(not any(_PACKAGE in n and n.endswith('.class') for n in other.namelist()),
                        'competing LMDB classes')
    resources, _ = _files(base)
    require(seeds.sha(base) == baseline, 'base changed during validation')
    # Freeze the replacement digest before writing to the extracted classpath.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as out:
        for name, data in [*resources.items(), *sorted(classes.items())]:
            out.writestr(zipfile.ZipInfo(name), data, compress_type=zipfile.ZIP_DEFLATED)
    require(_files(buffer) == (resources, classes), 'staged reader mismatch')
    data = buffer.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    stage = base.with_suffix('.tmp')
    with stage.open('xb') as out:
        out.write(data)
    os.replace(stage, base)
    return digest


def evidence(plan, jars, runtime, compiled, folder):
    prefixes = tuple(_PACKAGE + name for name in ('SampleAdjacency', 'SamplePostingExtension',
                                                   'SampleMixed', 'evaluation/MixedRoutes'))
    module = next(j for j in jars if re.fullmatch(r'rdf4j-sail-lmdb-[0-9].*\.jar', j.name))
    with zipfile.ZipFile(module) as archive:
        production = set(archive.namelist())
    for path in compiled:
        name = path.relative_to(folder).as_posix()
        require(name not in production, 'probe shadows production class')
        require(any(name == stem + '.class' or name.startswith(stem + '$') for stem in prefixes),
                'unexpected probe output')
    digest = hashlib.sha256()
    for jar in jars:
        require(seeds.sha(jar) == runtime[jar], 'classpath changed during probe compilation')
        digest.update(f'{runtime[jar]}  {jar.name}\n'.encode())
    pins = profile(plan)
    return digest.hexdigest(), dict(bootSha256=plan['bootSha256'], moduleSha256=runtime[module],
                                    **{k: v for k, v in pins.items() if k != 'workspace'})


def _pin_request(root, ids):
    require(_matches(ids, _SELECTORS), 'invalid verifiedLmdb selection')
    receipt = root / '.mvnf/workspaces' / ids['workspace'] / 'verified-install.json'
    # The exporter confirms this exact receipt and run under its workspace lock.
    return dict(ids, receiptSha256=seeds.sha(receipt))


def _inspect_jar(root, build, sources, pins):
    # Named build directories end with the Maven artifact ID and version.
    _, classes = _files(build / f'{build.parent.name}-{build.name}.jar')
    pins['classesSha256'] = _class_digest(root, build, sources, classes)
    return classes


def _main():
    parser = argparse.ArgumentParser(description='Print verified LMDB sample profile keys without building or launching.',
                                     allow_abbrev=False)
    parser.add_argument('--workspace', required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--boot-commit', dest='bootCommit', required=True)
    pins = _pin_request(_ROOT, vars(parser.parse_args()))
    jdk = Path(os.environ.get('JAVA_HOME', ''))
    require(jdk.is_absolute(), 'set JAVA_HOME to the JDK used for verification')

    def inspect(build, sources):
        return _inspect_jar(_ROOT, build, sources, pins)

    _export(pins, jdk, inspect)
    print(json.dumps(dict(schema=2, verifiedLmdb=pins), indent=2))


if __name__ == '__main__':
    _main()

"""Prepare private benchmark inputs. Never open the retained repository."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile

import seed_cache as seeds
import truthy_samples as samples
from truthy_samples import require


def regenerate(cache, target, pins):
    ten, one = pins['ten'], pins['one']
    require((ten['sample_sha256'], ten['sample_bytes'], ten['selected'], ten['output_bytes']) ==
            (one['source_sha256'], one['source_bytes'], one['parsed'], one['input_bytes']), 'parent mismatch')
    code = Path(__file__).with_name('sample.c').read_bytes()
    token = b'UINT64_C(1844674407370955161)'
    require(hashlib.sha256(code).hexdigest() == ten['cSha'] and code.count(token) == 1, 'scanner source')
    child = code.replace(token, b'UINT64_C(184467440737095516)')
    require(hashlib.sha256(child).hexdigest() == one['cSha'], 'nested scanner')
    with tempfile.TemporaryDirectory(dir=target) as tmp:
        work = Path(tmp)
        require(samples.cached(cache, 'ten', work, ten) is not None, 'need verified 10% sample')
        (work / 'sample.c').write_bytes(child)
        subprocess.run(['cc', '-std=c17', '-O3', 'sample.c', '-o', 'scanner'], cwd=work,
                       env=dict(os.environ, TMPDIR=tmp), check=True)
        output = target / 'sample.nt.gz'
        with output.open('xb') as dst, (work / 'counts').open('xb') as counts:
            processes = []
            try:
                for command, sink, error in (
                        (['gzip', '-dc', 'sample.nt.gz'], subprocess.PIPE, None),
                        (['./scanner'], subprocess.PIPE, counts),
                        (['gzip', '-n', '-1', '-c'], dst, None)):
                    source = processes[-1].stdout if processes else None
                    processes.append(subprocess.Popen(command, stdin=source, stdout=sink, stderr=error, cwd=work))
                    if source:
                        source.close()
                require([p.wait() for p in processes] == [0, 0, 0], 'gzip or scanner failed')
            finally:
                for proc in reversed(processes):
                    if proc.poll() is None:
                        proc.kill()
                    proc.wait()
                    if proc.stdout:
                        proc.stdout.close()
        stats = json.loads((work / 'counts').read_bytes(), object_pairs_hook=samples.unique)
        stats.update(source_sha256=ten['sample_sha256'], source_bytes=ten['sample_bytes'],
                     sample_sha256=samples.digest(output), sample_bytes=output.stat().st_size,
                     cutoff=(1 << 64)//100, cSha=one['cSha'])
        samples.check(stats, one)


@contextmanager
def _trial(cache, target, dose, pins, *, loader=None, seed_sha256=None, keep=False, floor=256 * seeds.GIB):
    require(dose in ('one', 'ten'), 'unknown dose')
    require(cache.is_dir() and cache.resolve(strict=True) == cache and target.parent.resolve(strict=True)
            == target.parent and samples.disjoint(cache, target),
            'separate absolute directories required')
    require((loader is None and seed_sha256 is None) or
            (isinstance(loader, dict) and re.fullmatch('[a-f0-9]{64}', loader.get('jarSha256', ''))
             and re.fullmatch('[a-f0-9]{64}', seed_sha256 or '')), 'supply both independent pins')
    if seed_sha256 and os.path.lexists(cache / 'seeds' / dose):
        seeds.preflight(cache, dose, pins[dose], loader, seed_sha256)
    target.mkdir(mode=0o700)
    owner = target.lstat()
    complete = False
    hit = False
    try:
        meta = samples.cached(cache, dose, target, pins[dose])
        if meta is None:
            require(dose == 'one' and not os.path.lexists(cache / samples.NAMES[dose]),
                    'invalid or unavailable sample')
            regenerate(cache, target, pins)
        seeds.emit(target / 'sample.json', pins[dose])
        hit = seeds.admit(cache, dose, target, target, pins[dose], loader, seed_sha256, floor=floor)
        if seed_sha256 and not hit:
            require(not os.path.lexists(cache / 'seeds' / dose), 'seed invalid or clone unsupported')
        seeds.emit(target / 'handoff.json', dict(dose=dose, sample='hit' if meta else 'generated',
                   store='verified-apfs-clone' if hit else 'import-required', seedSha256=seed_sha256,
                   loader=loader, sampleSha256=pins[dose]['sample_sha256']))
        yield target
        complete = keep
    finally:
        if not complete:
            require(target.resolve(strict=True) == target and os.path.samestat(owner, target.lstat())
                    and shutil.rmtree.avoids_symlink_attacks, 'scratch identity changed')
            if hit:
                seeds.require_stopped(target / 'spoc-posc/store')
            shutil.rmtree(target)


def trial(cache, target, dose, *, loader=None, seed_sha256=None):
    """Close all consumers before leaving the context. Without pins request a fresh import."""
    return _trial(cache, target, dose, samples.PINS, loader=loader, seed_sha256=seed_sha256)


def _main(argv, pins):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('new_trial', type=Path)
    parser.add_argument('dose', choices=['one', 'ten'])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--fresh-import', action='store_true')
    mode.add_argument('--loader-pin', type=Path)
    parser.add_argument('--seed-sha256')
    parser.add_argument('--verify-adjacency', type=Path, metavar='PROFILE',
                        help='check build and scan-free restore on a private seed clone, retaining only evidence')
    args = parser.parse_args(argv)
    if args.verify_adjacency and not args.loader_pin:
        parser.error('--verify-adjacency requires a pinned seed')
    if bool(args.loader_pin) != bool(args.seed_sha256):
        parser.error('supply --loader-pin and --seed-sha256 together')
    loader = None
    if args.loader_pin:
        require(0 < samples.identity(args.loader_pin)[2] < 65536, 'loader pin size')
        loader = json.loads(args.loader_pin.read_bytes(), object_pairs_hook=samples.unique)
        require(isinstance(loader, dict), 'loader identity')
    if args.verify_adjacency:
        from verify_adjacency import verify
        verify(args, pins[args.dose], loader)
        return
    with _trial(args.cache, args.new_trial, args.dose, pins, loader=loader,
                seed_sha256=args.seed_sha256, keep=True) as target:
        print(target / 'handoff.json')


if __name__ == '__main__':
    def stop(signum, frame):
        raise SystemExit(128 + signum)

    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, stop)
    _main(None, samples.PINS)

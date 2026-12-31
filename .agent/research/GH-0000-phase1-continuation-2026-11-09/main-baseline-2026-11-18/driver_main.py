#!/usr/bin/env python3
"""Runs core/sail/lmdb test classes in batches on the main tree, in parallel chains.

usage: driver.py <label> <class-file> <batch-size> <chains> [repeat]
Each chain has its own workspace build root; all share the 'revertverify' workspace repository (root install done
beforehand). Before each batch the free POSIX semaphores are probed; a Maven that outlives the watchdog is asked to
stop with SIGTERM (never SIGKILL).
"""
import glob
import multiprocessing
import os
import shutil
import signal
import subprocess
import sys
import threading
import time

M2 = '/Users/havardottestad/Documents/Programming/rdf4j-small-things/.m2_repo'
R = '/private/tmp/claude-501/-Users-havardottestad-Documents-Programming-rdf4j-small-things/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/main-1acc280c48'
P = '/Users/havardottestad/Documents/Programming/rdf4j-small-things/.agent/research/GH-0000-phase1-continuation-2026-11-09/main-baseline-2026-11-18'
H = R + '/.mvnf/workspaces/pre/repository'
MIN_FREE = 3000
WATCHDOG_S = 40 * 60
lock = threading.Lock()


def progress(msg):
    with lock:
        with open(P + '/progress.txt', 'a') as o:
            o.write('%s %s\n' % (time.strftime('%H:%M:%S'), msg))


def free_semaphores(limit=MIN_FREE + 200):
    held = []
    try:
        for _ in range(limit):
            held.append(multiprocessing.Semaphore(1))
    except OSError:
        pass
    n = len(held)
    del held
    return n


def run_batch(label, tag, classes, chain):
    w = '%s/.mvnf/workspaces/postmerge-b%d' % (R, chain)
    reports = glob.glob(w + '/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports')
    for d in reports:
        shutil.rmtree(d, ignore_errors=True)
    tmp = '%s/tmp/ff-%s-%s' % (w, label, tag)
    os.makedirs(tmp, exist_ok=True)
    free = free_semaphores()
    if free < MIN_FREE:
        progress('STOP %s %s: only %d free semaphores' % (label, tag, free))
        return False
    env = dict(os.environ)
    env['MAVEN_OPTS'] = '-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
    cmd = ['mvn', '-B', '-ntp', '-Dmaven.compiler.showWarnings=false', '-Dmaven.repo.local=' + M2,
           '-Dmaven.repo.local.head=' + H, '-Drdf4j.build.root=%s/build' % w, '-Drdf4j.test.tmpRoot=' + tmp,
           '-Dformatter.skip=true', '-T', '1', '-o', '-pl', 'core/sail/lmdb', '-Dimpsort.skip=true',
           '-DskipFrontend=true', '-Djapicmp.skip=true', '-Dtest=' + ','.join(classes), '-DskipITs',
           '-Dsurefire.failIfNoSpecifiedTests=false', '-Dmaven.test.redirectTestOutputToFile=true'] + os.environ.get('EXTRA_MVN', '').split() + ['verify']
    log = '%s/log_%s_%s.txt' % (P, label, tag)
    start = time.time()
    with open(log, 'w') as out:
        proc = subprocess.Popen(cmd, cwd=R, env=env, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
        note = ''
        try:
            proc.wait(timeout=WATCHDOG_S)
        except subprocess.TimeoutExpired:
            note = ' WATCHDOG'
            for _ in range(6):
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                except ProcessLookupError:
                    break
                try:
                    proc.wait(timeout=30)
                    break
                except subprocess.TimeoutExpired:
                    continue
    res = '%s/res_%s_%s' % (P, label, tag)
    os.makedirs(res, exist_ok=True)
    n = 0
    for f in glob.glob(w + '/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports/TEST-*.xml'):
        shutil.copy(f, res)
        n += 1
    progress('done %s %s chain=%d classes=%d xmls=%d exit=%s secs=%d free-before=%s%s' % (
        label, tag, chain, len(classes), n, proc.returncode, time.time() - start,
        '>=%d' % free if free >= MIN_FREE + 200 else free, note))
    return True


def chain_main(label, batches, chain, chains):
    for i, (tag, classes) in enumerate(batches):
        if i % chains == chain:
            if not run_batch(label, tag, classes, chain):
                return
    progress('CHAIN-DONE %s %d' % (label, chain))


def main():
    label, class_file, size, chains = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    repeat = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    classes = [c for c in open(class_file).read().split() if c]
    batches = []
    for r in range(repeat):
        for i in range(0, len(classes), size):
            tag = 'pb_%02d' % (i // size) if repeat == 1 else 'r%d' % (r + 1)
            batches.append((tag, classes[i:i + size]))
    progress('START %s classes=%d batches=%d chains=%d head=%s(main copy)' % (
        label, len(classes), len(batches), chains,
        '314bba3beb(copy)'))
    threads = [threading.Thread(target=chain_main, args=(label, batches, k, chains)) for k in range(chains)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    progress('ALL-DONE %s' % label)


if __name__ == '__main__':
    main()

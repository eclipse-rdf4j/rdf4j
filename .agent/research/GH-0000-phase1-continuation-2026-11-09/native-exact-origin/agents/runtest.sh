#!/bin/bash
# usage: runtest.sh <worktree-dir> <Class[#method][,Class2...]> [extra mvn args]
# Compiles core/sail/lmdb from the worktree and runs the selected unit tests. Never uses -am or -q.
W="$1"; T="$2"; shift 2
R=/Users/havardottestad/Documents/Programming/rdf4j-small-things
export MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
B="${WT_BUILD:-$W/.wtbuild}"; mkdir -p "$B/tmp" "$B/logs"
LOG="$B/logs/$(date +%H%M%S)-$(echo "$T" | tr -c 'A-Za-z0-9\n' '_' | cut -c1-60).log"
python3 - <<PY
import multiprocessing
h=[]
try:
    for _ in range(3200): h.append(multiprocessing.Semaphore(1))
except OSError: pass
print("free-semaphores>=%d"%len(h) if len(h)>=3200 else "LOW free-semaphores=%d (stop and report)"%len(h))
PY
cd "$W" && mvn -B -ntp -Dmaven.compiler.showWarnings=false -Dmaven.repo.local=$R/.m2_repo \
  -Dmaven.repo.local.head=${HEAD_REPO:-$R/.mvnf/workspaces/revertverify/repository} -Drdf4j.build.root="$B/build" \
  -Drdf4j.test.tmpRoot="$B/tmp" -Dformatter.skip=true -Dimpsort.skip=true -DskipFrontend=true \
  -Djapicmp.skip=true -T 1 -o -pl core/sail/lmdb -Dtest="$T" -DskipITs -Dsurefire.failIfNoSpecifiedTests=false \
  -Dmaven.test.redirectTestOutputToFile=true "$@" verify > "$LOG" 2>&1
echo "exit=$? log=$LOG"
grep -E "Tests run:|ERROR\]   |FAIL|BUILD" "$LOG" | grep -v "^\[INFO\] Tests run:.*Time elapsed" | tail -25
echo "reports: $B/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports/"

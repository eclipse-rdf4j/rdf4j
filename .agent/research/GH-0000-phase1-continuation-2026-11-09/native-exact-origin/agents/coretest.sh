#!/bin/bash
# usage: coretest.sh <module> <Class[#method][,Class2...]> [extra mvn args]   (runs unit tests of a core module from the real tree; never -am/-q)
M="$1"; T="$2"; shift 2
R=/Users/havardottestad/Documents/Programming/rdf4j-small-things
S=/private/tmp/claude-501/-Users-havardottestad-Documents-Programming-rdf4j-small-things/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
export MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
B=${CORE_BUILD:-$S/build-core}; mkdir -p "$B/tmp" "$B/logs"
A=$(sed -n 's:.*<artifactId>\(rdf4j-[^<]*\)</artifactId>.*:\1:p' "$R/$M/pom.xml" | sed -n 2p); mkdir -p "$B/tmp/org.eclipse.rdf4j/$A/6.2.0-SNAPSHOT"
LOG="$B/logs/$(date +%H%M%S)-$(echo "$T" | tr -c 'A-Za-z0-9\n' '_' | cut -c1-60).log"
cd "${CORE_ROOT:-$R}" && mvn -B -ntp -Dmaven.compiler.showWarnings=false -Dmaven.repo.local=$R/.m2_repo \
  -Dmaven.repo.local.head=$R/.mvnf/workspaces/corefix/repository -Drdf4j.build.root="$B/build" \
  -Drdf4j.test.tmpRoot="$B/tmp" -Dformatter.skip=true -Dimpsort.skip=true -DskipFrontend=true \
  -Djapicmp.skip=true -T 1 -o -pl "$M" -Dtest="$T" -DskipITs -Dsurefire.failIfNoSpecifiedTests=false \
  -Dmaven.test.redirectTestOutputToFile=true "$@" verify > "$LOG" 2>&1
echo "exit=$? log=$LOG"
grep -E "Tests run:|ERROR\]   |FAIL|BUILD|ERROR.*\.java" "$LOG" | grep -v "^\[INFO\] Tests run:.*Time elapsed" | tail -30
echo "reports: $B/build/org.eclipse.rdf4j/rdf4j-queryalgebra-evaluation/*/surefire-reports/"

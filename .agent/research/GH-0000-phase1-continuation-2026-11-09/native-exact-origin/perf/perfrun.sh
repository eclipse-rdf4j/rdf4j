#!/bin/bash
# usage: perfrun.sh <label> [only-list] [repeat] [profile:yes|no] [tree: now|main]
S=/private/tmp/claude-501/-Users-havardottestad-Documents-Programming-rdf4j-small-things/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
R=/Users/havardottestad/Documents/Programming/rdf4j-small-things
L="$1"; ONLY="${2:-}"; REP="${3:-7}"; PROF="${4:-no}"; TREE="${5:-now}"
if [ "$TREE" = main ]; then W=$S/main-1acc280c48; H=$W/.mvnf/workspaces/pre/repository; B=$S/build-perf-main; else W=$R; H=$R/.mvnf/workspaces/corefix/repository; B=$S/build-real; fi
T=$W/core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation/ZzPerfCensusTest.java
cp $S/ZzPerfCensusTest.java $T
EXTRA=()
if [ "$PROF" = yes ]; then EXTRA+=("-Dperf.profile=$S/prof_$L"); fi
EXTRA+=("-Dperf.explain=$S/explain_$L")
HEAD_REPO=$H WT_BUILD=$B $S/runtest.sh $W ZzPerfCensusTest -Dscratch.out=$S/perf_$L.tsv -Dperf.only="$ONLY" -Dperf.repeat=$REP "${EXTRA[@]}" > $S/x_perf_$L.out 2>&1
rm -f $T
grep -E "BUILD|ERROR.*java|Tests run:.*Fail" $S/x_perf_$L.out | tail -2

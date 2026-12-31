#!/bin/bash
# usage: probe.sh <queries-file> [explain]
S=/private/tmp/claude-501/-Users-havardottestad-Documents-Programming-rdf4j-small-things/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
R=/Users/havardottestad/Documents/Programming/rdf4j-small-things
WT_BUILD=$S/build-real $S/runtest.sh $R ZzScratchProbeTest -Dscratch.queries="$1" -Dscratch.explain=${2:+true} > $S/probe.last 2>&1
grep -E "BUILD|ERROR\]   " $S/probe.last | head -5
cat $S/build-real/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports/*ZzScratchProbeTest-output.txt

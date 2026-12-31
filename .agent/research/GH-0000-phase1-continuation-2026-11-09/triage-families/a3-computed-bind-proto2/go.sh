#!/bin/bash
# usage: go.sh <wsn> <tag> <test-selector> [extra]
E=/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/computed-bind-proto2
cd $E; export WSN=triage-a3-q0-$1
S=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
tag=$2; sel=$3; shift 3
./run_rr.sh triage-a3-q0 $tag "$sel" "$@"
sleep 1
W=$S/trees/triage-a3-q0/.mvnf/workspaces/triage-a3-q0-$(echo $WSN | sed 's/triage-a3-q0-//')/build/org.eclipse.rdf4j/rdf4j-sail-lmdb
for f in $W/*/surefire-reports/*-output.txt; do cp $f $E/out_${tag}_$(basename $f | sed 's/.*lmdb\.//; s/.*evaluation\.//'); done
echo "$(date +%H:%M:%S) copied outputs $tag" >> $E/progress.txt

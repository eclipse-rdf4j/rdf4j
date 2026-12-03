#!/bin/bash
# usage: rerun8.sh <copy> <class-file> <round-label>   (8 runs, 4 parallel workspaces, 2 rounds)
E=/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/computed-bind-proto2
copy=$1; cf=$2; lab=$3; cd $E
CL=$(paste -sd, $cf)
for round in 1 2; do
  for k in 1 2 3 4; do
    n=$(( (round-1)*4 + k ))
    ( export WSN=$copy-rr$k; ./run_b.sh $copy ${lab}_r$n "$CL" ) &
  done
  wait
done
echo "RERUN-DONE $copy $lab" >> $E/progress.txt

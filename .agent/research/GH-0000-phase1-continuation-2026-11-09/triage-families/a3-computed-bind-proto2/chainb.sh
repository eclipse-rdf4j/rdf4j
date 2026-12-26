#!/bin/bash
# usage: chainb.sh <copy> <chain-index 0..2>
E=/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/computed-bind-proto2
copy=$1; k=$2; cd $E; export WSN=$copy-b$k
i=0
for b in $(ls pb_* | sort); do
  if [ $((i % 3)) -eq $k ]; then ./run_b.sh $copy $b "$(paste -sd, $E/$b)"; fi
  i=$((i+1))
done
echo "CHAIN-DONE $copy $k" >> $E/progress.txt

#!/bin/bash
# usage: vrun.sh <label> <class-file> [chains=2] [worktree=wt-v] [batch=40] : runs the classes on the snapshot worktree wt-v in parallel chains,
# collects TEST-*.xml into res_<label>/ and prints the flips against the post-merge baseline.
S=/private/tmp/claude-501/-Users-havardottestad-Documents-Programming-rdf4j-small-things/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
L="$1"; F="$2"; N="${3:-2}"; W="${4:-$S/wt-v}"; B="${5:-40}"
mkdir -p $S/res_$L; rm -f $S/res_$L/*.xml
for k in $(seq 0 $((N-1))); do
  ( awk -v n=$N -v k=$k 'NF && (NR-1)%n==k' "$F" > $S/res_$L/chain$k.classes
    split -l $B $S/res_$L/chain$k.classes $S/res_$L/chain$k.part.
    for part in $S/res_$L/chain$k.part.*; do
      C=$(paste -sd, "$part")
      rm -rf $S/build-$L-$k/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports
      WT_BUILD=$S/build-$L-$k $S/runtest.sh "$W" "$C" >> $S/res_$L/chain$k.out 2>&1
      cp $S/build-$L-$k/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports/TEST-*.xml $S/res_$L/ 2>/dev/null
      echo "$(date +%H:%M:%S) chain $k done $(basename $part)" >> $S/res_$L/progress.txt
    done ) &
done
wait
grep -h "Tests run:.*Fail" $S/res_$L/chain*.out | tail -$N
python3 $S/flips.py $S/res_$L > $S/res_$L/flips.txt; head -60 $S/res_$L/flips.txt | cut -c1-250

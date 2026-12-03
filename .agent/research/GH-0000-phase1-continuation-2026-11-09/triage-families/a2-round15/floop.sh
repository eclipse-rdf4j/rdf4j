#!/bin/bash
# usage: floop.sh <a2b|a2> <testsfile> <prefix> <max>
E=/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a2/round15
extra=-1
for i in $(seq 1 $4); do
  L=$3-$(printf %02d $i)
  bash $E/fast.sh $1 $2 $L
  if grep -q '^FAIL.*domainEnabledEmptyStartupAcceptsSmallAutoGrowCapacity' $E/$L-all.txt; then echo "SMALLAUTOGROW FAIL at $L" >> $E/progress.txt; [ $extra -lt 0 ] && extra=3; fi
  if grep -q '^FAIL' $E/$L-all.txt; then echo "other FAIL at $L" >> $E/progress.txt; fi
  if [ $extra -ge 0 ]; then extra=$((extra-1)); [ $extra -lt 0 ] && break; fi
done
echo "floop $3 finished" >> $E/progress.txt

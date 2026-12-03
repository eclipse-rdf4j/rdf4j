#!/bin/zsh
set -u
setopt nullglob
S=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/redbase
F=/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families
cd /Users/havardottestad/Documents/Programming/rdf4j-small-things
export MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
cat $F/*.classes.txt | awk '{print $1}' | sort -u > $S/classes.txt
split -l 90 $S/classes.txt $S/batch-
: > $S/progress.txt
for b in $S/batch-*; do
  label=${b:t}
  free=$(python3 -I /private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/evidence/requal14-runner-scripts/semprobe.py | tail -1)
  echo "$(date '+%F %T') start $label semaphores=$free load=$(uptime | sed 's/.*averages: //')" >> $S/progress.txt
  if [ "${free:-0}" -lt 500 ]; then echo "ABORT semaphores" >> $S/progress.txt; exit 3; fi
  sel=$(paste -sd, $b)
  python3 .codex/skills/mvnf/scripts/mvnf.py core/sail/lmdb --workspace revertverify --retain-logs -- -Dimpsort.skip=true -DskipFrontend=true -Djapicmp.skip=true "-Dtest=$sel" -DskipITs -Dsurefire.failIfNoSpecifiedTests=false > $S/$label.out 2>&1
  echo "$label rc=$?" >> $S/progress.txt
  mkdir -p $S/$label-reports
  for d in .mvnf/workspaces/revertverify/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports; do cp $d/TEST-*.xml $S/$label-reports/ 2>/dev/null; done
  echo "$(date '+%F %T') end $label" >> $S/progress.txt
done
echo DONE >> $S/progress.txt

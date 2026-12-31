#!/bin/zsh
set -u
setopt nullglob
S=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/revert-verify
cd /Users/havardottestad/Documents/Programming/rdf4j-small-things
export MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
free=$(python3 -I /private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/evidence/requal14-runner-scripts/semprobe.py | tail -1); echo "semaphores $free" > $S/progress.txt
run() { # label module selection [extra mvnf flag]
  date "+%F %T start $1" >> $S/progress.txt
  python3 .codex/skills/mvnf/scripts/mvnf.py $2 --workspace revertverify --retain-logs ${4:-} -- -Dimpsort.skip=true -DskipFrontend=true -Djapicmp.skip=true "-Dtest=$3" -DskipITs -Dsurefire.failIfNoSpecifiedTests=false > $S/$1.out 2>&1
  echo "$1 rc=$?" >> $S/progress.txt
  mkdir -p $S/$1-reports
  for d in .mvnf/workspaces/revertverify/build/org.eclipse.rdf4j/*/*/surefire-reports; do cp $d/TEST-*.xml $S/$1-reports/ 2>/dev/null; done
  date "+%F %T end $1" >> $S/progress.txt
}
run core core/queryalgebra/evaluation 'PackedWinnerTableChildRefreshTest,PackedPlanningDeadlineOverrunTest,PackedPlanCacheFlightWaiterTest,PackedPlanCacheTest,PackedPlannerDeadlineTest,PackedSearchBudgetTest' --no-offline
run lmdb core/sail/lmdb 'LmdbPackedRepeatedVariableAccessCostTest,LmdbAccessQuoteExecutionRegressionTest,LmdbFrontierReadOwnershipContractTest,LmdbNativeRawEqualityDispatchTest,LmdbFrontierPlanningBenchmarkTest,LmdbNativeLeftJoinSweepTest,LmdbAASQuery2CascadesHypergraphPlanningTest,LmdbSubSelectDirectLookupEstimateTest,LmdbNativeDeepOptionalStrategyTest,LmdbPipelinePlanCacheCancelledWaiterTest,LmdbAccessQuoteEvidenceQualificationTest,LmdbNativeScanBackedHashBuildParityTest,LmdbEstimateAuditHarnessTest'
echo DONE >> $S/progress.txt

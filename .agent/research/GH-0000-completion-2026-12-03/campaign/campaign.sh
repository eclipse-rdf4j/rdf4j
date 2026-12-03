#!/bin/zsh
# usage: campaign.sh <main|branch|stock|spare> <arm> <engine: ordinary|native|adjacency> <scale> <out.tsv> [extra -D args...]
# Runs one arm of LmdbStockComparisonCampaignTest in its own JVM and appends its rows to <out.tsv>.
S=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-cTQwsR/5efc50c3-5be9-4458-98c4-1765aa8455ee/scratchpad
M=/Users/havardottestad/Documents/Programming/rdf4j-small-things
tree=$1; arm=$2; engine=$3; scale=$4; out=$5; shift 5
case $tree in
  main) dir=$M; ws=ten;;
  branch) dir=$S/wt-premerge; ws=premerge;;
  stock) dir=$S/wt-stock; ws=stock;;
  spare) dir=$S/wt-d; ws=agentd;;
  *) echo "unknown tree $tree"; exit 1;;
esac
T=core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb
if [[ $tree != main ]]; then
  cp $M/$T/LmdbHeldOutWorkload.java $M/$T/LmdbStockComparisonCampaignTest.java $dir/$T/
fi
cd $dir || exit 1
export MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
log=$S/campaign-$tree-$arm-$engine-$scale.log
python3 .codex/skills/mvnf/scripts/mvnf.py --workspace $ws --threads 6 core/sail/lmdb --retain-logs -- -DskipITs \
  -Dtest=LmdbStockComparisonCampaignTest -Dsurefire.failIfNoSpecifiedTests=false \
  -Drdf4j.lmdb.campaign.out=$out -Drdf4j.lmdb.campaign.arm=$arm -Drdf4j.lmdb.campaign.engine=$engine \
  -Drdf4j.lmdb.campaign.scale=$scale "$@" > $log 2>&1
echo "$tree $arm $engine scale=$scale: $(grep -E '^\[mvnf\] Summary|ERROR.*\.java:\[' $log | head -2 | tr '\n' ' ') rows=$(grep -c "^$arm	$engine	$scale	" $out 2>/dev/null)"

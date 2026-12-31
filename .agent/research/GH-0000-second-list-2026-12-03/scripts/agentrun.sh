#!/bin/zsh
# usage: agentrun.sh <letter> <tag> <module> <artifactId> <test-selection>
# Runs the selected tests of one module in worktree wt-<letter> with Maven workspace agent<letter>.
# Prints the red test list and the grouped failure messages. Full log: $S/<tag>.log
S=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-cTQwsR/5efc50c3-5be9-4458-98c4-1765aa8455ee/scratchpad
letter=$1; tag=$2; module=$3; artifact=$4; sel=$5
cd $S/wt-$letter || exit 1
export MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
python3 .codex/skills/mvnf/scripts/mvnf.py --workspace agent$letter --threads 4 $module --retain-logs -- -DskipITs -Dtest="$sel" -Dsurefire.failIfNoSpecifiedTests=false > $S/$tag.log 2>&1
R=.mvnf/workspaces/agent$letter/build/org.eclipse.rdf4j/$artifact/6.2.0-SNAPSHOT/surefire-reports
python3 $S/failset.py $R > $S/$tag.fail 2> $S/$tag.count
rm -rf $S/$tag-reports; cp -R $R $S/$tag-reports 2>/dev/null
cat $S/$tag.count; grep -E "^\[mvnf\] Summary|ERROR.*(COMPILATION|Compilation|cannot find symbol)|ERROR.*\.java:\[" $S/$tag.log | head -8
echo "--- red:"; cat $S/$tag.fail
echo "--- messages:"; python3 $S/failmsg.py $S/$tag-reports "" 4 | cut -c1-600

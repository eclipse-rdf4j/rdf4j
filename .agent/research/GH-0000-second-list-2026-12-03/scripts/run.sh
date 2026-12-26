#!/bin/zsh
# usage: run.sh <tag> <module> <artifactId> [test-selection]   (main tree, workspace ten)
S=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-cTQwsR/5efc50c3-5be9-4458-98c4-1765aa8455ee/scratchpad
cd /Users/havardottestad/Documents/Programming/rdf4j-small-things
export MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
tag=$1; module=$2; artifact=$3; sel=$4
if [[ -n "$sel" ]]; then
  python3 .codex/skills/mvnf/scripts/mvnf.py --workspace ten --threads 6 $module --retain-logs -- -DskipITs -Dtest="$sel" -Dsurefire.failIfNoSpecifiedTests=false > $S/$tag.log 2>&1
else
  python3 .codex/skills/mvnf/scripts/mvnf.py --workspace ten --threads 6 $module --retain-logs -- -DskipITs > $S/$tag.log 2>&1
fi
R=.mvnf/workspaces/ten/build/org.eclipse.rdf4j/$artifact/6.2.0-SNAPSHOT/surefire-reports
python3 $S/failset.py $R > $S/$tag.fail 2> $S/$tag.count
rm -rf $S/$tag-reports; cp -R $R $S/$tag-reports 2>/dev/null
cat $S/$tag.count; grep -E "^\[mvnf\] Summary|BUILD|ERROR.*(Compilation|cannot find)" $S/$tag.log | head -5

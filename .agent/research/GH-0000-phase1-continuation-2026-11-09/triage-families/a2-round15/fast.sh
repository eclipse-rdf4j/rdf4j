#!/bin/bash
# usage: fast.sh <a2b|a2> <testsfile> <label>
E=/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a2/round15
T=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/trees/triage-$1
cd $T
CMD=$(cat $E/fast-cmd-$1.txt); CMD=${CMD//@TESTS@/$(cat $2)}
export MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading'
D=$T/.mvnf/workspaces/triage-$1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports
rm -rf $D
eval "$CMD" > $E/$3.log 2>&1
mkdir -p $E/$3-reports; cp $D/TEST-*.xml $D/*-output.txt $E/$3-reports/ 2>/dev/null
python3 -I - "$E/$3-reports" > $E/$3-all.txt <<'PY'
import sys,glob,re
import xml.etree.ElementTree as ET
for f in sorted(glob.glob(sys.argv[1]+'/TEST-*.xml')):
    for tc in ET.parse(f).getroot().iter('testcase'):
        st='FAIL' if (tc.find('failure') is not None or tc.find('error') is not None) else ('SKIP' if tc.find('skipped') is not None else 'PASS')
        print(st, tc.get('classname').split('.')[-1]+'#'+re.sub(r'\s+',' ',tc.get('name')))
PY
echo "done $3 $(date)" >> $E/progress.txt

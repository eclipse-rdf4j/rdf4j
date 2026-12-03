#!/bin/bash
# usage: run.sh <copy> <tag> <tests-csv> [extra mvn args]
S=/private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
E=/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/computed-bind-proto2
copy=$1; tag=$2; tests=$3; shift 3
T=$S/trees/$copy; H=$T/.mvnf/workspaces/$copy/repository; W=$T/.mvnf/workspaces/${WSN:-$copy}
rm -rf $W/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports; mkdir -p $W/tmp/ff-$tag
cd $T; MAVEN_OPTS='-Xmx4G -XX:+UseParallelGC -XX:ParallelGCThreads=4 -XX:+EnableDynamicAgentLoading' mvn -B -ntp -Dmaven.compiler.showWarnings=false -Dmaven.repo.local=$T/.m2_repo -Dmaven.repo.local.head=$H -Drdf4j.build.root=$W/build -Drdf4j.test.tmpRoot=$W/tmp/ff-$tag -Dformatter.skip=true -T 1 -o -pl core/sail/lmdb -Dimpsort.skip=true -DskipFrontend=true -Djapicmp.skip=true "$@" "-Dtest=$tests" -DskipITs -Dsurefire.failIfNoSpecifiedTests=false -Dmaven.test.redirectTestOutputToFile=true verify > $E/log_${copy}_$tag.txt 2>&1
mkdir -p $E/res_${copy}_$tag; cp $W/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/*/surefire-reports/TEST-*.xml $E/res_${copy}_$tag/ 2>/dev/null
echo "$(date +%H:%M:%S) done $copy $tag exit-xmls=$(ls $E/res_${copy}_$tag | wc -l) compile877=$(grep -c 'Compiling 877' $E/log_${copy}_$tag.txt)" >> $E/progress.txt

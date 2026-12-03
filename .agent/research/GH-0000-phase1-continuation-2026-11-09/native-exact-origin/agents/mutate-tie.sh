#!/bin/bash
# Each mutation of RowProjection.compareTied alone must turn NativeSealedOrderInRowStepTest red. Restores the file after each.
S=/private/tmp/claude-501/-Users-havardottestad-Documents-Programming-rdf4j-small-things/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
R=/Users/havardottestad/Documents/Programming/rdf4j-small-things
F=$R/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeSealedProjection.java
cp "$F" $S/NativeSealedProjection.java.premutation
run() { # name, old, new
  python3 - "$F" "$2" "$3" <<'PY'
import sys
p,old,new=sys.argv[1:4]
s=open(p).read(); assert s.count(old)==1, (old, s.count(old)); open(p,'w').write(s.replace(old,new))
PY
  out=$(HEAD_REPO=$R/.mvnf/workspaces/corefix/repository WT_BUILD=$S/build-main-tree $S/runtest.sh $R 'NativeSealedOrderInRowStepTest' 2>&1 | grep -E "Tests run:.*Fail" | tail -1)
  echo "MUTATION $1: $out"
  cp $S/NativeSealedProjection.java.premutation "$F"
}
run count-rule 'return leftBound < rightBound ? 1 : -1;' 'return leftBound < rightBound ? -1 : 1;'
run names-rule 'return tieNames[l].compareTo(tieNames[r]);' 'return tieNames[r].compareTo(tieNames[l]);'
run string-rule 'compared = leftValue.toString().compareTo(rightValue.toString());' 'compared = 0;'
run value-rule 'int compared = values.comparator.compare(leftValue, rightValue);' 'int compared = 0;'
cmp -s $S/NativeSealedProjection.java.premutation "$F" && echo RESTORED

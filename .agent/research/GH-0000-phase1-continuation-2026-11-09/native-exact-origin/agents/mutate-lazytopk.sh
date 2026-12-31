#!/bin/bash
# Applies one mutation at a time to NativeLazyTopK.java, runs its two test classes, restores the file.
S=/private/tmp/claude-501/-Users-havardottestad-Documents-Programming-rdf4j-small-things/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
R=/Users/havardottestad/Documents/Programming/rdf4j-small-things
F=$R/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeLazyTopK.java
cp "$F" $S/NativeLazyTopK.java.orig
trap 'cp $S/NativeLazyTopK.java.orig "$F"' EXIT
run() {
  name="$1"; old="$2"; new="$3"
  cp $S/NativeLazyTopK.java.orig "$F"
  OLD="$old" NEW="$new" python3 - "$F" <<'PY' || { echo "MUTATION $name: NOT APPLIED"; return; }
import os, sys
p = sys.argv[1]; s = open(p).read(); old = os.environ['OLD']; new = os.environ['NEW']
if s.count(old) != 1: sys.exit(1)
open(p, 'w').write(s.replace(old, new))
PY
  out=$(WT_BUILD=$S/build-main-tree HEAD_REPO=$R/.mvnf/workspaces/corefix/repository $S/runtest.sh $R 'NativeLazyTopKTest,LmdbNativeLazyTopKQueryTest' 2>&1)
  echo "MUTATION $name: $(echo "$out" | grep -E "Tests run:.*Failures" | head -1 | sed 's/\[[A-Z]*\] *//')"
  echo "$out" | grep -E "^\[ERROR\]   " | cut -c1-170 | head -4
}
run "payload does not follow a moved row" 'if (mover != null) {
				mover.move(from, to);
			}' ''
run "a row that ties on the leading keys is rejected" 'if (compared != 0) {
			return compared > 0;
		}
		if (!exactInBand) {
			return false;
		}' 'if (compared != 0) {
			return compared > 0;
		}
		if (!exactInBand) {
			return true;
		}'
run "the prefix does not shrink for a key that needs its value" '			prefix = cheap;
			exactInBand = exact != null && keys.compare(exact, 0, band, 0, prefix) == 0;
		}
		if (rejects(row, ordinal)) {' '		}
		if (rejects(row, ordinal)) {'
run "the band is cut without the complete comparator" '			selectComplete(index, better, last, target);
' ''
run "the K-th row is compared although its band was displaced" 'if (!exactInBand) {
			return false;
		}
		int complete' 'int complete'
run "a band never gets more room" 'if (limit < maximumLimit) {' 'if (false) {'
run "the final reduction keeps the whole band" '		return reduce(true);
	}

	NativeSortBuffer buffer()' '		return reduce(false);
	}

	NativeSortBuffer buffer()'
run "the budget refusal is ignored for the index" '		if (!budget.tryReserve(0, delta)) {
			return false;
		}
		index = new int[length];' '		budget.tryReserve(0, delta);
		index = new int[length];'

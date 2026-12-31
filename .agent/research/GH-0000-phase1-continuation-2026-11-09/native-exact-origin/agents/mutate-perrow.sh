#!/bin/bash
# Applies one mutation at a time to a production file, runs the named test classes, restores the file.
# usage: mutate-perrow.sh   (edit the run lines below)
S=/private/tmp/claude-501/-Users-havardottestad-Documents-Programming-rdf4j-small-things/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad
R=/Users/havardottestad/Documents/Programming/rdf4j-small-things
E=$R/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation
run() {
  file="$1"; tests="$2"; name="$3"; old="$4"; new="$5"
  cp "$E/$file" "$S/$file.orig"
  OLD="$old" NEW="$new" python3 - "$E/$file" <<'PY' || { echo "MUTATION $name: NOT APPLIED"; cp "$S/$file.orig" "$E/$file"; return; }
import os, sys
p = sys.argv[1]; s = open(p).read(); old = os.environ['OLD']; new = os.environ['NEW']
if s.count(old) != 1: sys.exit(1)
open(p, 'w').write(s.replace(old, new))
PY
  out=$(WT_BUILD=$S/build-main-tree HEAD_REPO=$R/.mvnf/workspaces/corefix/repository $S/runtest.sh $R "$tests" 2>&1)
  cp "$S/$file.orig" "$E/$file"
  echo "MUTATION $name: $(echo "$out" | grep -E "Tests run:.*Failures" | head -1 | sed 's/\[[A-Z]*\] *//')"
  echo "$out" | grep -E "^\[ERROR\]   " | cut -c1-170 | head -3
}
A=LmdbNativeExpressionRuntime.java; AT=LmdbNativeIntegerArithmeticTest
run $A $AT "a product that leaves 64 bits is kept" 'if (high != result >> 63) {' 'if (false) {'
run $A $AT "19-digit operands are added in 64 bits" 'left.precision() > 18 || right.precision() > 18' 'left.precision() > 19 || right.precision() > 19'
run $A $AT "an operand with a scale is read as its unscaled value" 'if (left.scale() != 0 || right.scale() != 0 || left.precision()' 'if (left.precision()'
run $A $AT "subtraction adds" 'result = l - r;' 'result = l + r;'
C=NativeCancellationToken.java; CT=LmdbNativeCoordinatorCancellationTest,LmdbNativeOwnedWorkerCancellationRegressionTest,LmdbNativeRowStepIterationTest,NativeCoordinatorCompletionContractTest,LmdbNativeFilterAttemptCompletionTest,LmdbNativeMorselOwnerCancellationTest
run $C $CT "a cancelled ancestor is not seen" '			if (token.cancellationRequested) {
				return false;
			}
		}
		return !evaluationThread' '		}
		return !evaluationThread'
run $C $CT "an interrupt of the evaluation thread is not seen" 'return !evaluationThread.isInterrupted()
				&& !(includeCurrentThreadInterrupt' 'return !(includeCurrentThreadInterrupt'
run $C $CT "an interrupt of the polling thread is not seen" '				&& !(includeCurrentThreadInterrupt && Thread.currentThread().isInterrupted());' '				;'

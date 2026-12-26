#!/bin/bash
# SPDX-License-Identifier: BSD-3-Clause
# Usage: bash matrix.sh RELEASE_CP_FILE CANDIDATE_CP_FILE OUTPUT
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
out=$3
heap=${HEAP:-768m}
mkdir -p "$out"
classes=$(mktemp -d)
trap 'rm -rf "$classes"' EXIT
javac -cp "$(cat "$1")" -d "$classes" "$here/Sequence.java" "$here/Doubling.java"
run() {
  local cp_file=$1 label=$2 warm=$3 runs=$4 medium=$5 small=$6 mode=$7
  local -a flags=() recording=()
  if [[ -n ${SIZES:-} ]]; then flags+=("-Dsizes=$SIZES"); fi
  if [[ $mode == tracking ]]; then flags+=(-Dinfo.aduna.concurrent.locks.trackLocks); fi
  if [[ $mode == profile ]]; then recording+=("$out/$label.jfr"); fi
  java --enable-native-access=ALL-UNNAMED "-Xms$heap" "-Xmx$heap" -XX:+UseG1GC -XX:ActiveProcessorCount=4 \
    -DtripleMiB=10 -DvalueMiB=10 "-DsmallRuns=$small" "-DmediumRuns=$medium" \
    "-Xlog:gc:file=$out/$label.gc" "${flags[@]}" -cp "$classes:$(cat "$cp_file")" \
    Doubling "$warm" "$runs" "${recording[@]}" > "$out/$label.log" 2>&1 || { tail -50 "$out/$label.log"; return 1; }
  grep '^MATRIX,' "$out/$label.log"
  echo "$label: $(grep -c '^RESULT,.*REOPEN_ORACLE_OK$' "$out/$label.log") verified cycles"
}
timing() {
  run "$1" "$2" "${WARM:-3}" "${RUNS:-5}" "${MEDIUM:-17}" "${SMALL:-61}" timing
}
timing "$1" release-a
timing "$2" candidate-a
timing "$2" candidate-b
timing "$1" release-b
if [[ ${CONTROLS:-yes} == yes ]]; then
  run "$1" release-tracking 2 3 9 31 tracking
  run "$2" candidate-tracking 2 3 9 31 tracking
  run "$1" release-cpu 2 3 9 31 profile
  run "$2" candidate-cpu 2 3 9 31 profile
  for file in "$out"/{release,candidate}-cpu.jfr; do
    jfr summary "$file" > "$file.summary"
    grep -Eq 'jdk.CPUTimeSample[[:space:]]+[1-9][0-9]*' "$file.summary"
    grep -Eq 'jdk.ObjectAllocationSample[[:space:]]+0[[:space:]]' "$file.summary"
    ! grep -Eq 'jdk.ObjectAllocation(InNewTLAB|OutsideTLAB)[[:space:]]+[1-9]' "$file.summary" || exit 1
  done
fi

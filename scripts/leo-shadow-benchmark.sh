#!/usr/bin/env bash
set -euo pipefail

# Lightweight helper for repeatable LEO observation experiments.
# It does not require a special harness class; pass the command that runs your workload after "--".
# Example:
#   scripts/leo-shadow-benchmark.sh -- ./mvnw -pl core/sail/lmdb -Dtest=LmdbMyWorkloadTest test

if [[ "${1:-}" == "--help" || "${1:-}" == "-h" || $# -eq 0 ]]; then
  cat <<'EOF'
Usage: scripts/leo-shadow-benchmark.sh -- <workload command...>

Enables LMDB operator feedback tracking in JVMs launched by the workload.
Set LEO_BENCH_TRACE=true to also trace estimates.
EOF
  exit 0
fi

if [[ "${1:-}" == "--" ]]; then
  shift
fi

export JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:+$JAVA_TOOL_OPTIONS }\
-Drdf4j.optimizer.lmdb.operatorFeedbackTracking=true \
-Drdf4j.optimizer.lmdb.estimateTrace=${LEO_BENCH_TRACE:-false}"

started_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)
echo "leo-shadow-benchmark started_at=${started_at}" >&2
echo "command=$*" >&2
"$@"
finished_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)
echo "leo-shadow-benchmark finished_at=${finished_at}" >&2

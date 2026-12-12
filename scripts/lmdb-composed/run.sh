#!/usr/bin/env bash
# Copyright (c) 2026 Eclipse RDF4J contributors.
# SPDX-License-Identifier: BSD-3-Clause
set -euo pipefail

usage() {
    cat <<'USAGE'
Usage: bash scripts/lmdb-composed/run.sh --data DIRECTORY --query FILE.rq [options]

  --classpath CP   LMDB benchmark JAR or test classpath (default core/sail/lmdb/target/jmh-benchmarks.jar)
  --fixture NAME   Create a NEW directory with the procurement or archives fixture, otherwise reuse a loaded store
  --awards N       Number of awards to load (default 50000)
  --graphs N       Number of round-robin agency archives (default 16)
  --workers N      Parallel threads and task budget (default 8)
  --routes LIST    Comma-separated serial, auto or exact forced strategy names (default serial,auto)
  --warmups N      Warmup rounds per route per fork (default 12)
  --samples N      Timed rounds per route per fork (default 15)
  --forks N        Fresh JVMs, with route order reversed each round and fork (default 2)
  --ordered        Compare the sequence as well as the bag for queries with a total outer order

Use a deterministic SELECT. The generic reference runs separately. Serial routes disable all native workers,
including nested workers. Each forced parallel strategy must actually run. Use JAVA_TOOL_OPTIONS for heap sizing.
Each sample times preparation, evaluation and compact SPARQL JSON serialization. Allow heap space for one
response buffer per JVM. Validation runs outside the timer. Standard output is a JSON array of measurements.

After the root quick install, package the benchmark JAR and run from the repository root.
  mvn -o -Dmaven.repo.local=.m2_repo -pl core/sail/lmdb -Pbenchmarks,quick package
  routes=serial,irKernel,irKernelInterpreted,irKernelParallel,irKernelParallelInterpreted,auto
  bash scripts/lmdb-composed/run.sh --fixture archives --data /tmp/agency-store --routes "$routes" \
      --query scripts/lmdb-composed/agency-graph.rq > agency.json
  bash scripts/lmdb-composed/run.sh --fixture procurement --data /tmp/award-store --routes "$routes" \
      --query scripts/lmdb-composed/recent-awards-subquery.rq > awards.json
USAGE
}

dir=$(cd "$(dirname "$0")" && pwd)
classpath=core/sail/lmdb/target/jmh-benchmarks.jar
data= query= fixture= ordered=false
awards=50000 graphs=16 workers=8 routes=serial,auto warmups=12 samples=15 forks=2
while (($#)); do
    case "$1" in
        --data|--query|--fixture|--classpath|--awards|--graphs|--workers|--routes|--warmups|--samples|--forks)
            printf -v "${1#--}" '%s' "${2:?missing value for $1}"
            shift 2 ;;
        --ordered) ordered=true; shift ;;
        -h|--help) usage; exit ;;
        *) echo "Unknown option $1" >&2; usage >&2; exit 2 ;;
    esac
done

if [[ -z $data || ! -f $query || ! $warmups =~ ^[0-9]+$ || -z $routes || $routes == *, ]]; then
    usage >&2
    exit 2
fi
for count in "$awards" "$graphs" "$workers" "$samples" "$forks"; do
    if [[ ! $count =~ ^[1-9][0-9]*$ ]]; then
        echo "Expected a positive integer, got $count" >&2
        exit 2
    fi
done
if ((workers > 64)) || [[ -n $fixture && $fixture != procurement && $fixture != archives ]]; then
    usage >&2
    exit 2
fi

classes=$(mktemp -d "${TMPDIR:-/tmp}/lmdb-composed.XXXXXXXX")
javac -proc:none --release 25 -cp "$classpath" -d "$classes" "$dir"/{ComposedBenchmark,WorkerSnapshot}.java
run=(java --enable-native-access=ALL-UNNAMED -Drdf4j.lmdb.irKernelParallel.enabled=true
    -Drdf4j.lmdb.janinoCodegen.thresholdRows=0 -Drdf4j.lmdb.janinoCodegen.synchronous=true
    -cp "$classes:$classpath" org.eclipse.rdf4j.sail.lmdb.benchmark.ComposedBenchmark)
if [[ -n $fixture ]]; then
    mkdir -- "$data"
    "${run[@]}" load "$data" "$fixture" "$awards" "$graphs" >&2
elif [[ ! -f $data/triples/data.mdb ]]; then
    echo "No loaded LMDB store at $data. Supply --fixture to create a new one." >&2
    exit 2
fi

# Keep JVM startup and logging messages out of the JSON document.
reference=$("${run[@]}" reference "$data" "$query" "$ordered" | sed -n 's/^reference //p')
[[ -n $reference ]] || exit 1
echo "query=$query data=$data workers=$workers ordered=$ordered reference=$reference" >&2
for ((fork = 1; fork <= forks; fork++)); do
    "${run[@]}" measure "$data" "$query" "$ordered" "$reference" "$workers" "$routes" "$warmups" "$samples" "$fork" \
        || exit 1
done | awk '
    BEGIN { print "[" }
    /^result / { sub(/^result /, ""); printf "%s%s", separator, $0; separator = ",\n" }
    END { print "\n]" }
'

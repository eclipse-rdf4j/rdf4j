#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/../.." && pwd)"
SCRIPT="${REPO_ROOT}/scripts/run-single-benchmark.sh"

set +e
OUTPUT="$(bash "${SCRIPT}" --dry-run --module testsuites/benchmark --class org.eclipse.rdf4j.benchmark.ReasoningBenchmark --method forwardChainingSchemaCachingRDFSInferencer 2>&1)"
STATUS=$?
set -e

echo "${OUTPUT}"

if [[ ${STATUS} -ne 0 ]]; then
        exit ${STATUS}
fi

if [[ "${OUTPUT}" != *"mvn -T 2C -Dmaven.repo.local=.m2_repo -pl testsuites/benchmark -am -P benchmarks\\,quick package"* ]]; then
        echo "Expected optimized parallel Maven command not found in output" >&2
        exit 1
fi

if [[ "${OUTPUT}" != *"ReasoningBenchmark.forwardChainingSchemaCachingRDFSInferencer"* ]]; then
        echo "Expected benchmark method not found in output" >&2
        exit 1
fi

if [[ "${OUTPUT}" == *" clean package"* ]]; then
        echo "Did not expect a clean rebuild in the default fast path" >&2
        exit 1
fi

if [[ "${OUTPUT}" != *$'# On failure, reruns single-threaded:\nmvn -Dmaven.repo.local=.m2_repo -pl testsuites/benchmark -am -P benchmarks\\,quick package'* ]]; then
        echo "Expected single-threaded fallback command not found in output" >&2
        exit 1
fi

set +e
CLEAN_OUTPUT="$(bash "${SCRIPT}" --dry-run --clean --module testsuites/benchmark --class org.eclipse.rdf4j.benchmark.ReasoningBenchmark --method forwardChainingSchemaCachingRDFSInferencer 2>&1)"
CLEAN_STATUS=$?
set -e

echo "${CLEAN_OUTPUT}"

if [[ ${CLEAN_STATUS} -ne 0 ]]; then
        exit ${CLEAN_STATUS}
fi

if [[ "${CLEAN_OUTPUT}" != *"mvn -T 2C -Dmaven.repo.local=.m2_repo -pl testsuites/benchmark -am -P benchmarks\\,quick clean package"* ]]; then
        echo "Expected clean rebuild command not found in output" >&2
        exit 1
fi

set +e
JFR_OUTPUT="$(bash "${SCRIPT}" --dry-run --module testsuites/benchmark --class org.eclipse.rdf4j.benchmark.ReasoningBenchmark --method forwardChainingSchemaCachingRDFSInferencer --enable-jfr 2>&1)"
JFR_STATUS=$?
set -e

echo "${JFR_OUTPUT}"

if [[ ${JFR_STATUS} -ne 0 ]]; then
        exit ${JFR_STATUS}
fi

if [[ "${JFR_OUTPUT}" != *"JFR profiling enabled:"* ]]; then
        echo "Expected JFR guidance banner when profiling is enabled" >&2
        exit 1
fi

EXPECTED_JFR_PATH="testsuites/benchmark/target/ReasoningBenchmark.forwardChainingSchemaCachingRDFSInferencer.jfr"
if [[ "${JFR_OUTPUT}" != *"${EXPECTED_JFR_PATH}"* ]]; then
        echo "Expected JFR banner to include the recording destination" >&2
        exit 1
fi

if [[ "${JFR_OUTPUT}" != *"-wi 0"* ]]; then
        echo "Expected JFR run to disable warmup iterations" >&2
        exit 1
fi

if [[ "${JFR_OUTPUT}" != *"-i 10"* ]]; then
        echo "Expected JFR run to force 10 measurement iterations" >&2
        exit 1
fi

if [[ "${JFR_OUTPUT}" != *"-r 10s"* ]]; then
        echo "Expected JFR run to set measurement time to 10 seconds" >&2
        exit 1
fi

if [[ "${JFR_OUTPUT}" != *"-f 1"* ]]; then
        echo "Expected JFR run to enforce a single fork" >&2
        exit 1
fi

if [[ "${JFR_OUTPUT}" != *"-XX:StartFlightRecording:settings=profile\\,dumponexit=true"* ]]; then
        echo "Expected JFR run to enable JFR profiling" >&2
        exit 1
fi

if [[ "${JFR_OUTPUT}" != *"-Drdf4j.benchmark.profiling=true"* ]]; then
        echo "Expected JFR run to mark benchmark profiling mode" >&2
        exit 1
fi

if [[ "${JFR_OUTPUT}" != *"testsuites/benchmark/target/ReasoningBenchmark.forwardChainingSchemaCachingRDFSInferencer.jfr"* ]]; then
        echo "Expected JFR run to emit recording into the module target directory" >&2
        exit 1
fi

set +e
JFR_CPU_OUTPUT="$(bash "${SCRIPT}" --dry-run --module testsuites/benchmark --class org.eclipse.rdf4j.benchmark.ReasoningBenchmark --method forwardChainingSchemaCachingRDFSInferencer --enable-jfr --enable-jfr-cpu-times 2>&1)"
JFR_CPU_STATUS=$?
set -e

echo "${JFR_CPU_OUTPUT}"

if [[ ${JFR_CPU_STATUS} -ne 0 ]]; then
        exit ${JFR_CPU_STATUS}
fi

if [[ "${JFR_CPU_OUTPUT}" != *"jdk.CPUTimeSample#enabled=true"* ]]; then
        echo "Expected CPU time sampling to be enabled when requested" >&2
        exit 1
fi

if [[ "${JFR_CPU_OUTPUT}" != *"report-on-exit=cpu-time-hot-methods"* ]]; then
        echo "Expected CPU time report to be enabled when requested" >&2
        exit 1
fi

set +e
JMH_JFR_OUTPUT="$(bash "${SCRIPT}" --dry-run --module testsuites/benchmark --class org.eclipse.rdf4j.benchmark.ReasoningBenchmark --method forwardChainingSchemaCachingRDFSInferencer --enable-jmh-jfr 2>&1)"
JMH_JFR_STATUS=$?
set -e

echo "${JMH_JFR_OUTPUT}"

if [[ ${JMH_JFR_STATUS} -ne 0 ]]; then
        exit ${JMH_JFR_STATUS}
fi

if [[ "${JMH_JFR_OUTPUT}" != *"JMH JFR profiling enabled:"* ]]; then
        echo "Expected JMH JFR guidance banner when profiling is enabled" >&2
        exit 1
fi

if [[ "${JMH_JFR_OUTPUT}" != *"-prof jfr:dir="* ]]; then
        echo "Expected JMH JFR run to enable the JMH JFR profiler" >&2
        exit 1
fi

if [[ "${JMH_JFR_OUTPUT}" != *"-Drdf4j.benchmark.profiling=true"* ]]; then
        echo "Expected JMH JFR run to mark benchmark profiling mode" >&2
        exit 1
fi

# Supply two real JARs. The decoy contains the JMH class and a named-section
# Main-Class attribute, but java -jar can only launch the second archive.
fixture="$(mktemp -d)"
trap 'rm -rf -- "$fixture"' EXIT
mkdir -p "$fixture/scripts" "$fixture/module/target" "$fixture/bin" "$fixture/META-INF"
cp "$SCRIPT" "$fixture/scripts/"
cat > "$fixture/Main.java" <<'JAVA'
package org.openjdk.jmh;
public class Main {
    public static void main(String[] args) {
        System.out.println("fixture benchmark launched");
    }
}
JAVA
javac -d "$fixture/classes" "$fixture/Main.java"
write_jar() {
    printf '%b' "$2" > "$fixture/META-INF/MANIFEST.MF"
    jar --create --no-manifest --file "$fixture/module/target/$1" \
        -C "$fixture" META-INF/MANIFEST.MF -C "$fixture/classes" .
}
write_jar a-benchmark.jar 'Manifest-Version: 1.0\r\n\r\nName: example\r\nMain-Class: org.openjdk.jmh.Main\r\n\r\n'
write_jar b-benchmark.jar 'Manifest-Version: 1.0\r\nMain-Class: org.openjdk.jmh.\r\n Main\r\n\r\n'
for tool in awk bash cat dirname find jar java mkdir mktemp rm sort tee; do
    ln -s "$(command -v "$tool")" "$fixture/bin/$tool"
done
runner="$fixture/scripts/run-single-benchmark.sh"
export RDF4J_BENCHMARK_PLAN_GUARD=false
selection=(--no-build --module module --class Example --method selected --forks 0)
for tool_path in "$fixture/bin" "$PATH"; do
    if ! output="$(PATH="$tool_path" bash "$runner" "${selection[@]}" 2>&1)"; then
        printf '%s\n' "$output" >&2
        exit 1
    fi
    if [[ "$output" != *"b-benchmark.jar"* || "$output" != *"fixture benchmark launched"* ]]; then
        printf 'Expected the executable benchmark JAR. Got %s\n' "$output" >&2
        exit 1
    fi
done
mv "$fixture/module/target/b-benchmark.jar" "$fixture/outside.jar"
if output="$(bash "$runner" "${selection[@]}" 2>&1)" || [[ "$output" != *"$fixture/module/target"* || "$output" == *"Running benchmark with jar"* ]]; then
    printf 'Expected archive selection to diagnose the missing executable. Got %s\n' "$output" >&2
    exit 1
fi
output="$(bash "$runner" --no-build --module module --main-class org.openjdk.jmh.Main)"
[[ "$output" == *"fixture benchmark launched"* ]]

exit 0

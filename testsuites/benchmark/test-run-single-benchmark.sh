#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/../.." && pwd)"
SCRIPT="${REPO_ROOT}/scripts/run-single-benchmark.sh"

python3 "${REPO_ROOT}/scripts/query-plan-risk-guard.py" --self-test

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
NO_BUILD_OUTPUT="$(bash "${SCRIPT}" --dry-run --no-build --module testsuites/benchmark --class org.eclipse.rdf4j.benchmark.ReasoningBenchmark --method forwardChainingSchemaCachingRDFSInferencer 2>&1)"
NO_BUILD_STATUS=$?
set -e

echo "${NO_BUILD_OUTPUT}"

if [[ ${NO_BUILD_STATUS} -ne 0 ]]; then
        exit ${NO_BUILD_STATUS}
fi

if [[ "${NO_BUILD_OUTPUT}" == *"mvn "* ]]; then
        echo "Did not expect Maven commands when --no-build is enabled" >&2
        exit 1
fi

if [[ "${NO_BUILD_OUTPUT}" != *"java -jar "* ]]; then
        echo "Expected benchmark command when --no-build is enabled" >&2
        exit 1
fi

set +e
SKIP_BUILD_OUTPUT="$(bash "${SCRIPT}" --dry-run --skip-build --module testsuites/benchmark --class org.eclipse.rdf4j.benchmark.ReasoningBenchmark --method forwardChainingSchemaCachingRDFSInferencer 2>&1)"
SKIP_BUILD_STATUS=$?
set -e

echo "${SKIP_BUILD_OUTPUT}"

if [[ ${SKIP_BUILD_STATUS} -ne 0 ]]; then
        exit ${SKIP_BUILD_STATUS}
fi

if [[ "${SKIP_BUILD_OUTPUT}" == *"mvn "* ]]; then
        echo "Did not expect Maven commands when --skip-build is enabled" >&2
        exit 1
fi

if [[ "${SKIP_BUILD_OUTPUT}" != *"java -jar "* ]]; then
        echo "Expected benchmark command when --skip-build is enabled" >&2
        exit 1
fi

set +e
PREFLIGHT_OUTPUT="$(RDF4J_BENCHMARK_FORK_SOCKET_PREFLIGHT_CMD=false bash "${SCRIPT}" --no-build --module docs --class org.eclipse.rdf4j.benchmark.MissingBenchmark --method missingMethod 2>&1)"
PREFLIGHT_STATUS=$?
set -e

echo "${PREFLIGHT_OUTPUT}"

if [[ ${PREFLIGHT_STATUS} -eq 0 ]]; then
        echo "Expected fork socket preflight to fail before benchmark execution" >&2
        exit 1
fi

if [[ "${PREFLIGHT_OUTPUT}" != *"JMH fork socket preflight failed"* ]]; then
        echo "Expected early JMH fork socket preflight failure" >&2
        exit 1
fi

if [[ "${PREFLIGHT_OUTPUT}" == *"Unable to locate a benchmark jar"* ]]; then
        echo "Expected fork socket preflight to run before benchmark jar lookup" >&2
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
mkdir -p "$fixture/scripts" "$fixture/module/target" "$fixture/bin" "$fixture/unzip-bin" "$fixture/META-INF"
cp "$SCRIPT" "$fixture/scripts/"
cat > "$fixture/Main.java" <<'JAVA'
package org.openjdk.jmh;
public class Main {
    public static void main(String[] args) throws Exception {
        String receipt = System.getenv("TEST_TEMP_RECEIPT");
        if (receipt != null) {
            var store = java.nio.file.Files.createTempDirectory("lmdb-addressing-");
            java.nio.file.Files.writeString(store.resolve("data.mdb"), "test");
            java.nio.file.Files.writeString(java.nio.file.Path.of(receipt), store.toString());
            var options = java.util.Arrays.asList(args);
            if (options.contains("-Xmx128m") != "23".equals(System.getenv("TEST_EXIT"))) {
                throw new AssertionError("Explicit JVM options must reach JMH");
            }
            // Skip all application cleanup, as with a crashed benchmark.
            Runtime.getRuntime().halt(Integer.parseInt(System.getenv("TEST_EXIT")));
        }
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
decoy_manifest='Manifest-Version: 1.0\r\n\r\nName: example\r\nMain-Class: org.openjdk.jmh.Main\r\n\r\n'
write_jar a-benchmark.jar "$decoy_manifest"
write_jar b-benchmark.jar 'Manifest-Version: 1.0\r\nMain-Class: org.openjdk.jmh.\r\n Main\r\nClass-Path: custom-main.jar\r\n\r\n'
cat > "$fixture/CustomMain.java" <<'JAVA'
package example;
public class CustomMain {
    public static void main(String[] args) { System.out.println("custom main launched"); }
}
JAVA
javac -d "$fixture/custom" "$fixture/CustomMain.java"
jar --update --file "$fixture/module/target/a-benchmark.jar" -C "$fixture/custom" example/CustomMain.class
for tool in awk bash cat dirname find jar java javap ln mkdir mktemp rm sort tee; do
    ln -s "$(command -v "$tool")" "$fixture/bin/$tool"
    if [[ "$tool" != jar ]]; then
        ln -s "$(command -v "$tool")" "$fixture/unzip-bin/$tool"
    fi
done
archive_paths=("$fixture/bin" "$PATH")
if command -v unzip >/dev/null 2>&1; then
    ln -s "$(command -v unzip)" "$fixture/unzip-bin/unzip"
    archive_paths+=("$fixture/unzip-bin")
fi
runner="$fixture/scripts/run-single-benchmark.sh"
export RDF4J_BENCHMARK_PLAN_GUARD=false
selection=(--no-build --module module --class Example --method selected --forks 0)
mkdir "$fixture/temp parent"
touch "$fixture/temp parent/keep"
for expected in 0 23; do
    status=0
    args=("${selection[@]}")
    if [[ "$expected" == 23 ]]; then
        args+=(--jvm-arg -Xmx128m)
    fi
    TMPDIR="$fixture/temp parent" TEST_TEMP_RECEIPT="$fixture/receipt" TEST_EXIT="$expected" \
        bash "$runner" "${args[@]}" || status=$?
    store="$(cat "$fixture/receipt")"
    if [[ "$status" != "$expected" || "$store" != "$(cd "$fixture/temp parent" && pwd -P)"/rdf4j-benchmark.*/* || -e "$store" || -e "${store%/*}" || ! -f "$fixture/temp parent/keep" ]]; then
        echo "Expected exit $expected and cleanup of the private benchmark directory, got $status for $store" >&2
        exit 1
    fi
done
for tool_path in "${archive_paths[@]}"; do
    if ! output="$(PATH="$tool_path" bash "$runner" "${selection[@]}" 2>&1)"; then
        printf '%s\n' "$output" >&2
        exit 1
    fi
    if [[ "$output" != *"b-benchmark.jar"* || "$output" != *"fixture benchmark launched"* ]]; then
        printf 'Expected the executable benchmark JAR. Got %s\n' "$output" >&2
        exit 1
    fi
    if ! output="$(PATH="$tool_path" bash "$runner" --no-build --module module --main-class example.CustomMain 2>&1)"; then
        printf '%s\n' "$output" >&2
        exit 1
    fi
    [[ "$output" == *"a-benchmark.jar"* && "$output" == *"custom main launched"* ]]
    output="$(PATH="$tool_path" bash "$runner" --no-build --module module --main-class org.openjdk.jmh.Main)"
    [[ "$output" == *"b-benchmark.jar"* && "$output" == *"fixture benchmark launched"* ]]
done
# Once neither candidate contains the main, the executable archive can still supply it on its manifest Class-Path.
write_jar a-benchmark.jar "$decoy_manifest"
jar --create --file "$fixture/module/target/custom-main.jar" -C "$fixture/custom" example/CustomMain.class
if ! output="$(bash "$runner" --no-build --module module --main-class example.CustomMain 2>&1)"; then
    printf 'Expected manifest class path to launch the custom main. Got %s\n' "$output" >&2
    exit 1
fi
[[ "$output" == *"b-benchmark.jar"* && "$output" == *"custom main launched"* ]]
write_jar a-benchmark.jar 'Manifest-Version: 1.0\r\nClass-Path: custom-main.jar\r\n\r\n'
write_jar b-benchmark.jar 'Manifest-Version: 1.0\r\nMain-Class: org.openjdk.jmh.Main\r\n\r\n'
for tool_path in "${archive_paths[@]}"; do
    if ! output="$(PATH="$tool_path" bash "$runner" --no-build --module module --main-class example.CustomMain 2>&1)"; then
        printf 'Expected the manifest class path candidate. Got %s\n' "$output" >&2
        exit 1
    fi
    [[ "$output" == *"a-benchmark.jar"* && "$output" == *"custom main launched"* ]]
done
mv "$fixture/module/target/b-benchmark.jar" "$fixture/outside.jar"
if output="$(bash "$runner" "${selection[@]}" 2>&1)" || [[ "$output" != *"$fixture/module/target"* || "$output" == *"Running benchmark with jar"* ]]; then
    printf 'Expected archive selection to diagnose the missing executable. Got %s\n' "$output" >&2
    exit 1
fi
output="$(bash "$runner" --no-build --module module --main-class org.openjdk.jmh.Main)"
[[ "$output" == *"fixture benchmark launched"* ]]

exit 0

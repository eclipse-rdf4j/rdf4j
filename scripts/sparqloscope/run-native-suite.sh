#!/bin/bash
set -euo pipefail

if [[ $# -ne 4 ]]; then
    printf "Usage: %s SERVER_BOOT_JAR APPDATA PORT WORK_DIR\n" "$0" >&2
    exit 2
fi

script_dir=$(cd "$(dirname "$0")" && pwd)
workdir=$(cd "$4" && pwd)
jar=$1
appdata=$2
port=$3
endpoint="http://127.0.0.1:$port/rdf4j-server/repositories/dblp"
config="$appdata/Server/repositories/dblp/config.ttl"

test -r "$jar"
test -r "$workdir/queries/sparqloscope-dblp.tsv"
test ! -e "$workdir/results"
rg -F 'ns:nativeEvaluationEnabled true' "$config" > "$workdir/native-config.txt"
rg -F 'ns:directAdjacencyEnabled true' "$config" >> "$workdir/native-config.txt"
if (lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null || true) | rg -q LISTEN; then
    printf 'Port %s already has a listener.\n' "$port" >&2
    exit 1
fi

mkdir -p "$workdir/server-tmp"
shasum -a 256 "$jar" > "$workdir/server-jar.sha256"
java -version > "$workdir/java-version.txt" 2>&1
printf '%s\n' "$appdata" > "$workdir/appdata.txt"
java -Xmx8g --enable-native-access=ALL-UNNAMED \
    "-Dorg.eclipse.rdf4j.appdata.basedir=$appdata" \
    "-Djava.io.tmpdir=$workdir/server-tmp" \
    -jar "$jar" --server.address=127.0.0.1 "--server.port=$port" \
    > "$workdir/server.log" 2>&1 &
server_pid=$!
stop_server() {
    kill "$server_pid" 2>/dev/null || true
    wait "$server_pid" 2>/dev/null || true
}
trap stop_server EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf '%s\n' "$server_pid" > "$workdir/server.pid"

curl -fsS --retry 25 --retry-all-errors --retry-delay 1 --max-time 5 \
    "http://127.0.0.1:$port/rdf4j-server/protocol" > "$workdir/protocol.txt"
curl -fsS --max-time 120 -H 'Accept: text/tab-separated-values' \
    --data-urlencode 'query=SELECT ?s ?p ?o WHERE {?s ?p ?o} LIMIT 1' \
    "$endpoint" > "$workdir/startup-single-triple.tsv"

printf '%s Waiting for in-memory direct adjacency.\n' "$(date -Iseconds)"
for ((check=0; check<280; check++)); do
    if rg -q 'Published in-memory adjacency structures' "$workdir/server.log"; then
        break
    fi
    kill -0 "$server_pid"
    sleep 2
done
rg -m 1 'Published in-memory adjacency structures' "$workdir/server.log" \
    | tee "$workdir/adjacency-ready.txt"
curl -fsS --max-time 120 "$endpoint/size" > "$workdir/repository-size.txt"
test "$(cat "$workdir/repository-size.txt")" = 613629327

python3 - "$endpoint" "$workdir" <<'PY'
import json
import subprocess
import sys
from pathlib import Path

endpoint, path = sys.argv[1:]
directory = Path(path)
first_row = (directory / "startup-single-triple.tsv").read_text().splitlines()[1]
subject, predicate, _ = first_row.split("\t")
queries = [
    "SELECT ?s WHERE {?s <https://dblp.org/rdf/schema#formerStreamTitle> ?title} LIMIT 5",
    f"SELECT ?o WHERE {{{subject} {predicate} ?o}} LIMIT 5",
]
for i, query in enumerate(queries, 1):
    response = subprocess.run(
        ["curl", "--disable", "-fsS", "--max-time", "45",
         "-H", "Accept: application/json", "--data-urlencode", f"query={query}",
         "--data-urlencode", "explain=Telemetry", "--data-urlencode", "Accept=application/json", endpoint],
        capture_output=True,
    )
    (directory / f"adjacency-calibration-{i}.json").write_bytes(response.stdout)
    if response.returncode:
        continue
    try:
        plan = json.loads(response.stdout).get("physicalPlanPrelude", "")
    except ValueError:
        continue
    if all(marker in plan for marker in (
        "LMDB native physical plan", "IN_MEMORY_ADJACENCY", "SELECTED_ADJACENCY"
    )):
        (directory / "adjacency-calibration-active.json").write_bytes(response.stdout)
        break
else:
    sys.exit("Native adjacency calibration did not demonstrate an active adjacency route")
PY

printf '%s Running all 105 DBLP queries.\n' "$(date -Iseconds)"
set +e
python3 "$script_dir/benchmark-with-archive.py" run --work-dir "$workdir" \
    --suite sparqloscope-dblp --timeout 180 --repetitions 1 \
    --endpoint "$endpoint?timeout=180" --output-dir "$workdir/results" \
    > "$workdir/benchmark.log" 2>&1
status=$?
set -e
printf '%s\n' "$status" > "$workdir/benchmark.exit-status"
cat "$workdir/benchmark.log"
printf '%s Full suite finished with driver status %s.\n' "$(date -Iseconds)" "$status"
exit "$status"

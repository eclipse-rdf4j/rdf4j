#!/usr/bin/env bash
#
# Copyright (c) 2026 Eclipse RDF4J contributors.
#
# All rights reserved. This program and the accompanying materials
# are made available under the terms of the Eclipse Distribution License v1.0
# which accompanies this distribution, and is available at
# http://www.eclipse.org/org/documents/edl-v10.php.
#
# SPDX-License-Identifier: BSD-3-Clause
#

# Starts the Docker image with its bundled OpenTelemetry Java agent attached and checks that RDF4J Server and Workbench
# answer. The image's entrypoint attaches the agent when OTEL_EXPORTER_OTLP_ENDPOINT is set. An agent that does not
# support the image's Java version attaches without complaint and then fails every request, which no spec notices: they
# all run without the agent. The image has to exist already (docker/build.sh builds it).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOCKER_DIR="$(cd "${SCRIPT_DIR}/../docker" && pwd)"
BASE_URL="http://127.0.0.1:8080"
export APP_SERVER="${APP_SERVER:-tomcat}"
# Nothing has to listen there: the agent attaches all the same and logs that it cannot export.
export OTEL_EXPORTER_OTLP_ENDPOINT="${OTEL_EXPORTER_OTLP_ENDPOINT:-http://127.0.0.1:4318}"

compose() {
  (cd "$DOCKER_DIR" && docker compose "$@")
}

# Reads the whole log before searching it: a search that stops at the first match would break the pipe to docker.
server_log_has() {
  local log
  log="$(compose logs rdf4j 2>&1)"
  grep -q "$@" <<<"$log"
}

cleanup() {
  local status=$?
  trap - EXIT
  if [ "$status" -ne 0 ]; then
    compose logs --tail=200 rdf4j || true
  fi
  compose down -v || true
  exit "$status"
}

trap cleanup EXIT

# Tomcat and Jetty each report their startup once the web applications are deployed.
wait_for_startup() {
  printf 'Waiting for %s to start' "$APP_SERVER"
  for _ in $(seq 1 90); do
    if server_log_has -e "Server startup in" -e "Started .*ServerConnector@"; then
      echo ""
      return
    fi
    printf '.'
    sleep 1
  done

  echo ""
  echo "Timed out waiting for ${APP_SERVER} to start with the OpenTelemetry agent attached" >&2
  return 1
}

expect_ok() {
  local label="$1"
  local url="$2"
  local status
  status="$(curl --location --silent --output /dev/null --write-out '%{http_code}' "$url" || true)"

  if [ "$status" != "200" ]; then
    echo "${label} answered HTTP ${status} at ${url} with the OpenTelemetry agent attached" >&2
    return 1
  fi
  echo "${label} answered HTTP 200 at ${url}"
}

echo "Starting Docker/${APP_SERVER} RDF4J container with the OpenTelemetry agent attached"
compose up --force-recreate -d
wait_for_startup

if ! server_log_has "opentelemetry-javaagent - version"; then
  echo "The OpenTelemetry agent was not attached although OTEL_EXPORTER_OTLP_ENDPOINT is set" >&2
  exit 1
fi

expect_ok "RDF4J Server" "${BASE_URL}/rdf4j-server/protocol"
# The Workbench lists the repositories, which it reads from RDF4J Server as a binary query result.
expect_ok "RDF4J Workbench" "${BASE_URL}/rdf4j-workbench/"

echo "OpenTelemetry agent check OK (${APP_SERVER})"

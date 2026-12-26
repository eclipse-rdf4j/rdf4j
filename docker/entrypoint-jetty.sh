#!/bin/sh
set -e

# Activate OpenTelemetry tracing when an OTLP endpoint is configured: the presence of
# the OTEL_EXPORTER_OTLP_ENDPOINT environment variable switches tracing on for this container.
#
# Other agent/instrumentation behaviour (log export, individual instrumentation modules, ...)
# is configured the standard OpenTelemetry way, via further OTEL_* environment variables set
# on the container - the agent reads those directly, no extra handling is needed here.
if [ -n "$OTEL_EXPORTER_OTLP_ENDPOINT" ]; then
	export JAVA_OPTIONS="$JAVA_OPTIONS \
	 -javaagent:/opt/otel/opentelemetry-javaagent.jar \
	 -Dotel.service.name=${OTEL_SERVICE_NAME:-rdf4j} \
	 -Dorg.eclipse.rdf4j.opentelemetry.enabled=true"
fi

# RDF4J_OPTS lets deployments add extra JVM options (e.g. further -D system properties) without
# having to repeat/replace the image's own JAVA_OPTIONS defaults.
export JAVA_OPTIONS="$JAVA_OPTIONS $RDF4J_OPTS"

# Probe the server runtime without starting user-supplied agents. A stripped runtime uses scalar code.
java_home=$JAVA_HOME
# An explicit --add-modules can expand a user-limited module graph. Leave that choice to the
# deployment when limits are set, including in options deliberately stripped from the probe.
case " $JAVA_OPTIONS $JAVA_TOOL_OPTIONS $_JAVA_OPTIONS $JDK_JAVA_OPTIONS " in
	*" --add-modules=jdk.incubator.vector "*|*--limit-modules*) ;;
	*)
		if (unset JAVA_TOOL_OPTIONS _JAVA_OPTIONS JDK_JAVA_OPTIONS
			"${java_home:+$java_home/bin/}java" --describe-module jdk.incubator.vector) >/dev/null 2>&1; then
			export JAVA_OPTIONS="$JAVA_OPTIONS --add-modules=jdk.incubator.vector"
		fi
		;;
esac

exec /docker-entrypoint.sh "$@"

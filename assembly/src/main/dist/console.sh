#!/bin/sh
#*******************************************************************************
# Copyright (c) 2015 Eclipse RDF4J contributors, Aduna, and others.
# All rights reserved. This program and the accompanying materials
# are made available under the terms of the Eclipse Distribution License v1.0
# which accompanies this distribution, and is available at
# http://www.eclipse.org/org/documents/edl-v10.php.
#*******************************************************************************

set -eu

lib_directory=$(CDPATH= cd -- "$(dirname -- "$0")/../lib" && pwd)
set -- -mx512m -cp "$lib_directory/*" org.eclipse.rdf4j.console.Console "$@"
if java --describe-module jdk.incubator.vector >/dev/null 2>&1; then
	set -- --add-modules=jdk.incubator.vector "$@"
fi

exec java "$@"

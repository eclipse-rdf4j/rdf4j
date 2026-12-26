#!/bin/bash
cd /private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/computed-bind-proto2
for c in triage-a3 triage-a3-q0; do for k in 0 1 2; do nohup ./chainb.sh $c $k >/dev/null 2>&1 & done; done

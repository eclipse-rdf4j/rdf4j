#!/bin/bash
cd /private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/computed-bind-proto2
nohup ./rerun8.sh triage-a3 flip_classes.txt F >/dev/null 2>&1 &
nohup ./rerun8.sh triage-a3-q0 flip_classes.txt F >/dev/null 2>&1 &

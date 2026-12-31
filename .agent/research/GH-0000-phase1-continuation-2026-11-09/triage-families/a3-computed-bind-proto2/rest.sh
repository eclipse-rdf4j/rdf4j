#!/bin/bash
E=/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/computed-bind-proto2
cd $E
for c in triage-a3 triage-a3-q0; do
  ( export WSN=$c-b0; ./run_b.sh $c rest_offers LmdbNativeOffersLifecycleTest ) &
  ( export WSN=$c-b1; ./run_b.sh $c rest_bulk LmdbBulkLoaderContractTest ) &
done
wait
echo REST-DONE >> $E/progress.txt

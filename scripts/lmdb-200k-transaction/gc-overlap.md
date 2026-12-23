# Optional LMDB GC-pause attribution

A slow wall-time leg can include a pause triggered by allocations in an earlier transaction.
The standard timing sweep keeps this diagnostic **off**. To investigate one case, compile
`Sequence.java` and `Doubling.java` as in the sweep, then run each arm in a separate JVM
configured the same way, for example:

```sh
java --enable-native-access=ALL-UNNAMED -Xms768m -Xmx768m -XX:+UseG1GC \
  -XX:ActiveProcessorCount=4 -DgcMarkers=true -DtripleMiB=10 -DvalueMiB=10 \
  -Dsizes=32768,65536,131072 -DmediumRuns=5 -DsmallRuns=5 \
  -Xlog:gc:file=arm.gc -cp "classes:$RDF4J_CP" Doubling 3 5 > arm.log
python3 scripts/lmdb-200k-transaction/gc_overlap.py arm.log arm.gc > arm-gc.csv
```

The added `CLOCK` lines record each phase's monotonic boundaries mapped to JVM uptime,
plus the surrounding whole-leg GC count and time deltas. Management-bean reads and
formatting stay outside the original timed regions. Time resolution from MXBeans and
GC logs is about a millisecond, so the parser reports separate definite and possible
overlaps, not exact pause attribution for tiny transactions. Concurrent GC CPU,
scheduler delays, and direct causes of pauses are outside this estimate. Do not subtract
the overlaps from the standard timing or combine marked and unmarked timings.

A Java 25 / RDF4J 6.1.0 smoke with 128 MiB G1, at 16, 8,192 and 32,768 statements,
matched all nine exact reopen controls in both marked and unmarked JVMs. The real
marked logs parsed and the synthetic parser tests cover definite, possible, concurrent
and rejected/missing-result cases. This smoke verifies the instrumentation, not engine
performance.

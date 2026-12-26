16:38:31 start boundary-census
sha256 real/ON-source: bc24afa3c1f3ca6c69151b81d62d9b75e255ce09b10eaf9c682925abb7b71fa9  /Users/havardottestad/Documents/Programming/rdf4j-small-things/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeRootPipeline.java
sha256 mutated source (OFF when -Dtriage.boundaryOff=true; ON when absent): bdb59b58d364d0fc76f1b53b0085402012617e277ead5cab1ac8b9f40f996455  /private/tmp/claude-501/-Users-havardottestad--claude-spares-spare-5bPeTt/157f627d-35d8-4517-9d49-1f48286fcd13/scratchpad/trees/triage-a3/core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation/NativeRootPipeline.java
16:39:13 launching ON and OFF loops concurrently (workspaces triage-a3-A2 = ON, triage-a3-B2 = OFF; gate -Dtriage.boundaryOff=true; touched NativeRootPipeline)
16:57:57 batch_00 done both states; compile proof 'Compiling 877' in log_ON_batch_00/log_OFF_batch_00
17:12:34 batch_01 done
17:21:04 OFF reruns of g2r classes (set a) x2 started in B2 (small batch of g2r classes only, not one JVM per class)
17:23:58 all batches done: cases 4276 redON 928 redOFF 1069 r2g 222 g2r 363; starting reruns: set b (16 g2r classes) x2 and set s (10 top r2g classes) x2 in both states, small-batch (not one JVM per class)
17:33:04 queued set t (remaining r2g classes) x1 per state after set s
sha256 restored: bc24afa3c1f3ca6c69151b81d62d9b75e255ce09b10eaf9c682925abb7b71fa9  real: bc24afa3c1f3ca6c69151b81d62d9b75e255ce09b10eaf9c682925abb7b71fa9
17:50:01 restored NativeRootPipeline + touched; compile-proof run (LmdbNativeRootPipelineTest)

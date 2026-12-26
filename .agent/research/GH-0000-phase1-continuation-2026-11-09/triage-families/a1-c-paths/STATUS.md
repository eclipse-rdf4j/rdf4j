15:06 start c-paths; rsync refresh
15:10 run1: 105 tests, 40 red (23/9/8) as expected; reports copied to c-paths
15:10 added temp A1C prints in compilePhysical (copy only), touched; run2
15:13 run2 prints: PROJECTION-BOUNDARY dominant (65/22/80 QueryRoot); mutation run3: projectionBoundary returns null (NativeRootPipeline.java ~150, copy only), touched
15:16 run3 (boundary disabled): 40 -> 7 red; 877 main files recompiled
15:16 run4: print EXPR on null results; ZeroLength only, boundary still disabled
15:20 run5: test-copy print of forced explain for node-domain failures + packed (ZeroLength only)
15:22 run5: planner turns ?s p? ?o into Distinct(Projection(Union(ZeroLengthPath,SP))); filter shapes decline natively (step=null), packed forced = NOT_ACTIVATED
15:23 run6: print needsSemanticProjection clause; all three classes (boundary still disabled)
15:25 run6: needsSemanticProjection clause=noProducerNoAuthority for ArbitraryLengthPath-arg projections (proven by print). Writing report.

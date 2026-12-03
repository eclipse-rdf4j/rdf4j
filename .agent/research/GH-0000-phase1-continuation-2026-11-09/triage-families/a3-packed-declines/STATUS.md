16:09:42 start packed-declines; refreshing copy via rsync --itemize-changes
16:11:37 rsync done:       26 files,       17 java touched; diff -rq of model/evaluation/lmdb src printed above (empty = identical)
16:21:12 run1: all 27 still red (Morsels 12, Algebra 9, Ftree 6); compile lines in compile_lines.txt (model 135/52, evaluation 664/456, lmdb 877/1803)
16:22:03 instrumented PackedFtree (numbered nulls in Planner.plan/tryEvaluateAggregate, site prints 194/257), PackedAlgebraAggregate.evaluate, NativeRootPipeline.needsSemanticProjection exits (#1 ctx, #2 E2*, #3 E3*) - touched; run p1
16:24:16 p1 results captured (res_p1); instrumentation removed + touched (not recompiled: time box)
16:25:01 round2 continuation start: touched 3 restored files, run c0 (restored state) for compile proof
16:26:36 c0 compile proof: Compiling 877/1803 (log_c0.txt); rowBagsMatchGeneric alone 5 errors
16:26:36 mutation: projectionBoundary returns null (touched); run m1 three classes
16:28:51 m1 (boundary off) result: 20 of 27 green; still red 7 = 6 Ftree witness + Algebra#originalOptionalUnionBag (Missing packedFtree in physical plan)
16:29:47 rep instrumentation (boundary ON, mutation removed): run r1
16:35:15 restored 7 files + touched; final compile-proof run c1

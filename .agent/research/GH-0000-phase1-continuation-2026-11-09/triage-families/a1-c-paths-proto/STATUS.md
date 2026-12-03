16:40 start c-paths-proto (hard stop 90 min -> 18:10)
16:42 P0 baseline run started
1590
16:58 done P0: [mvnf] Summary: tests=210, failures=41, errors=0, skipped=0, time=144.748s
16:58 P0: 210 tests/41 red; compile 135/52,664/456,877/1806 (model/eval/lmdb); running new test on P0
1586
17:11 done P0new: [mvnf] Summary: tests=20, failures=7, errors=0, skipped=0, time=6.558s
17:11 P0new: 20 tests, 7 red = exactly the 7 sealed-route assertions; all 13 bag/refusal green
17:11 step3: first implementation with A1P print (copy only), shape of rows.arg printed via completeRows
1558
17:16 done P1a: [mvnf] Summary: tests=21, failures=1, errors=0, skipped=0, time=10.741s
17:16 P1a: 7 admitted green; 1 refusal red (FROM sealed: contexts=[258] fixed); assuredMask(PathPlan)=0 for all printed plans; adding contexts-unrestricted check, removing print
1562
17:20 done P1: [mvnf] Summary: tests=231, failures=28, errors=0, skipped=0, time=98.230s
17:20 P1 compared
17:21 driver started: cost P1 r1, mutations minlen0/objres/ctxvar, cost P1 r2
1538
17:34 done mut-minlen0: [mvnf] Summary: tests=21, failures=4, errors=0, skipped=0, time=13.466s
1540
17:40 done mut-objres: [mvnf] Summary: tests=21, failures=1, errors=0, skipped=0, time=8.085s
1534
17:45 done mut-ctxvar: [mvnf] Summary: tests=21, failures=1, errors=0, skipped=0, time=6.629s
17:49 done: P1 231 tests/28 red (0 g2r, 13 r2g); mutations minlen0->4 red, objres->1 red, ctxvar->1 red; cost P1 r1/r2 a=351/341, d=2736/2634, f=3310/2994; copy left in P1 state (NativeSealedProjection == NSP.P1, compilable, no prints)

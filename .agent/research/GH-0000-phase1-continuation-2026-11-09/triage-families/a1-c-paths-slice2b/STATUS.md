01:34 start slice2b (hard stop 03:34)
01:34 shas recorded (R0 b122904d/R1 4b2e4bea; test 1e28008e both; diff -rq only NSP); 622 missing classes (excl LmdbPreparedBulkStoreTest) in 4 lists of ~150-172; chains started both copies
01:34 patch -p1 --dry-run of pathslice2.diff against real tree's current NativeSealedProjection.java (sha 870e71eb...): clean, no offsets, no rejects; applied copy sha 18e19c66... (in /tmp/dry only)
01:46 done L1-R0: [ERROR] Tests run: 1785, Failures: 47, Errors: 7, Skipped: 18
01:47 done L1-R1: [ERROR] Tests run: 1785, Failures: 48, Errors: 5, Skipped: 18
01:59 done L2-R0: [ERROR] Tests run: 2042, Failures: 61, Errors: 43, Skipped: 8
01:59 done L2-R1: [ERROR] Tests run: 2042, Failures: 62, Errors: 43, Skipped: 8
02:16 done L3-R0: [ERROR] Tests run: 2402, Failures: 64, Errors: 5, Skipped: 4
02:16 done L3-R1: [ERROR] Tests run: 2402, Failures: 59, Errors: 5, Skipped: 4
02:28 done L4-R0: [ERROR] Tests run: 2137, Failures: 32, Errors: 4, Skipped: 7
02:28 done L4-R1: [ERROR] Tests run: 2137, Failures: 33, Errors: 4, Skipped: 7
02:28 L1-L4 done both states; 8x loops (surefire:test, all g2r candidate classes in one invocation) started both copies
02:30 loop R0 1: [ERROR] Tests run: 280, Failures: 26, Errors: 6, Skipped: 0
02:30 loop R1 1: [ERROR] Tests run: 280, Failures: 25, Errors: 5, Skipped: 0
02:30 reconciliation: 1540 of 1542 list entries compared by name; LmdbPreparedBulkStoreTest excluded (too slow), LmdbNativeOfferBridgeLifecycleTest.java declares class LmdbNativeOffersLifecycleTest which was compared (B1). 80 B4 classes without R1 result were compared in L1-L4
02:32 loop R1 2: [ERROR] Tests run: 280, Failures: 18, Errors: 4, Skipped: 0
02:32 loop R0 2: [ERROR] Tests run: 280, Failures: 21, Errors: 5, Skipped: 0
02:34 loop R0 3: [ERROR] Tests run: 280, Failures: 19, Errors: 6, Skipped: 0
02:34 loop R1 3: [ERROR] Tests run: 280, Failures: 18, Errors: 6, Skipped: 0
02:36 loop R1 4: [ERROR] Tests run: 280, Failures: 18, Errors: 6, Skipped: 0
02:36 loop R0 4: [ERROR] Tests run: 280, Failures: 16, Errors: 3, Skipped: 0
02:38 loop R1 5: [ERROR] Tests run: 280, Failures: 22, Errors: 5, Skipped: 0
02:38 loop R0 5: [ERROR] Tests run: 280, Failures: 18, Errors: 3, Skipped: 0
02:40 loop R1 6: [ERROR] Tests run: 280, Failures: 23, Errors: 3, Skipped: 0
02:40 loop R0 6: [ERROR] Tests run: 280, Failures: 25, Errors: 3, Skipped: 0
02:42 loop R1 7: [ERROR] Tests run: 280, Failures: 22, Errors: 4, Skipped: 0
02:42 loop R0 7: [ERROR] Tests run: 280, Failures: 17, Errors: 4, Skipped: 0
02:43 loop R1 8: [ERROR] Tests run: 280, Failures: 24, Errors: 5, Skipped: 0
02:43 loop R0 8: [ERROR] Tests run: 280, Failures: 19, Errors: 3, Skipped: 0
02:48 loop R0r 1: [ERROR] Tests run: 248, Failures: 33, Errors: 2, Skipped: 0
02:48 loop R1r 1: [ERROR] Tests run: 248, Failures: 17, Errors: 3, Skipped: 0
02:52 loop R0r 2: [ERROR] Tests run: 248, Failures: 30, Errors: 1, Skipped: 0
02:53 loop R1r 2: [ERROR] Tests run: 248, Failures: 16, Errors: 1, Skipped: 0
02:53 comparison complete (g2r stable 0, r2g stable 14); item 4: reduced test applied to both copies; running R1 then R0 alone
02:54 done I4-R1: [INFO] Tests run: 0, Failures: 0, Errors: 0, Skipped: 0
02:55 done I4-R0: [ERROR] Tests run: 69, Failures: 11, Errors: 0, Skipped: 0
02:55 item 4 done: R1 69 tests green 20.8s; R0 69 tests 11 red (9 admitted + 2 closed pair), 17.2s

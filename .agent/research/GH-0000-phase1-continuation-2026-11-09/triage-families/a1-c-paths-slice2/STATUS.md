22:40 start slice2 (hard stop 01:40)
22:46 restore proof finished: 41 tests 0 failures, compile 877/1804
22:51 test updated (R0 base saved as .R0.java); running on R0 (no production change)
1164
23:15 done T-R0: [mvnf] Summary: tests=69, failures=11, errors=0, skipped=0, time=92.322s
23:15 R0 test run: 69 tests, 11 red = exactly the 11 sealed-route assertions (9 admitted + 2 closed pair), all bag/origin green; class 92s under load; random loop reduced 4->2 per shape; R1 production patch applied (state R1), running T-R1
1064
23:27 p0 refresh rsync started
23:36 ordered class list + batches written
23:37 R0 (triage-a1-p0) batch-1 started via mvnf (includes root install)
23:50 done T-R1: [mvnf] Summary: tests=69, failures=0, errors=0, skipped=0, time=35.622s
23:50 T-R1: 69 tests 0 failures; R1 NSP sha 4b2e4bea...; direct verify runner a1v.sh created; starting R1 batch-1
00:04 done B1-R0: [ERROR] Tests run: 3657, Failures: 198, Errors: 24, Skipped: 0
00:06 B1-R0 done (3657 tests); chains started: R0 batches 2-5 (p0), R1 mutations -> cost -> batches 2-5 (triage-a1); stop file stop-chains to cut
00:09 done B1-R1: [ERROR] Tests run: 3657, Failures: 184, Errors: 25, Skipped: 0
00:14 done MUT-anyzero: [ERROR] Tests run: 69, Failures: 1, Errors: 0, Skipped: 0
00:16 done B2-R0: [ERROR] Tests run: 3301, Failures: 189, Errors: 75, Skipped: 0
00:18 done MUT-zeroclaim: [ERROR] Tests run: 69, Failures: 1, Errors: 0, Skipped: 0
00:22 done MUT-positions: [INFO] Tests run: 0, Failures: 0, Errors: 0, Skipped: 0
00:27 done MUT-general: [ERROR] Tests run: 69, Failures: 2, Errors: 0, Skipped: 0
00:34 done MUT-mixed: [INFO] Tests run: 0, Failures: 0, Errors: 0, Skipped: 0
00:39 done COST-r1: [INFO] Tests run: 0, Failures: 0, Errors: 0, Skipped: 0
00:40 done COST-r2: [INFO] Tests run: 0, Failures: 0, Errors: 0, Skipped: 0
00:43 done B3-R0: [ERROR] Tests run: 2723, Failures: 100, Errors: 15, Skipped: 16
00:46 done B2-R1: [ERROR] Tests run: 3301, Failures: 187, Errors: 76, Skipped: 0
00:46 stop-chains created; R0 B4 terminated; B3-R1 running; B1/B2 compared
00:46 p0 reruns of B1/B2 flip classes started
00:49 done RRa1-R0: [ERROR] Tests run: 163, Failures: 28, Errors: 1, Skipped: 0
00:51 done RRa2-R0: [ERROR] Tests run: 163, Failures: 27, Errors: 1, Skipped: 0
00:55 B4-R0 started now, B4-R1 queued after B3-R1
01:02 done B3-R1: [ERROR] Tests run: 2723, Failures: 100, Errors: 16, Skipped: 16
01:02 B3 compared (250/2723, 2 g2r candidates TripleStoreRetirementNativeFailureTest, 1 r2g); rerun chains queued after B4
01:18 done B4-R0: [ERROR] Tests run: 2688, Failures: 91, Errors: 4, Skipped: 16
01:22 done B4-R1: [INFO] Tests run: 5, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 5.356 s -- in org.eclipse.rdf4j.sail.lmdb.LmdbCommitAtomicityTest
01:23 B4-R1 terminated (SIGTERM) for time; B4 not compared
01:23 B4 compared partially (170 common classes/1571 cases; 8 g2r candidates in 4 load-sensitive classes); reruns queued
01:24 done RRb1-R0: [ERROR] Tests run: 42, Failures: 1, Errors: 3, Skipped: 0
01:27 done RRab1-R1: [ERROR] Tests run: 205, Failures: 16, Errors: 7, Skipped: 0
01:28 done RRb2-R0: [ERROR] Tests run: 42, Failures: 2, Errors: 2, Skipped: 0
01:30 done RRc1-R0: [ERROR] Tests run: 49, Failures: 9, Errors: 1, Skipped: 0
01:31 done RRc2-R0: [ERROR] Tests run: 49, Failures: 6, Errors: 3, Skipped: 0
01:32 done RRab2-R1: [ERROR] Tests run: 205, Failures: 14, Errors: 3, Skipped: 0

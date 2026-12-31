Tue Nov 17 03:59:37 CET 2026
04:05:05 A facts: a1,a3a,a3b take no boundary (x assured by the join pattern); a1b/a2 admitted+sealed bag/origin equal; a3ab/bb/cb refused (object-only); a4 refused (relocated Filter node); a5 refused (BIND on both union arms after join distribution). No mismatches. Implementing rule.
04:05:36 rule implemented (post2); test extended with a1-a5 refusals; running T on post2 and on pre2
04:08:18 T on post2: 183/183 green; rule dropped (pre2): 2 red (computed IRI join subject, OPTIONAL key: route assertions only, bag/origin equal)
04:10:43 PART A DONE (diffs written). Part B setup: refresh both copies from R
04:11:24 PART B setup done; mvnf root rebuilds started
04:15:47 PART B batches launched: 16 batches of <=100 classes, 3 parallel chains per copy (ws <copy>-b0..2); R0=triage-a3 (NSP 18e19c66), R1=triage-a3-q0 (NSP c8cc37a4)
05:49:30 all 32 batch runs done
05:51:49 batches compared (flips: 11 g2r candidates, 89 r2g incl 73 new-test); reruns 8x per state of 19 flip classes launched; missing: LmdbBulkLoaderContractTest (pb_02 fork timeout) + LmdbNativeOfferBridgeLifecycleTest (class declared LmdbNativeOffersLifecycleTest) rerun separately
06:18:57 PART B DONE: 1545/1545 classes; 0 stable g2r; 73 stable r2g (new test); see report

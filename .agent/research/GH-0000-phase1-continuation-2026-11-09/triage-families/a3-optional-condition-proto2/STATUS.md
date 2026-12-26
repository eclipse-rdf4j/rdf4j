Mon Nov 16 21:19:40 CET 2026
21:19:57 Part1 edits applied in triage-a3 (Regex removed, import, comment); running Q1b tests
21:20:41 triage-a3-q0 rsynced (excl .git .mvnf target benchmark-evidence agent/research)
21:20:48 q0 copy: slice1 applied + slice2 test + scratch; NSP sha b122904de4b7
21:21:23 MISTAKE: an rsync overwrote triage-a3 NativeSealedProjection.java with the real-tree version; restored from NativeSealedProjection.Q1b.java; q1b run invalid, rerun
21:21:53 Part1 done: q1b new test 50/50, path 43/43, composite 136/12 same as Q1; diffs written
21:22:03 mvnf root installs started for triage-a3-q0 and triage-a3 (compile lines)
21:29:07 compile lines (model 135/52, evaluation 664/456, lmdb 877/1806) identical in both; NSP sha q0=b122904d..., Q1b=a6f09ad5...; batches of 150 (11) launched on both copies in parallel (driver_all.sh)
21:40:02 coordinator info: real tree now has slice1; my q0 copy was created BEFORE that, slice1 diffs applied, both copies carry identical path test (diff -rq: only NativeSealedProjection.java)
21:59:04 batches slow (15-20 min each); reordered remaining: after batch_02 run 10,09,08,...,03 (native-related classes are late alphabetically)
21:59:33 driver_b relaunched with order 08,09,07,06,05,04,03,10 (after batch_02)
22:37:15 flip reruns (rrAa, rrAb per state) for 7 classes from batches 00,01,02,08,09 started in extra workspaces <copy>-rr (parallel to main drivers; same trees)
22:54:39 rechained: main ws batch_07 -> 06,05; second ws (<copy>-rr2): 10,03,04
23:10:46 batch_07 hit fork timeout (33 min) in both states; missing classes -> batch_07b rerun in <copy>-rr3
23:22:53 rechain2: batch_05 (rr4) and batch_04 (rr5) started now in parallel; running 06 (main), 03 (rr2), 07b (rr3) continue
23:39:05 round-2 flip reruns (rrBa, rrBb per state, parallel workspaces rr6/rr7) for 7 classes found in batches 03,06,07,09,10 etc.
23:58:08 all batches + reruns done; final analysis

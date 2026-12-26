Tue Nov 17 00:00:35 CET 2026
00:00:35 item3: patch dry-run vs real NSP (sha b122904d) exit above
00:00:39 item3 done: exit=0
00:00:54 SWAP1: triage-a3-q0 has Q1b file, triage-a3 has Q0 file (see sha_swap1.txt)
00:08:13 SWAP-BACK: q0 copy=Q0 file, triage-a3=Q1b file; swap1 result: 5/8 each copy (file-independent)
00:13:42 2x2 done; item2 runs started (alone, both states)
00:19:29 Historical alone running since 00:17 (fork timeout 1800s); Prepared alone started in parallel workspaces <copy>-p3b
00:40:01 Prepared alone: both states hang in defaultCapacityAllowsTenPercentAppendsWithoutGrowth at BulkTaskScheduler.runOrdered (jstack_prep_*.txt); waiting for fork timeout
00:53:55 all done; copies: q0=Q0 file, triage-a3=Q1b file

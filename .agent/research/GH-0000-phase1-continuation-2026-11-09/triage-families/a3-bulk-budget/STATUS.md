Tue Nov 17 01:25:13 CET 2026
01:25:28 instrumentation applied (triage.bulkBudget gate) in 3 files; originals in orig/
01:25:55 scratch test + two runs started: A=64,16,8,4,3 MiB w1 + 64 w4 (ws bbA); B=2 MiB w1, 2 MiB w4 (ws bbB)
01:26:32 items 3-4 code facts gathered
01:28:00 run A done (64,16,8,4,3 MiB w1 + 64 w4 all OK ~1-2.4s); run B (2 MiB) running; item5 run C started with load() helper budget 64 MiB (ws bbC)
01:32:06 B done (2 MiB: 124s/170s), C done (43 pass, slow cases 1.4s/1.1s); D = fine-grained 2.58..2.9 MiB started

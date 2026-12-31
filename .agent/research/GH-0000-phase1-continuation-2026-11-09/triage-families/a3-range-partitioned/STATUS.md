15:46:25 start range-partitioned diagnosis; copy not refreshed
15:46:31 no TRIAGE leftovers in lmdb src; last build run8 compiled restored sources (install.log 4658/4700 Compiling 877/1803)
15:47:06 instrumented LmdbSailStore.openParallelSources (2 null branches) + test status print (touched); run a1 unfixed alone
15:49:55 a1 unfixed alone: 1 error (aggregationMatchesAcrossModes) - TRIAGE-OPS null: sibling txn id 5 != source txn id 4; TRIAGE-STATUS after load: auxiliaryMaintenance=RUNNING backgroundWorkPending=true in all 5 setUps; storeTxnStarted branch never fired
15:49:55 fixture fix in copy: setUp throws Exception + LmdbTestUtil.awaitBackgroundMaintenance(store,30s) after commit; running f1..f5 alone
16:00:24 fixed alone x5: 5/5 green (5 tests each), 0 TRIAGE-OPS nulls; now unfixed alone x3 (fix removed, prints kept) u1..u3
16:06:09 unfixed alone u1-u3: 2,2,1 errors each with TRIAGE-OPS sibling id N+1 != source id N and auxiliaryMaintenance=RUNNING in all setUps; restoring files + touch + final uninstrumented run
16:08:22 final uninstrumented alone: 3 errors (compile lines 877/1803 present); DONE

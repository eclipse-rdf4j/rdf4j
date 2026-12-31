Tue Nov 17 03:24:43 CET 2026
03:25:11 step1: crude lift (OB_LIFT=3) + counters applied; originals in orig/
03:26:51 STEP1 PASS: sealed branch executes for the measured query (choiceSealedEval=1/semantic=0 per invocation; RowProjection.project 100000 calls, 200000 bound cells; supportsSource true; catalog empty (compile-time PlanValueCatalog; runtime computed values interned into evaluation synthetic id space)). STEP2: CopyBinding.requiredMask()/keyReadMask() + LmdbNativeCompiledValue.requiredMask exist
03:28:08 step3: implementation applied (apply_cb.py); sha_post recorded; not yet compiled/tested
03:29:20 step4: test written; running on PRE state
03:30:50 T0 (pre-state): 182 cases, 78 sealed-route reds + 1 fixture flag (family !bound||= fails somewhere; flag corrected); all 103 other (bag/origin/key) green
03:35:35 T1 first post run: 174/182 green; findings: semantic-value copy (compare of 2 vars) has no read mask -> physical refusal; FROM dataset is sealed (no rule refuses it); sealed explain text cannot show run-time input fallback -> use row class. Test adjusted; rerun
03:38:35 T0c final pre-state: 170 cases 73 red all sealed-route assertions; T2 post 170 green. Mutation driver started (M0 baseline, 1,2,22,3,4,5,55,6,7)
03:50:04 mutations done: caught M1(2) M22(1) M3(56) M4(3) M55(1); survived M2 M5 (single; guarded by physical proof), M6 (dictionary precondition subsumes), M7 (planner never sets setNullOnError)
03:54:04 step6 done: 13 classes 534 cases identical pre/post (61 red both), 0 state changes. step7 cost next
03:57:13 DONE. copy = post state (sha d0d3ec87...), tripwires removed, test class present; FINAL run 171/171 green; compile 877/1808

Mon Nov 16 20:17:02 CET 2026
20:17:30 refresh: no content changes (mtime-only); slice1.diff + slice1-tests.diff applied; NSP sha b122904d
20:17:46 Q0 baseline run started (A2),       21 classes
20:25:13 new test written (instrumentation/); Q0 new-test run started (B2)
20:27:03 Q0 baseline done: cases_q0.tsv
20:30:27 fixed test import; Q0 new-test rerun (B2)
20:36:02 STOP per instruction: origin assertion red on Q0 (reported-shape regex(str(?w),a) right-only: native rows with w bound have locals [s,v] without w). Copy = Q0 + new test file (compiles); apply_q1.py prepared, not applied.
20:37:24 coordinator decision: regex right-only origin mismatch out of scope; moved to NativeRelocatedOptionalFilterOriginScratchTest; slice test updated; Q0 rerun q0_new2 (B2)
20:39:53 Q1 applied (apply_q1.py), touched; Q1 run started (A2)
20:45:16 Q1 result: 21 classes identical to Q0, new test 17->3 red, 0 g2r. Built M state (Q1 + MUT switches + diag log + boundaryOff gate), driver running diag, m0, mut1-5 (A2)
21:04:11 mutations (old test): m1 uncaught, m2 caught (8 composite NPE), m3 uncaught, m4 uncaught, m5 uncaught
21:04:42 diag2 (tree printing) started; updated slice test copied
21:07:26 findings: regex() parses to FunctionCall (refused); isNumeric&& split -> relocated; s,v projection takes no boundary; two-pattern right arm -> condition count mismatch (physical refuse); M1/M5 neutralized by redundant guards -> paired mutants 6 (M1+sticky/mask check off) and 7 (M5+physical assured checks off); driver2 started: n0, nmut1,6,7, cost_1
21:13:41 n0 all 50 green; nmut1 uncaught; nmut6 caught (neither-side shape sealed); nmut7 see mutcmp; cost_1 running
21:15:40 restored copy to Q1 (NSP=Q1.java, NativeRootPipeline real), removed Diag/Cost tests; final Q1 run q1final started (A2)
21:18:04 final: copy = Q1 clean (NSP sha 1d722e31...), q1final 0 flips vs Q0 over 617 existing cases, new test 50/50, scratch 3 red as at Q0. Deliverables in dir.

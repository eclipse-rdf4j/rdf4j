Mon Nov 16 19:40:47 CET 2026
refresh: 1 file transferred (content), others mtime-only
19:43:32 patch applied to copy (gates triage.optLog/optLet/optProbe/optNoLex)
19:44:02 running item-1 shape probe default (A2) and optLet (B2)
19:48:34 launching ON (A2: optProbe+optLog) and OFF (B2: optLog) over        0 classes
19:49:04 (first launch had an empty class list: killed by SIGTERM within 5s, nothing ran) relaunch ON (A2) / OFF (B2)
19:50:05 origin probe test added; will run in the third workspace triage-a3 default and optProbe
19:52:39 origin probe run default then optProbe in workspace triage-a3
20:03:45 both class runs done
20:04:30 gates: OPT_PROBE now non-final; boundaryOff gate added in NativeRootPipeline (copy); cost test added
20:04:36 launched reruns (A2 probe x2, B2 default x2) and cost run (triage-a3)
20:06:19 diff test added
20:08:37 rr_*_2 first attempt hit my own test compile error (variable ex); fixed; relaunched rr_ON_2/rr_OFF_2 + diff_1
20:12:42 restored NativeSealedProjection/NativeRootPipeline from real tree + touched; 4 temp tests moved to instrumentation/*.removed.java; running compile proof
20:14:50 restore proof: Compiling 877 + 1803 in log_restore_proof.txt; diff -rq src/main and src/test vs real tree empty. Done.

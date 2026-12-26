17:51 start proto2 (hard stop 20:21)
17:52 part1 test extended; running new class + contract + path classes
1542
17:57 done part1: [mvnf] Summary: tests=204, failures=28, errors=0, skipped=0, time=136.567s
17:58 triage-a1-p0 created (rsync + .m2_repo link)
17:58 part1: new class 43 cases all green (random seeds 5, provenance equal, closed pair 1/0 rows); other 28 reds unchanged vs P1
17:59 part2: whole-module single-run per state started (P1 in triage-a1, P0 in triage-a1-p0, --no-offline first run)
664
874
17:59 removed stray EMPTY NativeSealedPathProjectionTest.java from triage-a1 main source dir (explains 878 vs 877 main-file counts in earlier P1 runs; harmless empty compilation unit); do P1 runs after this have 877
18:22 whole-module run too slow (~7 classes/min, root pkg first): TERMed both; restarting with -Dsurefire.runOrder=reversealphabetical so evaluation pkg runs first; will stop ~19:45 and compare intersection
18:22 restarted both (reversealphabetical)
746
774
18:56 done M-P0: [ERROR]   NativeSubquerySummaryNullCompatibilityTest.anActualReturnedNullMappingKeepsAnExistingGroupConcatSummaryWithoutRdfCoercion:107 expected: not <null>
[mvnf] Summary: tests=8545, failures=445, errors=101, skipped=7, time=3441.845s
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/TEST-org.eclipse.rdf4j.sail.lmdb.evaluation.NativeExtraValuesSummaryCollisionTest.xml
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/TEST-org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSubquerySummaryNullCompatibilityTest.xml
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/TEST-org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSummaryRowStateTest.xml
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeExtraValuesSummaryCollisionTest-output.txt
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeExtraValuesSummaryCollisionTest.txt
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSubquerySummaryNullCompatibilityTest-output.txt
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSubquerySummaryNullCompatibilityTest.txt
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSummaryRowStateTest-output.txt
- .mvnf/workspaces/triage-a1-p0/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSummaryRowStateTest.txt
18:56 done M-P1: [ERROR]   NativeNestedSelectInvocationScopeTest.projectedSummaryCompatibilityUsesItsRdfValueBeforeOuterLength:157->assertParity:284->assertParity:337 the Group on this same executed plan owns its actual aggregate path ==> expected: not <null>
[ERROR]   NativeNestedSelectInvocationScopeTest.projectedSummaryCompatibilityUsesItsRdfValueBeforeOuterLength:157->assertParity:284->assertParity:337 the Group on this same executed plan owns its actual aggregate path ==> expected: not <null>
[ERROR]   NativeNestedSelectInvocationScopeTest.projectedSummaryCompatibilityUsesItsRdfValueBeforeOuterLength:157->assertParity:284->assertParity:337 the Group on this same executed plan owns its actual aggregate path ==> expected: not <null>
[ERROR]   NativeNestedSelectInvocationScopeTest.projectedSummaryCompatibilityUsesItsRdfValueBeforeOuterLength:157->assertParity:284->assertParity:337 the Group on this same executed plan owns its actual aggregate path ==> expected: not <null>
[ERROR]   NativeNestedSelectInvocationScopeTest.projectedSummaryCompatibilityUsesItsRdfValueBeforeOuterLength:157->assertParity:284->assertParity:337 the Group on this same executed plan owns its actual aggregate path ==> expected: not <null>
[ERROR]   NativeSubquerySummaryNullCompatibilityTest.anActualReturnedNullMappingKeepsAnExistingGroupConcatSummaryWithoutRdfCoercion:107 expected: not <null>
[mvnf] Summary: tests=8545, failures=420, errors=102, skipped=7, time=3416.474s
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/TEST-org.eclipse.rdf4j.sail.lmdb.evaluation.NativeExtraValuesSummaryCollisionTest.xml
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/TEST-org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSubquerySummaryNullCompatibilityTest.xml
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/TEST-org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSummaryRowStateTest.xml
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeExtraValuesSummaryCollisionTest-output.txt
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeExtraValuesSummaryCollisionTest.txt
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSubquerySummaryNullCompatibilityTest-output.txt
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSubquerySummaryNullCompatibilityTest.txt
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSummaryRowStateTest-output.txt
- .mvnf/workspaces/triage-a1/build/org.eclipse.rdf4j/rdf4j-sail-lmdb/6.2.0-SNAPSHOT/surefire-reports/org.eclipse.rdf4j.sail.lmdb.evaluation.NativeSummaryRowStateTest.txt
18:56 batch1 (reverse-alphabetical) ended by surefire fork timeout after ~641 classes in both states (Tests run: 8545); computing remaining classes for batches 2a/2b
18:56 started 3 sequential batches (301 classes each) per copy
19:18 killed chain scripts (children continue); plan: batch aa, then ab, then flip alone-reruns; ac (299 classes) only if time remains
19:21 done Baa-P0: [ERROR] Tests run: 3047, Failures: 62, Errors: 6, Skipped: 15
19:21 done Baa-P1: [ERROR] Tests run: 3047, Failures: 63, Errors: 6, Skipped: 15
19:55 done Bab-P0: [ERROR] Tests run: 3685, Failures: 173, Errors: 57, Skipped: 27
19:55 done Bab-P1: [ERROR] Tests run: 3777, Failures: 171, Errors: 58, Skipped: 27
19:55 batches aa/ab done (ac 299 classes NOT run); alone-reruns of 22 flipped classes x2 per state started
20:05 done RR1-P1: [ERROR] Tests run: 431, Failures: 34, Errors: 17, Skipped: 0
20:05 done RR1-P0: [ERROR] Tests run: 431, Failures: 66, Errors: 15, Skipped: 0
20:11 done RR2-P1: [ERROR] Tests run: 431, Failures: 38, Errors: 16, Skipped: 0
20:12 done RR2-P0: [ERROR] Tests run: 431, Failures: 64, Errors: 17, Skipped: 0
20:12 final: stable g2r 0, stable r2g 29; reruns done

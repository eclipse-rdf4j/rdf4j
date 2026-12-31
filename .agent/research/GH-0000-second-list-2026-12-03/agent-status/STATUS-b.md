# Agent b status

All 8 tests: classification `outdated test`. Cause: commit a08727c366 (2026-12-02, "GH-6530 Remove the statement
pattern direct lookup cache", StatementPatternQueryEvaluationStep.getIteration ~line 812-850) removed the cache of
fully bound reads on purpose; the same commit changed the neighbouring green tests
(StatementPatternQueryEvaluationStepTest.repeatedFullyBoundEvaluateLooksUpEachInput: 1 -> 2 lookups).
The join-level "guard" was removed earlier (26f0bc9757, 2026-11-23). Red run: tag b-run1 (expected 1/2, actual 3/9/3).
Actuals are exactly one lookup per left row, plus one second-pattern lookup per matching copy (stored in 2 graphs)
for chains: 3 rows -> 3*(1+2)=9; 1 row -> 3.

Changed (tests only): JoinIteratorTest (6 tests: 1->3, chain 2->9, filtered/constant chain 2->3),
JoinGuardKernelTrackingTest (right bound 1->LEFT_ROWS, chain 2->LEFT_ROWS*3). Assertions stay exact; comments updated.
Green evidence: tag b-run2 (see final message).

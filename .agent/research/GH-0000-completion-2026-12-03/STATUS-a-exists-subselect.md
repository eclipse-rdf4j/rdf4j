# Agent a status
Contract commit: 0610031d4a (2026-09-28, "bug fixes", adds BindingAssignerOptimizer.substituteInScope; green ExistsSubSelectScopeTest / ExistsFilteredProbePreparationTest pin it).
All 9 cases: outdated test (expected unprojected-subselect cases still assumed outer ?x visible; fresh ?x => FILTER(?x=1) errors => sub-select empty => EXISTS false, NOT EXISTS true, BIND ok=false).
- ScopedUnionFilterOptimizerTest 2 cases: VERSION 1.2 SELECT ?z case -> empty; OPTIONAL context triple -> exists [], notExists all 4 rows, bind ok=false. Evidence a9-ev1 (265 green).
- MemoryCorrelatedSubqueryTest#version12...: same rewrite. a9-mem1 red -> a9-mem2 green.
- ScopedUnionFilterStoreTest 6 cases (3 methods x2 modes): unprojected cases rewritten, projected untouched. a9-lm1 green (14). Memory, LMDB generic, LMDB native all agree (tests assert all three).
Only test files changed.

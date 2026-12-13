# Use shared query memory before spilling

Maintain this plan according to .agent/PLANS.md.

## Purpose and scope

Native LMDB query operators should keep intermediate results in memory while the query and process can admit their working sets. Operators that implement external algorithms can still write temporary files under pressure. An explicitly configured operator limit continues to constrain its working set.

## Progress

- [x] Identify file creation and admission paths.
- [x] Reproduce premature spill and admission refusal.
- [x] Charge growing operator workspaces to the shared ledger.
- [x] Verify pressure, results and cleanup.

## Milestones and validation

Start with focused Surefire tests in NativeCoordinatorCompletionContractTest and LmdbNativePackedSortTest. Verify temporary file creation for concatenation, runtime-value reservations, typed aggregate startup, bounded sort reduction and concurrent reservations. Then run nearby aggregate, ordering and replay contract tests with mvnf. Check both the no-spill and constrained-memory cases.

## Surprises and discoveries

The baseline flushed a GROUP_CONCAT page after 32 entries, preclaimed two full sort runs for typed groups and wrote a temporary run to discard Top-K candidates. With a raw LMDB source, generated aggregate terms used a second ledger and an adjacency sort could open its own.

## Decision log

Preserve operator limits explicitly set by administrators. Admit growing arrays before allocation and retain enough workspace to complete an external merge under pressure. Preserve disk-free replay and independent cache limits.

The generated Java kernels require a public KernelOrderSink constructor that accepts their query ledger. The LMDB storage cursor needs public access to CursorCancellation.queryMemoryLedger across the evaluation package boundary. Both declarations carry @InternalUseOnly.

## Outcomes and retrospective

Four baseline tests reproduced premature spill or refusal. The first focused run passed 183 tests. Two additional raw-source regressions reproduced missing ledger ownership. After the fix, all 219 selected tests passed, including a sibling claiming the remaining memory, 600,000 resident groups, stable sorting under pressure, and automatic selection for UNION, GRAPH and subqueries.

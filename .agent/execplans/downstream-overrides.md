# Preserve RDF4J downstream overrides

Maintain this living plan per .agent/PLANS.md.

## Purpose / Big Picture

An extension compiled for RDF4J 6.1.0 should be able to cache a numeric or calendar value, supply its own literal factory and customize a cast. Verify that its methods still supply the actual results, while invalid literals still produce SPARQL errors and correctly typed numbers retain their precision.

## Progress

- [x] (2026-12-14 10:23Z) Check release and branch extension points.
- [x] (2026-12-14 10:30Z) Reproduce bypasses with focused tests.
- [x] (2026-12-14 10:39Z) Restore virtual calls and isolate helpers.
- [x] (2026-12-14 10:44Z) Check remaining factory and string optimizations.
- [x] (2026-12-14 10:49Z) Verify extension compatibility and measured performance.
- [x] (2026-12-14 10:53Z) Evaluate measured MemoryStore costs and recheck.
- [x] (2026-12-14 10:58Z) Publish and verify separate review scopes.
- [x] (2026-12-14) Hand off verified results and limitations.
- [x] Verify the independent LMDB change set.
- [x] Check the combined source and tests.

- [x] Isolate approved performance work from corrections.
- [x] Verify each independent branch with regressions.
- [x] Check normal and squash merge results.
- [ ] (in_progress) Publish and confirm both remote branches.

## Surprises & Discoveries

After the first push the focused evaluator run passed 220 of 222 tests. A recording factory still received a BigDecimal instead of a typed string in SECONDS. The generic test also needed a subgroup to express that FILTER should run before BIND. The native arithmetic compiler checks registered functions even inside nested arithmetic. Separate tests reproduced and verified the string optimizer’s integer constant handling for STRLEN and SUBSTR.

The 6.1.0 source uses integerValue for integer comparisons. The label shortcut in be1f4ad254 is in the 6.2.0-M2 milestone. NumericRangeComparisonTest deliberately supplied inconsistent labels and values to distinguish callbacks. Preserve that distinction with explicit observations of valid values, wide operands and invalid input.

A generic assertion failed in the original #6640 split at LmdbZeroFractionDateTimeTest line 216. With native evaluation disabled the registered MONTH accepted an extended year with a leading zero. The earlier matrix also included generic failures in cast, rounding and calendar cases. Separate generic expected results from native path checks.

## Decision Log

On 2026-12-14 the user prioritized independent review and allowed rare edge cases to land in #6643. Supersede the previous 16-file boundary. Keep LMDB, Turtle, Maven and the shared performance paths on #6640. Move generic behavior and its tests to #6643. Both start from origin/main at 7d99941763. Retain the immutable starting commits 47af33c9b5 and 2454f9be24 for comparing results.

On 2026-12-14 paired microbenchmarks showed that skipping primitive parsing for custom integer operands made MemoryStore comparisons slower. Keep the measured implementation. Preserve the supplied factory overload and the entire XML year range.

On 2026-12-14 the user requested an immediate commit and push during verification. Pushed f29ae05372 to the tracked hmottestad branch and plan follow-up commits on the same branch. Keep origin/main's calendar predicate cache keyed by literal identity, datatype and label. Each new key reads the calendar through its supplied getter.

On 2026-12-14 use the final 6.1.0 tag and jars for compatibility. Keep source precision for floats and unbounded integer ranges even where that corrects a historical getter selection. No new public extension contract. Keep native formats and range checks unchanged.

On 2026-12-14 a fixture compiled against 6.1.0 exposed five collisions when recompiled on the branch, including QueryEvaluationUtility.calendarOperand. Move shared helpers to final classes because an internal annotation alone cannot prevent a source collision. See logs/downstream-overrides/before-compile.log. The red selections reproduced one compiler failure, six LMDB failures and fourteen generic failures in initial-evidence.overrides.txt.

On 2026-12-14 the user requested that #6640 merge first and #6643 remain independently reviewable against main. Start from f939656f81, before the merge of the shared branch, and defer the independent changes to #6643. Keep Turtle buffering, Maven quick builds, numeric validation, integer comparisons, direct subtotal promotion and calendar accessor reuse on #6640.

The first split exposed dependencies in native delegation and in comparisons against the generic evaluator. Six LMDB consumers call QueryOperands, which needs NumericLexical and CalendarValues. Keep matching lexical checks, numeric rounding, casts and calendar handling where the parity tests require them. With the negative integer check deferred, the generic evaluator accepted true as a negative integer while the native evaluator correctly left the binding empty. Keep that check as well.

## Context and Orientation

The checkout starts at 058d5d8026 with a pending calendar fix. Compare git diff origin/main (7d99941763) and git show 6.1.0:<path>. Generic evaluation lives in core/queryalgebra/evaluation/src/main/java/org/eclipse/rdf4j/query/algebra/evaluation. A literal's label is its original text. Its typed getters can use cached conversions. LMDB native execution in core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation can also compute on packed database IDs without creating a literal.

## Plan of Work

First add recording test implementations under each module's src/test/java. Capture the failing callbacks before changing production. In util/QueryEvaluationUtility, QueryEvaluationUtil and MathUtil separate lexical checks from typed reads. Keep the original object for padded values and use normalized conversion only after the documented conversion failure for valid spelling. Route functions, comparisons, arithmetic, aggregates and effective Boolean value through those rules. Keep proven built-in fast paths. In function/xsd restore the original cast argument and dispatch validation and conversion at the historical hooks. Restore the supplied factory overloads for date parts and numeric results. Preserve timezone spelling and exact decimal results.

Move copying out of core/model-api/src/main/java/org/eclipse/rdf4j/model/base/AbstractLiteral.java into an internal CalendarValues utility. Update model, memory and evaluation consumers. Copy before modifying a calendar, including when constructing ValueComparator keys. Move new calendar and numeric helpers off QueryEvaluationUtility, Abs and Round into util/QueryOperands.java, a final internal class. In LMDB handle application constants through the original accessor, preserve custom strategy, registry and filter dispatch, and keep worker reader defaults safe.

## Concrete Steps

Run at repository root with JDK 25 or newer. Use mvnf's private workspace and retained logs for each selection. For example run

    python3 .codex/skills/mvnf/scripts/mvnf.py --workspace overrides --threads 12 --retain-logs NumericRangeComparisonTest

Start with smallest selections and repeat them on the patch. Run the copyright checker from scripts before formatting changed Java sources. Verify representative model, cast, numeric, calendar, aggregation and native routes. Compile a fixture with javac against the cached 6.1.0 artifacts, run those class files against the new build, then compile the original sources again. Compare matched Java Microbenchmark Harness (JMH) measurements using the same runtime and data.

## Validation and Acceptance

Require passing tests for an overridden integer getter on 17 and a wide integer, padded conversions, malformed ranges, custom factories, aliases and mixed providers, and native and generic query composition. Verify registered functions, compiled and interpreted kernels, and stable result spelling. Confirm original extension sources and binaries still work. Report measurable regressions and investigate them before handoff.

## Idempotence and Recovery

Reuse the named workspace serially. Keep the initial evidence and per-run logs. Retry failed selections after correcting the cause. Preserve existing calendar changes, prior artifacts and untracked files.

## Artifacts and Notes

Record first failures in initial-evidence.overrides.txt and keep workspace logs under .mvnf/workspaces/overrides. Leave broad suites to CI.

## Interfaces and Dependencies

Use existing Literal getters, ValueFactory overloads and protected cast methods. Shared implementation helpers spanning packages carry InternalUseOnly. Add no dependencies.

## Outcomes & Retrospective

The independent LMDB checkout passed 366 focused tests after the split. The first attempts exposed numeric and calendar differences, including the generic negative integer conversion and leap-second ordering. Keep the comparator and calendar snapshots together so ordering can reuse cached calendars without changing the RDF term. The remaining 16 files in #6643 cover DAY, HOURS, MINUTES, MONTH, other casts and their tests. A trial merge reproduced the original combined source and tests exactly.

In the independent workspace under .mvnf/workspaces/independent/logs, see 20261214T111212.143363Z-21211-bed74a25 for 160 LMDB tests, 20261214T111256.616539Z-21447-468e0bff for 139 evaluation tests and 20261214T111313.175739Z-21553-ddba1332 for 67 model API, model and MemoryStore tests. The separate extension and benchmark results below describe the combined implementation.

The corrected generic run passed all 222 selected tests plus 65 model and memory tests. The two string-filter constant tests failed before conversion was changed. See .mvnf/workspaces/overrides/logs/20261214T104225.499243Z-8228-0ba32c82/invocation.json and maven.log. The existing grouped test harness uses scripts/mvn-agent.py in the same workspace as mvnf. The LMDB verify log .mvnf/workspaces/overrides/logs/20261214T104454.531043Z-8876-30b584a1/verify.log recorded 67 passes. The standalone PR #6643 passed 293 cases including four GRAPH tests and two extra XML lexing cases, recorded in .mvnf/workspaces/shared-sparql-operands/logs/20261214T105716.356378Z-14693-a643911d/maven.log in the linked checkout. Verify both ordinary and squash merges of #6640 before #6643 using git merge-tree against the final commits.

In logs/downstream-overrides see verify-extensions.sh, compare-api.sh, jmh-summary.md and experiments/summary.md. The unchanged 6.1.0 extension ran and recompiled, and the API comparison passed across the five affected components. The predicate cache on main can reuse a validated calendar for repeat comparisons. TZ uses the accessor for validation and preserves original spelling. Precision changes include widening the source float, retaining negative zero and rounding decimal ties toward positive infinity. The alternative integer validator was slower, and year formatting showed no measurable benefit. Neither experiment was adopted.

Created 2026-12-14 to implement the agreed extension compatibility plan.

Revised 2026-12-14 after reproducing the source collisions and missed callbacks.

Updated 2026-12-14 to record the first push and additional coverage identified by verification.

Revised 2026-12-14 after the second evaluator run and separate string-filter reproductions.

Updated 2026-12-14 after pushing f939656f81. All 354 focused checks passed. The released source and binary checks passed on the five affected modules. Reverse-order benchmarks showed an extra 1.7 ns for MemoryStore integers and 2.8 ns for YEAR. Both measurements are relative to the checkout before the override changes.

Revised 2026-12-14 for the requested review split, explicit performance scope and final verification.

Revised 2026-12-14 to verify the independent LMDB-first merge order.

## Second split and verification

In core/queryalgebra/evaluation keep the optimized integer and subtotal paths and the internal operand utilities used by core/sail/lmdb. Move generic functions, casting, calendar ownership, sorting and error handling to the separate shared-sparql-operands checkout. Generic assertions exercise the supplied factories and disabled native engine there. In the LMDB checkout keep checks on actual native execution and handle invalid stored numeric operands at decoding or conversion. Keep the CONCAT decline cache in a separate commit.

Use python3 .codex/skills/mvnf/scripts/mvnf.py --workspace concat --threads 12 --retain-logs core/sail/lmdb -- -DskipITs -Dtest=LmdbNativeExactArithmeticTest,LmdbZeroFractionDateTimeTest for a focused check, then expand to the matrix and expression suites. Use the shared-sparql-operands workspace in the other checkout. Check git merge-base and git merge-tree --write-tree for both orders of parent construction (merge commit and squash of #6640 followed by #6643). Compare the merged core sources to the complete generic implementation. Push only fast-forward updates to the two existing branches.

Revised 2026-12-14 after permission to defer rare generic correctness changes to the independent follow-up PR.

The LMDB branch retains the character-sequence lexical scanner, typed operand helpers, integer comparison fast paths and subtotal promotion. Calendar comparisons and their normalization now live in a separate package-private class in the evaluator PR, leaving model and model-api untouched in the LMDB PR. The only changes to existing query evaluator production files in the LMDB PR are in MathUtil and QueryEvaluationUtil.

The native decoder and aggregate reader reject malformed numbers before falling back to generic arithmetic. Direct Boolean and negative-integer casts remain native. Test their results against explicit terms because the pre-fix generic evaluator gets nonzero doubles and Boolean-to-negative-integer conversion wrong. When a function is delegated, compare to the registered implementation. Check the stricter generic semantics separately in ScalarNumericOperandTest and ScalarAggregateOperandTest.

The independent LMDB checkout passed 364 tests across Turtle, query evaluation and LMDB. The final 152-test rerun also covered same-slot comparison of malformed numbers, NaN and negative zero. The separate compilation check passed all five nested CONCAT tests and 16 comparison compiler tests. The shared checkout passed 441 selected tests across the model, model API, query evaluator, MemoryStore and the LMDB calendar round trip.

Both simulated merge strategies yielded identical trees. The follow-up changes four model-api files, four model files, 50 query evaluation files and two MemoryStore files, with no additional LMDB changes. Check the published PR heads against the local commits after pushing.

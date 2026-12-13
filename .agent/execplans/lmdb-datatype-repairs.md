# Preserve typed values through SPARQL expressions

## Purpose / Big Picture

Correct shared datatype errors in RDF4J and keep packed LMDB values typed through evaluation. A filter over a packed float should not format and parse the value just to compare it. Lexical consumers must still see the original RDF term. The starting revision is b988d88811f49ab117bf0aa6ba24b1e9564cbccb. Format 8 certifies inline integer ranges at admission. The version number is the only format change. Transaction behavior stays unchanged.

## Progress

- [x] (2026-12-13 19:54Z) Build baseline and capture existing coverage.
- [x] (2026-12-13 19:57Z) Reproduce shared and native conversion errors.
- [x] (2026-12-13 20:00Z) Correct core casts and numeric functions.
- [x] (2026-12-13 20:12Z) Keep packed operands typed during evaluation.
- [x] (2026-12-13 20:18Z) Check lexical and packed operand parity.
- [x] (2026-12-13 20:23Z) Validate ranges before assigning inline IDs.
- [x] (2026-12-13 20:28Z) Skip redundant checks for certified inputs.
- [x] (2026-12-13 20:37Z) Restore compatible exact fractional seconds labels.
- [x] (2026-12-13 20:38Z) Verify kernel parity and resource costs.
- [x] (2026-12-13 20:40Z) Review changes and publish verified commits.

## Surprises & Discoveries

The stored float contains IEEE bits. The native decoder nevertheless formats and reparses its label to supply a double even when the expression only needs a float. The generic arithmetic and comparison code have distinct promotion paths. SPARQL numeric promotion requires using the float value in both arithmetic and comparison. Parity alone also concealed errors shared by both engines.

Before format 8 a packed ID certified the ability to reconstruct the original term. It could not prove all integer facets. An unsignedByte overflow or a positive negativeInteger could therefore reach an expression. Conversely, negative double zero fails the existing round-trip guard and remains a dictionary term. The low-level encoder alone is not a store fixture.

The direct cast range check and malformed-operand tests pass. A second review identified whitespace-padded lexical numbers as a separate case where the functions must validate a collapsed spelling while integer ROUND returns the original RDF term.

## Decision Log

- 2026-12-13, Codex. Establish independent expected values for Boolean casts, nonfinite conversions, negative ties, derived integers and fractional seconds. Apply shared logic in query evaluation, keeping native dispatch subject to pinned function and ownership checks.
- 2026-12-13, Codex. Preserve projection and RDF term identity. A dictionary term can contain significant original spelling that a canonical binary result cannot reproduce.

- 2026-12-13, Codex. Per user direction bump the current version to 8. Reject 7 through the existing version check. Leave the marker and bulk protocols alone. Keep format 2 readable and writable. Use the existing distinction between inline IDs and dictionary IDs, without consuming another bit.

## Outcomes & Retrospective

The initial offline root quick install succeeded on JDK 27. LmdbNativeExpressionSemanticsDivergenceTest ran 31 tests with zero failures, errors or skips. NumericFunctionBoundaryTest went from four failures to five passes, SecondsTest from one failure to two passes and RoundTest passed three cases. Commit ebd5e78788 contains those repairs. NumericCastTest found 28 failures and 9 errors in 58 cases. MathUtilTest and LmdbNativeFloatingNarrowingTest independently reproduced the incorrect promotion of 0.1f.

NumericCastTest now passes 61 cases. MathUtilTest#promotesTheFloatValueAndNotItsLexicalDigits passes. The forced IR matrix reproduced a decimal tie sum of 0 instead of 96, and each of three packed fractional-second spellings matched 0 instead of 32 rows. The first Boolean shape declined the parallel route, so the matrix uses a supported equivalent.

The 17-test LmdbNativeIrAggregateParityMatrixTest verified generic execution and both compiled and interpreted IR with one or two workers. The supported Boolean form uses sameTerm. Direct comparisons and cached worker filters now pass their zero-decode checks. Review found a further need for source validation, reproduced by NumericFunctionBoundaryTest#invalidNumericOperandsProduceAnExpressionError.

The final cast grammar passed 62 cast cases and both EBV checks. The packed IEEE arithmetic test reached zero row decodes and retained NaN and signed zero. A malformed integer previously escaped COALESCE as NumberFormatException. LmdbNativeExpressionSemanticsDivergenceTest#malformedNumbersCannotBecomeValidThroughNestedFunctions now passes with an absent expression binding and the requested fallback value.

The 33 expression divergence tests passed after the lexical repair. Commit abde9c00a0 includes the native changes. LmdbValidatedInlineNumbersTest failed in both modern modes before the range guard. The format 2 case passed.

The scoped version test failed three of five cases before the bump. The two format 2 controls passed. A subsequent incremental build retained the old Java constant in a test class, so verification uses a fresh clean install. A test-side BigDecimal measured two unnecessary precision probes before the query change.

The clean root build succeeded. The five targeted version cases and the 41-test compatibility class passed, including nonmutation on version 7 rejection. LmdbValidatedInlineNumbersTest passed all three configurations. The first grouped format selector passed 106 unit cases before an unintended integration phase was stopped. Subsequent grouped runs used -DskipITs.

LmdbNativeExactArithmeticTest#certifiedInputsSkipSourceChecksButNarrowingStillChecksTheTarget now observes zero source checks and one target check, with an error for 255 cast to xsd:byte.

The 106-case format group passed with integration tests disabled. Another 141 tests passed including the 17 IR cases. Two test classes found a constructor regression. Looking up the format while constructing the codec triggers nested Mockito calls in 22 cases. Defer the format read to an actual integer decode on a cache miss.

LmdbZeroFractionDateTimeTest reproduced four failures in 11 cases. SECONDS returned 0.000 in place of the established 0.0. Preserve the fractional part without rounding through binary arithmetic, remove insignificant terminal zeros and keep one fractional digit when the source included a fraction. Whole seconds without a fraction keep their integer spelling as decimals.

The constructor regression is fixed. The three affected classes passed 38 cases. An explicit fraction with zero value yields one decimal place, a whole second without a fraction stays whole, and trailing zeros are removed without losing significant digits. The SECONDS test first failed on 0.000, and the IR test reproduced the label mismatch in all five executions. Commit dcafe2a43e restores the labels, with 3 core tests, 17 IR tests and 11 store calendar tests passing.

For the format 8 integration, 452 tests in distinct selected classes or methods passed with zero failures, errors or skips. These include 41 compatibility cases, 106 version, fence, workspace and release fixture cases, 16 snapshot and rebuild cases, 20 datatype and comparison cases, 38 scope and memory cases, 3 generic seconds tests, 153 native expression and parity cases, and 75 storage tests. The matrix asserts the actual generated and interpreted routes and two workers for parallel execution. The format 2 release fixture was read, written and reopened. Cross-process historical binaries and full module suites were outside this run.

The final format 8 JARs matched for 544 paired generic and native observations and 953 additional string assertions. A fresh 589,824-statement store produced identical signatures on ten shapes in both orders. Relative to the saved pre-fusion samples, measured allocation for 65,536 rows fell from 13.743 MiB to 0.283–0.286 MiB for the compiled float filter, 13.747 MiB to 0.288–0.291 MiB for the interpreted float filter and 18.247 MiB to 0.305 MiB for the compiled decimal filter. These comparisons include the preceding typed-expression changes. They do not isolate the cost of the version bump. The string control varied from 29.088 to 37.752 ms against 33.154 ms previously. Integer STR was 11.036–11.755 ms against 11.712 ms. There is no general throughput claim and no historical executable was benchmarked again.

Commit 784c4aba15 contains the format 8 change. The remote branch matched this commit after push. Review checked admission, numeric cache promotion, typed operands, target validation and the ordinary and prepared startup paths. The compatibility marker and publication and workspace schemas are unchanged. Copyright, formatting and git diff --check passed. All 61 Java source checksums remained identical after the final formatter pass. The archived probe JARs and the tested JARs contained identical bytecode for all 2,988 LMDB and 1,061 evaluation classes.

## Context and Orientation

Start at core/queryalgebra/evaluation in the function/xsd, function/numeric and function/datetime packages. In core/sail/lmdb the evaluation package contains LmdbNativeValueCodec, the numeric helpers in LmdbNativeSlotResolver, LmdbNativeScalarExpressionCompiler and LmdbNativeFunctionLibrary. The compiler is shared by the serial, parallel, interpreted and generated paths.

The 6.1.0 and 5.3.2 release-tag trees contain the original MathUtil, BooleanCast, Round and Seconds behaviors. The Maven Central 6.1.0 sources JAR confirms the MathUtil double conversion. The published 6.2.0-M2 prerelease used format 7. The user excludes milestone compatibility. No nightly distribution was checked. Format 2 from 6.1.0 stays supported.

## Plan of Work

Write focused regressions first. Repair core conversions and functions, then consume binary operands directly in the native path. Verify observable labels separately from numeric results and expression errors. Check new IDs and reopened stores with ordered and zigzag encodings. Check allocations and actual kernel routes before publication.

## Concrete Steps

Run the root quick install described by AGENTS.md, then python3 .codex/skills/mvnf/scripts/mvnf.py --module MODULE --retain-logs SELECTOR one selection at a time. Preserve reports before each clean. Run scripts/checkCopyrightPresent.sh from scripts and the repository process-resources formatter, then git diff --check.

## Validation and Acceptance

Require an independent expected value for each repair. Compare the same expression on stored data and temporary operands, including nested functions and materialization. Check error recovery under COALESCE, noncanonical spellings, signed zero, large integer and decimal values, calendar precision and the selected IR routes.

## Idempotence and Recovery

Use fresh test stores. Only commit scoped files after verification. Keep unsupported inputs on existing evaluators and retain failure reports on retries. Do not retry old benchmark versions. Rebuild experimental version 7 stores from source data. Never relabel an old store as version 8.

## Artifacts and Notes

Local evidence is under logs/lmdb-datatype-repairs-20261213/runs with each selector, console, Surefire reports and exit code. The original baseline evidence is preserved in initial-evidence.txt. The run directories contain command.txt, verify.log and the archived Surefire reports. For grouped runs the command is python3 .codex/skills/mvnf/scripts/mvnf.py --retain-logs core/sail/lmdb -- -DskipITs -Dtest=SELECTION. The class and report index is logs/lmdb-datatype-repairs-20261213/final-selected-reports.tsv. The verification directory verified-203559 contains the two JARs, their SHA-256 file, per-case results and cost/results.tsv and cost-reverse/results.tsv. The allocation comparison reads the earlier logs/lmdb-datatype-cost-20261213/isolated/results.tsv. Each order used one new JVM, six warmups and five measured calls per shape.

## Interfaces and Dependencies

Reuse the current RDF4J functions, native decoded values and JDK arithmetic. New internal helpers on Abs, Round and QueryEvaluationUtility expose common promotion, rounding, lexical and operand validation rules across Java packages to the registered functions, cast evaluators and LMDB. They are annotated @InternalUseOnly. Format 8 adds no public API, encoding flag or ID bit. Share nontrivial expression policies across the two modules where necessary. No new external dependencies.

Revision 2026-12-13, Codex. Began the follow-up after the datatype boundary and cost investigations.

Revision 2026-12-13, Codex. Added validation at insertion and the requested version-only compatibility boundary.

Revision 2026-12-13, Codex. Completed the review and recorded format 8 compatibility, precision, kernel parity and allocation evidence.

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

- [x] (2026-12-13 20:44Z) Publish numeric and calendar regression checkpoint.
- [x] (2026-12-13 20:49Z) Reproduce remaining native and aggregate defects.
- [x] (2026-12-13 21:01Z) Validate arithmetic, comparisons and date conversions.
- [x] (2026-12-13 21:12Z) Preserve leap seconds and lexical identity.
- [x] (2026-12-13 21:12Z) Bind calendar comparisons in parallel kernels.
- [x] (2026-12-13 21:17Z) Preserve offset rollover for time comparisons.
- [x] (2026-12-13 21:21Z) Verify stored and temporary term parity.
- [x] (2026-12-13 21:22Z) Review changes and publish focused commits.

- [x] (2026-12-13 21:41Z) Reproduce remaining lexical conversions and lookups.
- [x] (2026-12-13 21:44Z) Validate stored numeric lexicals without decoding.
- [x] (2026-12-13 21:42Z) Preserve packed calendars and unsigned operands.
- [x] (2026-12-13 21:50Z) Accumulate packed numeric subtotals without literals.
- [x] (2026-12-13 21:47Z) Avoid textual conversion during casts and rebinding.
- [x] (2026-12-13 21:54Z) Read exact arithmetic operands from dictionary bytes.
- [x] (2026-12-13 21:54Z) Compare packed calendar fields without reparsing.
- [x] (2026-12-13 21:58Z) Preserve malformed metadata errors during verification.
- [x] (2026-12-13 22:01Z) Verify kernel parity and review measurements.
- [x] (2026-12-13 22:03Z) Reuse dictionary numbers across repeated consumers.
- [x] (2026-12-13 22:08Z) Preserve identity of comparison calendar constants.
- [x] (2026-12-13 22:14Z) Confirm affected routes and publish results.

- [x] (2026-12-13 22:20Z) Restore clean compilation of aggregate assertions.
- [x] (2026-12-13 22:25Z) Verify current import and recovery markers.
- [x] (2026-12-13 22:29Z) Validate pre-encoded bulk numeric object IDs.
- [x] (2026-12-13 22:34Z) Align format reporting and publication evidence.

## Surprises & Discoveries

The canonical IRI harness accepted a milestone jar and still described formats 2 and 7. The javac constant can disagree with the actual loaded writer. Locally cached 6.2.0-M2, M3 and M4 jars all report 7 and match their cached SHA-1 sidecars. Only M2 was checked against a local release tag. No publication claim is made for the other cached builds.

Both statement index inputs and both RDF-star index inputs accepted IDs for out-of-range integers. These streams bypass literal admission and the evaluator trusts the format 8 range guarantee.

The initial import marker still named v7 while the reset state carried 8. A foreign marker could authorize removal or be ignored alongside a current marker. javap also confirmed that incrementally compiled tests retained the inlined v7 filename after the constant changed.

The clean install at 2279ab2154 exposed four stale literal accesses in LmdbNativeMarginalAggregateStateTest. Incremental compilation in the typed evaluation follow-up had left this test uncompiled against the compact accumulator. The new format audit also found that the initial import still emitted a marker with the milestone generation's name.


A high-precision dateTime comparison took 48.94 ms before and 52.65 ms after the first integration in a separate check. The fallback rebuilt a fresh literal for the threshold. The shared calendar parser checks object identity and parsed it three times in three rows. A stored packed threshold also formatted twice for two high-precision inputs.

The matched 0d04978e5b run improved distinct high-precision decimal isNumeric from 21.46 to 12.10 ms for 32,768 inputs, but repeated wide-integer filter plus BIND rose from 41.13 to 47.56 ms on 65,536 rows. The byte path bypassed the decode bank, so two consumers of a stored exact term could parse its digits independently. The follow-up test verifies that later lexical access still recovers the original label.

A follow-up fixture deliberately paired a numeric ID with a date reference. At 215004 the outer tag alone gave a false positive. At 215137 both the raw and overlay tests passed after checking the record reference through the datatype IRI memo. The first occurrence may read metadata before subsequent calls require just the one lexical callback. The retained label is never replaced by the scratch representation.

The old MIN test expected a malformed integer to precede 2. The current generic comparator places valid numeric inputs first. The regression now checks both extrema against that comparator, including the encounter order guard.

The 21:39 UTC follow-up on 3808657b6b found that numeric lexical validation allocated 1,190,400 bytes for 128 checks and weighted packed subtotals requested lazy values. The initial arithmetic selection passed all ten tests, followed by a Spotless failure on a newly added aggregate test.

Review identified that normalizing xsd:time loses the date carry, even for ordinary times. The XML Schema time ordering uses an arbitrary common date. Confirm the XPath example 08:00:00+09:00 versus 17:00:00-06:00, plus leap seconds and unknown offsets.

The JDK can roll second 60 into the next minute when it normalizes different offsets for comparison. Check field extraction, both comparison entry points and ORDER BY together.

The wider 210409 LMDB selection caught an existing test deriving expectations from XMLGregorianCalendar for "00001-03-01". XML Schema prohibits the leading zero in a five-digit year. The same fixture also contains a real leap second, for which the blanket second=60 rejection is too strict under XML Schema 1.0. Preserve the literal and Java API values, and assert SPARQL results separately.

The 205851 calendar matrix exposed an independent error after fixing timezone validation. COUNT(YEAR(?v)) discarded years too large for an inline ID, while a comparison on the same YEAR result succeeded. A valid packed date still supplies its year directly, but a dictionary calendar can yield a wider integer. XMLGregorianCalendar can normalize invalid fields such as +01:60 instead of rejecting them. A numeric comparison that read each label twice also broke a callback-count test.

The follow-up at 95cd428df7 showed that validating conversions and inline admission left general arithmetic, comparisons and isNumeric with separate acceptance rules. Rounding a numerator before division can change a nonterminating quotient. Date casts dropped the eon of a large year.

The stored float contains IEEE bits. The native decoder nevertheless formats and reparses its label to supply a double even when the expression only needs a float. The generic arithmetic and comparison code have distinct promotion paths. SPARQL numeric promotion requires using the float value in both arithmetic and comparison. Parity alone also concealed errors shared by both engines.

Before format 8 a packed ID certified the ability to reconstruct the original term. It could not prove all integer facets. An unsignedByte overflow or a positive negativeInteger could therefore reach an expression. Conversely, negative double zero fails the existing round-trip guard and remains a dictionary term. The low-level encoder alone is not a store fixture.

The direct cast range check and malformed-operand tests pass. A second review identified whitespace-padded lexical numbers as a separate case where the functions must validate a collapsed spelling while integer ROUND returns the original RDF term.

## Decision Log

- 2026-12-13, Codex. Require the current and historical benchmark jars to report 8 and 6 respectively. Also verify the loaded writer against the compiled version before any output. Keep the isolated historical comparison independent of the current store policy. Retain format 7 only in negative checks and historical guidance.

- 2026-12-13, Codex. Use one primitive range validator for the normal codec and raw bulk objects, selecting biased or ZigZag decoding from the ID. Values.hasValidInlineIntegerRange is public with @InternalUseOnly solely because ValueStore is in the parent package. The format 2 codec is unchanged. The only packCanonicalNumber caller already checks the exact input before packing.

- 2026-12-13, Codex. Derive the incomplete marker from CURRENT_VERSION and refuse any foreign initial import marker before reset. The 6.2.0-M2 tag and cached milestone jar use 7. The supported 6.1.0 release uses 2. No nightly distribution was verified. Do not recover interrupted milestone imports as current ones.

- 2026-12-13, Codex. Read aggregate results through sumValue so the assertions keep the same expected integers for compact and promoted states. A clean reactor build must compile the entire LMDB test tree before selecting individual tests.

- 2026-12-13, Codex. Preserve a detached calendar literal for a lexical constant. For a packed constant in a cached filter wait for the first fallback in that worker. Keep the original ID for inline comparisons and worker rebinding. The existing eight-entry thread-local calendar cache may evict parsed operands.

- 2026-12-13, Codex. The repeat-read reproduction at 220149 justifies using the existing position-specific cache for exact dictionary numbers. Require inline ownership before reconstructing a label from a cached number. A dictionary lexical consumer upgrades the entry from the actual record.

- 2026-12-13, Codex. Use the existing numeric facets for the byte view and the generic evaluator. The new internal CharSequence overload crosses from LMDB into query evaluation. The internal canonical number encoder crosses from the native evaluator to the inline codecs and preserves the numeric ID mode. No persisted layout or API for applications changes.
- 2026-12-13, Codex. Accumulate exact coefficients using the existing group state. Check weight, rescaling and addition before committing, so promotion receives the prior subtotal plus the pending input exactly once.

- 2026-12-13, Codex. Measure each remaining conversion at the boundary where it occurs. Keep arbitrary precision and RDF lexical identity even when a compact representation is unavailable.

- 2026-12-13 21:17Z. Use signed minute differences for xsd:time to retain day carry without creating full calendar values. Compare seconds and arbitrary precision fractions at a timezone boundary. When only one timezone is known and the possible intervals overlap, propagate an expression error.

- 2026-12-13 21:13Z. Two new QueryEvaluationUtility methods have public visibility with @InternalUseOnly because their callers span packages. The LMDB codec and evaluator share isValidNumericLexical to check a collapsed numeric operand. Date-part functions, casts and comparators share parseCalendarOperand to validate the declared calendar shape before using fields. Neither method is intended as an external API.

- 2026-12-13 21:12Z. The 211039 leap-second matrix verified generic and serial evaluation but both parallel routes refused the expression. Allow a calendar constant to anchor a worker-bound comparison. Continue to use the generic comparison for calendar pairs. Preserve XML Schema 1.0 possible UTC leap positions for dateTime and time, excluding dateTimeStamp per XML Schema 1.1. Do not depend on a historical table.

- 2026-12-13 21:01Z. Use a shared validated calendar parser for the evaluator packages. Keep the existing XML Schema grammar and EBV contracts. Exact integer comparisons check facets using the parsed long where possible and validate wide labels before invoking the arbitrary-precision callbacks. Keep signed zero for IEEE operands and negative underflow, and promote an exact zero from its numeric value.

- 2026-12-13 20:55Z. Scope repairs to core and format 8 per user direction. Do not add version 2 guards or special tests. Existing readers continue to share ordinary validation. Merge calendar operand checks across functions, casts and comparisons after the new focused failures.

- 2026-12-13 20:44Z. Publish the failing core examples separately as requested. Apply shared operand validation before promotion and keep literal identity separate from its numeric interpretation. Exercise core and native execution with explicit results.

- 2026-12-13, Codex. Establish independent expected values for Boolean casts, nonfinite conversions, negative ties, derived integers and fractional seconds. Apply shared logic in query evaluation, keeping native dispatch subject to pinned function and ownership checks.
- 2026-12-13, Codex. Preserve projection and RDF term identity. A dictionary term can contain significant original spelling that a canonical binary result cannot reproduce.

- 2026-12-13, Codex. Per user direction bump the current version to 8. Reject 7 through the existing version check. Leave the marker and bulk protocols alone. Keep format 2 readable and writable. Use the existing distinction between inline IDs and dictionary IDs, without consuming another bit.

## Outcomes & Retrospective

The CLI check failed before the change and passed afterward. See cli-red.log, cli-review.log, milestones.log and packaged-review.log in logs/lmdb-format8-audit-20261213. Both runtime slots and the direct Java harness refused the milestone jar. No benchmark was run. Copyright, formatting, bash syntax and git diff --check passed. A clean compile caught a local-variable collision in the new harness guard, corrected before the successful serial module clean install. Combined verification at runs/20261213T223343.753462Z-core-sail-lmdb passed 233 tests across 18 classes with no failures, errors or skips. The final packaged jar rejected the archived v7 store without changing any of its eight files. Review covered current writers, import reset, metadata, bulk resume, prepared stores, query packing and the supported format 2 read/write/reopen path.

Four bulk rejection assertions failed at 222628 and passed at 222723. Extended boundary and workspace checks passed 77 cases at 222803. Adding explicit format 7 resolver and bulk constructor refusals and inline codec coverage passed 149 at 222902, with zero skips. No query-time validation or storage layout was added.

The marker reproducer at 222059 had five failures in ten cases. The same cases passed at 222139. After a stale test bytecode failure at 222204, a clean module install and the same eight-class selection at 222445 passed all 164 cases, including the 6.1.0 process checks. The archived format 7 fixture was rejected before opening storage and all eight copied files had unchanged SHA-256 hashes. See logs/lmdb-format8-audit-20261213/v7-rejection.log and m2-versions.log.

The format audit starts at 2279ab2154. The initial test compilation report and serial clean install are in logs/lmdb-format8-audit-20261213/initial-build.log and serial-build.log. The latter succeeded. LmdbNativeMarginalAggregateStateTest passed both methods at 221913. Each selector under logs/lmdb-format8-audit-20261213/runs has its exact command, Surefire reports, exit code, evidence.txt and verify.log.

The typed evaluation follow-up compares 3808657b6b with f94eee8292 on the same format 8 fixtures. The final focused selections passed 339 query evaluation tests and 337 LMDB tests with no failures, errors or skips. The 22 IR matrix cases and the 22 value overlay cases are included. The paired probes matched for 544 generic and native evaluations, 10 ordered signed-zero results and 953 string assertions. The JARs contained the tested class bytes for all 19 changed production sources. No store layout, transaction or commit path changed in this follow-up. The final copyright check, process-resources and git diff --check passed. Formatting left the tested sources unchanged.

All 45 prepared-query and execution-route comparisons matched their result signatures and paths. The nine common orders queries also matched between engines. Telemetry reported four workers for each forced parallel shape. The grouped sales join refused forced parallel IR on both builds during the initial check because the root could not be partitioned. The final measurement used serial IR for that join.

On 32,768 order lines, median elapsed time and total JVM allocation per query changed as follows. Packed dateTime comparison went from 21.43 to 5.87 ms and 27.72 to 0.30 MiB. YEAR over a date cast went from 29.83 to 12.07 ms and 44.79 to 7.03 MiB. Checking high-precision decimals with isNumeric went from 21.28 to 12.21 ms and 16.29 to 0.29 MiB. Packed integer SUM went from 11.14 to 5.03 ms and 13.04 to 0.15 MiB. The high-precision dateTime comparison went from 47.775 to 45.602 ms after the constant fix. Shared RDF4J decimal arithmetic went from 24.49 to 16.50 ms.

The pooled medians were sensitive to warmup and query order. A targeted follow-up on seven cases found changes between −4.8% and +2.3%. Native decimal arithmetic and the interpreted parallel inline decimal filter both measured +2.3%. The wide-integer filter with arithmetic changed from 38.69 to 38.50 ms and 55.44 to 52.88 MiB. The JVM compilation counter advanced during 90 of 100 timed sales checks. These short runs establish neither universal throughput gains nor a guarantee against small regressions. Cold disk reads, startup, loading, transactions and the full Sparqloscope suite were outside this follow-up.

The lexical record remains necessary for RDF spelling, dictionary floating-point arithmetic and high-precision calendar functions. Arithmetic on a dictionary integer or decimal beyond the 4 KiB scratch limit uses ordinary exact decoding. A large subtotal can promote to an arbitrary-precision number and require a literal. No allocation-free claim applies to whole queries.

LmdbNativeValueOverlayTest#storedArithmeticReusesNumbersWithoutChangingOriginalSpelling passed at 220306 and 220608 after the failure at 220149. It observes one dictionary read for repeated arithmetic, comparison and validation before a lexical consumer requests the original term, on raw and compressed records. The calendarFallbackRetainsTheComparisonConstant method went from three parses at 220246 to one at 220549. The cachedCalendarFormatsPackedConstantOnlyOnFallback method failed at 220718 and passed at 220806, with zero threshold formats for packed inputs and one across two fallback rows.

LmdbNativeValueOverlayTest#exactArithmeticAndComparisonsUseStoredDigits went from one failure at 214824 to green at 215414. A review then found that a malformed URI record could bypass the literal callback's error handling. LmdbNativeValueOverlayTest#malformedNumericDatatypeMetadataRemainsAnExpressionError reproduced BufferUnderflowException at 215704 and passed at 215738 after covering both records. Cancellation, deadlines and storage I/O remain independent signals. The 215625 rerun of storedNumericTestsReadLexicalBytes passed. The 215457 calendar query checked exact counts 64, 64, 32 and 96 with generic RDF4J and four IR paths, including the actual two workers on each parallel route.

The first integrated focused selections passed 339 core cases at 215535 and 334 LMDB cases at 215757 with zero failures, errors or skips. The initial LMDB run at 215552 had just the malformed metadata error. Exact mvnf commands, JUnit fragments and logs are in the respective command.txt, evidence.txt and verify.log files in logs/lmdb-typed-fusion-20261213/runs. The copyright check, repository process-resources formatting and git diff --check passed.

NativeSerialReducerCorrectnessTest#weightedPackedIntegersAndDecimalsAvoidLiteralLookup failed at 213742 and passed at 214900. The full class passed 14 cases at 214919, with 3 bounded, 3 malformed-input, 2 parallel DISTINCT and 4 generated kernel cases also green. The eight LmdbNativeZeroFractionDateTimeTest cases passed at 215052. The two-selector calendar comparison and cast follow-up checks include malformed custom dates and zero-offset conversion spelling.

At 214601 the eight selected core classes passed 125 tests including the allocation controls. The previous evaluator JAR reproduced an obsolete expectation of a thrown SUM error, corrected to require unbound SUM and AVG while COUNT succeeds. At 214704 both typed rebinding and validated cast tests passed. A review of dictionary-only arithmetic identified another opportunity to avoid creating a label for exact numbers.

At 214421 the raw and overlay numeric validity selector passed with one callback and zero codec decodes for each of 18 stored terms, under positive and negated filters on both representations. At 214505 both newly added LmdbNativeExactArithmeticTest cases for typed rebinding and validated source casts failed. Both packing entry points asked for a label and the cast delegated even for a valid source integer.

LmdbNativeExactArithmeticTest#packedCalendarsDeferFormattingUntilLexicalAccess+numericSlotsAvoidDecodingInlineExactTerms failed twice in the 214114 report and passed both assertions at 214205. Packed dates retain their bits until lexical access and adding one to the largest unsignedLong produces 18446744073709551616 with zero full term decodes. LmdbNativeValueOverlayTest#storedNumericTestsReadLexicalBytes failed at 214033 due to a full codec decode.

Follow-up evidence goes under logs/lmdb-typed-fusion-20261213/runs. Each selection retains its command, console, verify log and Surefire report. The initial offline JDK 27 build succeeded.

Final follow-up from 95cd428df7 through db04f5a6aa on 2026-12-13. The 44 Java sources passed the header check, offline formatter and git diff --check. All 611 selected tests passed with zero failures, errors or skips. The 211755 selector found no report, so it is excluded. The actual QueryEvaluationUtilityTest#unknownTimezonesRequireStrictSeparationAtTheFourteenHourBoundary run at 211957 executed and passed one test before the integrated checks. The final report directories under logs/lmdb-datatype-audit-20261213/runs each contain command.txt, verify.log and surefire-reports with the individual XML and text reports.

- 20261213T212014.987536Z-core-queryalgebra-evaluation. 328 tests, including all six comparison operators at the timezone boundaries, comparator transitivity, wide values, casts, functions and aggregate error isolation.
- 20261213T212031.767009Z-core-sail-lmdb. 275 tests, including the 21 IR parity tests and four aggregate error tests. Telemetry verified the four requested kernel routes. These tests include a valid census control, invalid census refusal and stored and temporary operands.
- 20261213T212104.486560Z-XMLDatatypeUtilTest. Eight model validator tests.

The archive logs/lmdb-datatype-audit-20261213/verified-212123 holds the final three JARs, checked SHA-256 digests, individual commands and output tables. The artifact-comparison.log summary includes 432 floating, 48 nested floating, 22 temporal, 11 Boolean, 15 rounding, six absolute-value and ten ordered signed-zero pairs. All 544 matched. The string probes passed 471 generic and 482 native assertions. No performance or full-suite claim follows from these focused runs.

The shared calendar fix was pushed as 514b2663a0, the scalar changes as f3b76b27ab and aggregate error isolation as db04f5a6aa. Existing format 2 handling can pick up shared operand validation. No format 2-specific fixes or storage changes were added in this follow-up. Existing XSD floating grammar remains in place, including the model's rejection of +INF.

QueryEvaluationUtilityTest#timeComparisonRetainsDayRolloverAcrossOffsets had eight failing assertions at 211521. LmdbNativeIrAggregateParityMatrixTest#timeOffsetsMatchEveryKernelRoute reported 192 defined comparisons and 64 equal times on all five routes. Both focused checks passed at 211649 and 211708 with 160 defined, 96 earlier and 32 equal. The preceding 211430 and 211447 selections passed 326 and 274 tests before this additional correction.

The unchanged LmdbNativeIrAggregateParityMatrixTest#leapSecondsMatchEveryKernelRoute passed at 2112. Across 192 inputs each route counted 96 leap seconds, 128 times before midnight and 64 at midnight. This includes an offset leap second with a fraction.

The three calendar regressions at 210552, 210608 and 210825 each failed one test. Repeating CalendarFunctionOperandTest#calendarFieldsKeepRealLeapSecondsAcrossTimezoneOffsets, LmdbZeroFractionDateTimeTest#ordinaryCalendarProjectionAndRetrievedValuesKeepTheirLexicalsAndMutableCopies and QueryEvaluationUtilityTest#leapSecondIsDistinctFromMidnightAcrossOffsets passed one each at 210958, 211018 and 210938. The latter also passes with indeterminate and ordered unzoned comparisons.

The 205910 core selection passed 274 tests and 205948 LMDB selection passed 208. XMLDatatypeUtilTest passed 8 tests. The separate 210053 IR calendar rerun confirmed all four kernel paths and generic execution agreed on 128 valid years, seconds, zone strings and dateTime casts, 96 offsets and 32 large years out of 224 rows. The mixed calendar and identity guard in QueryEvaluationUtilTest failed before the final correction and passed afterwards. Recheck the integrated code after formatting.

The matching six native operand tests passed at 205202 including 96/224 on every engine route. ValueComparatorTest and LmdbNativeExactArithmeticTest ordering and facet checks passed at 205143 and 205301. Core aggregate errors are isolated in all five cases at 205245. The two model validator tests and NumericCastTest digitless case passed before f2dadbeaff. Two new QueryEvaluationUtilTest cases failed at 205428, including a rejected valid twenty-digit year and accepted ill-typed calendar operands. Interrupted compiles during editing do not count as test runs.

The focused native tests archived at 204637 confirmed all five modes accepted 224 inputs for isNumeric and 192 for arithmetic and comparison, with just 96 valid inputs. GroupIteratorNumericDatatypeErrorTest threw five errors and LmdbNativeAggregateDatatypeErrorTest failed two cases. The generic comparator can form a cycle for 2, 10 and invalid "1a" as integers. Calendar/string changes in 59556f5972 passed all 27 focused checks.

Follow-up evidence in logs/lmdb-datatype-audit-20261213/runs includes the complete mvnf command in command.txt and the matching Surefire report for each selection. Initial LmdbNativeExpressionSemanticsDivergenceTest passed 33/33. At 42f4568371 the selected MathUtilTest cases produced two failures and one error, both selected QueryEvaluationUtilityTest cases failed, and CalendarAndStringCastBoundaryTest failed all four tests. No cases skipped.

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

For the follow-up from 3808657b6b, the two focused runs are in logs/lmdb-typed-fusion-20261213/runs/20261213T215535.924450Z-core-queryalgebra-evaluation and logs/lmdb-typed-fusion-20261213/runs/20261213T220824.269343Z-core-sail-lmdb. Each contains command.txt with the exact mvnf selection, evidence.txt, verify.log and the original Surefire reports. The measured JARs are under logs/lmdb-typed-fusion-20261213/verified-220928. The initial integration comparison is in logs/lmdb-typed-fusion-cost-20261213. The final comparison is in logs/lmdb-typed-fusion-final-20261213/report.md, with the raw samples, route telemetry, parity.log, engine-overlap.tsv and classes-checked.txt alongside it. Both comparisons used JDK 27 with -Xbatch, six active processors and a fixed 768 MiB heap. The two fresh JVMs per build ran in A-B-B-A order with the query sequence reversed in the second pair. Each measured five calls per query after three or four warmups. The controls and salescheck directories record the seven targeted follow-ups with 14 and 16 warmups respectively.

Local evidence is under logs/lmdb-datatype-repairs-20261213/runs with each selector, console, Surefire reports and exit code. The original baseline evidence is preserved in initial-evidence.txt. The run directories contain command.txt, verify.log and the archived Surefire reports. For grouped runs the command is python3 .codex/skills/mvnf/scripts/mvnf.py --retain-logs core/sail/lmdb -- -DskipITs -Dtest=SELECTION. The class and report index is logs/lmdb-datatype-repairs-20261213/final-selected-reports.tsv. The verification directory verified-203559 contains the two JARs, their SHA-256 file, per-case results and cost/results.tsv and cost-reverse/results.tsv. The allocation comparison reads the earlier logs/lmdb-datatype-cost-20261213/isolated/results.tsv. Each order used one new JVM, six warmups and five measured calls per shape.

## Interfaces and Dependencies

Reuse the current RDF4J functions, native decoded values and JDK arithmetic. New internal helpers on Abs, Round and QueryEvaluationUtility expose common promotion, rounding, lexical and operand validation rules across Java packages to the registered functions, cast evaluators and LMDB. They are annotated @InternalUseOnly. Format 8 adds no public API, encoding flag or ID bit. Share nontrivial expression policies across the two modules where necessary. No new external dependencies.

Revision 2026-12-13, Codex. Began the follow-up after the datatype boundary and cost investigations.

Revision 2026-12-13, Codex. Added validation at insertion and the requested version-only compatibility boundary.

Revision 2026-12-13, Codex. Completed the review and recorded format 8 compatibility, precision, kernel parity and allocation evidence.

Revision 2026-12-13 20:45Z. Reopened to cover operators and aggregates after the format 8 change.

Revision 2026-12-13 21:22Z, Codex. Completed the shared datatype and format 8 review. Added offset, leap-second and aggregate regressions, checked the 49 final Surefire XML reports and recorded the packaged results.

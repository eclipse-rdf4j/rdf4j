# Keep LMDB numeric work proportional to its precision

This living ExecPlan follows `.agent/PLANS.md` and `PLANS.md` at RDF4J revision `9690d88f2958bd26fc747ef3f56e23ae672ac264`.

## Purpose / Big Picture

An LMDB query such as `SELECT (SUM(?n) AS ?sum) WHERE { ?s <urn:p> ?n }` can add small stored integers without reconstructing RDF literals. Filtering or projecting arithmetic can read numbers from inline identifiers and skip unneeded conversions. The result must retain the same precision, datatype, observable spelling, error behavior and multiplicity for large and small inputs.

## Progress

- [x] (2026-12-13 19:12Z) Verify initial expression behavior and build.
- [x] (2026-12-13 19:16Z) Establish independent numeric work count controls.
- [x] (2026-12-13 19:16Z) Avoid redundant floating point parsing.
- [x] (2026-12-13 19:21Z) Reuse exact arithmetic and inline payloads.
- [x] (2026-12-13 19:25Z) Reuse repeated inline operands within budget.
- [x] (2026-12-13 19:25Z) Accumulate proven integer inputs without literals.
- [x] (2026-12-13 19:29Z) Keep fitting scaled decimal subtotals unboxed.
- [x] (2026-12-13 19:36Z) Verify integrated execution and review changes.

## Surprises & Discoveries

Integer addition, subtraction and multiplication explicitly convert each scale-zero BigDecimal to BigInteger. An inline decimal already carries a signed coefficient and scale, the digits and number of places after the decimal point. Reconstructing it via BigInteger is unnecessary. A float rounded first to double can still need the original text at a rounding midpoint. Generic arithmetic uses the double parsed from the stored label in mixed operations. Comparing a float to a double uses float precision for the float operand.

The ordered integer test alone missed both older zigzag payloads and unsigned byte IDs in ordered stores. An inline decimal contains a signed coefficient and a scale, allowing exact addition after checked scale alignment.

Review of fc514aa11e found that a repeated inline operand such as ?v + ?v can reconstruct a compact decimal twice when neither access requests a label. The new test checks reuse with both a warm decoded input and an initially cold slot.

A numeric subtotal must distinguish an empty group, integer zero and decimal zero at the input scale. Scale alignment itself can overflow before the addition, even if each operand individually fits.

## Decision Log

On 2026-12-13 Codex chose to keep exact scalar arithmetic in the JDK BigDecimal implementation. It already widens when its compact integer representation cannot hold the result. Keep the generic division algorithm and configured repeating scale. Use a checked integer subtotal for aggregate hooks, promoting only the affected group. Only decode inline bits when the current source owns the ID. Keep existing treatment of synthetic IDs, signed zero and unproven cases.

On 2026-12-13 Codex extended the inlined aggregate proof to both integer encodings and planned a separate check for decimals. Use the same subtotal storage and promote on scale or arithmetic overflow.

On 2026-12-13 Codex chose to publish either an immutable number or a full decoded term into the same atomic slot. No new cache capacity is assigned. The full decoder can derive the canonical label from the exact number only for eligible store IDs.

On 2026-12-13 Codex kept the existing per-group array sizes. The byte previously used for errors also records a compact subtotal and its scale. A long holds either that subtotal or the retained charge for an exact literal. A promoted group keeps its literal until finalization.

## Outcomes & Retrospective

On 2026-12-13 the original three arithmetic operations made six BigInteger conversions and the numeric slot performed one complete decode. The original aggregate hook requested lazy values. The floating test first observed a second parse of an ordinary value, then all three checks passed in c42950f0f7, including signed underflow and overflow ties.

All four scalar checks passed in fc514aa11e. Add, subtract and multiply performed zero operand conversions and inline terms used zero full decodes. A high unsigned long and temporary IDs followed the normal resolution path.

In fe51f73c75 the repeated-operand test first found different objects for 123456789, then passed with one slot per position bank, forced collisions and a disabled-cache control. The first integration check with 384 mixed integers and decimals passed on all four IR routes.

The two integer encodings first failed on extra lazy lookups, then passed in 83b3b6a94e with no retained charge for the fitting groups. The 11 hook memory, 4 Boolean sum and 45 kernel aggregate checks passed.

The scaled decimal test failed on unnecessary lazy value resolution, then passed in a6c5800f2a. All 12 memory and hook tests passed. The 384-row matrix passed again for both exact 384.0000 and 11520000000000001152 totals with forced generated and interpreted serial and parallel IR execution.

On revision a6c5800f2a the four forced routes were also observed directly in the forked test JVM. In both SUM and AVG, all 320 decimal and 64 integer contributions in the mixed fixture took the compact path. For the large-integer fixture both serial routes accepted 256 weighted inputs compactly and 128 through the exact path. The first 64 of those 128 triggered the promotion. Parallel workers accepted all 384 compactly and merged to the same wide result. The Boolean cast SUM accepted all 384 inputs compactly in every case. These are represented rows, not method call counts. The trace covered the query evaluation only and ended before telemetry collection.

The packaged LMDB JAR with SHA-256 `3634101258b58ddab3830a399e74fc158a417e0f9d15383b856bb784e0f9ca86` matched generic evaluation in 544 paired outcomes. These included ten signed-zero rows and six matching NumberFormatException outcomes when converting float or double NaN or infinity to an integer. Those exceptions remain shared behavior. A separate 471 generic and 482 native string and binary assertions passed. These probes compare engines and do not certify every registered function against a specification.

The initial offline quick install succeeded and the 31 original expression tests passed. The final run on JDK 27 passed 160 tests in 11 classes with zero failures, errors or skips. All 2,984 LMDB class files in the final build matched those in the probe JAR byte for byte. The copyright, formatting and diff checks passed. Review found no unresolved correctness issue in the changed code. These checks measure work avoided and result parity. No throughput or latency measurements were made.

| Final mvnf selector | Tests |
| --- | ---: |
| `LmdbNativeExactArithmeticTest` | 5 |
| `LmdbNativeFloatingNarrowingTest` | 3 |
| `LmdbNativeExpressionSemanticsDivergenceTest` | 31 |
| `LmdbNativeIrAggregateParityMatrixTest` | 12 |
| `LmdbNativeKernelHooksMemoryTest` | 12 |
| `LmdbNativeKernelAggregateTest` | 45 |
| `LmdbNativeBooleanIntegerSumTest` | 4 |
| `LmdbNativeValueCodecConcurrencyTest` | 1 |
| `LmdbNativeValueCodecPositionTest` | 3 |
| `LmdbNativeScalarPlanTest` | 28 |
| `LmdbNativeComparisonCompilerTest` | 16 |

## Context and Orientation

Start at the RDF4J repository root. The production directory is `core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/evaluation` and the test directory is `core/sail/lmdb/src/test/java/org/eclipse/rdf4j/sail/lmdb/evaluation`. A slot is a row column. A slot's authority distinguishes a store ID from a temporary query result. Inline IDs carry complete values. The intermediate representation (IR) has generated and interpreted execution paths sharing numeric hooks, with separate partials on parallel workers.

## Plan of Work

In LmdbNativeValueCodec.java and LmdbNativeSlotResolver.java, skip redundant float parsing only when rounding is determined. Test the two sides of ties and the overflow and underflow transitions. In the same files and LmdbNativeScalarExpressionCompiler.java, use the integer scale invariant and consume eligible exact inline operands without constructing a label. Preserve the complete operand for operations that return it unchanged. In LmdbNativeKernelHooks.java, keep ordinary and weighted SUM and AVG exact, validating group growth, memory accounting, type errors and merging. Exercise the shared paths through the existing forced IR matrix and compare public query results.

## Concrete Steps

Run on JDK 25 or newer, sequentially from the repository root. Start with the offline root quick install using `mvn -B -ntp -Dmaven.compiler.showWarnings=false -T 1C -o -Dmaven.repo.local=.m2_repo -Pquick clean install`. Preserve the previous initial evidence, then run the selectors individually.

    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/sail/lmdb --retain-logs LmdbNativeExpressionSemanticsDivergenceTest
    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/sail/lmdb --retain-logs LmdbNativeFloatingNarrowingTest
    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/sail/lmdb --retain-logs LmdbNativeExactArithmeticTest
    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/sail/lmdb --retain-logs LmdbNativeKernelHooksMemoryTest
    python3 .codex/skills/mvnf/scripts/mvnf.py --module core/sail/lmdb --retain-logs LmdbNativeIrAggregateParityMatrixTest

The repeated scalar probe uses `LmdbNativeExactArithmeticTest#repeatedOperandsShareTheBoundedCodecEntryAndRespectFullDecodes`. The two focused hook selectors are `LmdbNativeKernelHooksMemoryTest#inlineIntegerSumsAndAveragesAvoidLiteralLookupAndRetention` and `LmdbNativeKernelHooksMemoryTest#compactDecimalSumsAlignScalesAndPromoteOnlyOnOverflow`. Run the same mvnf command with `LmdbNativeIrAggregateParityMatrixTest#compactAndWidenedAggregatesMatchEveryKernelRoute` for the integrated case. Before the final class selections run `(cd scripts && ./checkCopyrightPresent.sh)`, `mvn -o -Dmaven.repo.local=.m2_repo -q -T 2C process-resources` and `git diff --check`. Keep the `-q` option confined to formatting.

## Validation and Acceptance

A newly added path assertion must distinguish the original work before an implementation change. Recheck the same selection and require zero skipped proofs. Include values outside long range, midpoint neighbors, weighted overflow, decimal promotion and an unowned ID. Check forced serial and parallel IR paths using their telemetry, and include controls that use the existing fallback. Review the differential tests for exact labels, types and absent bindings. Run the repository copyright check, formatting and `git diff --check`.

## Idempotence and Recovery

Use fresh temporary stores and the same focused selector after correcting a build or test failure. Never replay a partially accumulated group. The original exact algorithm consumes the prior subtotal and the current contribution once on overflow. Preserve the read snapshot, query memory ledger, previous reports and unrelated changes.

## Artifacts and Notes

Store commands, Surefire excerpts and full verify logs under `logs/lmdb-numeric-fast-20261213/runs/` with per-run directories. Preserve `initial-evidence.txt`, the install log and `logs/mvnf/`. Use the exit status and the actual Surefire result together.

In that local evidence directory `selected-tests.tsv` identifies the Surefire report for each class and `verification-summary.txt` contains the class file comparison. The packaged probes live under `verified-192841/`, and `actual-jar.log` records the comparison counts. The local `kernel-proof/NumericTrace.java` observer used the JDK debugger interface with Surefire on loopback. The entry and exit of the forced evaluation delimited the counts. Breakpoints at compact success, overflow and ordinary literal resolution recorded the weights from the method arguments. `kernel-proof/observations.log` contains generated and interpreted call stacks and `kernel-proof/weights.tsv` separates the 24 fixture, route and output combinations. The debug run had one passing method and is excluded from the class totals.

## Interfaces and Dependencies

Keep helpers package-private or private. Use existing ValueIds, Values, BigDecimal and the query's native authority and memory ledger. Keep external APIs, persisted IDs, registry functions, costs and query configuration unchanged.

Revision 2026-12-13 by Codex. Recorded precision constraints, baseline and focused verification procedure.

Revision 2026-12-13 by Codex. Added the repeated-operand check after review, recorded compact decimal alignment and overflow, and verified real kernel paths and packaged behavior.

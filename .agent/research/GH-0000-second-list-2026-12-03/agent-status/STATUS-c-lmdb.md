# Agent c status (core/sail/lmdb)

## LmdbPhysicalReadCompositionTest.skewedCompositionVisitsEachNativeLeafOnlyLinearly (2 cases) - defect, FIXED
Root cause: LmdbPhysicalReadComposition.union walked each leaf's planeOccurrences() twice (once in summary(), once
via default frontierPlaneMask() in combinedPlaneMask), so 2 inspections per leaf where the test (and the "linear"
contract) allows 1 at compose time.
Change: core/sail/lmdb/src/main/java/org/eclipse/rdf4j/sail/lmdb/LmdbPhysicalReadComposition.java - union now
inspects each input once (new Inspected record: pair + mask from the same occurrence list).
Evidence: red in lb-c* baseline, green in c-run4 (and neighbours LmdbFrontierReadOwnershipContractTest etc. in c-run5: only the 2 baseline reds remain).

## LmdbPhysicalFallbackFrameAuthorityTest (31 cases) - outdated test, FIXED
One cause: line 312 asserted getPrefixFactors().isEmpty(). Commit 1f5ad11c98 (2026-12-03) changed
LmdbPackedCostModel.physicalFallback (~line 4854) on purpose to pass materializePrefix(..).factors() so that
LmdbPrefixEvidenceResolver.withValueDomainBounds can bound distinct join values; the context still declares
withPrefixFactorsDescribeCurrentRows(false) (asserted two lines earlier). Roadmap text in the commit explains it.
All other assertions of the class (distinct NaN, finite values empty, no mapped evidence query, costs) still hold.
Test change: LmdbPhysicalFallbackFrameAuthorityTest.java ~line 312: now asserts factors non-empty and all
BindingSetAssignment (the pre-filter source relations, never the filtered prefix).
Evidence: c-run2/c-run1 red 31, c-run4 green.

## LmdbPhysicalLearningKeyStabilityTest.collectionPreparationsShareAllLearningKeys - outdated test, FIXED
The test data has no rdf:first/rest; the optimizer (statistics READY) folds the query to EmptySet (explain tree =
QueryRoot/Projection/EmptySet), so no learning key and no parser-generated names exist. Test now adds a 2-element
list and rebuilds statistics before planning (helper addCollection). Evidence: c-run3 red with EmptySet dump, c-run4 green.

## LmdbPhysicalLearningKeyStabilityTest 5 golden-digest tests - UNDECIDED
(identitiesWithoutInternalNamesStayByteIdentical, join/optional/group/existsFilter ...Pinned/StayByteIdentical)
Facts: only the LOGICAL digests differ. For PLAIN the physical (edc09acd...) and event (a4e76ba9...) digests still
equal the goldens (c-run2 xml "KEYSTAB golden ..." line). Logical digest now 9f42861c..., golden 53ea818c....
Logical bytes = logicalKey + applicability (bucket "input:..|range:..|guarantee:<EvidenceGuarantee>", binding-shape
and correlation fingerprints). The digest is deterministic (same in baseline run lb-c5 and mine). The test file was
added in one commit (fd73d98706, 2026-11-17) so there is no earlier green evidence. Candidate movers since then
(touch evidence guarantee / learning session): 437fd596ea, cf6a651658, f99b95547f; LmdbMappedFrontierLearningSession
logical part was not changed by 437 except the exact-rows branch. I could not bisect with the allowed tooling, so I
cannot show that the new logical bytes are the right ones. Proposal: owner decides whether guarantee/range in the
logical applicability bucket is meant to move; if yes re-pin goldens (print lines are in the test output
"KEYSTAB pin <label> Golden[...]" and "KEYSTAB golden logical=...").

## LmdbPairedDomainWitnessFixtureCompatibilityTest (8 cases) - outdated test, UNDECIDED (needs owner decision)
The captured fixtures are LmdbStore format 6 (test asserts getVersion()=="6"). PreparedBulkStore.supportsPreparedFormat
(PreparedBulkStore.java:295) accepts only CANONICAL_IRI_VERSION (7); commit 75753ac897 (2026-10-29) "reject
unreleased format 6", and LmdbCanonicalIriFormatPolicyTest (green) asserts format 6 is unsupported and its
fixtures cannot be opened. The test (de7d35f97b, 2026-10-24) predates it. PreparedBulkStore.read therefore returns
null by design (line 91 assert). The fixtures come from a real old writer jar and cannot be regenerated here, so
the test cannot be rewritten to format 7 without that writer. Options: (a) re-capture format-7 fixtures from an
equivalent writer, (b) turn the test into "format-6 incomplete-authority fixtures are rejected" (read()==null and
open throws), (c) retire it. Not done: product decision.

## Run summary
c-run4: 92 tests, 13 red = 5 golden + 8 fixture (all undecided above). c-run5 (neighbours of changed class): 66 tests,
2 red, both in lb.fail baseline. Temporary debug prints removed.

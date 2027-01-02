# Full Truthy HTTP results with a format-8 checkpoint

Run 776 completed all **492 scored HTTP requests** over 7,919,157,949 statements.
The 105 upstream queries took **52.039 s** on their first pass, down 31.4% from run 758.
Their warm median sum rose 5.9% to **15.061 s**. The 18 RDF4J extension queries took
2.1% longer on the first pass and 6.5% longer warm. The format-8 reader restored a
smaller set of posting lists, and some searches lost useful access paths.

[Upstream timings](upstream105.tsv) · [Extension timings](extension18.tsv) ·
[Passes and distributions](totals.tsv) · [Paired differences](comparisons.tsv) ·
[Response checks](proofs.tsv)

## Scored requests

| Suite | Phase | 758 sum (ms) | 776 sum (ms) | Faster in 776 | 776 mean (ms) | Geometric mean (ms) | p95 (ms) | p99 (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Upstream 105 | First | 75890.359245 | 52038.624659 | 67 | 495.606 | 36.818 | 586.979 | 11736.810 |
| Upstream 105 | Warm | 14217.771878 | 15061.108836 | 39 | 143.439 | 14.699 | 304.683 | 3858.113 |
| RDF4J 18 | First | 19902.956833 | 20315.163001 | 7 | 1128.620 | 119.265 | 8553.112 | 8553.112 |
| RDF4J 18 | Warm | 1851.190665 | 1972.325252 | 4 | 109.574 | 41.176 | 343.559 | 343.559 |

For each query we used its first execution and the median of three subsequent
executions. Each distribution gives one observation per query. Percentiles use
nearest rank, so p95 and p99 both select the slowest of 18 queries. The 105-query
repeat passes in 776 took 18.348, 15.041 and 14.139 s. The warm sum uses individual
query medians and can differ from all three pass totals.

Two first-pass changes account for 13.716 s of the 23.852 s upstream reduction.
The blank-node count fell from 7443.633 to 381.458 ms and the large-result
two-way EXISTS query fell from 7017.403 to 363.733 ms. On the extension,
the unordered `helmet` SELECT rose from 401.297 to 449.117 ms on first use
and from 142.587 to 173.944 ms warm.

For every corresponding request in 758 and 776 the recorded query digest,
response digest and row count agreed. We rechecked 480 archived response
bodies for 776. For 12 large exports the receipts preserve byte counts and
digests only. These checks establish agreement under the benchmark policy.
They cannot independently establish SPARQL correctness.

## Startup and coverage

Both servers required the original checkpoint, its posting companion and
the restored reverse projection. Each reported zero primary scan visits,
zero replay bytes and no posting extension. Both restored 6,938,192 lexical
pages. The incoming predicate census shows a difference in coverage.

| Measurement | 758, format 7 | 776, format 8 |
|---|---:|---:|
| Launch to verified HTTP readiness (ms) | 279993.888791 | 80489.789334 |
| Shared account at publication (bytes) | 68888956604 | 37642111934 |
| Lexical bytes reported at restore | 47228013484 | 15981168814 |
| Incoming predicates with regular postings | 10 | 6 |
| Incoming predicates with compact postings | 6629 | 4083 |
| Predicates classified as restore-absent | 3197 | 5747 |
| Missing blocks across distinct posting owners | 0 | 38 |
| Incomplete buckets reported | 0 | 0 |
| Search heap admission refusals during build | 0 | 66792 |
| Search shared-budget refusals during build | 0 | 0 |
| Longer-anchor sampling threshold out of 65536 | 3252 | 2783 |

The 38 missing blocks belong to owners 6 and 21, with 2 and 36 respectively.
The label owner reported zero missing blocks. A block can still lack an
individual posting slot. During both the format-8 build and its independent
reopen, the standalone probe declined all four folded streams for `hel`,
`elm`, `lme` and `met`. The broader `helmet` search could still offer
28,235 candidate IDs. The format-7 build used by 758 offered all four
individual streams and 8,592 candidates for the full needle. Both builds
found 8,457 matching IDs and 8,740 bindings. The counters from 776 do not
give a total for all missing slots or identify exactly when these four
streams became unavailable. Allocation refusals count attempts.

The original format-8 builder reported a full refund. Its supervisor lost
process observation before verifying exit, so the original exit status
remains unknown. A separate recovery checked the clean transaction and
file digests and reopened the checkpoint before HTTP testing. This report
covers the completed scoring and diagnostic stages. It does not certify
the final HTTP service shutdown or completion of the later extra panel.

## Requests outside the score

Both runs began with six [ordered searches](ordered.tsv) for `helmet` and a
separate telemetry request. The first POST went from 7102.762 to 549.672 ms.
The median of the five repeats went from 156.350 to 157.230 ms. This query
orders by the item string and limits output to 65,536 rows. It precedes
the unordered search in the timed suite.

The [diagnostic panel](diagnostics.tsv) followed both suites. Run 776 verified
36 POSTs over twelve queries and twelve later telemetry GETs. Run 758 tried
four POSTs and timed out on one. The order and deadlines differ.

* The label search for `1A2B3C` timed out after 180288.649458 ms in 758.
  Run 776 returned zero rows in 348.708833 ms, then 162.594542 and 152.750958 ms.
  The timeout supplies neither a result count nor a basis for a speed ratio.
  There is no independent exhaustive oracle for this needle.
* The ordered title search for `"The` returned the same 13,257-row bag.
  The initial request rose from 118586.046042 to 177182.159041 ms. Repeats
  in 776 took 249.218458 and 89.4685 ms. Its title predicate had 49,049,583
  literal IDs and no installed postings on the format-8 reopen.
* The lowercase search for `i̇stanbuł` returned zero rows. Initial time rose
  from 1214.533625 to 69151.9955 ms. Repeats took 46050.615458 and
  42134.899542 ms.

A later extra search for `universit of` returned HTTP 503 after 180055.831208 ms.
That response is incomplete. An earlier execution in run 706 returned two rows.
Neither observation enters the scored or twelve-query tables.

## Configuration and limits

The store used format 10 and SPOC/POSC indexes. Checkpoint versions refer
to the derived adjacency files. Use the [same import](../../format-10-load.md#reproduction)
and [HTTP scoring procedure](../checkpoint-24dc978f/http.md#validation-and-reproduction),
preceded by the ordered requests above. Run all four upstream passes before
the four extension passes. Use serial requests, HTTP/1.1 connection reuse,
a 300-second server deadline for scored requests and no result caching.
Measure until the final response body read.

Both services used 16 visible processors, a 24 GiB heap, a 90 GiB shared
adjacency limit and an explicit 25% mapped-page charge. They enabled Janino,
native lexical storage and Unicode postings and disabled the kernel interpreter
and dedicated digit postings. The charge controls admission. It cannot predict
physical residency. Earlier reads, concurrent work, differing access paths and
uncontrolled filesystem cache state limit interpretation. These are individual
observations on different builds and readers. They do not isolate the format
change or establish a cold-start speedup.

Run 758 used build `a62ce91919c1d47dd2d4f9468c318b9fccb728f3` and reader
`ac0f4726b7bf2760cfd9fe09ae44969b81bdcc01`. Run 776 used an uncommitted
candidate based on `8226e9a0b36a71835e4be0535b3d54dffe2940e6`. Checking out
that base alone cannot reproduce the measured binary.

| Artifact | SHA-256 |
|---|---|
| 758 server JAR | `06c245c95a1fb15e3ad7902339d4cf607781123548223cfe962913d356b95b70` |
| 776 source manifest | `2f71b506a2fc7dd84c8faa7b9ed7d92b20d87add250bf750e249de228b50eea4` |
| 776 production patch | `06053badb3e368795187e263a00fc075a3ac956227cbb63a5afe7d6fee2eea58` |
| 776 server JAR | `f1f55ec5a411dbac7b34a2056423c17986f9480c42a7eda6fe6a568045d2a526` |

# Sharing successor sets in Truthy substring postings

**Keep direct four-grams as the reference.** Sharing exact successor sets across three-scalar prefixes saved 22,460 encoded bytes (6.44%). At half the reference budget, it admitted one more 512-rank block on P214. That single block explains all 97,937 avoided candidate checks. At full coverage, sharing improved the directory-walk estimate but increased work when outer keys were already decoded. This offline experiment measures encoded bytes and logical work. It gives no JVM memory, physical I/O or latency result.

| Layout | Full bytes | Candidates at half | Candidates at matched ceiling | Full inner bytes | Full bytes with walk |
|---|---:|---:|---:|---:|---:|
| Direct four-grams | 349,019 | 748,994 | 3,347 | 11,220 | 363,509 |
| Shared successors | 326,559 | 651,057 | 3,347 | 40,174 | 336,578 |
| Shared with position masks | 367,487 | 945,193 | 285,180 | 42,038 | 338,874 |
| Direct five-grams | 418,871 | 945,193 | 454,827 | 9,475 | 449,122 |

The matched ceiling is the full direct four-gram encoding for each predicate. Half rounds down per predicate. Full gives each layout enough space to cover every rank. The simulator admits complete blocks in hash order until the next exceeds the allowance. The first block requires an eight-byte header and four bytes per block in the domain. Every unfunded rank remains a candidate. Zero budget required all 1,141,248 query-rank checks. The simulator builds alternatives before admission and charges only the encoded image.

Each prefix owns sorted successor columns. Up to 127 profitable successor sets share one-byte references per block. Equal columns can share a payload. Four-bit masks retain all start positions modulo four for alignment checks. Reverse postings recover shorter windows down to three scalars, including isolated triples. Inner bytes cover consumed rank lists, masks, local headers and referenced set encodings. Walk totals add a modeled four-byte offset and front-coded key and length bytes scanned from a preselected 32-key restart, skipping payloads. This excludes fence selection and assumes no reuse across probes.

## Sample and verification

In the [1% whole-subject archive](sample-cache/README.md), skip 8 MiB, index lines starting in the next 64 MiB and draw external probes from the remaining complete lines through 96 MiB. The clustered slice can split subjects. Keep the lowest deterministic hashes of literal text and language within each predicate. The 5,944 ranks comprise 2,048 labels in 223 languages, P646 (2,048), P214 (888), P244 (571) and P528 (389). P528 is a smaller supplemental control. Actual retained weights were all one.

For each predicate draw 32 distinct central windows at each of three, four and seven Unicode scalars from indexed terms and again from later spellings absent from that index. Windows can overlap between groups. All fully funded layouts returned exactly 3,347 candidates for 960 requests, including 1,301 matches on the 480 external requests. Every budget preserved the full case-sensitive substring oracle after residual verification.

## Reproduce

From this directory, run the [standard-library script](contextual_postings.py) with Python 3.11 or newer. The first command checks hashes, [240 aggregate rows](contextual-postings.tsv), [input and query receipts](contextual-postings.jsonl), and generated controls for repeated successors, Unicode, multiplicity, refusal and unknown ranks. The second optionally replays the pinned private gzip and compares all rows and cohort hashes. It checks the full compressed digest and manifest before reading the bounded slice in memory. Use direct paths without symlinks. The manifest defaults to `one-sample.json` beside the gzip.

```sh
python3 -I -S -B contextual_postings.py
python3 -I -S -B contextual_postings.py --gzip "$SAMPLE" --manifest "$MANIFEST"
```

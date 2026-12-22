# 200,000-statement transactions with the default LMDB maps

This follow-up starts with **10 MiB for both maps**, rather than the roomy maps from the earlier Docker run. The sequence uses one fresh repository: add/prepare/abort, add a disjoint batch/commit, and add a third disjoint batch/prepare/abort. All three batches contain 200,000 distinct short-IRI statements. It checks the exact remaining quads during the run and after reopening.

## Result

Native Linux, Corretto 25.0.5.1+2, 768 MiB G1 heap, four active processors, `spoc,posc`, `forceSync=false`, lock tracking off. Six serial JVM forks in release / original / candidate / candidate / original / release order; three warmups and five scored cycles per fork. All 30 scored reopen checks passed. Medians in milliseconds:

| Operation | RDF4J 6.1.0 | Original experiment (`e66ac965`) | Relaxed value estimate |
| --- | ---: | ---: | ---: |
| First prepare only | 0.244 | 45.400 | 2.075 |
| First add + prepare + abort | 41.114 | 80.170 | 37.216 |
| Second add + commit | 752.933 | 516.141 | 532.884 |
| Last add + prepare + abort | 39.202 | 37.307 | 38.325 |
| Whole cycle | 840.732 | 653.313 | 610.292 |

The change reduced first prepare by about 95% from the original experiment; prepare itself remains slower than 6.1.0. All three full transaction legs and the whole cycle met the 15% median target versus 6.1.0 on this fixture. The commit and final abort legs did not get faster versus the original experiment. These are cloud Linux measurements, not Docker measurements or a claim about general write throughput.

An untimed diagnostic observed one triple resize, one value resize and zero statement replays for each experiment build. Neither map grew during the first prepare/rollback. The post-commit triple map was 86.15 MiB in all three experiment builds. Merely removing the two advisory gates still gave a 12.41 GiB virtual value map, comparable to the original's 12.27 GiB. Using the ordinary buffered-write forecast for sampled SERIALIZABLE statements instead reduced that to 928.47 MiB. All three used 37.94 MiB of value-map pages at the observation point. Virtual capacity is not physical allocation or RSS.

The focused Maven gate passed **177 tests**, with no failures or skips. It includes a pinned triple reader through value-only growth, snapshot value lifetime, real and injected capacity/replay paths, and the small-map sampling and outlier regressions.

## Scope and recovery

The old prefix sampler required free map headroom for twice the large-record budget and twice the resulting forecast. The latter could count an extrapolated structural reservation for a fresh dictionary. The new path is still scoped to one frozen, large add-only generation with an exact deduplicated count and no metadata changes. The numeric value forecast can now request pre-growth on a small map. An oversized row in the sampled prefix uses the original full traversal rather than projecting the outlier across the whole batch. The exact triple count, triple-map sizing, native write reservations, and generation-bound abort/replay checks are unchanged.

A separate stress case used 8,192 unique statements with 768 distinct Unicode labels of roughly 144 KiB each at the end, a 64 MiB triple map, and a 10 MiB value map. The sample missed the expensive suffix. The candidate recovered via **two** certified statement replays, grew only the value map, and reopened with every expected quad; the original forecast avoided those replays at the cost of a larger value map. This is a correctness witness and a performance trade-off, not evidence that prefix sampling eliminates replay on skewed data.

A separate design would pre-intern complete insert-only dictionary batches, checkpoint before exhausting native capacity, retain stable IDs, and keep the authoritative quad transaction atomic. That would move large lexical values out of statement replay but would still need exact native value capacity, ID lifetime protection, crash/reopen and pinned-reader tests. The frozen path explicitly prohibits those dictionary checkpoints today. This patch does not change that rule.

## Reproduce

Use `scripts/lmdb-200k-transaction/Sequence.java` with `-DtripleMiB=10 -DvalueMiB=10 -Xms768m -Xmx768m -XX:+UseG1GC -XX:ActiveProcessorCount=4`, arguments `3 5`, and each verified version's own runtime libraries. Exclude `WARM` rows. The branch README explains the scoring and the separate CPU-time JFR run.

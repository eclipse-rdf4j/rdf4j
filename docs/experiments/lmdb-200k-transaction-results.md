# LMDB 200,000-statement transaction results

The fork candidate code is `cf837d6807a89a6d06608b5700df217a35e6cbad` on HASMAC-AS main `48c161c6188cfedc40784f8f838a09930c4e4075`. [Harness](../../scripts/lmdb-200k-transaction/README.md). Compare released RDF4J 6.1.0 with the candidate on an empty LMDB store per sequence. See the harness for Java, G1, map sizes, isolation, and synchronization configuration.

## Native cloud Linux (not Docker)

Four independent JVMs per build in ABBA + BAAB order; each has three warmup and five measured sequences. All 40 exact reopen oracles passed. Results time the same API operations, excluding fixture term construction and validation.

| Step | 6.1.0 median | Candidate median | Elapsed change |
| --- | ---: | ---: | ---: |
| Stage, prepare, rollback on empty store | 32.370 ms | 34.920 ms | +7.88% |
| Stage and commit | 681.457 ms | 477.923 ms | −29.87% |
| Stage, prepare, rollback on populated store | 37.665 ms | 36.859 ms | −2.14% |
| Complete sequence | 751.495 ms | 563.599 ms | −25.00% |

Every paired fork was 18.04–29.22% faster in total. The first rollback's p90 was 65.934 ms versus 42.991 ms, so the improvement does not eliminate tail latency. With both initial maps configured to 512 MiB (one four-sample fork per build), the whole sequence was +1.75% and first rollback remained slower from the full growth projection. The primary comparison had ample map headroom and lock tracking off.

Separate JFR used CPU-time sampling with a requested 1 ms interval and allocation recording disabled. Actual cloud timer periods were predominantly 4 ms. The three optimizations reduce staging hash-map work, advisory sizing traversals, and low-hit writer memo traffic. Exact dictionary lookup, native capacity controls and replay semantics remain in place.

The exact combined source passed 345 focused tests, including model, shared Sail, LMDB growth/replay/cache, and NativeStore overflow. This was not a full RDF4J test run.

## Independent GitHub Actions Docker confirmation

[Successful Docker run](https://github.com/HASMAC-AS/rdf4j/actions/runs/49623009973) at `47ec205f91dc2169b2a9941c2eb2f29e119bc0ac`, containing the exact three candidate changes above. Two JVMs per build (ABBA), three warmups plus five measured sequences each; all 20 measured sequences passed exact reopen validation.

| Step | 6.1.0 median | Candidate median | Elapsed change |
| --- | ---: | ---: | ---: |
| Stage, prepare, rollback on empty store | 51.771 ms | 55.396 ms | +7.00% |
| Stage and commit | 827.365 ms | 586.228 ms | −29.15% |
| Stage, prepare, rollback on populated store | 51.973 ms | 56.310 ms | +8.34% |
| Complete sequence | 932.409 ms | 698.836 ms | −25.05% |

Docker JFR used CPU-time sampling only. The exact 1.00 ms period accounted for 6,781/7,298 (6.1.0) and 4,399/4,465 (candidate) recorded CPU samples. Both recordings had zero allocation samples. These are independent hosted-runner measurements; compare versions within the same environment.

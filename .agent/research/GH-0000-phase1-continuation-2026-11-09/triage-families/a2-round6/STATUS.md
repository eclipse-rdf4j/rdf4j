Mon Nov 16 15:05:38 CET 2026 round6 start
Mon Nov 16 15:06:18 CET 2026 scratch probes R6RawProbeTest/R6ServiceProbeTest written to a2 and a2b
Mon Nov 16 15:09:44 CET 2026 probes ran both copies: only GRAPH ... FILTER(?member = :red) bodies (also OPTIONAL{GRAPH}) differ: S0 OK, S1 forced irKernel* declined (no fusion opportunity); 108 query outcomes otherwise identical
Mon Nov 16 15:10:10 CET 2026 per-site switch R6Old added to a2b (sites bgp144,bgp162,sealed183,prim113,prim121); not yet compiled
Mon Nov 16 15:12:52 CET 2026 chain-sw restarted with outputs preserved (none, all, bgp162, sealed183, bgp144, prim113+121)
Mon Nov 16 15:18:23 CET 2026 switch results: [3]/[4]/[73]/[74] restored by bgp162 alone; [23]/[24] bindsDelta 1->0 with prim113+121 (and all); running prim113 / prim121 split
Mon Nov 16 15:19:59 CET 2026 fusion-print runs: S0 shows whole GRAPH join compiled natively as 2-scan MultiJoin (fusion ok); S1 run + bgp162 run started
Mon Nov 16 15:26:05 CET 2026 round6 done; probes+switches removed; clean compile proof clean-S0/S1.log; diff -rq: a2 only TupleExprsTest, a2b TupleExprs+TupleExprsTest

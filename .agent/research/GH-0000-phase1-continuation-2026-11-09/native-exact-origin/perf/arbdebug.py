import sys
p=sys.argv[1]; mode=sys.argv[2]
s=open(p).read()
a='''			return LmdbStatementAccessArbiter.choose(adjacencyLow, adjacencyHigh, lmdbLow, lmdbHigh,
					Math.max(0D, adjacencyMean - adjacencyRadius), adjacencyMean + adjacencyRadius,
					Math.max(0D, lmdbMean - lmdbRadius), lmdbMean + lmdbRadius, true);
'''
b='''			Source zzChosen = LmdbStatementAccessArbiter.choose(adjacencyLow, adjacencyHigh, lmdbLow, lmdbHigh,
					Math.max(0D, adjacencyMean - adjacencyRadius), adjacencyMean + adjacencyRadius,
					Math.max(0D, lmdbMean - lmdbRadius), lmdbMean + lmdbRadius, true);
			if (adjacencyKey % 8 == TRAVERSAL_ROOT && zzDebug++ < 4000 && (zzDebug % 5 == 0 || zzChosen == Source.LMDB)) {
				System.err.println("ZZARB key=" + adjacencyKey + "/" + lmdbKey + " n=" + completions[adjacencyKey] + "/"
						+ completions[lmdbKey] + " rate=" + mean(adjacencyKey) + "/" + mean(lmdbKey) + " work="
						+ adjacencyWork + "/" + lmdbWork + " adj=" + (adjacencyMean - adjacencyRadius) + ".."
						+ (adjacencyMean + adjacencyRadius) + " lmdb=" + (lmdbMean - lmdbRadius) + ".."
						+ (lmdbMean + lmdbRadius) + " est=" + adjacencyLow + ".." + adjacencyHigh + "/" + lmdbLow + ".."
						+ lmdbHigh + " -> " + zzChosen);
			}
			return zzChosen;
'''
if mode=='on':
    assert a in s; s=s.replace(a,b)
    c="		private final long[] regimes = new long[EVIDENCE_SLOTS];\n"
    assert c in s; s=s.replace(c,c+"		private long zzDebug;\n")
else:
    assert b in s; s=s.replace(b,a); s=s.replace("		private long zzDebug;\n","")
open(p,'w').write(s)

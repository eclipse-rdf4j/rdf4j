import sys,collections
# usage: proftree.py <collapsed> [min-pct] : inclusive % of the test thread per rdf4j frame, ordered by first depth (call-tree flavour)
incl=collections.Counter(); depth={}; total=0
minpct=float(sys.argv[2]) if len(sys.argv)>2 else 2.0
for l in open(sys.argv[1]):
    l=l.rstrip(); i=l.rfind(' ')
    if i<0 or 'ZzPerfCensusTest.run' not in l: continue
    n=int(l[i+1:]); st=l[:i].split(';'); k=[j for j,f in enumerate(st) if 'ZzPerfCensusTest.run' in f][0]
    st=st[k:]; total+=n
    seen=set()
    for d,f in enumerate(st):
        if 'rdf4j' not in f or f in seen: continue
        seen.add(f); incl[f]+=n; depth[f]=min(depth.get(f,999),d)
print("test-thread samples",total)
for f,n in sorted(incl.items(), key=lambda x:(depth[x[0]],-x[1])):
    p=100.0*n/total
    if p>=minpct: print("%5.1f%% d%-3d %s"%(p,depth[f],f.replace('org/eclipse/rdf4j/','')[-100:]))

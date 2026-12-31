import sys,collections
# usage: profsub.py <collapsed> <root-needle> [min-pct-of-root] [maxlines]: inclusive samples below the first frame matching needle (test thread)
incl=collections.Counter(); depth={}; total=0; allrun=0
needle=sys.argv[2]; minpct=float(sys.argv[3]) if len(sys.argv)>3 else 3.0; maxl=int(sys.argv[4]) if len(sys.argv)>4 else 60
for l in open(sys.argv[1]):
    l=l.rstrip(); i=l.rfind(' ')
    if i<0 or 'ZzPerfCensusTest.run' not in l: continue
    n=int(l[i+1:]); st=l[:i].split(';'); allrun+=n
    ks=[j for j,f in enumerate(st) if needle in f]
    if not ks: continue
    st=st[ks[0]:]; total+=n; seen=set()
    for d,f in enumerate(st):
        if f in seen: continue
        seen.add(f); incl[f]+=n; depth[f]=min(depth.get(f,999),d)
print("root samples",total,"of test thread",allrun)
out=0
for f,n in sorted(incl.items(), key=lambda x:-x[1]):
    p=100.0*n/total
    if p>=minpct and out<maxl:
        print("%6d %5.1f%% d%-3d %s"%(n,p,depth[f],f.replace('org/eclipse/rdf4j/','')[-105:])); out+=1

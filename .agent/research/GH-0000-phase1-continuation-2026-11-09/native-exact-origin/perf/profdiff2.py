import sys,collections
# usage: profdiff2.py <now.collapsed> <base.collapsed> [n] : test-thread only; self-time and inclusive deltas for rdf4j/java frames
def load(p):
    incl=collections.Counter(); self_=collections.Counter(); total=0
    for l in open(p):
        l=l.rstrip(); i=l.rfind(' ')
        if i<0 or 'ZzPerfCensusTest.run' not in l: continue
        n=int(l[i+1:]); st=l[:i].split(';')
        k=[j for j,f in enumerate(st) if 'ZzPerfCensusTest.run' in f][0]; st=[short(x) for x in st[k:]]
        total+=n; self_[st[-1]]+=n
        for f in set(st): incl[f]+=n
    return incl,self_,total
def short(f):
    f=f.replace('org/eclipse/rdf4j/','')
    import re
    f=re.sub(r'\$\$Lambda\.0x[0-9a-f]+','$$L',f)
    return f[-90:]
a,sa,ta=load(sys.argv[1]); b,sb,tb=load(sys.argv[2]); n=int(sys.argv[3]) if len(sys.argv)>3 else 30
print("test-thread samples now",ta,"base",tb,"delta",ta-tb)
print("-- self deltas (now, base, delta)")
for k in sorted(set(sa)|set(sb),key=lambda k:-(sa[k]-sb[k]))[:n]: print("%7d %7d %+7d  %s"%(sa[k],sb[k],sa[k]-sb[k],k))
print("-- self decreases")
for k in sorted(set(sa)|set(sb),key=lambda k:(sa[k]-sb[k]))[:10]: print("%7d %7d %+7d  %s"%(sa[k],sb[k],sa[k]-sb[k],k))
print("-- inclusive deltas")
for k in sorted(set(a)|set(b),key=lambda k:-(a[k]-b[k]))[:n+15]: print("%7d %7d %+7d  %s"%(a[k],b[k],a[k]-b[k],k))

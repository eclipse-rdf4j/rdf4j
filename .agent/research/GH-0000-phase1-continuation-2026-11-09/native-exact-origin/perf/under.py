import sys,collections,re
# usage: under.py <collapsed> <frame-substring> [n]  -- inclusive samples per frame (lmdb/rdf4j only) below the first matching frame, with depth
p,sub=sys.argv[1],sys.argv[2]; n=int(sys.argv[3]) if len(sys.argv)>3 else 30
inc=collections.Counter(); dep={}
def short(x): return re.sub(r'\$\$Lambda\.0x[0-9a-f]+','$$L',x.split('/')[-1])[-70:]
for l in open(p):
    l=l.rstrip(); i=l.rfind(' '); c=int(l[i+1:]); st=l[:i].split(';')
    for j,f in enumerate(st):
        if sub in f:
            seen=set()
            for d,x in enumerate(st[j:]):
                if 'rdf4j' not in x: continue
                s=short(x)
                if s in seen: continue
                seen.add(s); inc[s]+=c; dep[s]=min(dep.get(s,99),d)
            break
for k,v in sorted(inc.items(), key=lambda kv:(-kv[1]))[:n]: print("%6d d%-2d %s"%(v,dep[k],k))

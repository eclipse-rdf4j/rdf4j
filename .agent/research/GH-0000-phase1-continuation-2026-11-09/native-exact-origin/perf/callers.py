import sys,collections,re
# usage: callers.py <collapsed> <frame-substring> [depth]
p,sub=sys.argv[1],sys.argv[2]; d=int(sys.argv[3]) if len(sys.argv)>3 else 4
c=collections.Counter()
for l in open(p):
    l=l.rstrip(); i=l.rfind(' ')
    if i<0 or 'ZzPerfCensusTest.run' not in l: continue
    n=int(l[i+1:]); st=l[:i].split(';')
    for j,f in enumerate(st):
        if sub in f:
            c[' <- '.join(re.sub(r'\$\$Lambda\.0x[0-9a-f]+','$$L',x.replace('org/eclipse/rdf4j/sail/lmdb/evaluation/','').replace('org/eclipse/rdf4j/',''))[-55:] for x in reversed(st[max(0,j-d):j+1]))]+=n
            break
for k,v in c.most_common(7): print("%6d %s"%(v,k))

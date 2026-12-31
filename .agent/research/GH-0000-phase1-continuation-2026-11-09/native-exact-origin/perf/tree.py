import sys,collections,re
# usage: tree.py <collapsed> <frame-substring> [levels]  -- inclusive samples of the subtree under the first matching frame
p,sub=sys.argv[1],sys.argv[2]; lv=int(sys.argv[3]) if len(sys.argv)>3 else 3
t=collections.Counter()
def short(x): return re.sub(r'\$\$Lambda\.0x[0-9a-f]+','$$L',x.split('/')[-1])[-60:]
for l in open(p):
    l=l.rstrip(); i=l.rfind(' ')
    if 'ZzPerfCensusTest.run' not in l: continue
    n=int(l[i+1:]); st=l[:i].split(';')
    for j,f in enumerate(st):
        if sub in f:
            for d in range(1,lv+1):
                if j+d<=len(st): t[tuple(short(x) for x in st[j:j+d+1])]+=n if j+d<len(st) else 0
            for d in range(0,lv+1):
                if j+d==len(st)-1: t[tuple(short(x) for x in st[j:j+d+1])+('SELF',)]+=n
            break
for k,v in sorted(t.items()):
    if v>=120: print("%6d %s%s"%(v,'  '*(len(k)-2),k[-1]))

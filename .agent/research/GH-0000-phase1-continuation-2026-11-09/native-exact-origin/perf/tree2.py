import sys,collections,re
# usage: tree2.py <collapsed> <frame-substring> [levels] [min]  -- like tree.py, any thread
p,sub=sys.argv[1],sys.argv[2]; lv=int(sys.argv[3]) if len(sys.argv)>3 else 3; mn=int(sys.argv[4]) if len(sys.argv)>4 else 40
t=collections.Counter()
def short(x): return re.sub(r'\$\$Lambda\.0x[0-9a-f]+','$$L',x.split('/')[-1])[-62:]
for l in open(p):
    l=l.rstrip(); i=l.rfind(' '); n=int(l[i+1:]); st=l[:i].split(';')
    for j,f in enumerate(st):
        if sub in f:
            for d in range(0,lv+1):
                if j+d<len(st): t[tuple(short(x) for x in st[j:j+d+1])]+=n
            break
for k,v in sorted(t.items(), key=lambda kv:(kv[0][:-1], -kv[1])):
    if v>=mn: print("%6d %s%s"%(v,'  '*(len(k)-1),k[-1]))

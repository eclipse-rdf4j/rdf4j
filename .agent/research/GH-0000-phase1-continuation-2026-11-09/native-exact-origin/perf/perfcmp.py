import sys
def load(p):
    d={}
    for l in open(p).read().splitlines()[1:]:
        f=l.split('\t')
        if len(f)>=7: d[f[0]]=f
    return d
a=load(sys.argv[1]); b=load(sys.argv[2])
print("%-22s %8s %8s %6s %8s  %-28s %s"%("query","base_ms","now_ms","ratio","rows","route(now)","paths(now) || paths(base)"))
for k in b:
    x=a.get(k); y=b[k]
    bm=float(x[3]) if x else float('nan'); nm=float(y[3])
    r=nm/bm if x and bm>0 else float('nan')
    flag=' <<' if r>1.15 else (' ++' if r<0.87 else '')
    rows=y[1]+('' if not x or x[1]==y[1] else '!='+x[1])
    print("%-22s %8.1f %8.1f %6.2f %8s  %-28s %s || %s%s"%(k,bm,nm,r,rows,y[5][:28],y[6][:60],(x[6][:50] if x else ''),flag))

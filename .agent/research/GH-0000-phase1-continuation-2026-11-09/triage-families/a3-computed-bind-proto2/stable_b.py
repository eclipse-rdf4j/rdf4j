import sys,json,collections
sys.path.insert(0,'.')
import cmp_b
flips=json.load(open('flips.json'))
red=lambda v:v not in (None,'SKIP')
runs={c:[cmp_b.load(c,'F_r%d'%n)[0] for n in range(1,9)] for c in ('triage-a3','triage-a3-q0')}
def counts(copy,k):
    present=[d[k] for d in runs[copy] if k in d]
    return sum(red(v) for v in present),len(present)
out={'g2r':[],'r2g':[]}
for kind in ('g2r','r2g'):
    for k,msg in flips[kind]:
        k=tuple(k)
        r0,n0=counts('triage-a3',k); r1,n1=counts('triage-a3-q0',k)
        if kind=='g2r': stable=(n0==8 and n1==8 and r0==0 and r1>=6)
        else:
            # red->green stable at 2/2 both: R0 red in 2/2 (first two runs), R1 green in 2/2
            f0=[red(d[k]) for d in runs['triage-a3'][:2] if k in d]; f1=[red(d[k]) for d in runs['triage-a3-q0'][:2] if k in d]
            stable=(len(f0)==2 and len(f1)==2 and all(f0) and not any(f1))
        out[kind].append((k,stable,'R0 red %d/%d'%(r0,n0),'R1 red %d/%d'%(r1,n1)))
for kind in out:
    print(kind,'candidates',len(out[kind]),'stable',sum(1 for r in out[kind] if r[1]))
    agg=collections.Counter()
    for k,s,a,b in out[kind]:
        if k[0]=='NativeSealedComputedBindProjectionTest':
            agg[(s,a,b)]+=1
        else: print('  ','STABLE' if s else 'flaky ',k[0],k[1][:60],a,b)
    for (s,a,b),n in agg.items(): print('   NativeSealedComputedBindProjectionTest cases',n,'STABLE' if s else 'not stable',a,b)

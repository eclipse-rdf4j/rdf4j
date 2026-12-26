import sys,re
f=sys.argv[1]
want=sys.argv[2] if len(sys.argv)>2 else None
cur=None; segs=[]
for line in open(f,errors='replace'):
    if not line.startswith('R15 '): continue
    m=re.match(r'R15 t=(\d+) thread=(\S+) (.*)',line.rstrip())
    if not m: continue
    t,th,msg=int(m[1]),m[2],m[3]
    if msg.startswith('MARK START'):
        cur=[msg[11:],t,[]]; segs.append(cur); continue
    if cur is not None:
        cur[2].append((t,th,msg))
    if msg.startswith('MARK END') and cur: cur=None
for name,t0,ev in segs:
    if want and want not in name: continue
    print('==',name)
    for t,th,msg in ev:
        k=msg.split(' ')[0]
        if msg.startswith(('DOMAIN','POST-READY','TripleStore.Map','LmdbUtil.Map')) or k in('COMMIT','VS-BEGIN'):
            s=msg.split(':: ')[0][:170] if msg.startswith('DOMAIN') else msg.split('\n')[0][:150]
            print('  +%4d %-34s %s'%(t-t0,th[:34],s))

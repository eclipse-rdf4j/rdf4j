import sys, glob, os, xml.etree.ElementTree as ET
# usage: cmpcases.py <baseline-dir> <new-dir> [class-substring...]  -> per testcase status diff
def load(d):
    out={}
    for f in glob.glob(os.path.join(d,'TEST-*.xml')):
        try: root=ET.parse(f).getroot()
        except Exception: continue
        for tc in root.iter('testcase'):
            st='ok'
            for ch in tc:
                if ch.tag in('failure','error'): st='RED'
                elif ch.tag=='skipped': st='skip'
            key=(tc.get('classname','').split('.')[-1], tc.get('name'))
            if out.get(key)!='RED': out[key]=st
    return out
a=load(sys.argv[1]); b=load(sys.argv[2])
cls=set(k[0] for k in b)
g2r=[k for k in b if b[k]=='RED' and a.get(k)=='ok']
r2g=[k for k in b if b[k]=='ok' and a.get(k)=='RED']
new=[k for k in b if k not in a and b[k]=='RED']
print("classes",len(cls),"cases",len(b),"red now",sum(1 for k in b if b[k]=='RED'),"red base(same cases)",sum(1 for k in b if a.get(k)=='RED'))
print("green->red",len(g2r)); [print("  G2R",k[0],k[1][:150]) for k in sorted(g2r)[:60]]
print("red->green",len(r2g)); 
from collections import Counter
for c,n in Counter(k[0] for k in r2g).most_common(40): print("  R2G",c,n)
print("new red (not in base)",len(new)); [print("  NEW",k[0],k[1][:150]) for k in sorted(new)[:30]]

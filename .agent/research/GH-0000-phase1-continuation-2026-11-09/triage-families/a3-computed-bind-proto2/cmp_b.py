import glob,sys,collections,json
import xml.etree.ElementTree as ET
E='/private/tmp/rdf4j-phase1-continue-20261109-2OK1vQjv/triage-families/a3/computed-bind-proto2'
def load(copy,pattern='pb_*'):
    d={}; classes=set()
    for f in sorted(glob.glob('%s/res_%s_%s/TEST-*.xml'%(E,copy,pattern))):
        try: r=ET.parse(f).getroot()
        except Exception: continue
        classes.add(r.get('name').split('.')[-1])
        for tc in r.iter('testcase'):
            k=(tc.get('classname').split('.')[-1],tc.get('name'))
            if tc.find('skipped') is not None: d[k]='SKIP'; continue
            e=tc.find('failure') if tc.find('failure') is not None else tc.find('error')
            d[k]=None if e is None else ((e.get('message') or e.text or '').strip().splitlines() or [''])[0][:240]
    return d,classes
if __name__=='__main__':
    q0,c0=load('triage-a3'); q1,c1=load('triage-a3-q0')  # q0 = R0 (baseline, triage-a3), q1 = R1 (prototype, triage-a3-q0)
    listed=set(open(E+'/all_classes.txt').read().split())
    keys=set(q0)&set(q1)
    red=lambda v:v not in (None,'SKIP')
    g2r=sorted(k for k in keys if q0[k] is None and red(q1[k]))
    r2g=sorted(k for k in keys if red(q0[k]) and q1[k] is None)
    print('classes listed',len(listed),'with xml q0',len(c0&listed),'q1',len(c1&listed),'both',len(c0&c1&listed))
    print('missing q0',sorted(listed-c0)[:20],'missing q1',sorted(listed-c1)[:20])
    print('cases q0',len(q0),'q1',len(q1),'common',len(keys),'only q0',len(set(q0)-set(q1)),'only q1',len(set(q1)-set(q0)))
    print('red q0',sum(red(v) for v in q0.values()),'red q1',sum(red(v) for v in q1.values()))
    print('g2r',len(g2r),collections.Counter(k[0] for k in g2r)); print('r2g',len(r2g),collections.Counter(k[0] for k in r2g))
    json.dump({'g2r':[[list(k),q1[k]] for k in g2r],'r2g':[[list(k),q0[k]] for k in r2g],'onlyq0':[list(k) for k in sorted(set(q0)-set(q1))][:200],'onlyq1':[list(k) for k in sorted(set(q1)-set(q0))][:200]},open(E+'/flips.json','w'),indent=1)
    with open(E+'/cases_compare.tsv','w') as o:
        o.write('class\tcase\tQ0\tQ1\n')
        for k in sorted(set(q0)|set(q1)):
            f=lambda d:('absent' if k not in d else 'SKIP' if d[k]=='SKIP' else 'GREEN' if d[k] is None else 'RED')
            o.write('%s\t%s\t%s\t%s\n'%(k[0],k[1],f(q0),f(q1)))

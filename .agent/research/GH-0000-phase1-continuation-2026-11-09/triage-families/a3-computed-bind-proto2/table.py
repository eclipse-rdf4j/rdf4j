import glob,sys,collections
import xml.etree.ElementTree as ET
def load(tag):
    d={}
    for f in glob.glob('res_triage-a3-q0_%s/TEST-*.xml'%tag):
        for tc in ET.parse(f).getroot().iter('testcase'):
            k=(tc.get('classname').split('.')[-1],tc.get('name'))
            if tc.find('skipped') is not None: continue
            e=tc.find('failure') if tc.find('failure') is not None else tc.find('error')
            d[k]=None if e is None else ((e.get('message') or e.text or '').strip().splitlines() or [''])[0][:160]
    return d
if __name__=='__main__':
    d=load(sys.argv[1])
    with open('cases_%s.tsv'%sys.argv[1],'w') as o:
        for k in sorted(d): o.write('%s\t%s\t%s\n'%(k[0],k[1],'GREEN' if d[k] is None else 'RED\t'+d[k]))
    c=collections.Counter()
    for k,v in d.items(): c[(k[0],v is None)]+=1
    for cls in sorted({k[0] for k in d}): print(cls,'green',c[(cls,True)],'red',c[(cls,False)])
    print('total',len(d),'red',sum(v is not None for v in d.values()))

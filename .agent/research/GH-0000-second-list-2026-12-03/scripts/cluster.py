import sys, glob, re, collections, xml.etree.ElementTree as ET
# usage: cluster.py <prefix> -> clusters red cases of <prefix>-c*-reports by normalized message head
S=sys.argv[1]
groups=collections.defaultdict(lambda: collections.Counter())
for f in glob.glob(S+'-c*-reports/TEST-*.xml'):
    try: root=ET.parse(f).getroot()
    except ET.ParseError: continue
    for tc in root.iter('testcase'):
        e = tc.find('failure') if tc.find('failure') is not None else tc.find('error')
        if e is None: continue
        text=e.text or ''
        msg=(e.get('message') or text.split('\n')[0]).replace('\n',' ')
        typ=(e.get('type') or '').split('.')[-1]
        key=re.sub(r'\d+','N',msg)
        key=re.sub(r'urn:\S+|<[^>]{12,}>|"[^"]{12,}"|/\S+','~',key)[:110]
        groups[typ+' | '+key][tc.get('classname','').split('.')[-1]]+=1
tot=0
for k,c in sorted(groups.items(), key=lambda kv:-sum(kv[1].values())):
    n=sum(c.values()); tot+=n
    print(n, len(c), k, '\n     ', ', '.join(f'{a}:{b}' for a,b in c.most_common(6)))
print('TOTAL',tot,'clusters',len(groups))

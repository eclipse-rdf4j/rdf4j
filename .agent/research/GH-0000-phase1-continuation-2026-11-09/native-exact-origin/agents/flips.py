#!/usr/bin/env python3
"""usage: flips.py <results-dir> : compares TEST-*.xml with the post-merge table cases_M.tsv (column post_merge)."""
import sys,glob,collections,xml.etree.ElementTree as ET
P='/Users/havardottestad/Documents/Programming/rdf4j-small-things/.agent/research/GH-0000-phase1-continuation-2026-11-09/postmerge-2026-11-17'
base={}
for l in open(P+'/cases_M.tsv').read().splitlines()[1:]:
    c,case,_,post=l.split('\t'); base[(c,case)]=post
cur={}
for f in glob.glob(sys.argv[1]+'/TEST-*.xml'):
    r=ET.parse(f).getroot()
    for tc in r.iter('testcase'):
        k=(tc.get('classname').split('.')[-1],tc.get('name'))
        if tc.find('skipped') is not None: cur[k]=('SKIP','');continue
        e=tc.find('failure') if tc.find('failure') is not None else tc.find('error')
        cur[k]=('GREEN','') if e is None else ('RED',((e.get('message') or e.text or '').strip().splitlines() or [''])[0][:200])
g2r=[k for k in cur if base.get(k)=='GREEN' and cur[k][0]=='RED']
r2g=[k for k in cur if base.get(k)=='RED' and cur[k][0]=='GREEN']
new=[k for k in cur if k not in base]
print('cases',len(cur),collections.Counter(v[0] for v in cur.values()),'g2r',len(g2r),'r2g',len(r2g),'new',len(new),'new red',sum(1 for k in new if cur[k][0]=='RED'))
for k in sorted(g2r): print('G2R',k[0],k[1][:70],'|',cur[k][1][:150])
for k in sorted(r2g): print('R2G',k[0],k[1][:90])
for k in sorted(new):
    if cur[k][0]=='RED': print('NEWRED',k[0],k[1][:70],'|',cur[k][1][:150])

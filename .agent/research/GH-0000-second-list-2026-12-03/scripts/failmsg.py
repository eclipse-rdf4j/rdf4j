import sys, glob, re, collections, xml.etree.ElementTree as ET
# usage: failmsg.py <surefire-dir> <ClassSubstring> [n] -> groups red cases by first message line + first rdf4j frame
d, pat = sys.argv[1], sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 12
groups = collections.defaultdict(list)
for f in glob.glob(d + '/TEST-*' + pat + '*.xml'):
    for tc in ET.parse(f).getroot().iter('testcase'):
        e = tc.find('failure') if tc.find('failure') is not None else tc.find('error')
        if e is None: continue
        text = e.text or ''
        msg = (e.get('message') or text.split('\n')[0])[:220].replace('\n', ' ')
        frames = [l.strip() for l in text.split('\n') if 'org.eclipse.rdf4j' in l and l.strip().startswith('at ')]
        top = frames[0][3:] if frames else ''
        test = next((l[3:] for l in frames if 'Test' in l), '')
        groups[(re.sub(r'\d+', 'N', msg), re.sub(r'^org\.eclipse\.rdf4j\.', '', top))].append(tc.get('name') + '  @' + test.split('(')[-1].rstrip(')'))
for (msg, top), cases in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    print(len(cases), '|', msg, '\n    at', top)
    for c in cases[:n]: print('      -', c[:170])

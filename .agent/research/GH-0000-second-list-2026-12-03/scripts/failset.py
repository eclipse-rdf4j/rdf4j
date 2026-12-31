import sys, glob, xml.etree.ElementTree as ET
# usage: failset.py <surefire-dir> -> prints sorted "class#method" of failures/errors; summary on stderr
d = sys.argv[1]; fails = set(); total = 0
for f in glob.glob(d + '/TEST-*.xml'):
    try:
        root = ET.parse(f).getroot()
    except ET.ParseError as e:
        print('PARSE-ERROR', f, e, file=sys.stderr); continue
    for tc in root.iter('testcase'):
        total += 1
        if tc.find('failure') is not None or tc.find('error') is not None:
            fails.add(tc.get('classname', '').split('.')[-1] + '#' + tc.get('name', ''))
for x in sorted(fails): print(x)
print('total', total, 'red', len(fails), file=sys.stderr)

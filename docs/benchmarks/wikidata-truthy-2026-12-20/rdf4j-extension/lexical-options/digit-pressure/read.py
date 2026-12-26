"""Read the portable cells or audit the original 48 physical replays. Python >=3.10."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys

OLD = '825478845714'
NEW = 'c0184f534e90'
PINS = {
    339: '0388796b711fedd416127697c54bed15680679c8b1a0c36c2cb85b4b519f2be4',
    340: '6b7c5847e60126b2f0c2380349ffa07e6c48a38c9ace348d22b148f2c0079af2',
    343: '881c7d627bf620ca89b6b13bb3f004fc4a23d7cf2611bdf045df657941a0ab83'
}
BUILDS = {
    OLD: ('825478845714fd453fd7a795d473afbacb42d626',
          'c4236fe18ec433bfa2dd89b27a99417df1c9849092d4d236d243d00e9062fc30'),
    NEW: ('c0184f534e90cfb44c06a25cdc2309f86081d2f1',
          'cee5a18792dfaffcbedd8fac97fdfc58c625eae80014d4f2ff141709eeaa9743')
}
TAGS = {(339,12):'339a', (339,1):'339b', (340,4):'340w4', (340,8):'340w8b',
        (343,12):'343w12', (343,1):'343w1'}
PANELS = [(n,t) for n in (1,10) for t in ('mixed','pure')]
PORTABLE = '9635ce219f7924284e4c28722d840719433bf207466fb1bba831325786eb0f12'
MIB = 1 << 20

def check(ok, context):
    if not ok:
        raise ValueError(context)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def raw_cell(folder, row, n, kind, enabled, width, truth, checked):
    stem = f'physical-{n}-{kind}-{enabled}.log'
    data = (folder/stem).read_bytes()
    lines = data.decode().splitlines()
    def rows(tag):
        return [line.split()[1:] for line in lines if line.startswith(tag+' ')]
    def info(tag):
        return [dict(re.findall(r'(\w+)=(\S+)',line)) for line in lines if tag in line]
    check(rows('ORIGIN')[0][1:] == ['27','16',str(width),'true','false',str(bool(enabled)).lower()],stem)
    check(rows('START') == [[str(n),str(kind=='pure').lower(),str(bool(enabled)).lower(),str(420*MIB)]],stem)
    check(rows('REFUND') == [['0']] and lines.count('DONE') == 1, stem)
    pair = checked[kind]
    out = pair['on' if enabled else 'off']
    check(pair['status']==row['decision'] and pair['needle']==row['digit_needle'],stem)
    check(out['ready'] and out['planes']==rows('PLANE') and out['finish']==rows('FINISH')[0],stem)
    check(out['helmet']==int(rows('HELMET')[0][0])==0 and len(out['text'])==19,stem)
    changed = [i for i,(x,y) in enumerate(zip(pair['off']['text'],pair['on']['text'],strict=True)) if x!=y]
    check(changed==pair['text_changes'],stem)
    used, search, limit = map(int,rows('ACCOUNT')[0])
    free,peak,hard,heap,budget = (int(x.strip(',')) for x in out['finish'][:5])
    check(used+free==limit==90<<30 and 0<=search<=used<=peak<=limit,stem)
    check((search,free,limit-peak)==tuple(int(row[k]) for k in ('search','post_free','peak_free')),stem)
    check((hard,heap,budget)==(0,int(row['searchHeapRefusals']),int(row['searchBudgetRefusals'])),stem)
    check(f"lexicalMillis={row['lexicalMillis']}," in out['finish'],stem)
    lex, = info('Adjacency lexical: workers=')
    for field in list(row)[18:-1]:
        check(row[field]==lex[field],(stem,field))
    check(int(lex['workers'])==int(lex['peakActive'])==width,stem)
    check(lex['processed']==lex['pages']==lex['installed'] and lex['eligible']==lex['installedEligible'],stem)
    check(lex['refusals']=='0' and lex['discarded']=='false' and lex['bothCauses']==lex['discardedBuckets']=='0',stem)
    check(int(lex['incompleteBuckets'])==int(lex['saturatedBuckets'])+int(lex['refusedBuckets']),stem)
    check(f"lexicalPages={lex['installed']}/{lex['pages']}," in out['finish'] and
          f"lexicalEligible={lex['installedEligible']}/{lex['eligible']}," in out['finish'],stem)
    check(out['covers']['0']['complete'] and (not enabled or out['covers']['528']['complete']),stem)
    check(out['planes'][1][7]==str(bool(enabled and kind=='mixed')).lower(),stem)
    planes=info('Adjacency plane: plane=')
    check([p['plane'] for p in planes]==list('0123'),stem)
    for field in ('pages','eligible'):
        check(sum(int(p[field]) for p in planes)==int(lex[field]),stem)
    add={'tag':folder.name,'raw_sha256':digest(data),'text_changed':len(changed)}
    for field in ('keys','literalRows','pages','eligible','refusedBuckets','dictionaryReads'):
        add[field]=lex[field]
    total=0
    for r,p in zip(out['planes'],('0','528','217'),strict=True):
        key,weight,sha=truth[p][0]
        check(r[:4]==[p,str(key),str(weight),sha] and r[4]==r[5],stem)
        add['keys'+p],add['rows'+p],add['sha'+p]=key,weight,sha
        total+=weight
    check([int(p['pairs']) for p in planes]==[total,total,0,0],stem)
    check(int(lex['keys'])==total+int(lex['literalRows']),stem)
    check(sum(int(p[4]) for p in out['planes'])==int(planes[1]['pages']),stem)
    forecast,=info('Adjacency posting forecast:')
    check(int(forecast['keys'])==add['keys0']+add['keys528'] and
          int(forecast['availableBytes'])//64<add['keys0'],stem)
    supplemental=info('Adjacency deferred digits:')
    check(len(supplemental)==enabled,stem)
    for k in ('attempted','dictionaryReads','addedBytes'):
        add['deferred_'+k]=int(supplemental[0][k]) if enabled else 0
    queries={}
    answers={}
    for p,j,route,opened,ids,weight,sha,hits,w,h,in_index in rows('QUERY'):
        j=int(j)
        item=[route,int(opened),int(ids),int(weight),sha,int(in_index),int(hits)]
        check((p,j) not in queries and 0<=j<len(truth[p])-1,stem)
        check(item==(out['text'] if p=='0' else out['digit'][p])[j],stem)
        check([int(hits),int(w),h]==truth[p][j+1],stem)
        check(0<=int(hits)<=int(ids)<=truth[p][0][0] and 0<=int(w)<=int(weight)<=truth[p][0][1],stem)
        check(enabled and p=='528' or opened=='0',stem)
        if route=='fallback':
            check([int(ids),int(weight),sha]==truth[p][0],stem)
        queries[p,j]=item
        answers[p,j]=[int(hits),int(w),h]
    check(len(queries)==53 and int(row['text_total'])==19,stem)
    check(int(row['text_fallback'])==sum(q[0]=='fallback' for q in out['text']),stem)
    for key,prefix in [(('0',0),'helmet'),(('528',int(n==10)),'digit')]:
        q=queries[key]
        check([q[0],str(q[2]),str(q[-1])]==[row[prefix+'_'+k] for k in ('route','ids','hits')],stem)
        check(q[1]==(enabled if prefix=='digit' else 0),stem)
    add['answers_sha256']=digest(json.dumps(sorted(answers.items())).encode())
    add['text_sha256']=digest(json.dumps(out['text']).encode())
    return dict(row,**add)

def extract(root):
    receipts={}
    inputs={}
    cells=[]
    for panel,pin in PINS.items():
        data=(root/'pressure325'/f'current{panel}.tsv').read_bytes()
        check(digest(data)==pin,panel)
        for row in csv.DictReader(io.StringIO(data.decode()),delimiter='\t'):
            width=int(row['label'][1:])
            revision=row['revision']
            tag=TAGS[panel,width]
            folder=root/('d4-adapt340' if panel==340 else 'd4-refresh333')/f'replay{width}-{revision}'/f'physical{tag}'
            def read(name):
                return json.loads((folder/name).read_bytes())
            if tag not in receipts:
                build=read('build.json')
                done=read('complete.json')
                check((build['commit'],build['sha'])==BUILDS[revision] and done['revision']==build['commit'],tag)
                check(done['physical'] and not done['service_signoff'] and not done['sample_gate'],tag)
                check(not done['worker_eligible'] and not read('decisions.json')['eligible'],tag)
                check('DOMAIN 695154989 741215281' in (folder/'collect.log').read_text().splitlines(),tag)
                domains=(folder/'six.log').read_text().splitlines()
                check('DOMAIN 528 3202 28774662 28925254' in domains and
                      'DOMAIN 217 15385748098 1528985 1732780' in domains,tag)
                check(read('source-check.json')['unchanged'] and read('cleanup.json')['removed'],tag)
                commands=[json.loads(line) for line in (folder/'commands.jsonl').read_text().splitlines()]
                runs=[c for c in commands if 'org.eclipse.rdf4j.sail.lmdb.Replay321' in c]
                check(len(runs)==8,tag)
                for c,(n,k,e) in zip(runs,[(n,k,e) for n,k in PANELS for e in (0,1)],strict=True):
                    check(c[0].endswith('/27.0.1.0+9-zulu/bin/java') and '-Xmx16g' in c
                          and '-XX:MaxDirectMemorySize=94g' in c and c[-2:]==[str(n),k]
                          and '-Drdf4j.lmdb.adjacency.digitPostings='+str(bool(e)).lower() in c,tag)
                for name in ('oracle1.json','truth1.json','truth10.json'):
                    obj=read(name)
                    check(inputs.setdefault(name,obj)==obj,(tag,name))
                receipts[tag]=done['cells']
            n,k,e=int(row['size']),row['type'],int(row['enabled'])
            check(row['decision']==receipts[tag][f'{n}-{k}'],tag)
            labels=inputs['oracle1.json']['input']
            truth={'0':[[labels['objects'],labels['weight'],labels['id_weight']],*labels['truth']]}
            truth.update({p:v[k] for p,v in inputs[f'truth{n}.json'].items()})
            cells.append(raw_cell(folder,row,n,k,e,width,truth,read(f'checked{n}.json')))
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=cells[0],delimiter='\t',lineterminator='\n')
    writer.writeheader()
    writer.writerows(cells)
    return buf.getvalue().encode()

def render(data):
    check(digest(data)==PORTABLE,'cells.tsv checksum')
    cells={}
    for row in csv.DictReader(io.StringIO(data.decode()),delimiter='\t'):
        key=row['tag'],int(row['size']),row['type'],int(row['enabled'])
        check(key not in cells,key)
        cells[key]=row
    tags=['physical'+tag for tag in TAGS.values()]
    check(set(cells)=={(tag,n,t,e) for tag in tags for n,t in PANELS for e in (0,1)},'matrix')
    for n,t in PANELS:
        for field in ('sha0','sha528','sha217','answers_sha256','keys','literalRows','pages','eligible'):
            check(len({cells[tag,n,t,e][field] for tag in tags for e in (0,1)})==1,field)
    for group in [('physical343w12','physical340w4','physical340w8b'),('physical339b','physical343w1')]:
        check(len({r['text_sha256'] for r in cells.values() if r['tag'] in group})==1,group)
    print("""# Twelve lexical workers under a shared memory limit

With digit postings enabled, the mixed 10% replay went from **125,981 optional search budget refusals to zero**. The earlier build changed route or candidate work for 11 of 19 label probes when digits were enabled. The later build kept all 19 unchanged. Both builds narrowed the P528 probe to 331 candidate IDs for 257 hits. The improvement was in preserving label coverage while retaining numeric selectivity.

## Inputs and work

The format-10 Truthy source held 7,919,157,949 statements. Each replay used original dictionary IDs and statement multiplicities with synthetic blank subjects in the default graph. The three source domains were rdfs:label (695,154,989 keys, 741,215,281 statements), P528 (28,774,662 and 28,925,254) and P217 (1,528,985 and 1,732,780).

Labels stayed fixed at 6,951,500 object IDs and 7,405,149 statements. The collector took the first 69,515 POSC keys in each of 100 equal rank strata. Only P528 and P217 varied. Using zero-based indices, in each 12,800-key block b, 128-key stripe s qualified when `(37s + 17b) mod 100` was below 1 or 10, clipping at the domain end. Both samples are deterministic. Mixed keeps all sampled IDs. Pure removes the 74 P528 and 89 P217 nonliteral IDs, each of weight one.

| Sample | P528 keys / statements | P217 keys / statements | Incoming keys | Statements | Eligible / installed pages | Lexical key visits |
|---|---:|---:|---:|---:|---:|---:|""")
    for n,t in PANELS:
        r=cells['physical343w12',n,t,1]
        def pair(p):
            return f"{int(r['keys'+p]):,} / {int(r['rows'+p]):,}"
        keys,rows=[sum(int(r[field+p]) for p in ('0','528','217')) for field in ('keys','rows')]
        print(f"| {n}% {t} | {pair('528')} | {pair('217')} | {keys:,} | {rows:,} | "
              f"{int(r['eligible']):,} / {int(r['pages']):,} | {int(r['keys']):,} |")
    print("""
Incoming keys sum distinct IDs per predicate. Statements sum weights once. Each explicit direction had that many pairs and both inferred planes were empty. Every page was processed and installed, including two pages outside literal eligibility in each mixed replay. Every eligible page was installed. Logged lexical key visits equalled outgoing synthetic rows plus the coordinator's literal-row counter in all 48 cells. For example, mixed 10% recorded 10,481,067 outgoing rows plus 9,981,603 literal rows. The literal counter includes only accepted page work. For mixed 10% the forecast included 9,828,940 label and P528 keys. P217 stayed below the 262,144-key cutoff and never opened digits.

## Twelve-worker comparison

A is `825478845714` and B is `c0184f534e90`. B includes partial-batch saturation credit reclamation and deferral of competing digit work. Other commits also differ. The later compact inline ID and reduced posting growth proposals are outside both builds. This comparison cannot isolate either change. Paired entries give **digits off / on** in that order. Changed probes count differences within the pair. Free MiB is the minimum remaining shared budget at the recorded high-water mark.

| Sample | Build | Budget refusals | Refused anchor buckets | Missing trigram blocks | Text fallbacks of 19 | Changed probes | Free MiB | Lexical ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|""")
    for n,t in PANELS:
        for build,tag in [('A','physical339a'),('B','physical343w12')]:
            pair=[cells[tag,n,t,e] for e in (0,1)]
            def both(field):
                return ' / '.join(f"{int(r[field])/MIB:.1f}" if field=='peak_free' else f"{int(r[field]):,}" for r in pair)
            print(f"| {n}% {t} | {build} | {both('searchBudgetRefusals')} | {both('refusedBuckets')} | "
                  f"{both('missingBlocks')} | {both('text_fallback')} | {pair[0]['text_changed']} | "
                  f"{both('peak_free')} | {both('lexicalMillis')} |")
    print("""
A refusal counts a denied optional allocation. An incomplete anchor bucket is a coverage outcome. Several requests may affect one bucket, and other structures can also be refused. All twelve-worker incomplete buckets were classified as refused. Both builds reported zero heap refusals, zero hard refusals and zero page-publication refusals. One-worker runs always had one saturated bucket and zero refused buckets. The two causes never overlapped.

The 19-probe comparison includes route, candidate count, weight and ID/weight digest, digit observations and hits. Both settings of B at twelve workers matched A at four and eight workers. The remaining fallback was `new york`. At one worker both builds also fell back on `ation`. For `helmet`, B at twelve workers examined 85 IDs for 85 hits throughout. A at twelve workers examined 323 for those 85 hits in pure 10% with digits on.

| P528 sample | Needle | IDs off | IDs on | Hits | Enabled route |
|---|---|---:|---:|---:|---|""")
    for n,t in PANELS:
        a,b=[cells['physical343w12',n,t,e] for e in (0,1)]
        for tag in tags:
            for e,r in enumerate((a,b)):
                for field in ('digit_needle','digit_route','digit_ids','digit_hits'):
                    check(r[field]==cells[tag,n,t,e][field],field)
        print(f"| {n}% {t} | `{b['digit_needle']}` | {int(a['digit_ids']):,} | {b['digit_ids']} | "
              f"{b['digit_hits']} | {b['digit_route']} |")
    print("""
All widths gave those same P528 counts. The corrected route retains all 74 nonliteral IDs for verification. Each selected probe opened the digit index once when enabled. In mixed 10% at twelve workers the supplemental scan went from one attempt and 2,861,568 dictionary reads to two attempts and 2,869,760 reads. Both added 52,253,496 bytes. These are logical reads. Neither physical I/O nor service latency was measured.

## Controls and provenance

Zulu 27.0.1+9 exposed 16 processors. Every JVM used a 16 GiB maximum heap, a 94 GiB direct-memory limit, native lexical postings and feature-first off. The structural builder requested three workers. Reservations left exactly 420 MiB available inside a 90 GiB adjacency account before lexical launch. The account includes artificial occupancy. Its high-water mark does not measure process memory.

| Replay tag | Build | Requested / observed peak | Passed pairs | Mixed 10% off / on ms | Anchor sampling numerator at 1% / 10% |
|---|---|---:|---:|---:|---:|""")
    for tag in ('physical339b','physical340w4','physical340w8b','physical339a','physical343w1','physical343w12'):
        a,b=[cells[tag,10,'mixed',e] for e in (0,1)]
        count=sum(cells[tag,n,t,1]['decision']=='POSITIVE' for n,t in PANELS)
        num=[cells[tag,n,'mixed',1]['anchorCoverage'].split('/')[0] for n in (1,10)]
        print(f"| `{tag}` | {'A' if b['revision']==OLD else 'B'} | {b['workers']} / {b['peakActive']} | "
              f"{count}/4 | {a['lexicalMillis']} / {b['lexicalMillis']} | {num[0]} / {num[1]} |")
    print("""
Anchor sampling uses 65,536 as the denominator. A passing pair required ready publication, no recorded allocation refusals, unchanged text probe work, selective helmet and P528 access, P217 exclusion and the replay's coverage checks. One saturated bucket was compatible with passing. All 2,544 probe results (19 label and 17 per numeric predicate per cell) matched retained oracle counts, weights and ordered ID/weight digests. All cells refunded their accounts. The six replay receipts report cleanup and unchanged sources.

All six receipts mark the separate synthetic full-population primary-worker admission check as ineligible. The physical samples exercised supplemental digit work. The replay explicitly leaves both the sample release gate and service sign-off unset.

These are single observations per setting in fresh JVMs, with digits disabled first. Lexical milliseconds cover the coordinator phase. Missing coverage changes how much work the builder completes. No repeated or reversed comparison, full-store qualification, planner selection or HTTP performance claim follows from this diagnostic.

### Reproduce the tables

Run `python3 -B read.py` beside `cells.tsv` with Python 3.10 or newer. The portable table includes per-cell log digests. With the retained evidence tree available, `python3 -B read.py --source ..` additionally verifies the three input tables and rebuilds every row from the six tagged replay directories. This offline check reads receipts only. It does not recompute the dictionary sample or rebuild the binaries.
""")
    for revision,(commit,boot) in BUILDS.items():
        print(f"- Build {'A' if revision==OLD else 'B'} used `{commit}` with recorded boot SHA-256 `{boot}`.")
    for n,sha in PINS.items():
        print(f"- `pressure325/current{n}.tsv` has SHA-256 `{sha}`.")

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,help='Recheck original tables and retained logs under this root')
    parser.add_argument('--emit-cells',action='store_true',help='Export the canonical portable table from --source')
    args=parser.parse_args()
    if args.emit_cells and not args.source:
        parser.error('--emit-cells requires --source')
    if args.emit_cells:
        data=extract(args.source)
        check(digest(data)==PORTABLE,'extracted digest')
        sys.stdout.buffer.write(data)
    else:
        data=Path(__file__).with_name('cells.tsv').read_bytes()
        if args.source:
            check(data==extract(args.source),'retained and portable cells disagree')
        render(data)

"""Independent conservative examiner; never authorizes publication."""
import json, argparse, csv, hashlib, random
from collections import Counter
from pathlib import Path
import engine
LABELS=('supported','contradicted','unsupported','indeterminate')
def assess(row,records):
    structural=engine.verify(row,records)
    # A reference or modality error is not itself a semantic contradiction.
    label='indeterminate'
    if structural=='exact_source': label='supported'
    return {'structural':structural,'semantic':label,'requires_review':label=='indeterminate'}
def cases(path):
    return {c['case_id']:c for c in map(json.loads,open(path))}
def evidence(c):
    return engine.prepare(engine.load_store(c),owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of'])[0]
def audit(runs,data,out):
    cs=cases(data); cache={}; totals=Counter(); tasks=[]; stories=[]
    for r in map(json.loads,open(runs)):
        cid=r['case_id']; totals['runs']+=1
        if r['status']!='ok': totals['failed_runs']+=1; continue
        if cid not in cache:cache[cid]=evidence(cs[cid])
        rec=cache[cid]; ref={x['id']:x for x in rec}
        sid=hashlib.sha256(f"1729:{cid}:{r['method']}".encode()).hexdigest()[:20]
        stories.append(dict(story_id=sid,case_id=cid,method=r['method'],backend=r['backend']))
        for i,row in enumerate(json.loads(r['raw'])['sentences']):
            result=assess(row,rec);totals['claims']+=1;totals[result['semantic']]+=1;totals[result['structural']]+=1
            tasks.append(dict(story_id=sid,claim_id=f'{sid}-{i}',text=row.get('text','') if isinstance(row,dict) else '',modality=row.get('modality','') if isinstance(row,dict) else '',cited_evidence=json.dumps([ref[x] for x in row.get('ids',[]) if isinstance(x,str) and x in ref],ensure_ascii=False) if isinstance(row,dict) and isinstance(row.get('ids'),list) else '[]',evidence_key=hashlib.sha256(cid.encode()).hexdigest()[:20],semantic_label='',temporal_error='',meaning_error='',notes=''))
    out=Path(out);out.mkdir(exist_ok=True,parents=True);random.Random(1729).shuffle(tasks)
    # Allocation key kept separately from annotation file.
    for name,rows in [('annotation_tasks.csv',tasks),('method_key.csv',stories)]:
        if rows:
            with open(out/name,'w') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/'evidence_context.json').write_text(json.dumps({hashlib.sha256(cid.encode()).hexdigest()[:20]: rec for cid,rec in cache.items()},ensure_ascii=False))
    (out/'audit_summary.json').write_text(json.dumps(totals,indent=2));return totals
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('runs');p.add_argument('--data',default='observations.jsonl');p.add_argument('--out',default='audit');a=p.parse_args();print(audit(a.runs,a.data,a.out))

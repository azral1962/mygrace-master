import argparse,json,collections
from pathlib import Path
import engine

def main():
 p=argparse.ArgumentParser();p.add_argument('--data',default='observations.jsonl');p.add_argument('--split',choices=['all','train','dev','test'],default='all');p.add_argument('--backend',choices=['fixture','ollama'],default='fixture');p.add_argument('--model',default='gemma3:4b');p.add_argument('--url',default='http://localhost:11434');p.add_argument('--limit',type=int);p.add_argument('--out',default='smoke.jsonl');a=p.parse_args();counts=collections.Counter()
 with open(a.out,'w') as f:
  cases=[json.loads(l) for l in open(a.data)];cases=[c for c in cases if a.split=='all' or c['split']==a.split][:a.limit]
  for c in cases:
   s=engine.load_store(c);ctx=dict(owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of']);records,edges=engine.prepare(s,**ctx)
   for m in (['F111'] if a.backend=='fixture' else [f'F{i:03b}' for i in range(8)]):
    row=dict(case_id=c['case_id'],method=m,backend=a.backend)
    try:
     out,meta=(engine.fixture(records),{}) if a.backend=='fixture' else engine.backend(engine.prompt(records,edges,m),a.model,a.url)
     d=engine.build(s,ctx,out,m);row.update(meta,claims=len(d['claims']),quarantined=d['quarantined'],exact=sum(x['verification']=='exact_source' for x in d['claims']),semantic_pending=sum(x['verification']!='exact_source' for x in d['claims']),draft=d)
     if a.backend=='fixture':
      for x in d['claims']:engine.review(d,x['id'],'accepted')
      engine.approve(d,s,ctx['policy_at']);row['fixture_approved']=bool(engine.publish(d,s,ctx['policy_at']))
     counts['success']+=1
     for k in ('claims','quarantined','exact','semantic_pending'):counts[k]+=row[k]
     counts['fixture_approved']+=int(row.get('fixture_approved',False))
    except Exception as e:row['error']=repr(e);counts['errors']+=1
    f.write(json.dumps(row,ensure_ascii=False)+'\n')
 print(json.dumps(counts,indent=2))
if __name__=='__main__':main()

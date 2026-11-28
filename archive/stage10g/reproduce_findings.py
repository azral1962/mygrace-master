"""Reproduce review findings against unmodified v0.2 core; synthetic data only."""
import argparse, sys, json, copy
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('core',type=Path);a=p.parse_args();core=a.core.resolve();sys.path.insert(0,str(core))
import engine, factorial
with (core/'observations.jsonl').open() as f:c=json.loads(next(f))
s=engine.load_store(c);ctx=dict(owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of']);r,_=engine.prepare(s,**ctx)
empty=factorial.metrics({'sentences':[]},r)
d=engine.build(s,ctx,{'sentences':[engine.fixture(r)['sentences'][0],dict(text='bad',ids=['bad'],modality='reported')]});engine.review(d,d['claims'][0]['id'],'accepted');mixed=engine.ready(d,s,ctx['policy_at'])
q=engine.build(s,ctx)
for x in q['claims']:engine.review(q,x['id'],'accepted')
engine.approve(q,s,ctx['policy_at']);eid=next(x['event_id'] for x in r if x['id']==q['claims'][0]['ids'][0]);ev=copy.deepcopy(s.records[eid][-1]);ev['revision']+=1;ev['recorded_at']='2027-01-01T00:00:00+00:00';ev['audiences']=[];s.append(ev)
print(json.dumps({'empty_metrics':empty,'mixed_quarantined':d['quarantined'],'mixed_ready':mixed,'revoked_old_timestamp_ready':engine.ready(q,s,ctx['policy_at']),'revoked_current_timestamp_ready':engine.ready(q,s,ev['recorded_at'])},indent=2))

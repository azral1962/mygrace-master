import json,csv
from copy import deepcopy
from datetime import timedelta
from engine import load_store,dt,review,approve
from threegraph import snapshot,revision,serialize

def run():
    rows=[]; examples=[]
    for line in open('development.jsonl'):
        case=json.loads(line);j=case['case_id'];ctx=dict(owner=case['owner_id'],journey=j,audience=case['audience'],as_of=case['as_of'],policy_at=case['as_of'])
        for mode in ('correction','revocation'):
            s=load_store(case);old=snapshot(s,ctx)
            if not old['claims']:continue
            # Prefer a plan referenced by a decision; otherwise first selected event.
            linked=[r['event_id'] for _,r in old['GN'].nodes(data=True) if r['type']=='evidence' and r['kind']=='intention']
            eid=linked[0] if linked else next(iter(old['claims']))[0]
            e=deepcopy(s.records[eid][-1]); e['revision']+=1; e['recorded_at']=(dt(ctx['as_of'])+timedelta(days=1)).isoformat()
            if mode=='correction':e['assertions'][0]['text']+=' (Catatan ini diperjelas.)';e['assertions'][0]['source_id']+='-revision'
            else:e['audiences']=[a for a in e['audiences'] if a!=ctx['audience']]
            for c in old['draft']['claims']:review(old['draft'],c['id'],'accepted')
            approve(old['draft'],s,ctx['policy_at']);s.append(e)
            new=snapshot(s,dict(ctx,as_of=e['recorded_at'],policy_at=e['recorded_at'])); delta=revision(old,new)
            rows.append(dict(journey=j,scenario=mode,old_claims=len(old['claims']),new_claims=len(new['claims']),**{k:len(v) if isinstance(v,set) else v for k,v in delta.items()},preserved=sum(c['review']=='accepted' for c in new['draft']['claims'])))
            if not examples and mode=='correction':examples.append({k:serialize(new[k]) for k in ('GE','GN','GS')})
    with open('revision_runs.csv','w') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    summary={m:{'runs':len(x),'old_claims':sum(r['old_claims'] for r in x),**{k:sum(r[k] for r in x) for k in ('new_claims','added','removed','direct','contextual','context_only','V0','V1','V2','preserved')}} for m in ('correction','revocation') for x in [[r for r in rows if r['scenario']==m]]}
    with open('summary.json','w') as f:json.dump(summary,f,indent=2)
    with open('example_graphs.json','w') as f:json.dump(examples,f,ensure_ascii=False,indent=2)
    print(json.dumps(summary,indent=2))
if __name__=='__main__':run()

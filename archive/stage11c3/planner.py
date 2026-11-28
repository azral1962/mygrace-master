"""Evidence-constrained planner; roles are supplied annotations, not inferred by an LLM."""
from model import dt
ROLES=('protagonist','shift','quest','allies','challenge','transformation','legacy')
ACTUAL={'completed','ongoing'}

def plan(store, as_of, owner, audience, annotations, journey, limit=8):
    if limit<1: raise ValueError('positive limit required')
    graph=store.graph(as_of,owner,audience)
    # Intersect historical permissions with latest known policy; not production ACL.
    current={k:vs[-1] for k,vs in store.records.items() if vs[-1]['owner_id']==owner}
    candidates=[]
    for ann in annotations:
        if ann['journey']!=journey or ann['role'] not in ROLES: continue
        eid=ann['event_id']
        if eid not in graph or not current[eid]['ai_allowed'] or audience not in current[eid]['audiences']: continue
        event=graph.nodes[eid]['record']
        if event['revision']!=ann['revision']: continue
        if event['status'] in ('canceled','postponed'): continue
        if ann.get('confirmed') is not True: continue
        a=next((a for a in event['assertions'] if a['claim_id']==ann['claim_id']),None)
        if not a or a['kind']=='ai_interpretation': continue
        prospective=event['status'] not in ACTUAL or a['kind']=='intention'
        if prospective and ann['role'] in ('transformation','legacy'): continue
        if event['status']=='ongoing' and ann['role'] in ('transformation','legacy'): continue
        candidates.append(dict(event_id=eid,revision=event['revision'],claim_id=a['claim_id'],source_id=a['source_id'],role=ann['role'],text=a['text'],modality='prospective' if prospective else 'reported',kind=a['kind'],earliest=event['time'].get('earliest'),latest=event['time'].get('latest')))
    # Greedy role coverage, then stable chronological presentation. No inferred causal link.
    candidates.sort(key=lambda a:(ROLES.index(a['role']),a['event_id'],a['claim_id']))
    selected=[]; seen=set(); covered=set()
    for novelty in (True,False):
        for a in candidates:
            key=(a['event_id'],a['revision'],a['claim_id'])
            if key in seen or (novelty and a['role'] in covered): continue
            if len(selected)>=limit: break
            selected.append(a);seen.add(key);covered.add(a['role'])
    selected.sort(key=lambda a:(a['modality']=='prospective',a['earliest'] is None,dt(a['earliest']).timestamp() if a['earliest'] else 0,a['event_id'],a['claim_id']))
    return dict(journey=journey,owner=owner,audience=audience,as_of=as_of,claims=selected,missing_roles=[r for r in ROLES if r not in covered],status='draft',resolution='not_established')

def render_draft(p):
    lines=[]
    for a in p['claims']:
        prefix='Rencana/harapan: ' if a['modality']=='prospective' else 'Catatan pengguna: '
        lines.append(prefix+a['text']+' ['+a['event_id']+'/'+a['claim_id']+']')
    return '\n'.join(lines)

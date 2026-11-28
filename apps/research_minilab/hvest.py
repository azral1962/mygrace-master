"""Reference renderer and human review workflow; not semantic verification or production ACL."""
from copy import deepcopy
from hashlib import sha256
import json
from planner import plan

def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()

def build(store,as_of,owner,audience,annotations,journey,limit=8):
    p=plan(store,as_of,owner,audience,annotations,journey,limit)
    claims=[]
    for a in p['claims']:
        c=deepcopy(a); c['id']=digest(a); c['status']='pending'; claims.append(c)
    return dict(context={k:p[k] for k in ('owner','audience','journey','as_of')},claims=claims,approval=None)

def fresh(c,store,context):
    vs=store.records.get(c['event_id'],[])
    if not vs:return False
    e=vs[-1]
    return (e['owner_id']==context['owner'] and e['revision']==c['revision'] and e['ai_allowed'] and context['audience'] in e['audiences'] and any(a['claim_id']==c['claim_id'] and a['text']==c['text'] and a['source_id']==c['source_id'] for a in e['assertions']))

def next_question(draft):
    pending=[c for c in draft['claims'] if c['status']=='pending']
    priority={'personal_meaning':3,'intention':2,'subjective_experience':2,'reported_fact':1}
    return max(pending,key=lambda c:priority.get(c['kind'],1),default=None)

def review(draft,cid,decision):
    if decision not in ('accepted','rejected','deferred'): raise ValueError('invalid decision')
    c=next(c for c in draft['claims'] if c['id']==cid); c['status']=decision; draft['approval']=None

def render(draft):
    # Verbatim source assertions, not unconstrained generated prose.
    return '\n\n'.join(('Rencana/harapan: ' if c['modality']=='prospective' else 'Catatan: ')+c['text'] for c in draft['claims'] if c['status']=='accepted')

def refresh(old,store,as_of,annotations,limit=8):
    x=old['context']; new=build(store,as_of,x['owner'],x['audience'],annotations,x['journey'],limit)
    previous={c['id']:c['status'] for c in old['claims']}
    for c in new['claims']: c['status']=previous.get(c['id'],'pending')
    return new

def ready(draft,store):
    return bool(render(draft)) and all(c['status'] in ('accepted','rejected') and (c['status']=='rejected' or fresh(c,store,draft['context'])) for c in draft['claims'])

def approve(draft,store):
    if not ready(draft,store): raise ValueError('review incomplete or stale')
    draft['approval']=digest({'context':draft['context'],'claims':draft['claims'],'text':render(draft)})

def publish(draft,store):
    if not ready(draft,store) or draft['approval']!=digest({'context':draft['context'],'claims':draft['claims'],'text':render(draft)}):raise ValueError('approval missing or stale')
    return render(draft)

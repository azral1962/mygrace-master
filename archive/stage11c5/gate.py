"""Research-only contextual approval gate; single-process, trusted caller."""
from engine import policy_head,ready,approve,publish,digest
from threegraph import snapshot

def signature(s):
    return digest(sorted((list(k),v['contextual']) for k,v in s['claims'].items()))

def fresh(s,store):
    ctx=s['draft']['context']; head=policy_head(store,ctx['owner'],ctx['policy_at'])
    current=snapshot(store,dict(ctx,as_of=head,policy_at=head),limit=s.get('limit',16))
    return signature(s)==signature(current) and [v['row'] for v in s['claims'].values()]==[dict(text=c['text'],ids=c['ids'],modality=c['modality']) for c in s['draft']['claims']]

def approve_graph(s,store):
    if not fresh(s,store):raise ValueError('stale graph or claim mismatch')
    ctx=s['draft']['context'];approve(s['draft'],store,policy_head(store,ctx['owner'],ctx['policy_at']))
    s['graph_approval']=digest([signature(s),s['draft']['approval']])

def publish_graph(s,store):
    if not fresh(s,store) or s.get('graph_approval')!=digest([signature(s),s['draft']['approval']]):raise ValueError('missing or stale contextual approval')
    ctx=s['draft']['context'];return publish(s['draft'],store,policy_head(store,ctx['owner'],ctx['policy_at']))

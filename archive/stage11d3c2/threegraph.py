"""Research graph integration. Exact-source realization only; not a production ACL."""
from copy import deepcopy
import networkx as nx
from engine import prepare, digest, verify, build, review, approve, publish
from contextual import graph, candidates

def snapshot(store, context, limit=16):
    records, edges = prepare(store, **context)
    j = context['journey']
    ge = nx.MultiDiGraph()
    for r in records:
        e=('event',r['event_id']); a=('evidence',r['id'])
        ge.add_node(e,type='event'); ge.add_node(a,type='evidence',record=r)
        ge.add_edge(e,a,relation='CONTAINS')
    for e in edges:
        ge.add_edge(('event',e['source']),('event',e['target']),relation=e['relation'])
    gn=graph(j,records,edges); roles=candidates(gn)
    # Keep all eligible assertions in the planner pool. Role diversity is a selection heuristic.
    ordered=sorted(records,key=lambda r:(r['time']['earliest'] or '',r['id']))
    selected=[]; seen=set(); covered=set()
    for diverse in (True,False):
        for r in ordered:
            rr=set(roles[r['id']]); key=r['text']
            if len(selected)>=limit:break
            if key in seen or (diverse and not rr-covered):continue
            selected.append(r); seen.add(key); covered.update(rr)
    selected.sort(key=lambda r:(r['time']['earliest'] or '',r['id']))
    gs=nx.MultiDiGraph(); claims={}; output={'sentences':[]}
    for r in selected:
        k=(r['event_id'],r['claim_id']); cn=('claim',*k); en=('evidence',r['id'])
        row=dict(text=r['text'],ids=[r['id']],modality=r['modality'])
        assert verify(row,records)=='exact_source'
        gs.add_node(cn,type='claim',text=r['text']);gs.add_node(en,type='evidence',record=r)
        gs.add_edge(en,cn,relation='GROUNDS')
        deps=[]
        for role in roles[r['id']]:
            rn=('role',j,r['id'],role);gs.add_node(rn,**gn.nodes[rn]);gs.add_edge(rn,cn,relation='PLANS')
            supporting=[]
            for src,_,d in gn.in_edges(rn,data=True):
                if d['relation'] not in ('CONTEXT','SUPPORTS_CANDIDATE'):continue
                gs.add_node(src,**gn.nodes[src]);gs.add_edge(src,rn,relation=d['relation'])
                supporting.append((src[1],d['relation'],digest(gn.nodes[src])))
            deps.append((role,sorted(supporting)))
        claims[k]={'row':row,'direct':digest(r),'contextual':digest([r,sorted(deps)])}
        output['sentences'].append(row)
    draft=build(store,context,output=output)
    return dict(limit=limit,GE=ge,GN=gn,GS=gs,claims=claims,draft=draft)

def revision(old,new):
    a,b=old['claims'],new['claims']; common=set(a)&set(b); added=set(b)-set(a); removed=set(a)-set(b)
    direct={k for k in common if a[k]['direct']!=b[k]['direct']}
    contextual={k for k in common if a[k]['contextual']!=b[k]['contextual']}
    # Reuse only unchanged contextual fingerprints, never a previous final approval.
    previous=dict(zip(a,old['draft']['claims']))
    for k,c in zip(b,new['draft']['claims']):
        if k in common-contextual and k in previous:c['review']=previous[k]['review']
    new['draft']['approval']=None
    return {'added':added,'removed':removed,'direct':direct,'contextual':contextual,'context_only':contextual-direct,'V0':len(b),'V1':len(added|direct),'V2':len(added|contextual)}

def serialize(g):
    return {'nodes':[{'key':list(n),**d} for n,d in g.nodes(data=True)],'edges':[{'source':list(s),'target':list(t),**d} for s,t,d in g.edges(data=True)]}

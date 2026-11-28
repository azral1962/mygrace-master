"""Provisional, journey-scoped multi-role graph. No publication authority."""
import networkx as nx
from roles import hybrid,proxy,gate

def graph(journey, records, edges):
    g=nx.MultiDiGraph(journey=journey)
    by_event={}
    for r in records:
        i=r['id']; g.add_node(('evidence',i),type='evidence',**r)
        by_event.setdefault(r['event_id'],[]).append(r)
    def add(r,role,reason,context=()):
        if role=='unknown' or gate(r,role)=='unknown':return
        n=('role',journey,r['id'],role)
        g.add_node(n,type='role',role=role,status='provisional',reason=reason)
        g.add_edge(('evidence',r['id']),n,relation='SUPPORTS_CANDIDATE')
        for c in context:g.add_edge(('evidence',c['id']),n,relation='CONTEXT')
    for r in records:
        add(r,hybrid(r,proxy(r)),'hybrid lexical')
        if r['kind']=='intention':add(r,'quest','explicit intention')
        if r['kind']=='personal_meaning':add(r,'reflection','declared meaning')
    for e in edges:
        for s in by_event.get(e['source'],[]):
            for t in by_event.get(e['target'],[]):
                g.add_edge(('evidence',s['id']),('evidence',t['id']),relation=e['relation'])
                # A generic plan link alone cannot establish cancellation or realization.
                if e['relation']=='RELATES_TO_PLAN' and t['kind']=='intention' and s['modality']=='reported':
                    if hybrid(s,proxy(s))=='decision':add(s,'decision','decision candidate linked to intention',[t])
    return g

def candidates(g):
    result={n[1]:[] for n,d in g.nodes(data=True) if d['type']=='evidence'}
    for n,d in g.nodes(data=True):
        if d['type']=='role':result[n[2]].append(d['role'])
    return {k:sorted(v) for k,v in result.items()}

def plan(g):
    return [{'id':i,'roles':r,'status':'provisional' if r else 'abstained'} for i,r in candidates(g).items()]

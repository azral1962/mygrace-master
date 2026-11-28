"""Minimal append-only temporal event graph; no LLM or external database."""
import networkx as nx
from datetime import datetime
from copy import deepcopy

def dt(s):
    d=datetime.fromisoformat(s.replace('Z','+00:00'))
    if d.tzinfo is None: raise ValueError('Timezone required')
    return d

class EventStore:
    def __init__(self): self.records={}
    def append(self,e):
        e=deepcopy(e); k=e['event_id']; versions=self.records.setdefault(k,[])
        if e['revision']!=len(versions)+1: raise ValueError('Revision must be sequential')
        now=dt(e['recorded_at'])
        if versions and now<=dt(versions[-1]['recorded_at']): raise ValueError('Recording time must increase')
        interval=e.get('time',{}); a,b=interval.get('earliest'),interval.get('latest')
        if a and b and dt(a)>dt(b): raise ValueError('Invalid time interval')
        if e['status']=='completed' and b and dt(b)>now: raise ValueError('Completed event cannot have future latest time')
        if versions and e['owner_id']!=versions[0]['owner_id']: raise ValueError('Owner immutable')
        versions.append(e)
    def snapshot(self,as_of,owner):
        cutoff=dt(as_of); out={}
        for k,vs in self.records.items():
            eligible=[v for v in vs if v['owner_id']==owner and dt(v['recorded_at'])<=cutoff]
            if eligible: out[k]=deepcopy(eligible[-1])
        return out
    def graph(self,as_of,owner,audience):
        g=nx.MultiDiGraph(); records=self.snapshot(as_of,owner)
        for k,e in records.items():
            if e['ai_allowed'] and audience in e['audiences']:
                g.add_node(k,record=e)
        for a in g.nodes:
            for b in g.nodes:
                if a==b: continue
                x,y=records[a],records[b]
                if x['status']!='completed' or y['status']!='completed': continue
                end=x['time'].get('latest'); start=y['time'].get('earliest')
                if end and start and dt(end)<dt(start): g.add_edge(a,b,relation='PRECEDES',basis='interval_bounds')
        return g

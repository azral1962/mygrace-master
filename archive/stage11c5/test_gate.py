import unittest,json
from copy import deepcopy
from engine import load_store,review,dt
from datetime import timedelta
from threegraph import snapshot,revision
from gate import approve_graph,publish_graph
class GateTests(unittest.TestCase):
 def setUp(self):
  with open('development.jsonl') as f:c=json.loads(next(f))
  self.store=load_store(c); self.ctx=dict(owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of']); self.s=snapshot(self.store,self.ctx)
  for v in self.s['draft']['claims']:review(self.s['draft'],v['id'],'accepted')
  approve_graph(self.s,self.store)
 def test_publish(self):self.assertTrue(publish_graph(self.s,self.store))
 def test_context_only(self):
  # Reject the directly changed claim before approval; remaining accepted claim depends on it.
  k=next(iter(self.s['claims'])); review(self.s['draft'],self.s['draft']['claims'][0]['id'],'rejected');approve_graph(self.s,self.store)
  e=deepcopy(self.store.records[k[0]][-1]);e['revision']+=1;e['recorded_at']=(dt(self.ctx['as_of'])+timedelta(days=1)).isoformat();e['assertions'][0]['text']+=' revised';self.store.append(e)
  with self.assertRaises(ValueError):publish_graph(self.s,self.store)
 def test_tamper(self):
  self.s['draft']['claims'][0]['text']='invented'
  with self.assertRaises(ValueError):publish_graph(self.s,self.store)
 def test_no_approval(self):
  self.s.pop('graph_approval')
  with self.assertRaises(ValueError):publish_graph(self.s,self.store)

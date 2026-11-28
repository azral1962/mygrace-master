import unittest,json
from copy import deepcopy
from engine import load_store,review,approve,publish
from threegraph import snapshot,revision
from datetime import timedelta
from engine import dt

class Tests(unittest.TestCase):
    def setUp(self):
        with open('development.jsonl') as f:self.case=json.loads(next(f))
        c=self.case;self.s=load_store(c);self.ctx=dict(owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of'])
        self.old=snapshot(self.s,self.ctx)
    def change(self,revoke=False):
        e=deepcopy(self.s.records[self.case['events'][0]['event_id']][-1]);e['revision']+=1;e['recorded_at']=(dt(self.ctx['as_of'])+timedelta(days=1)).isoformat()
        if revoke:e['audiences']=['self']
        else:e['assertions'][0]['text']+=' (dikoreksi)'
        self.s.append(e);return snapshot(self.s,dict(self.ctx,as_of=e['recorded_at'],policy_at=e['recorded_at']))
    def accepted(self):
        for c in self.old['draft']['claims']:review(self.old['draft'],c['id'],'accepted')
        approve(self.old['draft'],self.s,self.ctx['policy_at'])
    def test_graphs(self):
        self.assertTrue(all(self.old[k].number_of_nodes()>0 for k in ('GE','GN','GS')))
    def test_grounding(self):
        self.assertTrue(all(any(d['relation']=='GROUNDS' for _,_,d in self.old['GS'].in_edges(n,data=True)) for n,d in self.old['GS'].nodes(data=True) if d['type']=='claim'))
    def test_context_propagation(self):
        delta=revision(self.old,self.change());self.assertEqual(len(delta['direct']),1);self.assertEqual(len(delta['context_only']),1)
    def test_preservation(self):
        self.accepted();new=self.change();delta=revision(self.old,new);self.assertEqual(sum(c['review']=='accepted' for c in new['draft']['claims']),len(new['claims'])-delta['V2']);self.assertIsNone(new['draft']['approval'])
    def test_revocation(self):
        self.accepted();new=self.change(True);delta=revision(self.old,new);self.assertEqual(len(delta['removed']),1);self.assertEqual(len(delta['context_only']),1)
        with self.assertRaises(ValueError):publish(self.old['draft'],self.s,self.ctx['policy_at'])
    def test_no_change(self):
        self.accepted();new=snapshot(self.s,self.ctx);delta=revision(self.old,new);self.assertEqual(delta['V2'],0);self.assertIsNone(new['draft']['approval'])
    def test_no_private_node(self):
        new=self.change(True);eid=self.case['events'][0]['event_id'];self.assertNotIn(('event',eid),new['GE']);self.assertFalse(any(d.get('record',{}).get('event_id')==eid or d.get('event_id')==eid for g in (new['GE'],new['GN'],new['GS']) for _,d in g.nodes(data=True)))
    def test_provisional(self):
        self.assertTrue(all(d['status']=='provisional' for _,d in self.old['GN'].nodes(data=True) if d['type']=='role'))

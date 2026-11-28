import unittest,json,copy
import engine
class Integrated(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  with open('observations.jsonl') as f:cls.cases=[json.loads(l) for l in f]
 def setUp(self):
  self.c=self.cases[0];self.s=engine.load_store(self.c);self.ctx=dict(owner=self.c['owner_id'],journey=self.c['case_id'],audience='family',as_of=self.c['as_of'],policy_at=self.c['as_of'])
 def test_prepare(self):
  r,e=engine.prepare(self.s,**self.ctx);self.assertTrue(r and e);self.assertTrue(all(x['role'] in engine.ROLES+('unknown',) for x in r))
 def test_factorial(self):
  r,e=engine.prepare(self.s,**self.ctx)
  for i in range(8):
   m=f'F{i:03b}';p=engine.prompt(r,e,m);v=json.loads(p.split('\n',1)[1]);self.assertEqual('relations' in v,bool(i&4));self.assertEqual('role_plan' in v,bool(i&2));self.assertEqual(len(v['records']),len(r));self.assertTrue(all('role' not in x for x in v['records']))
 def test_semantic(self):
  r,_=engine.prepare(self.s,**self.ctx);x=engine.fixture(r)['sentences'][0];x['text']='Saya sudah menjadi presiden.';d=engine.build(self.s,self.ctx,{'sentences':[x]});self.assertEqual(d['claims'][0]['verification'],'semantic_review_required');self.assertRaises(ValueError,engine.review,d,d['claims'][0]['id'],'accepted')
 def test_invalid(self):
  d=engine.build(self.s,self.ctx,{'sentences':[dict(text='x',ids=['bad'],modality='reported')]});self.assertEqual(d['quarantined'],1);self.assertFalse(engine.ready(d,self.s,self.ctx['policy_at']))
 def test_cancellation(self):
  c=next(c for c in self.cases if any('membatalkan rencana' in a['text'] for e in c['events'] for a in e['assertions']));s=engine.load_store(c);r,e=engine.prepare(s,c['owner_id'],c['case_id'],'family',c['as_of'],c['as_of']);self.assertTrue(any(x['modality']=='historical_intention' for x in r));self.assertTrue(any('membatalkan' in x['text'] for x in r))
 def test_privacy(self):
  for c in self.cases:
   s=engine.load_store(c);r,_=engine.prepare(s,c['owner_id'],c['case_id'],'family',c['as_of'],c['as_of']);self.assertFalse(any('SECRET_' in x['text'] or x['kind']=='ai_interpretation' for x in r))
 def accepted(self):
  d=engine.build(self.s,self.ctx)
  for c in d['claims']:engine.review(d,c['id'],'accepted')
  engine.approve(d,self.s,self.ctx['policy_at']);return d
 def test_approval(self):
  d=self.accepted();self.assertTrue(engine.publish(d,self.s,self.ctx['policy_at']));d['claims'][0]['text']+=' edited';self.assertRaises(ValueError,engine.publish,d,self.s,self.ctx['policy_at'])
 def test_revision(self):
  d=self.accepted();new=engine.correct_source(self.s,self.ctx,d['claims'][0]['ids'][0],'Saya mengoreksi catatan tersebut.','2026-11-29T00:00:00+00:00');self.assertRaises(ValueError,engine.publish,d,self.s,new['policy_at']);fresh=engine.refresh(d,self.s,new);self.assertIsNone(fresh['approval']);self.assertTrue(any(c['review']=='pending' for c in fresh['claims']));self.assertTrue(any(c['review']=='accepted' for c in fresh['claims']))
 def test_revocation(self):
  d=self.accepted();r,_=engine.prepare(self.s,**self.ctx);eid=next(x['event_id'] for x in r if x['id']==d['claims'][0]['ids'][0]);e=copy.deepcopy(self.s.records[eid][-1]);e['revision']+=1;e['recorded_at']='2026-11-29T00:00:00+00:00';e['audiences']=['self'];self.s.append(e);self.assertRaises(ValueError,engine.publish,d,self.s,e['recorded_at'])
 def test_defer(self):
  d=engine.build(self.s,self.ctx);engine.review(d,d['claims'][0]['id'],'deferred');self.assertFalse(engine.ready(d,self.s,self.ctx['policy_at']))
if __name__=='__main__':unittest.main()

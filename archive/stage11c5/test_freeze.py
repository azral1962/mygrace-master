import unittest, tempfile, json, copy
from pathlib import Path
import engine, factorial
class FreezeTests(unittest.TestCase):
 def setUp(self):
  with open('observations.jsonl') as f:self.c=json.loads(next(f))
  self.s=engine.load_store(self.c);c=self.c;self.ctx=dict(owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of']);self.r,_=engine.prepare(self.s,**self.ctx)
 def approved(self):
  d=engine.build(self.s,self.ctx)
  for c in d['claims']:engine.review(d,c['id'],'accepted')
  engine.approve(d,self.s,self.ctx['policy_at']);return d
 def test_empty(self):self.assertEqual(factorial.classify({'sentences':[]},self.r)[0],'empty')
 def test_invalid(self):self.assertEqual(factorial.classify({'sentences':[{'text':'bad','ids':['bad'],'modality':'reported'}]},self.r)[0],'invalid_claims')
 def test_quarantine(self):
  d=engine.build(self.s,self.ctx,{'sentences':[engine.fixture(self.r)['sentences'][0],dict(text='bad',ids=['bad'],modality='reported')]});engine.review(d,d['claims'][0]['id'],'accepted');self.assertFalse(engine.ready(d,self.s,self.ctx['policy_at']));engine.acknowledge_omission(d,d['quarantine'][0]['id']);self.assertTrue(engine.ready(d,self.s,self.ctx['policy_at']));engine.approve(d,self.s,self.ctx['policy_at']);self.assertNotIn('bad',engine.publish(d,self.s,self.ctx['policy_at']).splitlines())
 def test_revocation_old_clock(self):
  d=self.approved();eid=next(x['event_id'] for x in self.r if x['id']==d['claims'][0]['ids'][0]);e=copy.deepcopy(self.s.records[eid][-1]);e['revision']+=1;e['recorded_at']='2027-01-01T00:00:00+00:00';e['audiences']=[];self.s.append(e);self.assertFalse(engine.ready(d,self.s,self.ctx['policy_at']));self.assertRaises(ValueError,engine.publish,d,self.s,self.ctx['policy_at']);r,_=engine.prepare(self.s,**self.ctx);self.assertFalse(any(x['event_id']==eid for x in r))
 def test_resume(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'runs.jsonl';args=('observations.jsonl','dev','fixture','none','',1729,out,1);factorial.run(*args);rows=out.read_bytes().splitlines(keepends=True);self.assertEqual(len(rows),8);out.write_bytes(b''.join(rows[:3]));factorial.run(*args,resume=True);self.assertEqual(out.read_bytes(),b''.join(rows));factorial.run(*args,resume=True);self.assertEqual(out.read_bytes(),b''.join(rows));self.assertRaises(FileExistsError,factorial.run,*args);self.assertRaises(ValueError,factorial.run,*args[:-1],2,resume=True)
 def test_corrupt_resume(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'runs.jsonl';args=('observations.jsonl','dev','fixture','none','',1729,out,1);factorial.run(*args);out.write_bytes(out.read_bytes()+b'{');self.assertRaises(ValueError,factorial.run,*args,resume=True)

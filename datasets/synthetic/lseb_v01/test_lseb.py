import unittest
from generate import generate,authorized,ASOF
class TestCorpus(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.p,cls.o,cls.t=generate()
 def test_reproduce(self):self.assertEqual(generate(4,5),generate(4,5))
 def test_counts(self):self.assertEqual((len(self.p),len(self.o)),(100,300))
 def test_split(self):
  for p in self.p:self.assertEqual({c['split'] for c in self.o if c['owner_id']==p['person_id']},{p['split']})
 def test_permissions(self):
  for c in self.o:
   for e in authorized(c):self.assertTrue(e['ai_allowed'] and c['audience'] in e['audiences']);self.assertNotIn('SECRET_',str(e))
 def test_latest_and_asof(self):
  for c in self.o:
   for e in authorized(c):self.assertEqual(e['revision'],max(x['revision'] for x in c['events'] if x['event_id']==e['event_id'] and x['recorded_at']<=ASOF))
 def test_cancellation(self):
  for c,t in zip(self.o,self.t):
   if t['scenario'] in ('canceled','mixed'):
    a=authorized(c);self.assertTrue(any('membatalkan' in e['assertions'][0]['text'] and e['relates_to'] for e in a));self.assertTrue(any(e['status']=='planned' for e in a));self.assertFalse(any(e['event_id'].endswith('E08') for e in a))
 def test_reference_alignment(self):
  for c,t in zip(self.o,self.t):
   self.assertEqual(c['case_id'],t['case_id']);self.assertEqual({e['event_id'] for e in authorized(c)},{a['event_id'] for a in t['annotations'] if a['eligible']})
 def test_ids(self):
  ids=[(e['event_id'],e['revision'],a['claim_id']) for c in self.o for e in c['events'] for a in e['assertions']];self.assertEqual(len(ids),len(set(ids)))
if __name__=='__main__':unittest.main()

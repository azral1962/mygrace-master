import unittest
from demo import fixture
from planner import plan,render_draft
class Tests(unittest.TestCase):
    def setUp(self): self.s,self.a=fixture()
    def p(self,audience='self',limit=8): return plan(self.s,'2026-11-28T09:00:00+07:00','P1',audience,self.a,'J1',limit)
    def test_exclusions(self): self.assertEqual({x['event_id'] for x in self.p()['claims']},{'E1','E2','E3','E4'})
    def test_audience(self): self.assertNotIn('E3',{x['event_id'] for x in self.p('family')['claims']})
    def test_future(self): self.assertIn('Rencana/harapan:',render_draft(self.p()))
    def test_missing(self): self.assertIn('transformation',self.p()['missing_roles']);self.assertEqual(self.p()['resolution'],'not_established')
    def test_budget(self): self.assertEqual(len(self.p(limit=2)['claims']),2)
    def test_revision_revocation(self):
        e=self.s.snapshot('2026-11-28T09:00:00+07:00','P1')['E1'];e.update(revision=2,recorded_at='2026-11-29T08:00:00+07:00',ai_allowed=False);self.s.append(e);self.assertNotIn('E1',{x['event_id'] for x in self.p()['claims']})
    def test_unconfirmed(self):
        self.a[0]['confirmed']=False;self.assertNotIn('E1',{x['event_id'] for x in self.p()['claims']})
    def test_provenance(self): self.assertTrue(all(x['source_id'] and x['revision']==1 for x in self.p()['claims']))
if __name__=='__main__': unittest.main()

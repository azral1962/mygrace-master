import unittest
from copy import deepcopy
from demo import fixture
from hvest import *
class TestHVEST(unittest.TestCase):
    def setUp(self):
        self.s,self.a=fixture(); self.t='2026-11-28T09:00:00+07:00'; self.d=build(self.s,self.t,'P1','family',self.a,'J1')
    def accept(self):
        for c in self.d['claims']:review(self.d,c['id'],'accepted')
    def test_pending(self):
        with self.assertRaises(ValueError):approve(self.d,self.s)
    def test_publish(self):
        self.accept();approve(self.d,self.s);self.assertIn('Rencana/harapan',publish(self.d,self.s));self.assertNotIn('kolega',publish(self.d,self.s))
    def test_priority(self):self.assertEqual(next_question(self.d)['kind'],'intention')
    def test_reject(self):
        self.accept();c=self.d['claims'][0];review(self.d,c['id'],'rejected');approve(self.d,self.s);self.assertNotIn(c['text'],publish(self.d,self.s))
    def test_defer(self):
        self.accept();review(self.d,self.d['claims'][0]['id'],'deferred');self.assertFalse(ready(self.d,self.s))
    def test_revocation(self):
        self.accept();approve(self.d,self.s);e=deepcopy(self.s.records['E1'][-1]);e.update(revision=2,recorded_at='2026-11-28T10:00:00+07:00',ai_allowed=False);self.s.append(e)
        with self.assertRaises(ValueError):publish(self.d,self.s)
    def test_refresh(self):
        self.accept();e=deepcopy(self.s.records['E1'][-1]);e.update(revision=2,recorded_at='2026-11-28T10:00:00+07:00');e['assertions'][0]['text']='Saya mulai mengajar luring.';self.s.append(e);a=deepcopy(self.a);a[0]['revision']=2
        n=refresh(self.d,self.s,'2026-11-28T11:00:00+07:00',a);self.assertEqual(next(c for c in n['claims'] if c['event_id']=='E1')['status'],'pending');self.assertTrue(all(c['status']=='accepted' for c in n['claims'] if c['event_id']!='E1'))
    def test_edit_invalidates(self):
        self.accept();approve(self.d,self.s);review(self.d,self.d['claims'][0]['id'],'rejected')
        with self.assertRaises(ValueError):publish(self.d,self.s)

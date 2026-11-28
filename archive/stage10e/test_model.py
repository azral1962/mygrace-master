import unittest
from model import EventStore

def event(k='E1',rev=1,recorded='2026-11-28T08:00:00+07:00',status='completed',day='2026-11-20',ai=True,audiences=None):
    return dict(event_id=k,owner_id='P1',revision=rev,recorded_at=recorded,status=status,time={'earliest':day+'T08:00:00+07:00','latest':day+'T09:00:00+07:00'},ai_allowed=ai,audiences=audiences or ['self'],assertions=[{'claim_id':'C1','kind':'reported_fact','text':'Synthetic example','source_id':'S1'}])
class Tests(unittest.TestCase):
    def test_snapshot(self):
        s=EventStore(); s.append(event()); s.append(event(rev=2,recorded='2026-11-29T08:00:00+07:00'))
        self.assertEqual(s.snapshot('2026-11-28T09:00:00+07:00','P1')['E1']['revision'],1)
    def test_order(self):
        s=EventStore(); s.append(event()); s.append(event(k='E2',day='2026-11-21')); self.assertTrue(s.graph('2026-11-28T09:00:00+07:00','P1','self').has_edge('E1','E2'))
    def test_privacy(self):
        s=EventStore(); s.append(event(ai=False)); self.assertEqual(len(s.graph('2026-11-28T09:00:00+07:00','P1','self')),0)
    def test_future(self):
        s=EventStore(); s.append(event(status='planned',day='2026-12-01')); self.assertEqual(s.graph('2026-11-28T09:00:00+07:00','P1','self').number_of_edges(),0)
    def test_invalid(self):
        s=EventStore(); self.assertRaises(ValueError,s.append,event(day='2026-12-01'))
if __name__=='__main__': unittest.main()

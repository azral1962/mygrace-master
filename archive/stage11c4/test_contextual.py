import unittest
from contextual import graph,candidates,plan

def r(i,text,kind='reported_fact',modality='reported'):
    return dict(id=i,event_id=i,text=text,kind=kind,modality=modality)
class Tests(unittest.TestCase):
    def test_quest(self):self.assertIn('quest',candidates(graph('J',[r('a','Harapan saya sederhana','intention','prospective')],[]))['a'])
    def test_multiple(self):
        g=graph('J',[r('a','Saya membagikan pengalaman','intention','prospective')],[])
        self.assertEqual(candidates(g)['a'],['legacy','quest'])
    def test_scope(self):
        a=r('a','Saya mulai belajar'); self.assertNotEqual(set(graph('J1',[a],[])),set(graph('J2',[a],[])))
    def test_ai(self):self.assertEqual(candidates(graph('J',[r('a','Saya mulai belajar','ai_interpretation')],[]))['a'],[])
    def test_absent_context(self):
        g=graph('J',[r('a','Saya mulai belajar')],[dict(source='a',target='private',relation='RELATES_TO_PLAN')]);self.assertNotIn(('evidence','private'),g)
    def test_no_false_cancellation(self):
        g=graph('J',[r('a','Saya mencatat hal ini'),r('b','Saya ingin belajar','intention','prospective')],[dict(source='a',target='b',relation='RELATES_TO_PLAN')]);self.assertNotIn('decision',candidates(g)['a'])
    def test_provisional(self):self.assertEqual(plan(graph('J',[r('a','Saya mulai belajar')],[]))[0]['status'],'provisional')
    def test_context_link(self):
        g=graph('J',[r('a','Saya membatalkan acara'),r('b','Saya ingin belajar','intention','historical_intention')],[dict(source='a',target='b',relation='RELATES_TO_PLAN')]);self.assertTrue(any(d['relation']=='CONTEXT' for _,_,d in g.edges(data=True)))
if __name__=='__main__':unittest.main()

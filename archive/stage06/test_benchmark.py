import unittest
from benchmark import run,world,engine,SCENARIOS
class BenchmarkTests(unittest.TestCase):
 def test_reproducible(self):self.assertEqual(run(2),run(2))
 def test_counts(self):self.assertEqual(len(run(2)),96)
 def test_access(self):self.assertTrue(all(r['unauthorized']==0 for r in run(3)))
 def test_budget(self):self.assertTrue(all(r['questions']<=2 for r in run(3) if r['method'] in ('hvest_random','hvest_priority')))
 def test_no_stale(self):self.assertTrue(all(r['stale']==0 for r in run(3)))
 def test_full_review(self):self.assertTrue(all(r['precision'] in (1,None) for r in run(3) if r['method']=='hvest_full'))
 def test_no_unapproved_publication(self):self.assertTrue(all(r['published']==0 for r in run(3,0) if r['method'] in ('hvest_random','hvest_priority')))

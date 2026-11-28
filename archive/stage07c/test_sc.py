import unittest
from sc_hvest import run_case, METHODS
class Tests(unittest.TestCase):
 def test_reproducibility(self):
  self.assertEqual(run_case(1,'signal_shift',8,'sc_hvest'),run_case(1,'signal_shift',8,'sc_hvest'))
 def test_posterior(self):
  for s in ['ideal','signal_shift','no_signal']:
   x=run_case(2,s,16,'sc_hvest'); self.assertAlmostEqual(sum(x[k] for k in ['p_positive','p_null','p_negative']),1)
 def test_zero_budget(self):
  a=[run_case(3,'imperfect',0,m) for m in METHODS]; self.assertTrue(all(x['risk']==a[0]['risk'] for x in a)); self.assertTrue(all(x['recall']==1 for x in a))
 def test_risk_nonnegative(self):
  self.assertTrue(all(run_case(4,'fatigue',8,m)['risk']>=0 for m in METHODS))
if __name__=='__main__': unittest.main()

import unittest
import numpy as np
from advanced import run_case,run,analyze
class Tests(unittest.TestCase):
 def test_repeat(self): self.assertEqual(run_case(3,'imperfect',8,'random'),run_case(3,'imperfect',8,'random'))
 def test_budget(self):
  for m in ['random','risk_aware','type_priority']: self.assertEqual(run_case(0,'imperfect',8,m)['questions'],8)
 def test_perfect(self): self.assertEqual(run_case(0,'ideal',8,'full')['residual_risk'],0)
 def test_none(self):
  x=run_case(0,'imperfect',8,'none'); self.assertEqual(x['initial_risk'],x['residual_risk'])
 def test_common_world(self):
  self.assertEqual(run_case(0,'imperfect',8,'random')['initial_risk'],run_case(0,'imperfect',8,'risk_aware')['initial_risk'])
 def test_rows(self): self.assertEqual(len(run(2)),240)
if __name__=='__main__':unittest.main()

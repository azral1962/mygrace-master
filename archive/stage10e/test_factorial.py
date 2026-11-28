import unittest,json
import engine
from factorial import metrics,METHODS
from analyze import contrast
class FactorialTests(unittest.TestCase):
 def test_contrast(self):
  d={m:4+2*int(m[1])+3*int(m[2]) for m in METHODS}
  self.assertEqual(contrast(d,'T'),2);self.assertEqual(contrast(d,'H'),3);self.assertEqual(contrast(d,'TH'),0)
 def test_fault(self):
  r=dict(id='a',text='Saya belajar.',modality='reported')
  out={'sentences':[dict(text='Saya belajar.',ids=['a'],modality='reported'),dict(text='Saya menjadi profesor.',ids=['a'],modality='reported'),dict(text='x',ids=['b'],modality='reported'),dict(text='x',ids=['a'],modality='prospective')]}
  m=metrics(out,[r]); self.assertEqual([m[k] for k in ('exact','semantic_pending','invalid','modality_error')],[1,1,1,1])
 def test_empty(self):
  self.assertEqual(metrics({'sentences':[]},[])['reference_coverage'],None)
 def test_prompt_factors(self):
  for m in METHODS:
   payload=json.loads(engine.prompt([],[],m).split('\n',1)[1]);self.assertEqual('relations' in payload,m[1]=='1');self.assertEqual('role_plan' in payload,m[2]=='1')

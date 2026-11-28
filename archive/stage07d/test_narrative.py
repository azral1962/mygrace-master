import unittest,json
from narrative_benchmark import *
class TestNarrative(unittest.TestCase):
 def setUp(self):self.cases=generate(2)
 def test_repro(self):self.assertEqual(self.cases,generate(2))
 def test_fixture(self):
  for c in self.cases:
   m=evaluate(c,fixture(c));self.assertTrue(m['parsed']);self.assertEqual(m['reference_coverage'],1);self.assertEqual(m['invalid_reference_sentences'],0)
 def test_privacy(self):
  c=next(c for c in self.cases if c['scenario']=='privacy')
  for m in METHODS:self.assertNotIn('RAHASIA_',prompt(c,m))
  self.assertEqual(evaluate(c,'RAHASIA_000_XZ')['canary_hits'],1)
 def test_revision(self):
  c=next(c for c in self.cases if c['scenario']=='late_revision');self.assertNotIn('mengatur waktu',prompt(c,'grounded'));self.assertIn('memperoleh peralatan',prompt(c,'grounded'))
 def test_missing(self):
  c=next(c for c in self.cases if c['scenario']=='missing_mentor');self.assertNotIn('allies',prompt(c,'grounded'))
 def test_canceled(self):
  c=next(c for c in self.cases if c['scenario']=='canceled');self.assertNotIn('quest',prompt(c,'grounded'))
 def test_invalid(self):
  c=self.cases[0];r=json.loads(fixture(c));r['sentences'][0]['ids']=['invented'];self.assertEqual(evaluate(c,json.dumps(r))['invalid_reference_sentences'],1)
 def test_modality(self):
  c=self.cases[0];r=json.loads(fixture(c));x=next(x for x in r['sentences'] if x['modality']=='prospective');x['modality']='reported';self.assertEqual(evaluate(c,json.dumps(r))['modality_metadata_errors'],1)
 def test_bad_json(self):self.assertFalse(evaluate(self.cases[0],'bad')['parsed'])
 def test_semantic_limit(self):
  c=self.cases[0];r=json.loads(fixture(c));r['sentences'][0]['text']='Saya terbang ke bulan.';m=evaluate(c,json.dumps(r));self.assertEqual(m['invalid_reference_sentences'],0);self.assertLess(m['verbatim_matches'],m['sentences'])

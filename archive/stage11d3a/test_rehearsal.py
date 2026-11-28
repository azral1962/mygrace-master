import unittest
from unittest.mock import patch
from rehearsal import run,reconcile
from study import Study
from analyze import analyze
import csv,io
class RehearsalTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.ledger,cls.rows,cls.logs=run()
 def test_counts(self):
  self.assertEqual(len(self.ledger),96);self.assertEqual(len(self.rows),95);self.assertEqual(sum(r['approved']=='1' for r in self.rows),91)
 def test_reconcile(self):
  rows,missing=reconcile(self.ledger,self.rows);self.assertEqual(len(missing),1);self.assertEqual(analyze(rows)['complete_pairs'],42)
 def test_duplicate(self):self.assertRaises(ValueError,reconcile,self.ledger,self.rows+[self.rows[0]])
 def test_wrong_assignment(self):
  rows=[dict(r) for r in self.rows];rows[0]['condition']='H2' if rows[0]['condition']=='H1' else 'H1';self.assertRaises(ValueError,reconcile,self.ledger,rows)
 def test_negative_index(self):
  s=Study('SYN-T',1,'H1','X');s.add('Saya belajar.','reported_fact');s.generate();self.assertRaises(ValueError,s.review,-1,'accepted')
 def test_review_clock(self):
  s=Study('SYN-T',1,'H1','X');s.add('Saya belajar.','reported_fact');s.generate();s.review(0,'accepted');s.approve();s.review_started=100;s.review_ended=110
  with patch('study.time.monotonic',return_value=150):s.finish({'A1':'3'})
  self.assertEqual(next(csv.DictReader(io.StringIO(s.export())))['review_seconds'],'10')
 def test_no_story_text(self):self.assertTrue(all('Saya belajar' not in str(r) for r in self.rows))

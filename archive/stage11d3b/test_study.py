import unittest,csv,io
from study import Study
class Tests(unittest.TestCase):
 def make(self,c='H2',fn=None):
  s=Study('SYN-01',1,c,'X',fn);s.add('Saya belajar musik.','reported_fact','2020-01-01');return s
 def test_both(self):
  for c in ('H1','H2'):
   s=self.make(c);s.generate();s.review(0,'accepted');s.approve();s.finish({'A1':'4'});r=next(csv.DictReader(io.StringIO(s.export())));self.assertEqual(r['condition'],c);self.assertEqual(r['approved'],'1');self.assertNotIn('musik',s.export())
 def test_defer(self):
  s=self.make();s.generate();s.review(0,'deferred');self.assertRaises(ValueError,s.approve)
 def test_correction(self):
  s=self.make();s.generate();s.review(0,'accepted','Saya belajar piano.');self.assertEqual(s.rows[0]['verification'],'author_edited_unverified');s.approve();s.add('Saya berlatih.','reported_fact');self.assertIsNone(s.approval)
 def test_bad(self):
  s=self.make(fn=lambda p:({'sentences':[{'text':'x','ids':['missing'],'modality':'reported'}]},{}));s.generate();self.assertRaises(ValueError,s.review,0,'accepted');s.review(0,'rejected');self.assertRaises(ValueError,s.approve)
 def test_empty(self):
  s=self.make(fn=lambda p:({'sentences':[]},{}));self.assertRaises(ValueError,s.generate);s.finish({},'generation_error');self.assertIn('generation_error',s.export())
 def test_delete(self):
  s=self.make();s.generate();s.remove();self.assertFalse(s.events);self.assertFalse(s.rows)
 def test_scope(self):self.assertRaises(ValueError,Study,'REAL-1',1,'H1','X')
 def test_prompt(self):
  ps=[]
  for c in ('H1','H2'):
   s=self.make(c,lambda p:(ps.append(p) or {'sentences':[{'text':'Saya belajar musik.','ids':['E1@1:A1'],'modality':'reported'}]},{}));s.generate()
  self.assertNotIn('role_plan',ps[0]);self.assertIn('role_plan',ps[1]);self.assertIn('Kandidat peran kontekstual',ps[1])
if __name__=='__main__':unittest.main()

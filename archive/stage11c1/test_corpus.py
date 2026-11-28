import unittest,json, pathlib,collections
import engine
from build import build
P=pathlib.Path(__file__).parent
class CorpusTests(unittest.TestCase):
 def setUp(self):
  self.obs,self.refs=build()
 def records(self,c):
  return engine.prepare(engine.load_store(c),owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of'])
 def test_unique(self):
  self.assertEqual(len({c['owner_id'] for c in self.obs}),24)
  self.assertEqual(len({c['case_id'] for c in self.obs}),24)
 def test_reference_alignment(self):
  for c,r in zip(self.obs,self.refs):
   rows,_=self.records(c); ids={x['id'] for x in rows}; self.assertEqual(ids,set(r['required_ids']));self.assertFalse(ids.intersection(r['excluded_ids']))
 def test_privacy(self):
  for c in self.obs:
   rows,edges=self.records(c)
   for i in range(8): self.assertNotIn('RAHASIA',engine.prompt(rows,edges,f'F{i:03b}'))
 def test_cancellation(self):
  rows,edges=self.records(self.obs[0]);self.assertEqual(rows[0]['modality'],'historical_intention');self.assertTrue(any(e['relation']=='RELATES_TO_PLAN' for e in edges))
 def test_uncertainty(self):
  _,edges=self.records(self.obs[7]);self.assertFalse(any({e['source'],e['target']}=={'C08-J0-E0','C08-J0-E1'} for e in edges))
 def test_no_labels_in_input(self):
  for c in self.obs:self.assertFalse({'scenario','required_ids','forbidden_examples','excluded_ids'}.intersection(c))
 def test_revisions(self):
  rows,_=self.records(self.obs[8]);self.assertTrue(any('tiga lukisan' in x['text'] for x in rows));self.assertFalse(any('dua lukisan' in x['text'] for x in rows))
 def test_fixture(self):
  runs=[json.loads(x) for x in (P/'fixture.jsonl').read_text().splitlines()];self.assertEqual(len(runs),192);self.assertEqual(len({(r['case_id'],r['method']) for r in runs}),192);self.assertTrue(all(r['status']=='ok' for r in runs))
if __name__=='__main__':unittest.main()

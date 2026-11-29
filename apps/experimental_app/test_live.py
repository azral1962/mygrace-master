import unittest
from unittest.mock import patch
import live
class LiveTests(unittest.TestCase):
 def test_authorized_id_schema(self):
  schema=live.response_schema('instruction\n{"records":[{"id":"E1@2:A1"}]}')
  self.assertEqual(schema['properties']['sentences']['items']['properties']['ids']['items']['enum'],['E1@2:A1'])
  self.assertNotIn('enum',live.OUTPUT_SCHEMA['properties']['sentences']['items']['properties']['ids']['items'])
 def test_success(self):
  with patch('live.identity',return_value='abc'),patch('live.request',return_value={'done':True,'done_reason':'stop','response':'{"sentences":[]}','prompt_eval_count':10,'eval_count':5}) as m:
   out,meta=live.generate('test','model');self.assertEqual(meta['digest'],'abc');self.assertEqual(m.call_args.args[1]['options']['num_ctx'],8192);self.assertEqual(m.call_args.args[1]['format'],live.OUTPUT_SCHEMA);self.assertTrue(meta['actual_llm']);self.assertEqual(meta['seed'],1729)
 def test_truncation(self):
  with patch('live.identity',return_value='abc'),patch('live.request',return_value={'done':True,'done_reason':'length'}):
   with self.assertRaises(ValueError):live.generate('test','model')
 def test_changed_model(self):
  with patch('live.identity',side_effect=['abc','def']),patch('live.request',return_value={'done':True,'done_reason':'stop','response':'{}'}):
   with self.assertRaises(ValueError):live.generate('test','model')
 def test_no_fallback(self):
  with patch('live.identity',side_effect=OSError('offline')):
   with self.assertRaises(OSError):live.generate('test','model')

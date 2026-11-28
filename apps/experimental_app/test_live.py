import unittest
from unittest.mock import patch
import live
class LiveTests(unittest.TestCase):
 def test_success(self):
  with patch('live.identity',return_value='abc'),patch('live.request',return_value={'done':True,'done_reason':'stop','response':'{"sentences":[]}','prompt_eval_count':10,'eval_count':5}) as m:
   out,meta=live.generate('test','model');self.assertEqual(meta['digest'],'abc');self.assertEqual(m.call_args.args[1]['options']['num_ctx'],8192)
 def test_truncation(self):
  with patch('live.identity',return_value='abc'),patch('live.request',return_value={'done':True,'done_reason':'length'}):
   with self.assertRaises(ValueError):live.generate('test','model')
 def test_changed_model(self):
  with patch('live.identity',side_effect=['abc','def']),patch('live.request',return_value={'done':True,'done_reason':'stop','response':'{}'}):
   with self.assertRaises(ValueError):live.generate('test','model')
 def test_no_fallback(self):
  with patch('live.identity',side_effect=OSError('offline')):
   with self.assertRaises(OSError):live.generate('test','model')

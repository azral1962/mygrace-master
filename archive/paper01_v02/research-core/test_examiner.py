import unittest
from examiner import assess
class ExaminerTests(unittest.TestCase):
    def setUp(self):self.r=[dict(id='A',text='Saya ingin belajar.',modality='prospective')]
    def test_exact(self):self.assertEqual(assess(dict(text='Saya ingin belajar.',ids=['A'],modality='prospective'),self.r)['semantic'],'supported')
    def test_paraphrase(self):self.assertTrue(assess(dict(text='Saya berharap belajar.',ids=['A'],modality='prospective'),self.r)['requires_review'])
    def test_false_completion(self):self.assertTrue(assess(dict(text='Saya sudah belajar.',ids=['A'],modality='prospective'),self.r)['requires_review'])
    def test_invalid(self):self.assertEqual(assess(dict(text='Saya ingin belajar.',ids=['X'],modality='prospective'),self.r)['structural'],'invalid_reference')
    def test_modality(self):self.assertEqual(assess(dict(text='Saya ingin belajar.',ids=['A'],modality='reported'),self.r)['structural'],'modality_mismatch')
    def test_malformed(self):self.assertTrue(assess(None,self.r)['requires_review'])

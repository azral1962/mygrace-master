import unittest
from roles import gate,hybrid,propose,proxy
class Tests(unittest.TestCase):
 def r(self,text='Saya ingin belajar',kind='intention',modality='prospective'):return dict(id='a',text=text,kind=kind,modality=modality)
 def test_future(self):self.assertEqual(gate(self.r(),'outcome'),'unknown')
 def test_transform(self):self.assertEqual(gate(self.r('Saya mengganti alat','reported_fact','reported'),'transformation'),'unknown')
 def test_ai(self):self.assertEqual(gate(self.r(kind='ai_interpretation'),'quest'),'unknown')
 def test_conflict(self):self.assertEqual(hybrid(self.r(),'legacy'),'unknown')
 def test_agreement(self):self.assertEqual(hybrid(self.r(),'quest'),'quest')
 def test_provisional(self):self.assertEqual(propose(self.r(),'quest')['status'],'provisional')
 def test_invalid(self):self.assertEqual(gate(self.r(),'invented'),'unknown')
 def test_tie(self):self.assertEqual(proxy(self.r('langit biru')),'unknown')
if __name__=='__main__':unittest.main()

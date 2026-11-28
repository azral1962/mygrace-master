import unittest,tempfile, pathlib, sqlite3
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.exceptions import InvalidTag
from vault import Vault
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=pathlib.Path(self.tmp.name)/'vault.db';self.key=AESGCM.generate_key(bit_length=256);self.v=Vault(self.path,self.key);self.o='SYN-A';self.v.register(self.o);self.v.consent(self.o,'participation',True,'v1');self.e=self.v.put(self.o,'event',{'text':'SECRET_SYN_CANARY'})
 def tearDown(self):self.v.close();self.tmp.cleanup()
 def grant(self,p):self.v.consent(self.o,p,True,'v1')
 def test_default_deny(self):
  with self.assertRaises(PermissionError):self.v.read(self.o,self.e,'local_ai')
 def test_grant_revoke(self):
  self.grant('local_ai');self.assertEqual(self.v.read(self.o,self.e,'local_ai')['text'],'SECRET_SYN_CANARY');self.v.consent(self.o,'local_ai',False,'v1')
  with self.assertRaises(PermissionError):self.v.read(self.o,self.e,'local_ai')
 def test_cross_owner(self):
  self.v.register('SYN-B');self.v.consent('SYN-B','participation',True,'v1')
  with self.assertRaises(KeyError):self.v.owner_read('SYN-B',self.e)
  with self.assertRaises(KeyError):self.v.put('SYN-B','story',{},[self.e])
 def test_purpose_scope(self):
  self.grant('research_metrics')
  with self.assertRaises(PermissionError):self.v.read(self.o,self.e,'research_metrics')
 def test_metrics(self):
  self.grant('research_metrics');r=self.v.put(self.o,'metrics',{'A1':3,'condition':'H1'});self.assertEqual(self.v.read(self.o,r,'research_metrics')['A1'],3)
  with self.assertRaises(ValueError):self.v.put(self.o,'metrics',{'text':'secret'})
  with self.assertRaises(ValueError):self.v.put(self.o,'metrics',{'A1':'secret'})
 def test_ciphertext(self):self.assertNotIn(b'SECRET_SYN_CANARY',self.path.read_bytes())
 def test_tamper(self):
  with self.v.db:self.v.db.execute('UPDATE records SET data=? WHERE id=?',(b'bad',self.e))
  with self.assertRaises(InvalidTag):self.v.owner_read(self.o,self.e)
 def test_cascade(self):
  r=self.v.put(self.o,'role_graph',{},[self.e]);s=self.v.put(self.o,'story',{},[r]);other=self.v.put(self.o,'event',{});self.assertEqual(self.v.delete(self.o,self.e),3)
  with self.assertRaises(KeyError):self.v.owner_read(self.o,s)
  self.assertEqual(self.v.owner_read(self.o,other),{})
 def test_withdraw(self):
  self.v.withdraw(self.o);self.assertEqual(self.v.db.execute('SELECT count(*) FROM records').fetchone()[0],0)
  with self.assertRaises(PermissionError):self.v.owner_read(self.o,self.e)
  with self.assertRaises(PermissionError):self.grant('local_ai')
 def test_persistence(self):
  self.grant('local_ai');self.v.close();self.v=Vault(self.path,self.key);self.assertEqual(self.v.read(self.o,self.e,'local_ai')['text'],'SECRET_SYN_CANARY')
 def test_optional_independent(self):
  self.grant('local_ai');self.assertTrue(self.v.permitted(self.o,'local_ai'));self.assertFalse(self.v.permitted(self.o,'excerpts'))
 def test_provenance(self):
  with self.assertRaises(ValueError):self.v.put(self.o,'story',{})
 def test_synthetic_only(self):
  with self.assertRaises(ValueError):self.v.register('REAL-1')
 def test_participation_revoke(self):
  self.grant('local_ai');self.v.consent(self.o,'participation',False,'v1')
  with self.assertRaises(PermissionError):self.v.read(self.o,self.e,'local_ai')
if __name__=='__main__':unittest.main()

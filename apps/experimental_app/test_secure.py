import unittest,tempfile,pathlib,csv,io,threading,urllib.request,urllib.parse,urllib.error,secrets
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from vault import Vault
from secure_study import VaultStudy
from secure_app import Handler
from http.server import HTTPServer
import app
class TestSecure(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.v=Vault(pathlib.Path(self.tmp.name)/'db',AESGCM.generate_key(bit_length=256));self.x=VaultStudy(self.v,'SYN-001',1,'H2','X')
 def tearDown(self):self.v.close();self.tmp.cleanup()
 def grant(self,*ps):
  for p in ps:self.x.consent(p,True)
 def ready(self):self.grant('participation','local_ai','research_metrics');self.x.add('CANARY_FICTION','reported_fact');self.x.generate();self.x.review(0,'accepted');self.x.approve()
 def test_default_deny(self):
  with self.assertRaises(PermissionError):self.x.add('x','reported_fact')
  self.grant('participation');self.x.add('CANARY','reported_fact')
  with self.assertRaises(PermissionError):self.x.generate()
 def test_full(self):
  self.ready();self.x.finish({'A1':'4'},assistance='CANARY_FICTION');r=next(csv.DictReader(io.StringIO(self.x.export())));self.assertEqual(r['A1'],'4');self.assertEqual(r['assistance'],'yes');self.assertNotIn('CANARY',self.x.export());self.assertNotIn(b'CANARY',pathlib.Path(self.tmp.name,'db').read_bytes())
 def test_ai_revocation(self):
  self.ready();old=self.x.draft;self.x.consent('local_ai',False);self.assertFalse(self.x.s.rows);self.assertIsNone(self.x.s.approval)
  with self.assertRaises(KeyError):self.v.owner_read(self.x.owner,old)
  with self.assertRaises(PermissionError):self.x.generate()
 def test_metrics_revocation(self):
  self.ready();self.x.finish({'A1':'4'});self.x.consent('research_metrics',False)
  with self.assertRaises(PermissionError):self.x.export()
  self.grant('research_metrics')
  with self.assertRaises(PermissionError):self.x.export()
 def test_revocation_cascade_metrics(self):
  self.ready();self.x.finish({'A1':'4'});self.x.consent('local_ai',False);self.assertIsNone(self.x.metric)
  with self.assertRaises(PermissionError):self.x.export()
  self.x.consent('research_metrics',False)
 def test_withdraw(self):
  self.ready();self.x.finish({'A1':'4'});self.x.withdraw();self.assertEqual(self.v.db.execute('select count(*) from records').fetchone()[0],0)
  with self.assertRaises(PermissionError):self.x.export()
 def test_source_change(self):
  self.ready();old=self.x.draft;self.x.add('new','reported_fact');self.assertIsNone(self.x.s.approval)
  with self.assertRaises(KeyError):self.v.owner_read(self.x.owner,old)
 def test_schema(self):
  self.grant('participation','research_metrics')
  for m in ({'A1':99},{'period':3},{'completed':2},{'missing_reason_code':99}):
   with self.assertRaises(ValueError):self.v.put(self.x.owner,'metrics',m)
 def test_remove(self):
  self.ready();self.x.remove();self.assertEqual(self.v.db.execute('select count(*) from records').fetchone()[0],0)
class TestSecureHTTP(unittest.TestCase):
 def test_http(self):
  with tempfile.TemporaryDirectory() as d:
   # SQLite connection is created on the same thread that serves requests.
   info={};ready=threading.Event()
   def server():
    v=Vault(pathlib.Path(d)/'db',AESGCM.generate_key(bit_length=256))
    with HTTPServer(('127.0.0.1',0),Handler) as srv:
     srv.session=VaultStudy(v,'SYN-HTTP',1,'H1','X');srv.secret='test-only-secret';srv.capability=secrets.token_urlsafe(32);info['srv']=srv;ready.set();srv.serve_forever()
    v.close()
   t=threading.Thread(target=server,daemon=True);t.start();self.assertTrue(ready.wait(5));srv=info['srv'];url='http://127.0.0.1:'+str(srv.server_port);cookie=''
   def req(path='/',action=None,**kw):
    data=None if action is None else urllib.parse.urlencode(dict(token=app.TOKEN,action=action,**kw)).encode();r=urllib.request.Request(url+path,data=data,headers={'Cookie':cookie} if cookie else {})
    try:
     with urllib.request.urlopen(r,timeout=5) as a:return a.status,a.read().decode(),a.headers.get('Set-Cookie','')
    except urllib.error.HTTPError as e:return e.code,e.read().decode(),''
   try:
    with urllib.request.urlopen(url,timeout=5) as response:self.assertEqual(response.headers['Referrer-Policy'],'same-origin')
    bad_origin=urllib.request.Request(url,data=urllib.parse.urlencode(dict(token=app.TOKEN,action='login',secret='test-only-secret')).encode(),headers={'Origin':'null'})
    with self.assertRaises(urllib.error.HTTPError) as rejected:urllib.request.urlopen(bad_origin,timeout=5)
    self.assertEqual(rejected.exception.code,403);rejected.exception.close()
    self.assertEqual(req('/export')[0],403);self.assertEqual(req(action='add',text='x',kind='reported_fact',date='')[0],403)
    self.assertEqual(req(action='login',secret='wrong')[0],403);st,body,c=req(action='login',secret='test-only-secret');self.assertEqual(st,200);cookie=c.split(';')[0]
    for p in ('participation','local_ai','research_metrics'):self.assertEqual(req(action='consent',purpose=p,allowed='yes')[0],200)
    self.assertEqual(req(action='add',text='CANARY_HTTP',kind='reported_fact',date='')[0],200);self.assertEqual(req(action='generate')[0],200);self.assertEqual(req(action='review',i=0,decision='accepted',text='CANARY_HTTP')[0],200);self.assertEqual(req(action='approve')[0],200);self.assertEqual(req(action='finish',A1=4)[0],200)
    st,text,_=req('/export');self.assertEqual(st,200);self.assertNotIn('CANARY_HTTP',text);self.assertIn('SYN-HTTP',text)
    self.assertEqual(req(action='consent',purpose='research_metrics',allowed='no')[0],200);self.assertEqual(req('/export')[0],403)
    self.assertEqual(req(action='withdraw')[0],200);self.assertEqual(req('/export')[0],403)
   finally:srv.shutdown();t.join(5)

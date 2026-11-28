import unittest,threading,urllib.request,urllib.parse,http.cookiejar
from http.server import HTTPServer
import app
class HTTPTest(unittest.TestCase):
 def test_workflow(self):
  app.state=None;server=HTTPServer(('127.0.0.1',0),app.Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url='http://127.0.0.1:'+str(server.server_port)
  def post(action,**kw):
   with urllib.request.urlopen(url,urllib.parse.urlencode(dict(token=app.TOKEN,action=action,**kw)).encode()) as r:return r.read().decode()
  try:
   self.assertIn('MyGRACE',urllib.request.urlopen(url).read().decode());post('start',pid='SYN-99',period=1,condition='H2',topic='X');post('add',text='Saya belajar musik.',kind='reported_fact',date='2020-01-01');self.assertIn('Kandidat peran',post('generate'));post('review',i=0,decision='accepted',text='Saya belajar musik.');post('approve');post('finish',A1=4);self.assertIn('SYN-99',urllib.request.urlopen(url+'/export').read().decode());post('reset');self.assertIsNone(app.state)
  finally:server.shutdown();server.server_close();thread.join()

import unittest,tempfile,threading,json
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
import factorial
class Handler(BaseHTTPRequestHandler):
    n=0
    def log_message(self,*args): pass
    def send(self,obj,status=200):
        self.send_response(status);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps(obj).encode())
    def do_GET(self):
        self.send({'models':[{'name':'mock:1','digest':'mock-not-a-model'}]})
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        payload=json.loads(body['prompt'].split('\n',1)[1]); r=payload['records'][0]
        good={'sentences':[{'text':r['text'],'ids':[r['id']],'modality':r['modality']}]}
        i=Handler.n;Handler.n+=1
        if i==7:return self.send({'error':'synthetic failure'},503)
        responses=[good,{'sentences':[]},'not json',{'wrong':[]},{'sentences':[{'text':'bad','ids':['missing'],'modality':'reported'}]},good,good]
        v=responses[i];self.send({'response':v if isinstance(v,str) else json.dumps(v),'model':'mock:1','done_reason':'length' if i==5 else 'stop','prompt_eval_count':123,'eval_count':45})
class Transport(unittest.TestCase):
    def test_http(self):
        Handler.n=0; server=HTTPServer(('127.0.0.1',0),Handler); thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with tempfile.TemporaryDirectory() as d:
                out=Path(d)/'mock.jsonl'; args=('observations.jsonl','dev','ollama','mock:1',f'http://127.0.0.1:{server.server_port}',1729,out,1)
                factorial.run(*args); rows=[json.loads(x) for x in out.read_text().splitlines()]
                from collections import Counter
                counts=Counter(x['status'] for x in rows)
                self.assertEqual(counts,{'ok':2,'empty':1,'parse_error':1,'schema_error':1,'invalid_claims':1,'truncated':1,'transport_error':1})
                before=out.read_bytes();factorial.run(*args,resume=True);self.assertEqual(before,out.read_bytes());self.assertEqual(Handler.n,8)
                Path('mock_transport_summary.json').write_text(json.dumps({'backend':'mock HTTP, NOT LLM','counts':counts,'resume_duplicate_requests':Handler.n-8},indent=2))
        finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':unittest.main()

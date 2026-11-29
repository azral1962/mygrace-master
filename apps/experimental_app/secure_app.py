"""Single local session, synthetic only. Session capability is NOT institutional authentication."""
import argparse, json,os,secrets,tempfile,urllib.parse
from http.server import HTTPServer
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import app as legacy
from vault import Vault
from secure_study import VaultStudy
from study import QUESTIONS
from live import generate
class Handler(legacy.Handler):
    def valid_host(self):return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
    def authorized(self):
        return secrets.compare_digest(self.headers.get('Cookie',''), 'mg='+self.server.capability)
    def send(self,text,typ='text/html; charset=utf-8',status=200,cookie=None):
        self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','same-origin');self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'")
        if cookie:self.send_header('Set-Cookie',cookie)
        self.end_headers();self.wfile.write(text.encode())
    def render(self,error=''):
        x=self.server.session
        if x.withdrawn:return '<h1>Sesi sintetis ditarik.</h1>'
        consent=''.join(legacy.form('consent',f'<input type="hidden" name="purpose" value="{p}"><p>{p}: {"diizinkan" if x.v.permitted(x.owner,p) else "tidak diizinkan"}</p>'+legacy.select('allowed',[('no','Cabut / tidak setuju'),('yes','Setuju')])+legacy.button('Simpan izin')) for p in ('participation','local_ai','research_metrics'))
        if not x.v.permitted(x.owner,'participation'):
            return '<h1>MyGRACE — izin sintetis</h1>'+consent+legacy.form('withdraw',legacy.button('Tarik sesi dan hapus data'))
        legacy.state=x.s
        try: page=legacy.page(error)
        finally:legacy.state=None
        # Remove legacy reset action; server enforces action allowlist regardless of UI.
        page=page.replace(legacy.form('reset',legacy.button('Hapus sesi dari memori / mulai ulang')),'')
        return page.replace('</main>', '<h2>Persetujuan dan data</h2>'+consent+legacy.form('withdraw',legacy.button('Tarik sesi dan hapus data'))+'</main>')
    def do_GET(self):
        if not self.valid_host():return self.send('Forbidden',status=403)
        if not self.authorized():
            if self.path!='/':return self.send('Forbidden',status=403)
            return self.send('<h1>MyGRACE — akses lokal sintetis</h1>'+legacy.form('login','<label>Kode akses operator <input name="secret" type="password" required></label>'+legacy.button('Masuk')))
        if self.path=='/export':
            try:return self.send(self.server.session.export(),'text/csv; charset=utf-8')
            except Exception:return self.send('Export blocked',status=403)
        if self.path=='/provenance':
            try:return self.send(json.dumps(self.server.session.provenance(),ensure_ascii=False,indent=2),'application/json; charset=utf-8')
            except Exception:return self.send('Provenance unavailable',status=403)
        if self.path=='/':return self.send(self.render())
        self.send('Not found',status=404)
    def do_POST(self):
        if not self.valid_host() or self.path!='/':return self.send('Forbidden',status=403)
        if self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}'):return self.send('Forbidden',status=403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=20000:raise ValueError()
            d={k:v[-1] for k,v in urllib.parse.parse_qs(self.rfile.read(n).decode(),keep_blank_values=True).items()}
            a=d['action'];x=self.server.session
            if not secrets.compare_digest(d.get('token',''),legacy.TOKEN):return self.send('Forbidden',status=403)
            if a=='login':
                if not secrets.compare_digest(d.get('secret',''),self.server.secret):return self.send('Forbidden',status=403)
                self.server.capability=secrets.token_urlsafe(32)
                return self.send(self.render(),cookie='mg='+self.server.capability+'; HttpOnly; SameSite=Strict; Path=/')
            if not self.authorized():return self.send('Forbidden',status=403)
            if a=='consent':
                if d['purpose'] not in ('participation','local_ai','research_metrics') or d['allowed'] not in ('yes','no'):raise ValueError()
                x.consent(d['purpose'],d['allowed']=='yes')
            elif a=='withdraw':x.withdraw();self.server.capability=secrets.token_urlsafe(32);return self.send('Sesi ditarik.',cookie='mg=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/')
            elif a=='add':x.add(d['text'],d['kind'],d['date'])
            elif a=='correct':x.correct(d['event_id'],d['text'])
            elif a=='remove':x.remove()
            elif a=='generate':x.generate()
            elif a=='review':x.review(int(d['i']),d['decision'],d.get('text'))
            elif a=='approve':x.approve()
            elif a=='finish':x.finish({k:d.get(k,'') for k in QUESTIONS},d.get('reason',''),d.get('assistance',''))
            else:raise ValueError()
            self.send(self.render())
        except PermissionError:self.send('Izin tidak tersedia.',status=403)
        except Exception as exc:
            message=str(exc) if isinstance(exc,ValueError) else 'Permintaan gagal.'
            self.send(self.render(message) if self.authorized() else 'Permintaan gagal.',status=400)
def main():
    p=argparse.ArgumentParser();p.add_argument('--participant',default='SYN-001');p.add_argument('--period',type=int,default=1);p.add_argument('--condition',choices=['H1','H2'],default='H1');p.add_argument('--topic',choices=['X','Y'],default='X');p.add_argument('--model',default=os.getenv('MYGRACE_MODEL',''));p.add_argument('--port',type=int,default=8765);args=p.parse_args()
    # Ephemeral key and directory by default; this is not a durable personal vault deployment.
    with tempfile.TemporaryDirectory(prefix='mygrace-synthetic-') as d:
        v=Vault(os.path.join(d,'vault.db'),AESGCM.generate_key(bit_length=256));model=args.model
        legacy.MODE='ollama' if model else 'fixture'
        with HTTPServer(('127.0.0.1',args.port),Handler) as srv:
            srv.session=VaultStudy(v,args.participant,args.period,args.condition,args.topic,(lambda p:generate(p,model)) if model else None);srv.secret=secrets.token_urlsafe(24);srv.capability=secrets.token_urlsafe(32)
            print(f'Synthetic-only: http://127.0.0.1:{srv.server_port}\nOperator access code:',srv.secret,flush=True)
            try:srv.serve_forever()
            except KeyboardInterrupt:pass
            finally:v.close()
if __name__=='__main__':main()

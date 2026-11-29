"""Single-user localhost synthetic rehearsal. Never expose to LAN/internet."""
import os,secrets,json,html,urllib.parse
from http.server import HTTPServer,BaseHTTPRequestHandler
from study import Study,QUESTIONS
from live import generate
TOKEN=secrets.token_urlsafe(32); state=None
MODEL=os.getenv('MYGRACE_MODEL',''); MODE='ollama' if MODEL else 'fixture'
def esc(x):return html.escape(str(x),quote=True)
def form(action,body):return f'<form method="post"><input type="hidden" name="token" value="{TOKEN}"><input type="hidden" name="action" value="{action}">{body}</form>'
def select(name,options):return '<select name="'+name+'">'+''.join(f'<option value="{esc(v)}">{esc(t)}</option>' for v,t in options)+'</select>'
def button(t):return '<button>'+t+'</button>'
def page(error=''):
 s=state;out='<h1>MyGRACE <small>Laboratorium interaksi</small></h1><p class="notice">Hanya data fiktif. Tidak untuk penelitian manusia. Backend: '+esc(MODE)+' · Tidak ada publikasi.</p>'
 if error:out+='<p role="alert" class="notice">'+esc(error)+'</p>'
 if not s:out+= '<h2>1. Persiapan sesi</h2>'+form('start','<label>Kode sintetis <input name="pid" value="SYN-001" required></label><label>Periode '+select('period',[('1','1'),('2','2')])+'</label><label>Kondisi '+select('condition',[('H1','H1'),('H2','H2')])+'</label><label>Set pengalaman '+select('topic',[('X','X'),('Y','Y')])+'</label>'+button('Mulai sesi sintetis'))
 else:
  out+='<p>Sesi sintetis: '+esc(s.meta['participant_id'])+' · Periode '+esc(s.meta['period'])+'</p>'
  if not s.finished:
   out+='<h2>2. Catatan kehidupan</h2>'+form('add','<label>Pengalaman fiktif <textarea name="text" required maxlength="1200"></textarea></label><label>Jenis '+select('kind',[('reported_fact','Kejadian'),('subjective_experience','Perasaan'),('personal_meaning','Makna pribadi'),('intention','Rencana')])+'</label><label>Tanggal (opsional) <input type="date" name="date"></label>'+button('Tambah catatan'))
   for e in s.current_events():out+='<div class="card"><p>'+esc(e['assertions'][0]['text'])+'</p>'+form('correct','<input type="hidden" name="event_id" value="'+esc(e['event_id'])+'"><label>Koreksi catatan sumber <textarea name="text" required maxlength="1200">'+esc(e['assertions'][0]['text'])+'</textarea></label>'+button('Simpan koreksi sumber'))+'</div>'
   out+=form('generate',button('Buat draf kisah'))+'<h2>3. Periksa kisah</h2>'
   if s.failure=='generation_error':out+='<p role="alert" class="notice">Model belum menghasilkan draf yang valid. Periksa model lokal, coba kembali, atau akhiri sesi. Tidak ada draf contoh pengganti.</p>'
   if s.context_info:
    out+='<p>Semua kalimat harus diperiksa sebelum persetujuan. '+('Kalimat yang memerlukan perhatian ditampilkan lebih dahulu.' if s.meta['condition']=='H2' else 'Kalimat ditampilkan sesuai urutan draf.')+'</p>'
    if s.context_info.get('roles'):out+='<details><summary>Kandidat peran perjalanan (belum dikonfirmasi)</summary><pre>'+esc(json.dumps(s.context_info['roles'],ensure_ascii=False,indent=2))+'</pre></details>'
   for r in s.ordered():
    out+='<div class="card"><p>'+esc({'exact_source':'Sama dengan catatan sumber','semantic_review_required':'Periksa makna kalimat','author_edited_unverified':'Disunting pengarang; belum diverifikasi','invalid_reference':'Sumber tidak valid','modality_mismatch':'Status waktu tidak cocok'}.get(r['verification'],r['verification']))+' · '+esc({'pending':'Belum diperiksa','accepted':'Diterima','rejected':'Ditolak','deferred':'Ditunda'}.get(r['decision'],r['decision']))+'</p>'
    for evidence in getattr(s,'records',[]):
     if evidence['id'] in r['ids']:out+='<p>Sumber: '+esc(evidence['text'])+'</p>'
    bad=r['verification'] in ('invalid_reference','modality_mismatch');out+=form('review',f'<input type="hidden" name="i" value="{r["id"]}">'+('Klaim tidak valid; isi disembunyikan.' if bad else '<label>Kalimat <textarea name="text">'+esc(r['text'])+'</textarea></label>')+'<label>Keputusan '+select('decision',[('rejected','Keluarkan')] if bad else [('deferred','Tunda / belum yakin'),('accepted','Terima / koreksi'),('rejected','Tolak')])+'</label>'+button('Simpan keputusan'))+'</div>'
   out+='<h2>4. Kisah pilihan Anda</h2><div class="card">'+esc(s.story()).replace('\n','<br>')+'</div>'+form('approve',button('Setujui versi privat'))
   if s.approval:out+='<p>Versi privat disetujui. Ini bukan sertifikasi kebenaran.</p>'
   out+='<h2>5. Pengalaman interaksi</h2>'+form('finish',''.join('<label>'+esc(q)+select(k,[('','Lewati')]+[(str(i),str(i)) for i in range(1,6)])+'</label>' for k,q in QUESTIONS.items())+'<label>Alasan berhenti / tidak menyetujui <input name="reason"></label><label>Bantuan fasilitator <input name="assistance"></label>'+button('Akhiri sesi'))+form('remove',button('Hapus seluruh catatan dan draf'))
  else:out+='<h2>Sesi ditutup</h2><p>Ekspor hanya metrik sesi, tanpa teks kisah. Data fixture bukan data penelitian manusia.</p><a href="/export">Unduh CSV sintetis</a>'
  out+=form('reset',button('Hapus sesi dari memori / mulai ulang'))
 return '<!doctype html><html lang="id"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MyGRACE Lab</title><style>body{font:20px/1.55 system-ui,sans-serif;background:#f5f6f2;color:#20332f;max-width:840px;margin:auto;padding:22px}h1{color:#176758}small{font-size:16px}h2{font-size:24px;margin-top:32px}label{display:block;margin:14px 0}input,textarea,select,button{font:inherit;padding:10px;border:1px solid #78938a;border-radius:8px;max-width:100%;box-sizing:border-box}textarea{width:100%;min-height:90px;display:block}input,select,button{min-height:48px}input,select{display:block;width:100%}button{background:#176758;color:white;margin:8px 0;cursor:pointer}button:focus,a:focus,input:focus,textarea:focus,select:focus{outline:3px solid #764600;outline-offset:3px}.card,form{background:white;padding:16px;border-radius:10px;margin:12px 0}.notice{background:#ffedcc;padding:14px;border-radius:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere}a{color:#176758}.skip{display:inline-block;padding:10px}.card{overflow-wrap:anywhere}body{box-sizing:border-box;width:100%} @media(max-width:480px){body{padding:12px}form,.card{padding:12px}button{width:100%}h1 small{display:block}}</style></head><body><a class="skip" href="#main">Langsung ke isi</a><main id="main" tabindex="-1">'+out+'</main></body></html>'
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def send(self,text,typ='text/html; charset=utf-8',status=200):
  self.send_response(status);self.send_header('Content-Type',typ);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'");self.end_headers();self.wfile.write(text.encode())
 def do_GET(self):
  if self.path=='/export' and state and state.finished:self.send(state.export(),'text/csv; charset=utf-8')
  elif self.path=='/':self.send(page())
  else:self.send('Not found',status=404)
 def do_POST(self):
  global state
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=20000:raise ValueError('Ukuran permintaan tidak valid.')
   d={k:v[-1] for k,v in urllib.parse.parse_qs(self.rfile.read(n).decode(),keep_blank_values=True).items()}
   if not secrets.compare_digest(d.get('token',''),TOKEN):return self.send('Forbidden',status=403)
   a=d['action']
   if a=='start':
    if state:raise ValueError('Reset sesi dahulu.')
    state=Study(d['pid'],int(d['period']),d['condition'],d['topic'],(lambda p:generate(p,MODEL)) if MODEL else None)
   elif a=='reset':state=None
   elif not state:raise ValueError('Mulai sesi dahulu.')
   elif a=='add':state.add(d['text'],d['kind'],d['date'])
   elif a=='correct':state.correct(d['event_id'],d['text'])
   elif a=='remove':state.remove()
   elif a=='generate':state.generate()
   elif a=='review':state.review(int(d['i']),d['decision'],d.get('text'))
   elif a=='approve':state.approve()
   elif a=='finish':state.finish({k:d.get(k,'') for k in QUESTIONS},d.get('reason',''),d.get('assistance',''))
   else:raise ValueError('Aksi tidak dikenal.')
   self.send(page())
  except Exception as e:self.send(page(str(e) if isinstance(e,ValueError) else 'Permintaan gagal.'),status=400)
if __name__=='__main__':
 print('Synthetic-only MyGRACE lab: http://127.0.0.1:8765');HTTPServer(('127.0.0.1',8765),Handler).serve_forever()

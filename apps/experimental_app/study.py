"""Synthetic-only author interaction prototype; no publication or persistence."""
import csv,io,time,re,json,socket,urllib.error
from datetime import datetime,timezone
from copy import deepcopy
from engine import load_store,prepare,prompt,verify,digest,fixture,backend
from contextual import graph,plan
from threegraph import snapshot
from pipeline import prepare_generation, claim_rows, inspection, manifest
FAILURE_MESSAGES={
 'model_timeout':'Waktu tunggu model lokal habis. Catatan sumber tetap tersimpan; coba kembali atau akhiri sesi. Tidak ada penggantian otomatis ke fixture.',
 'model_unavailable':'Model lokal tidak tersedia atau gagal dihubungi. Periksa layanan Ollama dan coba kembali, atau akhiri sesi. Tidak ada penggantian otomatis ke fixture.',
 'malformed_output':'Keluaran model tidak sesuai format yang diharapkan. Catatan sumber tetap tersimpan; coba kembali atau akhiri sesi. Tidak ada penggantian otomatis ke fixture.',
 'generation_error':'Generasi gagal. Periksa model lokal dan coba kembali, atau hentikan sesi. Tidak ada penggantian otomatis ke fixture.',
}
def classify_generation_error(exc):
 if isinstance(exc,(TimeoutError,socket.timeout)):return 'model_timeout'
 if isinstance(exc,urllib.error.URLError):
  if isinstance(getattr(exc,'reason',None),(TimeoutError,socket.timeout)):return 'model_timeout'
  return 'model_unavailable'
 if isinstance(exc,OSError):return 'model_unavailable'
 if isinstance(exc,json.JSONDecodeError):return 'malformed_output'
 text=str(exc).lower()
 if 'timeout' in text or 'timed out' in text:return 'model_timeout'
 if 'malformed' in text or 'empty' in text or 'json' in text or 'incomplete' in text:return 'malformed_output'
 if 'unavailable' in text or 'offline' in text or 'connection' in text:return 'model_unavailable'
 return 'generation_error'
QUESTIONS={'A1':'Kisah ini terasa seperti kisah kehidupan saya sendiri.','A2':'Kisah ini mencerminkan pengalaman saya dengan tepat.','A3':'Makna yang disampaikan sesuai dengan pemahaman saya sendiri.','G1':'Saya dapat menentukan bagian kisah yang dipertahankan.','G2':'Saya dapat menolak interpretasi AI yang tidak sesuai.','G3':'Saya merasa tetap menjadi penulis kisah saya.','M1':'Proses ini membantu saya mengartikulasikan makna pengalaman saya.','B1':'Proses pemeriksaan kisah terasa melelahkan.','P1':'Saya memahami siapa yang dapat mengakses kisah saya.'}
FIELDS='participant_id period condition topic_set completed approved A1 A2 A3 G1 G2 G3 M1 B1 P1 total_seconds review_seconds questions corrections assistance missing_reason'.split()
KINDS={'reported_fact','subjective_experience','personal_meaning','intention'}
def safe_csv(s):
 return '\''+s if s.lstrip().startswith(('=','+','-','@')) else s
class Study:
 def __init__(self,participant,period,condition,topic,backend_fn=None):
  if not re.fullmatch(r'SYN-[A-Za-z0-9-]{1,24}',participant) or period not in (1,2) or condition not in ('H1','H2') or topic not in ('X','Y'):raise ValueError('Gunakan kode sintetis SYN-... dan alokasi yang valid.')
  self.meta=dict(participant_id=participant,period=period,condition=condition,topic_set=topic);self.events=[];self.rows=[];self.backend_fn=backend_fn;self.started=time.monotonic();self.review_started=None;self.review_ended=None;self.approval=None;self.finished=False;self.corrections=0;self.questions=0;self.scores={};self.failure='';self.telemetry={};self.context_info={}
  self.generation_manifest={};self.prepared=None;self.records=[]
 def invalidate(self):
  self.rows=[];self.records=[];self.approval=None;self.context_info={};self.review_started=None;self.review_ended=None;self.telemetry={};self.generation_manifest={};self.prepared=None;self.scores={};self.failure=''
 def current_events(self):
  store=load_store(dict(events=self.events));return [versions[-1] for versions in store.records.values()]
 def active(self):
  if self.finished:raise ValueError('Sesi sudah ditutup.')
 def add(self,text,kind,date=''):
  self.active();text=text.strip()
  if not text or len(text)>1200 or kind not in KINDS or len(self.current_events())>=16:raise ValueError('Isi, jenis, atau jumlah catatan tidak valid.')
  now=datetime.now(timezone.utc).isoformat();stamp=datetime.fromisoformat(date+'T00:00:00+07:00').isoformat() if date else None
  eid='E'+str(len(self.current_events())+1);e=dict(event_id=eid,owner_id=self.meta['participant_id'],journey_id='J1',revision=1,recorded_at=now,status='intended' if kind=='intention' else 'completed',time=dict(earliest=stamp,latest=stamp),ai_allowed=True,audiences=['private'],assertions=[dict(claim_id='A1',kind=kind,text=text,source_id=eid)])
  load_store(dict(events=self.events+[e]));self.events.append(e);self.invalidate()
 def correct(self,event_id,text):
  self.active();text=text.strip()
  if not text or len(text)>1200:raise ValueError('Teks koreksi tidak valid.')
  event=next((e for e in self.current_events() if e['event_id']==event_id),None)
  if event is None:raise ValueError('Catatan tidak tersedia.')
  event=deepcopy(event);event['revision']+=1;event['recorded_at']=datetime.now(timezone.utc).isoformat()
  event['assertions'][0]['text']=text;event['assertions'][0]['source_id']=event_id+'-correction-'+str(event['revision'])
  load_store(dict(events=self.events+[event]));self.events.append(event);self.corrections+=1;self.invalidate()
 def remove(self):
  self.active();self.events=[];self.invalidate()
 def generate(self):
  self.active();self.invalidate()
  if not self.events:raise ValueError('Masukkan catatan terlebih dahulu.')
  store=load_store(dict(events=self.events));now=datetime.now(timezone.utc).isoformat();ctx=dict(owner=self.meta['participant_id'],journey='J1',audience='private',as_of=now,policy_at=now);records,edges=prepare(store,**ctx);self.records=records
  try:
   self.prepared=prepare_generation(store,ctx,self.meta['condition']);p=self.prepared['prompt']
   output,telemetry=self.backend_fn(p) if self.backend_fn else (fixture(records),{'backend':'fixture','actual_llm':False})
   self.telemetry=telemetry
   self.rows=claim_rows(output,records);self.context_info=inspection(self.prepared,self.rows)
   self.generation_manifest=manifest(self.prepared,self.events,output,telemetry)
   self.review_started=time.monotonic()
  except Exception as exc:
   code=classify_generation_error(exc)
   self.invalidate();self.failure=code;raise ValueError(FAILURE_MESSAGES[code]) from None
 def ordered(self):
  return sorted(self.rows,key=lambda r:(r['decision']!='pending',r['verification']=='exact_source',r['modality']=='reported')) if self.meta['condition']=='H2' else self.rows
 def review(self,i,decision,text=None):
  self.active();
  if type(i) is not int or not 0<=i<len(self.rows):raise ValueError("Identitas klaim tidak valid.")
  r=self.rows[i]
  if decision not in ('accepted','rejected','deferred'):raise ValueError('Keputusan tidak valid.')
  if r['verification'] in ('invalid_reference','modality_mismatch') and decision!='rejected':raise ValueError('Klaim karantina hanya dapat dikeluarkan.')
  if text is not None and decision=='accepted':
   text=text.strip()
   if not text or len(text)>1800:raise ValueError('Teks koreksi tidak valid.')
   if text!=r['text']:self.corrections+=1;r['text']=text;r['verification']='author_edited_unverified'
  r['decision']=decision;self.questions+=1;self.approval=None;self.review_ended=None
  if self.prepared:self.context_info=inspection(self.prepared,self.rows)
 def story(self):return '\n\n'.join(r['text'] for r in self.rows if r['decision']=='accepted')
 def approve(self):
  self.active()
  if not self.generation_manifest or self.generation_manifest['source_sha256']!=digest(self.events):raise ValueError('Sumber berubah. Buat dan periksa ulang draf.')
  if not self.story() or any(r['decision'] not in ('accepted','rejected') for r in self.rows):raise ValueError('Selesaikan review semua klaim terlebih dahulu.')
  self.approval=digest([self.events,self.rows,self.story()]);self.review_ended=time.monotonic();return self.story()
 def finish(self,scores,reason='',assistance=''):
  self.active()
  if any(k not in QUESTIONS or v not in ('','1','2','3','4','5') for k,v in scores.items()):raise ValueError('Skor tidak valid.')
  if not self.approval and not reason.strip():raise ValueError('Catat alasan jika belum menyetujui kisah.')
  self.scores=scores;self.failure=reason or self.failure;self.assistance=assistance;self.ended=time.monotonic();self.finished=True
 def export(self):
  if not self.finished:raise ValueError('Tutup sesi dahulu.')
  approved=bool(self.approval and self.approval==digest([self.events,self.rows,self.story()]));row=dict(self.meta,completed=int(approved),approved=int(approved),**self.scores,total_seconds=round(self.ended-self.started,2),review_seconds=round((self.review_ended if self.review_ended is not None else self.ended)-self.review_started,2) if self.review_started else '',questions=self.questions,corrections=self.corrections,assistance=safe_csv(self.assistance),missing_reason=safe_csv(self.failure))
  f=io.StringIO();w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerow(row);return f.getvalue()

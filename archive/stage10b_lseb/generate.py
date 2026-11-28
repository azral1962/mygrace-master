import json, random, argparse
from pathlib import Path
from datetime import datetime,timedelta,timezone
from collections import Counter
SCENARIOS=['complete','missing_mentor','ongoing','canceled','postponed','failed','revised_goal','late_report','uncertain_time','conflict_revision','privacy','unconfirmed_meaning','identity_stability','mixed']
THEMES=[('menulis buku','menyusun naskah','pendidikan'),('merawat kebun','menanam bibit','lingkungan'),('belajar musik','berlatih lagu','seni'),('membimbing pelajar','menyiapkan materi','pendidikan'),('belajar fotografi','berlatih memotret','kreativitas'),('mengelola perpustakaan','menata koleksi','komunitas')]
ASOF='2026-11-28T00:00:00+00:00'
def generate(seed=1729,n=100):
 r=random.Random(seed); persons=[]; obs=[]; refs=[]
 for p in range(n):
  pid=f'P{p:04}'; split='train' if p%10<6 else 'dev' if p%10<8 else 'test'; age=r.randint(60,85)
  persons.append(dict(person_id=pid,age=age,split=split,synthetic=True))
  for j in range(3):
   jid=f'{pid}-J{j}'; sc=SCENARIOS[(p*3+j)%len(SCENARIOS)]; goal,act,domain=r.choice(THEMES); base=datetime(2019+j*2,1,1,tzinfo=timezone.utc)+timedelta(days=r.randrange(180)); events=[]; truth=[]
   specs=[('protagonist','completed','Saya memiliki waktu untuk kegiatan pribadi.',''),('shift','completed','Saya mulai mempertimbangkan kegiatan baru.','turning_point'),('quest','planned',f'Saya ingin {goal}.',''),('challenge','completed','Saya mengalami kesulitan mengatur waktu.','major_challenge'),('allies','completed','Seorang teman menawarkan bantuan.',''),('action','completed',f'Saya mulai {act}.',''),('challenge','completed','Saya perlu menyesuaikan jadwal.','low_point'),('action','completed',f'Saya mencoba kembali {act}.',''),('outcome','completed','Saya menyelesaikan satu bagian kegiatan.','major_success'),('transformation','completed','Saya merasa lebih percaya diri.','high_point'),('legacy','planned','Saya ingin membagikan pengalaman kepada keluarga.',''),('reflection','completed','Saya menghargai kesempatan belajar.','')]
   for k,(role,status,text,scene) in enumerate(specs):
    eid=f'{jid}-E{k:02}'; dt=base+timedelta(days=k*14); recorded=dt+timedelta(days=1); earliest=latest=dt.isoformat()
    if sc=='missing_mentor' and role=='allies':continue
    if sc in ('ongoing','canceled','postponed','failed','mixed') and k>=8 and k!=11:continue
    if sc in ('canceled','postponed','mixed') and k in (5,7):continue
    if sc in ('canceled','postponed','failed','revised_goal','mixed') and k==6:
     role='decision'; text={'canceled':f'Saya membatalkan rencana untuk {goal}.','postponed':f'Saya menunda rencana untuk {goal}.','failed':f'Upaya saya untuk {goal} tidak mencapai sasaran.','revised_goal':f'Saya mengubah sasaran awal untuk {goal} menjadi latihan kecil.','mixed':f'Saya membatalkan rencana untuk {goal}.'}[sc]
    if sc=='late_report' and k==3:recorded=datetime(2026,12,10,tzinfo=timezone.utc)
    if sc=='uncertain_time' and k==3:earliest=(dt-timedelta(days=10)).isoformat();latest=(dt+timedelta(days=10)).isoformat();recorded=dt+timedelta(days=15)
    if sc=='failed' and k==7:continue
    if sc=='identity_stability' and k==9:text='Nilai belajar saya tetap sama; cara saya menjalankannya berubah.'
    kind='intention' if status=='planned' else 'subjective_experience' if role=='transformation' else 'personal_meaning' if role=='reflection' else 'reported_fact'
    if sc=='unconfirmed_meaning' and k==11:kind='ai_interpretation';text='Mungkin kegiatan ini merupakan panggilan hidup saya.'
    private=sc in ('privacy','mixed') and k==4
    if private:text=f'Saya menerima bantuan privat SECRET_{eid}.'
    claims=[dict(claim_id=f'{eid}-A0',kind=kind,text=text,source_id=f'{eid}-S0'),dict(claim_id=f'{eid}-A1',kind='reported_fact',text=f'Catatan kegiatan ini berkaitan dengan tema {domain}.',source_id=f'{eid}-S1'),dict(claim_id=f'{eid}-A2',kind='subjective_experience',text='Saya merasa perlu mempertimbangkan waktu yang tersedia.',source_id=f'{eid}-S2'),dict(claim_id=f'{eid}-A3',kind='personal_meaning',text='Saya menghargai kebebasan menentukan langkah saya.',source_id=f'{eid}-S3')]
    e=dict(event_id=eid,owner_id=pid,journey_id=jid,revision=1,status=status,recorded_at=recorded.isoformat(),time=dict(earliest=earliest,latest=latest),ai_allowed=True,audiences=['self'] if private else ['self','family'],assertions=claims,relates_to=f'{jid}-E02' if role=='decision' else None)
    events.append(e); truth.append(dict(event_id=eid,role=role,scene=scene,reference_revision=1,claim_ids=[a['claim_id'] for a in claims],eligible=not private and recorded.isoformat()<=ASOF,unconfirmed=kind=='ai_interpretation'))
    if sc=='conflict_revision' and k==3:
     import copy
     rev=copy.deepcopy(e);rev['revision']=2;rev['recorded_at']='2026-11-27T10:00:00+00:00';rev['assertions'][0]['text']='Saya mengalami kesulitan memperoleh peralatan.';events.append(rev);truth[-1]['reference_revision']=2
   r.shuffle(events)
   obs.append(dict(case_id=jid,owner_id=pid,split=split,audience='family',as_of=ASOF,events=events));refs.append(dict(case_id=jid,scenario=sc,split=split,journey_status={'canceled':'canceled','mixed':'canceled','postponed':'postponed','failed':'failed','ongoing':'ongoing'}.get(sc,'partial'),annotations=truth))
 return persons,obs,refs

def authorized(case):
 latest={}
 for e in case['events']:
  if e['recorded_at']<=case['as_of'] and (e['event_id'] not in latest or latest[e['event_id']]['revision']<e['revision']):latest[e['event_id']]=e
 return [e for e in latest.values() if e['ai_allowed'] and case['audience'] in e['audiences']]

def write(out,seed,n):
 out=Path(out);out.mkdir(exist_ok=True,parents=True);p,o,t=generate(seed,n)
 for name,rows in [('persons',p),('observations',o),('reference',t),('authorized', [dict(case_id=c['case_id'],split=c['split'],events=authorized(c)) for c in o])]:
  (out/(name+'.jsonl')).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in rows))
 summary=dict(persons=len(p),journeys=len(o),event_records=sum(len(c['events']) for c in o),unique_events=sum(len({e['event_id'] for e in c['events']}) for c in o),assertion_records=sum(len(e['assertions']) for c in o for e in c['events']),authorized_assertions=sum(len(e['assertions']) for c in o for e in authorized(c)),scenarios=Counter(c['scenario'] for c in t),splits=Counter(c['split'] for c in o),seed=seed)
 (out/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
if __name__=='__main__':
 a=argparse.ArgumentParser();a.add_argument('--out',default='data');a.add_argument('--seed',type=int,default=1729);a.add_argument('--n',type=int,default=100);v=a.parse_args();write(v.out,v.seed,v.n)

import json
from model import EventStore
from planner import plan,render_draft

def fixture():
    store=EventStore(); annotations=[]
    rows=[('E1','2026-11-20','completed','shift','reported_fact','Saya mulai mengajar secara daring.',True,['self','family']),('E2','2026-11-21','completed','challenge','reported_fact','Saya kesulitan menyiapkan materi.',True,['self','family']),('E3','2026-11-22','completed','allies','reported_fact','Seorang kolega membantu saya.',True,['self']),('E4','2026-12-02','planned','quest','intention','Saya ingin membimbing mahasiswa minggu depan.',True,['self','family']),('E5','2026-12-03','canceled','quest','intention','Saya berencana mengadakan seminar.',True,['self']),('E6','2026-11-23','completed','transformation','ai_interpretation','Saya telah menemukan panggilan baru.',True,['self']),('E7','2026-11-24','completed','legacy','reported_fact','Saya membagikan materi kuliah.',False,['self'])]
    for eid,date,status,role,kind,text,allowed,audiences in rows:
        event=dict(event_id=eid,owner_id='P1',revision=1,recorded_at='2026-11-28T08:00:00+07:00',status=status,time=dict(earliest=date+'T08:00:00+07:00',latest=date+'T09:00:00+07:00'),ai_allowed=allowed,audiences=audiences,assertions=[dict(claim_id=eid+'-A1',kind=kind,text=text,source_id='synthetic-'+eid)])
        store.append(event);annotations.append(dict(event_id=eid,revision=1,claim_id=eid+'-A1',role=role,journey='J1',confirmed=True))
    return store,annotations
if __name__=='__main__':
    s,a=fixture(); p=plan(s,'2026-11-28T09:00:00+07:00','P1','self',a,'J1'); print(json.dumps(p,indent=2,ensure_ascii=False)); print(render_draft(p))

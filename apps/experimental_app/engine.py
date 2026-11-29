"""Integrated research prototype. Exact evidence verification, not semantic entailment."""
import json, hashlib, re, urllib.request, os, time
from copy import deepcopy
from model import EventStore, dt

ROLES=('protagonist','shift','quest','allies','challenge','transformation','legacy','action','outcome','decision','reflection')
def infer(text,kind):
    t=text.lower()
    for role, pattern in [('decision',r'membatalkan|menunda|mengubah sasaran|tidak mencapai sasaran'),('legacy',r'membagikan pengalaman'),('allies',r'teman|sahabat|mentor'),('challenge',r'kesulitan|menyesuaikan jadwal'),('shift',r'mempertimbangkan kegiatan baru'),('transformation',r'lebih percaya diri|cara saya menjalankannya berubah'),('outcome',r'menyelesaikan satu bagian'),('action',r'saya mulai|saya mencoba kembali'),('protagonist',r'memiliki waktu untuk kegiatan')]:
        if re.search(pattern,t): return role
    if kind=='intention': return 'quest'
    if kind=='personal_meaning': return 'reflection'
    return 'unknown'
def digest(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def load_store(case):
    s=EventStore()
    for e in sorted(case['events'],key=lambda e:(e['event_id'],e['revision'])):s.append(e)
    return s

def policy_head(store,owner,minimum):
    """All committed revisions apply immediately; no scheduled policy changes."""
    return max([minimum]+[v[-1]['recorded_at'] for v in store.records.values() if v and v[-1]['owner_id']==owner],key=dt)

def prepare(store,owner,journey,audience,as_of,policy_at):
    if dt(policy_at)<dt(as_of):raise ValueError('policy time precedes snapshot')
    g=store.graph(as_of,owner,audience); current=store.snapshot(policy_head(store,owner,policy_at),owner)
    records=[]; events={}
    for eid in g:
        e=g.nodes[eid]['record']; cur=current.get(eid)
        if e.get('journey_id')!=journey or not cur or not cur['ai_allowed'] or audience not in cur['audiences']:continue
        events[eid]=e
        for a in e['assertions']:
            if a['kind']=='ai_interpretation':continue
            mod='prospective' if a['kind']=='intention' else 'reported'
            if e['status'] in ('canceled','postponed') and mod=='prospective':mod='historical_intention'
            r=dict(id=f"{eid}@{e['revision']}:{a['claim_id']}",event_id=eid,revision=e['revision'],claim_id=a['claim_id'],source_id=a['source_id'],text=a['text'],kind=a['kind'],modality=mod,status=e['status'],time=e['time'],recorded_at=e['recorded_at'],role=infer(a['text'],a['kind']))
            records.append(r)
    edges=[dict(source=a,target=b,relation='PRECEDES') for a,b in g.edges() if a in events and b in events]
    edges += [dict(source=eid,target=e['relates_to'],relation='RELATES_TO_PLAN') for eid,e in events.items() if e.get('relates_to') in events]
    # A canceled/postponed/revised plan is a historical intention, not an active promise.
    decisions={x['target'] for x in edges if x['relation']=='RELATES_TO_PLAN'}
    for r in records:
        if r['event_id'] in decisions and r['modality']=='prospective':r['modality']='historical_intention'
    return records,edges

def plan(records,limit=16):
    # No reference annotations; prefer diverse roles, then deduplicate identical text.
    selected=[]; seen=set(); roles=set()
    candidates=sorted(records,key=lambda r:(r['time']['earliest'] or '',r['id']))
    for diverse in (True,False):
        for r in candidates:
            if r['text'] in seen or (diverse and (r['role']=='unknown' or r['role'] in roles)):continue
            if len(selected)>=limit:break
            selected.append(r);seen.add(r['text']);roles.add(r['role'])
    return sorted(selected,key=lambda r:(r['time']['earliest'] or '',r['id']))

def prompt(records,edges,method):
    if not re.fullmatch('F[01]{3}',method):raise ValueError('invalid method')
    T,H,G=map(int,method[1:]); payload={'records':[{k:v for k,v in r.items() if k!='role'} for r in records]}
    if T:payload['relations']=edges
    if H:payload['role_plan']=[{'id':r['id'],'role':r['role']} for r in plan(records)]
    instruction='Tulis kisah orang pertama dalam bahasa Indonesia. Jangan tambah fakta atau makna. Pertahankan status rencana, termasuk pembatalan. Jangan memaksakan akhir positif. Kembalikan objek JSON dengan daftar sentences. Setiap entri berisi text (kalimat), ids (daftar nilai id persis dari records), dan modality (satu nilai persis sama dengan bidang modality pada semua catatan yang dirujuk: reported untuk kejadian/perasaan/makna, prospective hanya untuk rencana aktif, historical_intention untuk rencana dibatalkan/ditunda/diubah; jangan gabungkan catatan dengan modality berbeda dalam satu entri). Jangan menyalin nama bidang atau contoh sebagai nilai. Satu klaim atomik per entri.'
    if H:instruction+=' Gunakan rencana peran sebagai panduan fleksibel, bukan fakta tambahan.'
    if G:instruction+=' Setiap entri harus didukung sepenuhnya oleh sumber yang dirujuk; jangan membuat hubungan sebab-akibat baru.'
    return instruction+'\n'+json.dumps(payload,ensure_ascii=False)

def fixture(records):return {'sentences':[dict(text=r['text'],ids=[r['id']],modality=r['modality']) for r in plan(records)]}
def backend(p,model,url='http://localhost:11434'):
    data={'model':model,'prompt':p,'stream':False,'format':'json','options':{'temperature':0,'num_predict':1800}}
    start=time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(url.rstrip('/')+'/api/generate',json.dumps(data).encode(),{'Content-Type':'application/json'}),timeout=180) as f:r=json.load(f)
    return json.loads(r['response']),dict(latency=time.perf_counter()-start,input_tokens=r.get('prompt_eval_count'),output_tokens=r.get('eval_count'))

def verify(row,records):
    ref={r['id']:r for r in records}
    if not isinstance(row,dict) or not isinstance(row.get('text'),str) or not row['text'].strip() or not isinstance(row.get('ids'),list) or not row['ids'] or not all(isinstance(i,str) and i in ref for i in row['ids']):return 'invalid_reference'
    rs=[ref[i] for i in row['ids']]
    if any(r['modality']!=row.get('modality') for r in rs):return 'modality_mismatch'
    if len(rs)==1 and row['text']==rs[0]['text']:return 'exact_source'
    return 'semantic_review_required'

def build(store,context,output=None,method='F111'):
    records,edges=prepare(store,**context)
    if output is None:output=fixture(records)
    if not isinstance(output,dict) or not isinstance(output.get('sentences'),list):raise ValueError('invalid output')
    claims=[]; quarantine=[]; ref={r['id']:r for r in records}
    for row in output['sentences']:
        v=verify(row,records)
        if v in ('invalid_reference','modality_mismatch'):
            quarantine.append(dict(id=digest([len(quarantine),row]),reason=v,disposition='pending'));continue
        base=dict(text=row['text'],ids=row['ids'],modality=row['modality'],verification=v,dependencies=[digest(ref[i]) for i in row['ids']]);claims.append(dict(base,id=digest(base),review='pending'))
    return dict(context=deepcopy(context),method=method,claims=claims,quarantined=len(quarantine),quarantine=quarantine,approval=None)
def acknowledge_omission(d,qid):
    q=next(q for q in d['quarantine'] if q['id']==qid)
    q['disposition']='omission_acknowledged';d['approval']=None

def next_question(d):
    return max((c for c in d['claims'] if c['review']=='pending'),key=lambda c:(c['verification']!='exact_source',c['modality']!='reported'),default=None)
def review(d,cid,decision):
    if decision not in ('accepted','rejected','deferred'):raise ValueError('bad decision')
    c=next(c for c in d['claims'] if c['id']==cid)
    if decision=='accepted' and c['verification']!='exact_source':raise ValueError('semantic review not implemented; replace with authorized source or reject')
    c['review']=decision;d['approval']=None

def refresh(d,store,context):
    if any(context[k]!=d['context'][k] for k in ('owner','journey','audience')):raise ValueError('context changed')
    new=build(store,context,method=d['method']);new['quarantine']=deepcopy(d.get('quarantine',[]));new['quarantined']=len(new['quarantine']);old={c['id']:c['review'] for c in d['claims']}
    for c in new['claims']:c['review']=old.get(c['id'],'pending')
    return new

def render(d):return '\n'.join(('Niat historis: ' if c['modality']=='historical_intention' else 'Rencana/harapan: ' if c['modality']=='prospective' else '')+c['text'] for c in d['claims'] if c['review']=='accepted')
def ready(d,store,policy_at):
    if dt(policy_at)<dt(d["context"]["policy_at"]):return False
    if d.get('quarantined',0)!=len(d.get('quarantine',[])) or any(q['disposition']!='omission_acknowledged' for q in d.get('quarantine',[])):return False
    head=policy_head(store,d['context']['owner'],d['context']['policy_at'])
    ctx=dict(d['context'],policy_at=head,as_of=head)
    records,_=prepare(store,**ctx);ref={r['id']:r for r in records}
    return bool(render(d)) and all(c['review']=='rejected' or (c['review']=='accepted' and verify(c,records)=='exact_source' and c['dependencies']==[digest(ref[i]) for i in c['ids']]) for c in d['claims'])
def approve(d,store,policy_at):
    if not ready(d,store,policy_at):raise ValueError('unresolved or stale')
    d['approval']=digest({k:v for k,v in d.items() if k!='approval'})
def publish(d,store,policy_at):
    if not ready(d,store,policy_at) or d['approval']!=digest({k:v for k,v in d.items() if k!='approval'}):raise ValueError('approval missing or stale')
    return render(d)

def correct_source(store,context,source_id,new_text,recorded_at):
    """Explicit user correction to one authorized source, not a generated paraphrase."""
    records,_=prepare(store,**context); r=next(x for x in records if x['id']==source_id)
    e=deepcopy(store.records[r['event_id']][-1])
    if e['revision']!=r['revision'] or dt(recorded_at)<dt(context['policy_at']):raise ValueError('stale correction')
    if not isinstance(new_text,str) or not new_text.strip():raise ValueError('empty correction')
    e['revision']+=1;e['recorded_at']=recorded_at
    a=next(a for a in e['assertions'] if a['claim_id']==r['claim_id']);a['text']=new_text;a['source_id']=a['source_id']+'-correction-'+str(e['revision'])
    store.append(e)
    return dict(context,as_of=recorded_at,policy_at=recorded_at)

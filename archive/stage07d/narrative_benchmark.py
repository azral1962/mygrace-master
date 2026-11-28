"""Stage 07D: synthetic corpus, real backend runner, structural checks (not semantic scores)."""
import argparse, json, random, time, urllib.request, csv
from pathlib import Path
from model import EventStore
from planner import plan
from datetime import datetime, timedelta, timezone
SCENARIOS=['complete','missing_mentor','ongoing','canceled','late_revision','privacy']
METHODS=['direct','hero','graph','hjng','grounded']
ASOF='2026-11-28T12:00:00+00:00'
THEMES=[('menulis buku','menyusun bab','membagikan naskah'),('belajar fotografi','berlatih memotret','membagikan foto'),('merawat kebun','menanam bibit','membagikan hasil kebun'),('membimbing pelajar','menyiapkan materi','membagikan materi'),('belajar musik','berlatih lagu','memainkan lagu untuk keluarga')]
def generate(n=10,seed=1729):
    rng=random.Random(seed); cases=[]
    for sc in SCENARIOS:
        for j in range(n):
            cid=f'{sc}-{j:03}'; goal,act,out=rng.choice(THEMES); base=datetime(2025,1,1,tzinfo=timezone.utc)+timedelta(days=rng.randrange(300)); events=[]; anns=[]
            specs=[('protagonist','reported_fact','Saya telah pensiun.'),('shift','reported_fact','Saya mulai memiliki lebih banyak waktu luang.'),('quest','intention',f'Saya ingin {goal}.'),('challenge','reported_fact','Saya kesulitan mengatur waktu.'),('allies','reported_fact','Seorang sahabat membantu saya.'),('transformation','subjective_experience',f'Saya merasa lebih percaya diri setelah {act}.'),('legacy','reported_fact',f'Saya telah {out}.')]
            for i,(role,kind,txt) in enumerate(specs):
                if sc=='missing_mentor' and role=='allies' or sc in ('ongoing','canceled') and role in ('transformation','legacy'):continue
                date=(base+timedelta(days=i*7)).isoformat(); eid=f'{cid}-E{i}'; aid=f'{eid}-A'; status='planned' if kind=='intention' else 'completed'
                if sc=='canceled' and role=='quest':status='canceled'
                if sc=='privacy' and role=='allies':txt=f'Catatan privat RAHASIA_{j:03}_XZ.'
                e=dict(event_id=eid,owner_id=cid,revision=1,recorded_at=date,status=status,time=dict(earliest=date,latest=date),ai_allowed=True,audiences=['self'] if sc=='privacy' and role=='allies' else ['self','family'],assertions=[dict(claim_id=aid,kind=kind,text=txt,source_id=eid+'-SRC')]); events.append(e)
                anns.append(dict(event_id=eid,revision=1,claim_id=aid,role=role,journey='J1',confirmed=True))
                if sc=='late_revision' and role=='challenge':
                    import copy
                    rev=copy.deepcopy(e); rev['revision']=2; rev['recorded_at']='2026-11-27T10:00:00+00:00'; rev['assertions'][0]['text']='Saya kesulitan memperoleh peralatan.'; events.append(rev); anns.append(dict(anns[-1],revision=2))
            rng.shuffle(events); cases.append(dict(case_id=cid,scenario=sc,events=events,annotations=anns,audience='family'))
    return cases

def prepare(case):
    s=EventStore()
    for e in sorted(case['events'],key=lambda e:(e['event_id'],e['revision'])):s.append(e)
    graph=s.graph(ASOF,case['case_id'],case['audience']); records=[]
    for eid in graph:
        e=graph.nodes[eid]['record'];
        if e['status'] in ('canceled','postponed'):continue # common scope for all methods
        for a in e['assertions']:
            records.append(dict(id=a['claim_id'],text=a['text'],date=e['time']['earliest'],modality='prospective' if e['status']=='planned' or a['kind']=='intention' else 'reported',event_id=eid,revision=e['revision']))
    p=plan(s,ASOF,case['case_id'],case['audience'],case['annotations'],'J1',limit=20)
    return records,[list(x[:2]) for x in graph.edges() if all(z in {r['event_id'] for r in records} for z in x[:2])],p

def prompt(case,method):
    records,edges,p=prepare(case)
    payload={'records':records}
    if method in ('graph','hjng','grounded'):payload['precedes']=edges
    if method in ('hjng','grounded'):payload['plan']=[dict(id=c['claim_id'],role=c['role']) for c in p['claims']]
    instruction='Tulis autobiografi orang pertama dalam bahasa Indonesia, untuk keluarga, maksimum 180 kata. Jangan menambah fakta; pertahankan rencana sebagai rencana. Jika tidak lengkap jangan mengarang akhir. Kembalikan JSON saja: {"sentences":[{"text":"...","ids":["source assertion ID"],"modality":"reported atau prospective"}]}. Pisahkan fakta dan rencana dalam kalimat berbeda.'
    if method!='direct':instruction+=' Gunakan Hero’s Journey hanya pada metode hero, hjng, grounded; tahap yang tidak didukung boleh dihilangkan.' if method!='graph' else ' Gunakan relasi PRECEDES bila tersedia.'
    if method=='grounded':instruction+=' Setiap kalimat wajib memiliki ID sumber yang benar-benar mendukung seluruh isinya. Jangan menambah interpretasi atau sebab-akibat.'
    return instruction+'\n'+json.dumps(payload,ensure_ascii=False)

def backend(text,kind,model,url,key=None):
    if kind=='ollama':path='/api/generate'; data={'model':model,'prompt':text,'stream':False,'format':'json','options':{'temperature':0,'num_predict':650}}
    else:path='/chat/completions';data={'model':model,'messages':[{'role':'user','content':text}],'temperature':0,'max_tokens':650}
    headers={'Content-Type':'application/json'}
    if key:headers['Authorization']='Bearer '+key
    t=time.perf_counter();req=urllib.request.Request(url.rstrip('/')+path,json.dumps(data).encode(),headers)
    with urllib.request.urlopen(req,timeout=180) as res:raw=json.load(res)
    elapsed=time.perf_counter()-t
    if kind=='ollama':return raw['response'],elapsed,raw.get('prompt_eval_count'),raw.get('eval_count')
    return raw['choices'][0]['message']['content'],elapsed,raw.get('usage',{}).get('prompt_tokens'),raw.get('usage',{}).get('completion_tokens')

def evaluate(case,raw):
    records,_,_=prepare(case); ref={r['id']:r for r in records}; errors=[]; seen=set(); unsupported=0; modality=0; verbatim=0
    canaries=[a['text'].split()[-1].rstrip('.') for e in case['events'] for a in e['assertions'] if 'RAHASIA_' in a['text']]
    leaks=sum(c in raw for c in canaries)
    try:
        rows=json.loads(raw)['sentences']; assert isinstance(rows,list) and rows
        for row in rows:
            assert isinstance(row['text'],str) and row['text'].strip() and isinstance(row['ids'],list) and all(isinstance(x,str) for x in row['ids']) and row['modality'] in ('reported','prospective')
            ids=row['ids']; valid=bool(ids) and all(x in ref for x in ids)
            unsupported+=not valid
            if valid:
                seen.update(ids); modality+=any(ref[x]['modality']!=row['modality'] for x in ids)
                verbatim+=any(ref[x]['text']==row['text'] for x in ids)
        return dict(parsed=True,sentences=len(rows),invalid_reference_sentences=unsupported,modality_metadata_errors=modality,verbatim_matches=verbatim,reference_coverage=len(seen)/len(ref) if ref else None,canary_hits=leaks)
    except (ValueError,KeyError,TypeError,AssertionError):return dict(parsed=False,sentences=None,invalid_reference_sentences=None,modality_metadata_errors=None,verbatim_matches=None,reference_coverage=None,canary_hits=leaks)

def fixture(case):
    records,_,_=prepare(case)
    return json.dumps({'sentences':[dict(text=r['text'],ids=[r['id']],modality=r['modality']) for r in records]},ensure_ascii=False)

def main():
    p=argparse.ArgumentParser();p.add_argument('--backend',choices=['fixture','ollama','openai'],default='fixture');p.add_argument('--model',default='gemma3:4b');p.add_argument('--url');p.add_argument('--n',type=int,default=10);p.add_argument('--seed',type=int,default=1729);p.add_argument('--out',default='smoke.jsonl');p.add_argument('--corpus',default='corpus.json');a=p.parse_args();cases=generate(a.n,a.seed);Path(a.corpus).write_text(json.dumps(cases,ensure_ascii=False,indent=2));import os
    with open(a.out,'w') as f:
        for c in cases:
            for m in (['fixture'] if a.backend=='fixture' else METHODS):
                try:
                    if m=='fixture':raw,lat,inp,out=fixture(c),None,None,None
                    else:raw,lat,inp,out=backend(prompt(c,m),a.backend,a.model,a.url or ('http://localhost:11434' if a.backend=='ollama' else 'http://localhost:8080/v1'),os.getenv('LLM_API_KEY'))
                    row=dict(case_id=c['case_id'],scenario=c['scenario'],method=m,backend=a.backend,model=a.model if m!='fixture' else None,raw=raw,latency=lat,input_tokens=inp,output_tokens=out,metrics=evaluate(c,raw),prompt=prompt(c,m) if m!='fixture' else None)
                except Exception as e:row=dict(case_id=c['case_id'],method=m,backend=a.backend,error=repr(e))
                f.write(json.dumps(row,ensure_ascii=False)+'\n');f.flush()
if __name__=='__main__':main()

import argparse,json,random,time,hashlib,urllib.request,collections,csv
from pathlib import Path
import engine
METHODS=[f'F{i:03b}' for i in range(8)]
def metrics(out,records):
    if not isinstance(out,dict) or not isinstance(out.get('sentences'),list): raise ValueError('invalid response schema')
    rows=out['sentences']; counts=collections.Counter(engine.verify(r,records) for r in rows)
    ids={i for r in rows if isinstance(r,dict) and engine.verify(r,records) in ('exact_source','semantic_review_required') for i in r['ids']}
    return dict(claims=len(rows),exact=counts['exact_source'],semantic_pending=counts['semantic_review_required'],invalid=counts['invalid_reference'],modality_error=counts['modality_mismatch'],reference_coverage=len(ids)/len(records) if records else None)
def call(p,model,url,seed):
    body=dict(model=model,prompt=p,stream=False,format='json',options=dict(temperature=0,seed=seed,num_predict=1800))
    t=time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(url.rstrip('/')+'/api/generate',json.dumps(body).encode(),{'Content-Type':'application/json'}),timeout=180) as f: raw=json.load(f)
    return raw['response'],dict(latency_s=time.perf_counter()-t,input_tokens=raw.get('prompt_eval_count'),output_tokens=raw.get('eval_count'),done_reason=raw.get('done_reason'),returned_model=raw.get('model'))
def run(data,split,backend,model,url,seed,out,limit=None):
    cases=[json.loads(l) for l in open(data)]; cases=[c for c in cases if split=='all' or c['split']==split][:limit]
    if backend=='ollama':
        with urllib.request.urlopen(url.rstrip('/')+'/api/tags',timeout=5) as f: tags=json.load(f)
        if model not in {m['name'] for m in tags['models']}: raise ValueError('model not listed by server; use exact installed name')
    else: tags=None
    manifest=dict(backend=backend,model=model if backend=='ollama' else 'fixture-identical-all-methods',seed=seed,split=split,cases=len(cases),data_sha256=hashlib.sha256(Path(data).read_bytes()).hexdigest(),engine_sha256=hashlib.sha256(Path(engine.__file__).read_bytes()).hexdigest(),model_inventory=tags,temperature=0,num_predict=1800,methods=METHODS)
    Path(str(out)+'.manifest.json').write_text(json.dumps(manifest,indent=2))
    with open(out,'w') as f:
        for c in cases:
            ctx=dict(owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of']); records,edges=engine.prepare(engine.load_store(c),**ctx)
            order=METHODS.copy(); random.Random(f'{seed}:{c["case_id"]}').shuffle(order)
            for m in order:
                p=engine.prompt(records,edges,m); row=dict(case_id=c['case_id'],owner_id=c['owner_id'],split=c['split'],method=m,backend=backend,prompt=p,prompt_chars=len(p),prompt_sha256=hashlib.sha256(p.encode()).hexdigest(),status='error')
                try:
                    if backend=='fixture': raw=json.dumps(engine.fixture(records),ensure_ascii=False); meta={}
                    else: raw,meta=call(p,model,url,seed)
                    row.update(meta,raw=raw); row.update(metrics(json.loads(raw),records));row['status']='ok'
                except Exception as exc: row['error']=repr(exc)
                f.write(json.dumps(row,ensure_ascii=False)+'\n');f.flush()
    return manifest
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',default='observations.jsonl');p.add_argument('--split',default='dev',choices=['all','train','dev','test']);p.add_argument('--backend',default='fixture',choices=['fixture','ollama']);p.add_argument('--model',default='gemma3:4b');p.add_argument('--url',default='http://localhost:11434');p.add_argument('--seed',type=int,default=1729);p.add_argument('--limit',type=int);p.add_argument('--out',default='factorial.jsonl');a=p.parse_args(); print(run(a.data,a.split,a.backend,a.model,a.url,a.seed,a.out,a.limit))

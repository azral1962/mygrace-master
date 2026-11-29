"""Resume-safe single-writer benchmark; synthetic data only."""
import argparse,json,random,time,hashlib,urllib.request,collections,os
from contextlib import contextmanager
from pathlib import Path
import engine
METHODS=[f'F{i:03b}' for i in range(8)]

@contextmanager
def writer_lock(path):
    """Hold a nonblocking OS lock; the lock file must not be deleted."""
    with open(path, 'a+b') as lock:
        if os.name == 'nt':
            import msvcrt
            lock.seek(0, os.SEEK_END)
            if lock.tell() == 0:
                lock.write(b'\0')
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            if os.name == 'nt':
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock, fcntl.LOCK_UN)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def metrics(out,records):
    if not isinstance(out,dict) or not isinstance(out.get('sentences'),list):raise ValueError('invalid response schema')
    rows=out['sentences']; counts=collections.Counter(engine.verify(r,records) for r in rows)
    ids={i for r in rows if isinstance(r,dict) and engine.verify(r,records) in ('exact_source','semantic_review_required') for i in r['ids']}
    return dict(claims=len(rows),exact=counts['exact_source'],semantic_pending=counts['semantic_review_required'],invalid=counts['invalid_reference'],modality_error=counts['modality_mismatch'],reference_coverage=len(ids)/len(records) if records else None)
def classify(out,records):
    m=metrics(out,records)
    return ('empty' if not m['claims'] else 'invalid_claims' if m['invalid'] or m['modality_error'] else 'ok'),m

def call(p,model,url,seed):
    body=dict(model=model,prompt=p,stream=False,format='json',options=dict(temperature=0,seed=seed,num_predict=1800))
    t=time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(url.rstrip('/')+'/api/generate',json.dumps(body).encode(),{'Content-Type':'application/json'}),timeout=180) as f:raw=json.load(f)
    return raw['response'],dict(latency_s=time.perf_counter()-t,input_tokens=raw.get('prompt_eval_count'),output_tokens=raw.get('eval_count'),done_reason=raw.get('done_reason'),returned_model=raw.get('model'))
def run(data,split,backend,model,url,seed,out,limit=None,resume=False):
    cases=[c for c in map(json.loads,Path(data).read_text().splitlines()) if split=='all' or c['split']==split][:limit]
    if not cases:raise ValueError('no cases selected')
    if len({c['case_id'] for c in cases})!=len(cases):raise ValueError('duplicate case IDs')
    model_digest=None
    if backend=='ollama':
        with urllib.request.urlopen(url.rstrip('/')+'/api/tags',timeout=5) as f:tags=json.load(f)
        model_digest=next((m.get('digest') for m in tags['models'] if m['name']==model),None)
        if not model_digest:raise ValueError('installed model digest not available')
    manifest=dict(version='0.3',backend=backend,model=model if backend=='ollama' else 'fixture-identical-all-methods',model_digest=model_digest,url=url if backend=='ollama' else None,seed=seed,split=split,case_ids=[c['case_id'] for c in cases],data_sha256=sha(data),code_sha256={p:sha(Path(__file__).parent/p) for p in ('factorial.py','engine.py','model.py')},temperature=0,num_predict=1800,methods=METHODS)
    out=Path(out); mp=Path(str(out)+'.manifest.json'); expected={(c['case_id'],m) for c in cases for m in METHODS}
    with writer_lock(str(out)+'.lock'):
        if resume:
            if not mp.exists() or not out.exists():raise ValueError('resume requires output and manifest')
            if json.loads(mp.read_text())!=manifest:raise ValueError('manifest mismatch')
        else:
            if out.exists() or mp.exists():raise FileExistsError('use --resume or a new output path')
            with mp.open('x') as f:json.dump(manifest,f,indent=2);f.flush();os.fsync(f.fileno())
            out.touch(exist_ok=False)
        seen=set(); rawbytes=out.read_bytes()
        if rawbytes and not rawbytes.endswith(b'\n'):raise ValueError('incomplete trailing record; preserve original, repair copy before resume')
        for line in rawbytes.splitlines():
            r=json.loads(line);key=(r['case_id'],r['method'])
            if key not in expected or key in seen or r.get('backend')!=backend:raise ValueError('invalid existing run identity')
            seen.add(key)
        with out.open('a') as f:
            for c in cases:
                ctx=dict(owner=c['owner_id'],journey=c['case_id'],audience=c['audience'],as_of=c['as_of'],policy_at=c['as_of']);records,edges=engine.prepare(engine.load_store(c),**ctx)
                order=METHODS.copy();random.Random(f'{seed}:{c["case_id"]}').shuffle(order)
                for m in order:
                    if (c['case_id'],m) in seen:continue
                    p=engine.prompt(records,edges,m);row=dict(case_id=c['case_id'],owner_id=c['owner_id'],split=c['split'],method=m,backend=backend,prompt=p,prompt_chars=len(p),prompt_sha256=hashlib.sha256(p.encode()).hexdigest(),status='transport_error',transport_success=False,parse_success=False,schema_success=False,nonempty_output=False)
                    try:
                        if backend=='fixture':raw=json.dumps(engine.fixture(records),ensure_ascii=False);meta={}
                        else:raw,meta=call(p,model,url,seed)
                        row.update(meta,raw=raw,transport_success=True,status='parse_error');parsed=json.loads(raw)
                        row.update(parse_success=True,status='schema_error');status,met=classify(parsed,records)
                        row.update(met,schema_success=True,nonempty_output=bool(met['claims']),status=status)
                        if row.get('done_reason')=='length':row['status']='truncated'
                    except Exception as exc:row['error']=repr(exc)
                    f.write(json.dumps(row,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
    return manifest
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',default='observations.jsonl');p.add_argument('--split',default='dev',choices=['all','train','dev','test']);p.add_argument('--backend',default='fixture',choices=['fixture','ollama']);p.add_argument('--model',default='gemma3:4b');p.add_argument('--url',default='http://localhost:11434');p.add_argument('--seed',type=int,default=1729);p.add_argument('--limit',type=int);p.add_argument('--out',default='factorial.jsonl');p.add_argument('--resume',action='store_true');a=p.parse_args();print(run(a.data,a.split,a.backend,a.model,a.url,a.seed,a.out,a.limit,a.resume))

"""Strict localhost Ollama adapter; no fallback to fixture."""
import json,urllib.request,time
BASE='http://127.0.0.1:11434'
def request(path,data=None,base=BASE):
    req=urllib.request.Request(base+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=180 if data else 4) as f:return json.load(f)
def identity(model,base=BASE):
    models=request('/api/tags',base=base)['models']
    m=next((m for m in models if m.get('name')==model or m.get('model')==model),None)
    if not m or not m.get('digest'):raise ValueError('Model or digest unavailable; use exact installed name.')
    return m['digest']
def generate(prompt,model,num_ctx=8192,base=BASE):
    before=identity(model,base);start=time.perf_counter()
    r=request('/api/generate',{'model':model,'prompt':prompt,'stream':False,'format':'json','options':{'temperature':0,'num_predict':1800,'num_ctx':num_ctx}},base)
    if r.get('done') is not True or r.get('done_reason')!='stop':raise ValueError('Incomplete or abnormal completion')
    if identity(model,base)!=before:raise ValueError('Model identity changed')
    return json.loads(r['response']),dict(backend='ollama',model=model,digest=before,num_ctx=num_ctx,latency=time.perf_counter()-start,input_tokens=r.get('prompt_eval_count'),output_tokens=r.get('eval_count'))
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('model');a=p.parse_args()
    try:print(json.dumps({'available':True,'digest':identity(a.model)}))
    except Exception as e:print(json.dumps({'available':False,'error':str(e)}));raise SystemExit(1)

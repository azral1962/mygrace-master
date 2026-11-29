"""Strict localhost Ollama adapter; no fallback to fixture."""
import json,urllib.request,time,hashlib
from copy import deepcopy
BASE='http://127.0.0.1:11434'
OUTPUT_SCHEMA={
    'type':'object','required':['sentences'],'additionalProperties':False,
    'properties':{'sentences':{'type':'array','minItems':1,'maxItems':40,
        'items':{'type':'object','required':['text','ids','modality'],'additionalProperties':False,
            'properties':{'text':{'type':'string','minLength':1,'maxLength':1800},
                          'ids':{'type':'array','minItems':1,'maxItems':16,'items':{'type':'string'}},
                          'modality':{'type':'string','enum':['reported','prospective','historical_intention']}}}}}}
def request(path,data=None,base=BASE):
    req=urllib.request.Request(base+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req,timeout=180 if data else 4) as f:return json.load(f)
def identity(model,base=BASE):
    models=request('/api/tags',base=base)['models']
    m=next((m for m in models if m.get('name')==model or m.get('model')==model),None)
    if not m or not m.get('digest'):raise ValueError('Model or digest unavailable; use exact installed name.')
    return m['digest']

def response_schema(prompt):
    schema=deepcopy(OUTPUT_SCHEMA)
    try:records=json.loads(prompt.split('\n',1)[1])['records']
    except (ValueError,IndexError,KeyError,TypeError):return schema
    ids=sorted({r['id'] for r in records if isinstance(r,dict) and isinstance(r.get('id'),str)})
    if ids:schema['properties']['sentences']['items']['properties']['ids']['items']['enum']=ids
    return schema
def generate(prompt,model,num_ctx=8192,base=BASE,seed=1729):
    before=identity(model,base);start=time.perf_counter();schema=response_schema(prompt)
    r=request('/api/generate',{'model':model,'prompt':prompt,'stream':False,'format':schema,'options':{'temperature':0,'num_predict':1800,'num_ctx':num_ctx,'seed':seed}},base)
    if r.get('done') is not True or r.get('done_reason')!='stop':raise ValueError('Incomplete or abnormal completion')
    if identity(model,base)!=before:raise ValueError('Model identity changed')
    try:parsed=json.loads(r['response'])
    except (ValueError,TypeError,KeyError) as exc:raise ValueError('Malformed JSON model output') from exc
    return parsed,dict(backend='ollama',actual_llm=True,model=model,digest=before,num_ctx=num_ctx,seed=seed,temperature=0,num_predict=1800,output_contract='mygrace-sentences-v2-authorized-ids',output_schema_sha256=hashlib.sha256(json.dumps(schema,sort_keys=True).encode()).hexdigest(),latency=time.perf_counter()-start,input_tokens=r.get('prompt_eval_count'),output_tokens=r.get('eval_count'),done_reason=r['done_reason'],base=base)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('model');a=p.parse_args()
    try:print(json.dumps({'available':True,'digest':identity(a.model)}))
    except Exception as e:print(json.dumps({'available':False,'error':str(e)}));raise SystemExit(1)

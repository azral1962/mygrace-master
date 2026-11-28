"""Optional local Ollama adapter. Deliberately not called by deterministic benchmark."""
import json, urllib.request

def render_local(claims,model,base_url='http://localhost:11434',timeout=120):
    prompt='Write an Indonesian autobiographical draft using ONLY the supplied claims. Keep future intentions as intentions. Do not add causal links, facts or meanings. Cite claim IDs. Return draft only. Claims: '+json.dumps(claims,ensure_ascii=False)
    req=urllib.request.Request(base_url.rstrip('/')+'/api/generate',data=json.dumps({'model':model,'prompt':prompt,'stream':False,'options':{'temperature':0}}).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=timeout) as r:return json.load(r)['response']

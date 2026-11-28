"""Audit attempted vs expected runs; no semantic performance claims."""
import json,sys,collections,statistics
from pathlib import Path
from factorial import METHODS

def report(path):
    p=Path(path); m=json.loads(Path(str(p)+'.manifest.json').read_text()); rows=[json.loads(l) for l in p.read_text().splitlines()]; expected={(c,k) for c in m['case_ids'] for k in METHODS}; seen=set(); result=[]
    for r in rows:
        key=(r['case_id'],r['method'])
        if key not in expected or key in seen or r['backend']!=m['backend']:raise ValueError('invalid run identity')
        seen.add(key)
    for k in METHODS:
        rr=[r for r in rows if r['method']==k]; ok=[r for r in rr if r['status']=='ok']; n=len(m['case_ids']); result.append({'method':k,'expected':n,'attempted':len(rr),'missing':n-len(rr),'structural_ok':len(ok),'ok_per_attempt':len(ok)/len(rr) if rr else None,'statuses':dict(collections.Counter(r['status'] for r in rr)),'mean_latency_all_reported':statistics.mean(v) if (v:=[r['latency_s'] for r in rr if r.get('latency_s') is not None]) else None})
    return {'backend':m['backend'],'model':m['model'],'expected':len(expected),'attempted':len(rows),'complete':seen==expected,'methods':result,'note':'Structural outcome only; no semantic or human evaluation. Mock data must never be treated as model inference.'}
if __name__=='__main__':print(json.dumps(report(sys.argv[1]),indent=2))

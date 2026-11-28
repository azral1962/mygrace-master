import argparse,json,csv,collections,random,statistics,itertools
from factorial import METHODS
TERMS=['T','H','G','TH','TG','HG','THG']
def contrast(values,term):
    indices=['THG'.index(x)+1 for x in term]
    return sum(v*__import__('math').prod(1 if m[i]=='1' else -1 for i in indices) for m,v in values.items())/4

def analyze(path,metric,out):
    rows=[json.loads(l) for l in open(path)]; modes={r['backend'] for r in rows}; assert len(modes)==1,'do not mix fixture and LLM'
    by=collections.defaultdict(dict); owners={};summary=[]
    for r in rows:
        key=r['case_id'];owners[key]=r['owner_id']; assert r['method'] not in by[key], 'duplicate method/case';by[key][r['method']]=r
    for m in METHODS:
        rr=[r for r in rows if r['method']==m];v=[r[metric] for r in rr if r['status']=='ok' and r.get(metric) is not None];summary.append(dict(method=m,n=len(rr),valid=len(v),mean=statistics.mean(v) if v else None))
    clusters=collections.defaultdict(list)
    for k,d in by.items():
        if set(d)==set(METHODS) and all(r['status']=='ok' and r.get(metric) is not None for r in d.values()):clusters[owners[k]].append({m:r[metric] for m,r in d.items()})
    effects=[];rng=random.Random(1729)
    for term in TERMS:
        v=[statistics.mean(contrast(d,term) for d in ds) for ds in clusters.values()]
        if not v:continue
        boot=sorted(statistics.mean(rng.choices(v,k=len(v))) for _ in range(2000))
        effects.append(dict(term=term,effect=statistics.mean(v),lo=boot[50],hi=boot[1949],persons=len(v),complete_cases=sum(map(len,clusters.values()))))
    result=dict(backend=next(iter(modes)),metric=metric,summary=summary,effects=effects,excluded_cases=len(by)-sum(map(len,clusters.values())),note='Exploratory cluster bootstrap; fixture effects are plumbing tests only; no multiplicity adjustment.')
    open(out,'w').write(json.dumps(result,indent=2));return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('runs');p.add_argument('--metric',default='prompt_chars');p.add_argument('--out',default='analysis.json');a=p.parse_args();print(json.dumps(analyze(a.runs,a.metric,a.out),indent=2))

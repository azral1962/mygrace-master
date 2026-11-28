import csv,json,collections,argparse
from engine import infer,load_store,prepare
from roles import proxy,hybrid,gate,ollama_role

def records(path):
    for line in open(path):
        c=json.loads(line); rs,_=prepare(load_store(c),c['owner_id'],c['case_id'],c['audience'],c['as_of'],c['as_of'])
        yield from rs

def evaluate(rs,backend=None):
    rows=[]
    for r in rs:
        a=infer(r['text'],r['kind']); b=gate(r,backend(r) if backend else proxy(r)); h=hybrid(r,b)
        rows.append(dict(id=r['id'],text=r['text'],R0=a,R1=b,R2=h))
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',default='development.jsonl');p.add_argument('--out',default='predictions.csv');p.add_argument('--model');args=p.parse_args()
    rows=evaluate(records(args.data),(lambda r:ollama_role(r,args.model)) if args.model else None)
    with open(args.out,'w') as f:w=csv.DictWriter(f,fieldnames=['id','text','R0','R1','R2']);w.writeheader();w.writerows(rows)
    print(json.dumps({m:dict(collections.Counter(r[m] for r in rows)) for m in ('R0','R1','R2')},indent=2))

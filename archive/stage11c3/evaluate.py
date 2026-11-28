import json,csv,collections,sys
from engine import prepare,load_store,infer
from roles import hybrid,proxy
from contextual import graph,candidates

def main(path):
    rows=[]; graphs=[]
    for line in open(path):
        c=json.loads(line); j=c['case_id']; rs,edges=prepare(load_store(c),c['owner_id'],j,c['audience'],c['as_of'],c['as_of']); g=graph(j,rs,edges); pred=candidates(g)
        graphs.append({'journey':j,'nodes':[{'id':list(n),**d} for n,d in g.nodes(data=True)],'edges':[{'source':list(s),'target':list(t),**d} for s,t,d in g.edges(data=True)]})
        for r in rs:rows.append({'journey':j,'id':r['id'],'text':r['text'],'R0':infer(r['text'],r['kind']),'R2':hybrid(r,proxy(r)),'R3':'|'.join(pred[r['id']])})
    with open('predictions.csv','w') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    with open('graphs.jsonl','w') as f:
        for g in graphs:f.write(json.dumps(g,ensure_ascii=False)+'\n')
    s={'journeys':len(graphs),'assertions':len(rows),'R0_classified':sum(r['R0']!='unknown' for r in rows),'R2_classified':sum(r['R2']!='unknown' for r in rows),'R3_classified':sum(bool(r['R3']) for r in rows),'R3_multi':sum('|' in r['R3'] for r in rows),'role_nodes':sum(n['type']=='role' for g in graphs for n in g['nodes']),'edges':sum(len(g['edges']) for g in graphs)}
    open('summary.json','w').write(json.dumps(s,indent=2));print(s)
    with open('annotation.csv','w') as f:
        w=csv.writer(f);w.writerow(['journey','id','text','rater','acceptable_roles','no_applicable_role','uncertain','rationale']);w.writerows([r['journey'],r['id'],r['text'],'','','','',''] for r in rows)
if __name__=='__main__':main(sys.argv[1])

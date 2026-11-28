"""Primary complete-pair analysis. No participant data included."""
import csv,json,sys,math
from collections import defaultdict
from scipy.stats import t,ttest_1samp

def analyze(rows):
    people=defaultdict(dict)
    for r in rows:
        p=r['participant_id']; c=r['condition']
        if not p or c not in ('H1','H2') or c in people[p]: raise ValueError('invalid or duplicate participant-condition')
        vals=[r.get(k,'') for k in ('A1','A2','A3')]
        for x in vals:
            if x!='' and x not in ('1','2','3','4','5'): raise ValueError('invalid rating')
        score=sum(map(int,vals))/3 if all(vals) and r['completed']=='1' else None
        people[p][c]=score
    ds=[]; low=[]; high=[]; missing={c:0 for c in ('H1','H2')}
    for p in people.values():
        a,b=p.get('H1'),p.get('H2')
        missing['H1']+=a is None;missing['H2']+=b is None
        low.append((b if b is not None else 1)-(a if a is not None else 5));high.append((b if b is not None else 5)-(a if a is not None else 1))
        if a is not None and b is not None: ds.append(b-a)
    n=len(ds); out={'participants_with_records':len(people),'complete_pairs':n,'missing_by_condition':missing,'mean_difference':None,'ci95':None,'p':None,'bounds_observed_participants':[sum(low)/len(low),sum(high)/len(high)] if low else None}
    if n:
        mean=sum(ds)/n;out['mean_difference']=mean
        if n>1:
            sd=math.sqrt(sum((d-mean)**2 for d in ds)/(n-1));out['sd_difference']=sd
            if sd>0:
                half=t.ppf(.975,n-1)*sd/math.sqrt(n);out['ci95']=[mean-half,mean+half];out['p']=float(ttest_1samp(ds,0).pvalue)
            else: out['note']='Zero paired variance; t inference not reported.'
    return out
if __name__=='__main__':
    with open(sys.argv[1]) as f: print(json.dumps(analyze(list(csv.DictReader(f))),indent=2))

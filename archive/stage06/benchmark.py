"""Synthetic claim-selection benchmark. No LLM scores or human outcomes are claimed."""
import random, json, csv, argparse
from pathlib import Path
from model import EventStore
from hvest import build, review, approve, publish
from planner import plan
SCENARIOS=('clean','missing','delayed','conflict','canceled','privacy','revision','mixed')
ASOF='2026-11-28T12:00:00+07:00'
ROLES=('protagonist','shift','quest','allies','challenge','transformation','legacy')
METHODS=('flat','chronological','hjng','hvest_random','hvest_priority','hvest_full')

def world(seed,scenario):
    rng=random.Random(seed); store=EventStore(); annotations=[]; oracle={}
    topics=['menulis buku','belajar musik','membimbing mahasiswa','merawat kebun']
    topic=rng.choice(topics)
    for i,role in enumerate(ROLES):
        eid=f'E{i}'; day=10+i; future=role=='quest'; status='planned' if future else 'completed'; kind='intention' if future else ('personal_meaning' if role=='transformation' else 'reported_fact')
        text={'protagonist':f'Saya menjalani kegiatan {topic}.','shift':f'Saya mulai mencoba cara baru untuk {topic}.','quest':f'Saya ingin melanjutkan kegiatan {topic} bulan depan.','allies':'Seorang teman memberi dukungan.','challenge':'Saya menghadapi keterbatasan waktu.','transformation':'Saya merasa lebih percaya diri.','legacy':'Saya membagikan pengalaman kepada orang lain.'}[role]
        if scenario in ('missing','mixed') and rng.random()<.22: continue
        if scenario in ('canceled','mixed') and future: status='canceled'
        allowed=not (scenario in ('privacy','mixed') and rng.random()<.35)
        # Synthetic reporting errors are independent of policy. Oracle is not passed to engines.
        wrong=(scenario in ('conflict','mixed') and rng.random()<.35)
        if wrong: text+=' Saya menerima penghargaan.'
        date='2026-12-10' if future else f'2026-11-{day:02d}'
        rec='2026-11-27' if scenario in ('delayed','mixed') else '2026-11-26'
        e=dict(event_id=eid,owner_id='P1',revision=1,recorded_at=rec+'T08:00:00+07:00',status=status,time=dict(earliest=date+'T08:00:00+07:00',latest=date+'T09:00:00+07:00'),ai_allowed=True,audiences=['self','family'] if allowed else ['self'],assertions=[dict(claim_id=eid+'A',kind=kind,text=text,source_id='synthetic-'+eid)])
        store.append(e)
        if scenario=='revision' and i==4:
            from copy import deepcopy
            e=deepcopy(e); e['revision']=2;e['recorded_at']='2026-11-28T08:00:00+07:00';e['assertions'][0]['text']='Saya menghadapi keterbatasan biaya.';store.append(e)
        annotations.append(dict(event_id=eid,revision=e['revision'],claim_id=eid+'A',role=role,journey='J1',confirmed=True))
        oracle[eid]=dict(correct=not wrong,allowed=allowed,eligible=allowed and status!='canceled',revision=e['revision'],role=role)
    return store,annotations,oracle

def engine(store,annotations,method,budget,seed,ask):
    # All comparators receive the same permitted snapshot. Flat is insertion order.
    records=store.snapshot(ASOF,'P1'); allowed=[e for e in records.values() if e['ai_allowed'] and 'family' in e['audiences'] and e['status'] not in ('canceled','postponed')]
    if method in ('flat','chronological'):
        if method=='chronological': allowed.sort(key=lambda e:e['time']['earliest'])
        return [dict(event_id=e['event_id'],revision=e['revision'],role=next(a['role'] for a in annotations if a['event_id']==e['event_id'])) for e in allowed[:5]],0,False
    if method=='hjng': return plan(store,ASOF,'P1','family',annotations,'J1',5)['claims'],0,False
    d=build(store,ASOF,'P1','family',annotations,'J1',5)
    pending=list(d['claims']);rng=random.Random(seed+100000)
    if method=='hvest_random':rng.shuffle(pending)
    else: pending.sort(key=lambda c:{'personal_meaning':3,'intention':2,'subjective_experience':2,'reported_fact':1}.get(c['kind'],1),reverse=True)
    n=0
    for c in pending[:len(pending) if method=='hvest_full' else budget]:
        review(d,c['id'],ask(c['event_id']));n+=1
    # Research draft metric: pending claims retained, not publication. Actual gate tested separately.
    out=[c for c in d['claims'] if c['status']!='rejected']
    published=False
    try: approve(d,store);publish(d,store);published=True
    except ValueError: pass
    return out,n,published

def run(n=20,budget=2,seed=1729):
    rows=[]
    for s in SCENARIOS:
        for i in range(n):
            k=seed+i;store,ann,oracle=world(k,s)
            def ask(eid): return 'accepted' if oracle[eid]['correct'] else 'rejected'
            for method in METHODS:
                claims,q,published=engine(store,ann,method,budget,k,ask)
                ids={c['event_id'] for c in claims};good={e for e,v in oracle.items() if v['correct'] and v['eligible']};correct=len(ids&good)
                rows.append(dict(scenario=s,case=i,seed=k,method=method,claims=len(ids),supported=correct,precision=correct/len(ids) if ids else None,recall=correct/len(good) if good else None,unauthorized=sum(not oracle[e]['allowed'] for e in ids),stale=sum(c['revision']!=oracle[c['event_id']]['revision'] for c in claims),questions=q,published=int(published)))
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('--n',type=int,default=20);p.add_argument('--budget',type=int,default=2);p.add_argument('--seed',type=int,default=1729);p.add_argument('--out',default='pilot.csv');a=p.parse_args();rows=run(a.n,a.budget,a.seed)
    with open(a.out,'w') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(f'{len(rows)} method-case runs; {a.n*len(SCENARIOS)} scenario-case pairs; synthetic only')
if __name__=='__main__':main()

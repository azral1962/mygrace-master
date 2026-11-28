"""Synthetic process rehearsal only. No human outcome inference."""
import csv,io,json
from collections import Counter
from pathlib import Path
from allocation import allocation
from study import FIELDS, QUESTIONS
from secure_study import VaultStudy
from vault import Vault
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import tempfile,os
from analyze import analyze

def run(vault):
    roster=allocation(48,1729); rows=[]; logs=[]; ledger=[]
    for i,(pid,m1,x1,m2,x2) in enumerate(roster,1):
        pid='SYN-'+pid
        for period,method,topic in [(1,m1,x1),(2,m2,x2)]:
            scenario={1:'backend_failure',2:'defer_stop',3:'missing_rating',4:'all_rejected',5:'withdraw_before_session',6:'retry',7:'correction',8:'quarantine'}.get(i,'normal') if period==2 else 'normal'
            ledger.append(dict(participant_id=pid,period=period,condition=method,topic_set=topic,scenario=scenario))
            if scenario=='withdraw_before_session':
                logs.append(dict(participant_id=pid,period=period,scenario=scenario,status='no_session'));continue
            fail=lambda p: (_ for _ in ()).throw(RuntimeError('synthetic transport failure'))
            bad=lambda p: ({'sentences':[{'text':'Fiktif','ids':['missing'],'modality':'reported'}]}, {'backend':'injected'})
            s=VaultStudy(vault,pid,period,method,topic,fail if scenario in ('backend_failure','retry') else bad if scenario=='quarantine' else None)
            for p in ('participation','local_ai','research_metrics'):s.consent(p,True)
            s.add('Saya belajar musik.' if topic=='X' else 'Saya merawat tanaman.','reported_fact','2020-01-01')
            s.add('Saya ingin melanjutkan kegiatan ini.','intention')
            reason=''; scores={k:'3' for k in QUESTIONS}; blocked=False
            try:s.generate()
            except ValueError:
                if scenario=='retry':s.s.backend_fn=None;s.generate()
                else:reason='generation_error'
            if not reason:
                for j,r in enumerate(s.s.rows):
                    decision='rejected' if scenario in ('all_rejected','quarantine') else 'deferred' if scenario=='defer_stop' and j==0 else 'accepted'
                    s.review(j,decision,'Saya belajar bermain musik.' if scenario=='correction' and j==0 else None)
                try:s.approve()
                except ValueError:blocked=True;reason=scenario
            if reason:scores={}
            elif scenario=='missing_rating':scores['A2']=''
            s.finish(scores,reason);row=next(csv.DictReader(io.StringIO(s.export())));rows.append(row)
            logs.append(dict(participant_id=pid,period=period,scenario=scenario,status='approved' if row['approved']=='1' else 'incomplete',approval_blocked=blocked,corrections=s.s.corrections))
    return ledger,rows,logs

def reconcile(ledger,rows):
    expected={(r['participant_id'],str(r['period'])):r for r in ledger};seen={}
    if len(expected)!=len(ledger):raise ValueError('duplicate roster')
    for r in rows:
        key=(r['participant_id'],str(r['period']))
        if key in seen or key not in expected:raise ValueError('duplicate or unknown session')
        if any(r[k]!=expected[key][k] for k in ('condition','topic_set')):raise ValueError('allocation mismatch')
        seen[key]=r
    missing=[];out=[]
    for key,e in expected.items():
        if key in seen:out.append(seen[key]);continue
        missing.append(key);out.append(dict.fromkeys(FIELDS,'')|{k:str(e[k]) for k in ('participant_id','period','condition','topic_set')}|{'completed':'0','approved':'0','missing_reason':'no_session'})
    return out,missing

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        v=Vault(os.path.join(tmp,'vault.db'),AESGCM.generate_key(bit_length=256));ledger,rows,logs=run(v);counts=dict(v.db.execute('select kind,count(*) from records group by kind').fetchall());v.close()
    reconciled,missing=reconcile(ledger,rows)
    for name,data,fields in [('roster.csv',ledger,list(ledger[0])),('synthetic_sessions.csv',rows,FIELDS),('reconciled_sessions.csv',reconciled,FIELDS)]:
        with open(name,'w',newline='') as f:w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(data)
    Path('process_log.json').write_text(json.dumps(logs,indent=2))
    result=dict(synthetic_only=True,encrypted_record_counts=counts,planned=len(ledger),recorded=len(rows),absent=len(missing),approved=sum(r['approved']=='1' for r in rows),scenarios=dict(Counter(r['scenario'] for r in ledger)),analysis_pipeline_check=analyze(reconciled))
    Path('summary.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))

"""Controlled claim-review simulation; no LLM, no human participants."""
import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import wilcoxon
from pathlib import Path
import argparse

SCENARIOS={'ideal':(1,1,0,0,1),'imperfect':(.8,.95,.1,0,1),'fatigue':(.8,.95,.1,.025,1),'anchoring':(.6,.95,.1,.01,1),'signal_shift':(.8,.95,.1,0,-1),'no_signal':(.8,.95,.1,0,0)}
METHODS=['none','random','type_priority','risk_aware','full']
BUDGETS=[2,4,8,16]

def world(seed,signal=1,n=30):
    r=np.random.default_rng(seed)
    kind=r.integers(0,4,n); impact=np.array([1,2,3,2])[kind]; degree=r.integers(1,4,n)
    # Observable warning signal, e.g. conflict or missing support. Its association with error is a simulation assumption.
    warning=r.normal(size=n); p=expit(-1.1+signal*1.4*warning+np.array([0,.2,.4,.2])[kind]); wrong=r.random(n)<p
    return kind,impact,degree,warning,wrong,r.random((n,3)),r.permutation(n)

def run_case(case,scenario,budget,method):
    sens,spec,defer,fatigue,signal=SCENARIOS[scenario]
    kind,impact,degree,warning,wrong,u,random_order=world(51000+case,signal)
    weights=impact*degree; n=len(wrong)
    # Fixed model calibrated only by assumed development generator, no test labels used.
    pred=expit(-1.1+1.4*warning+np.array([0,.2,.4,.2])[kind]);
    if method=='none': order=[]
    elif method=='random': order=random_order[:budget]
    elif method=='type_priority': order=np.argsort(-impact,kind='stable')[:budget]
    elif method=='risk_aware': order=np.argsort(-pred*weights,kind='stable')[:budget]
    elif method=='full': order=random_order
    else: raise ValueError(method)
    kept=np.ones(n,dtype=bool); deferred=0
    for j,i in enumerate(order):
        if u[i,0]<defer: deferred+=1; continue
        if wrong[i]: kept[i]=not (u[i,1]<max(0,sens-fatigue*j))
        else: kept[i]=not (u[i,2]<1-spec)
    good=(~wrong)&kept; bad=wrong&kept
    return dict(case=case,scenario=scenario,budget=budget,method=method,questions=len(order),deferred=deferred,precision=good.sum()/kept.sum() if kept.sum() else np.nan,recall=good.sum()/(~wrong).sum() if (~wrong).sum() else np.nan,residual_risk=float(weights[bad].sum()),initial_risk=float(weights[wrong].sum()),false_rejections=int(((~wrong)&(~kept)).sum()),brier=float(np.mean((pred-wrong)**2)))

def run(n):
    return pd.DataFrame(run_case(i,s,b,m) for i in range(n) for s in SCENARIOS for b in BUDGETS for m in METHODS)

def analyze(df):
    summary=df.groupby(['scenario','budget','method']).agg({k:'mean' for k in ['precision','recall','residual_risk','initial_risk','questions','deferred','false_rejections','brier']}).reset_index()
    rng=np.random.default_rng(789); rows=[]
    for (s,b),g in df.groupby(['scenario','budget']):
        p=g.pivot(index='case',columns='method',values='residual_risk'); d=(p['random']-p['risk_aware']).to_numpy(); boot=d[rng.integers(0,len(d),(2000,len(d)))].mean(1)
        rows.append(dict(scenario=s,budget=b,n=len(d),mean_risk_reduction=d.mean(),ci_low=np.quantile(boot,.025),ci_high=np.quantile(boot,.975),p=wilcoxon(d).pvalue if np.any(d) else 1.0))
    stats=pd.DataFrame(rows); order=np.argsort(stats.p.to_numpy()); adj=np.maximum.accumulate(stats.p.to_numpy()[order]*(len(order)-np.arange(len(order)))); stats['p_holm']=1.;stats.loc[order,'p_holm']=np.minimum(1,adj)
    return summary,stats

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--n',type=int,default=400);a=a.parse_args();df=run(a.n);s,t=analyze(df);df.to_csv('runs.csv',index=False);s.to_csv('summary.csv',index=False);t.to_csv('paired_stats.csv',index=False);print(len(df));print(s[(s.budget==8)&(s.scenario.isin(['imperfect','signal_shift','no_signal']))].to_string(index=False));print(t[t.budget==8].to_string(index=False))

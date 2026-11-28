import numpy as np
import pandas as pd
from scipy.special import expit
from advanced import world, SCENARIOS
SIGNS=np.array([1,0,-1]); PRIOR=np.array([.7,.2,.1])
METHODS=['random','risk_aware','weight_only','sc_hvest','sc_no_explore']
def run_case(case,scenario,budget,method):
    sens,spec,defer,fatigue,signal=SCENARIOS[scenario]
    kind,impact,degree,warning,wrong,u,order=world(910000+case,signal)
    w=impact*degree; n=len(w); probs=expit(-1.1+1.4*SIGNS[:,None]*warning+np.array([0,.2,.4,.2])[kind]); posterior=PRIOR.copy(); remaining=np.ones(n,bool); kept=remaining.copy(); rng=np.random.default_rng(810000+case)
    for j in range(budget):
        pred=posterior@probs
        if method=='random': i=next(i for i in order if remaining[i])
        elif method=='weight_only': i=int(np.argmax(np.where(remaining,w,-1)))
        elif method=='risk_aware': i=int(np.argmax(np.where(remaining,probs[0]*w,-1)))
        else:
            epsilon=.15+.35*(1-posterior.max()) if method=='sc_hvest' else 0
            if rng.random()<epsilon: i=int(rng.choice(np.flatnonzero(remaining)))
            else: i=int(np.argmax(np.where(remaining,pred*w,-1)))
        remaining[i]=False
        if u[i,0]<defer: continue
        rejected=bool(u[i,1]<max(0,sens-fatigue*j)) if wrong[i] else bool(u[i,2]<1-spec)
        kept[i]=not rejected
        if method.startswith('sc_'):
            likelihood=.8*probs[:,i]+.05*(1-probs[:,i]); posterior*=likelihood if rejected else 1-likelihood; posterior/=posterior.sum()
    return dict(case=case,scenario=scenario,budget=budget,method=method,risk=float(w[wrong&kept].sum()),precision=(~wrong&kept).sum()/kept.sum() if kept.any() else np.nan,recall=(~wrong&kept).sum()/(~wrong).sum() if (~wrong).any() else np.nan,p_positive=posterior[0],p_null=posterior[1],p_negative=posterior[2])
def main(n=400):
    df=pd.DataFrame(run_case(i,s,b,m) for i in range(n) for s in SCENARIOS for b in [4,8,16] for m in METHODS)
    df.to_csv('runs.csv',index=False); summary=df.groupby(['scenario','budget','method']).mean(numeric_only=True).reset_index(); summary.to_csv('summary.csv',index=False)
    rng=np.random.default_rng(2026); rows=[]
    for (s,b),g in df.groupby(['scenario','budget']):
        p=g.pivot(index='case',columns='method',values='risk')
        for baseline in ['random','risk_aware','weight_only','sc_no_explore']:
            d=(p[baseline]-p.sc_hvest).to_numpy(); boot=d[rng.integers(0,n,(2000,n))].mean(1)
            rows.append(dict(scenario=s,budget=b,baseline=baseline,improvement=d.mean(),low=np.quantile(boot,.025),high=np.quantile(boot,.975)))
    pd.DataFrame(rows).to_csv('paired.csv',index=False)
    print(summary[summary.budget==8].pivot(index='scenario',columns='method',values='risk').round(2)); print(pd.DataFrame(rows).query('budget==8 and baseline=="risk_aware"').round(3).to_string(index=False))
if __name__=='__main__': main()

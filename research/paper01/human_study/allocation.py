"""Example allocation, not actual randomization list. Custodian generates secure seed privately."""
import random,csv,argparse
from pathlib import Path

def allocation(n,seed):
    if n%4: raise ValueError('n must be multiple of four')
    a=[(m,s) for m in ('H1','H2') for s in ('X','Y')]*(n//4)
    random.Random(seed).shuffle(a)
    return [(f'P{i+1:03}',m,s,'H2' if m=='H1' else 'H1','Y' if s=='X' else 'X') for i,(m,s) in enumerate(a)]
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--n',type=int,default=48);p.add_argument('--seed',type=int,required=True);p.add_argument('--out',required=True);a=p.parse_args()
    with open(a.out,'x',newline='') as f:
        w=csv.writer(f);w.writerow(['participant_id','period1_method','period1_set','period2_method','period2_set']);w.writerows(allocation(a.n,a.seed))

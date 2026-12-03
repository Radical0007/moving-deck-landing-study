"""Scenario-level paired inference for binary outcomes and continuous diagnostics."""
from math import comb
import numpy as np

def paired(values, seed, draws=20000):
    x=np.asarray(values, dtype=float)
    if x.ndim != 1 or len(x)<2 or not np.isfinite(x).all():
        raise ValueError("One finite value per independent scenario is required")
    sample=np.random.default_rng(seed).integers(len(x), size=(draws,len(x)))
    lo,hi=np.quantile(x[sample].mean(axis=1), [.025,.975])
    leave=(x.sum()-x)/(len(x)-1)
    pos,neg=int((x>0).sum()),int((x<0).sum())
    n=pos+neg
    tail=lambda k: sum(comb(n,j) for j in range(k,n+1))/2**n
    return dict(n=len(x),mean=float(x.mean()),ci=[float(lo),float(hi)],
                signs=[pos,neg,len(x)-n],p_greater=tail(pos),p_two=min(1.,2*tail(max(pos,neg))),
                leave=leave.tolist(),loo=[float(leave.min()),float(leave.max())])

def fourway(arms):
    n=arms['NV']-arms['NC']
    l=arms['LV']-arms['LC']
    return dict(delta_N=n,delta_L=l,Delta=l-n)

def paired_counts(a,b):
    a,b=np.asarray(a,bool),np.asarray(b,bool)
    return dict(gain=int((a&~b).sum()),loss=int((~a&b).sum()),
                both_win=int((a&b).sum()),both_fail=int((~a&~b).sum()))


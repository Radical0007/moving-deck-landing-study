"""Positive and rejecting examples for the isolated audit state predicate."""
import json
import numpy as np
from landing_repro import operators
from channel_driver import channel_preview
from preview_states import factual_contract


def fixture(bits="10",branch=True):
    t=np.arange(0,601,20);released=np.isin(t,[0,220,460,480,500,520,540,560,580,600])
    measurement=np.zeros((len(t),6));measurement[:,0]=t;measurement[:,1]=released
    out=np.zeros((len(t),22));out[:,0]=t;out[:,11]=(t-np.maximum.accumulate(np.where(released,t,-1)))/240
    reg=np.full((len(t),14),np.nan);op=np.zeros((len(t),5));use=np.zeros((len(t),4))
    co=np.array([[.1,.3],[.2,-.4],[-.3,.1],[.5,.2]])
    f=np.zeros((len(t),2,12,2,2));tb=500 if branch else None
    for j,tick in enumerate(t):
        f[j,0]=2.;f[j,1]=f[j,0];op[j]=[tick,0,0,460 if tick>=460 else -1,-1]
        use[j]=[tick,0,-1,-1]
        if tick<420:continue
        if tick in (440,520):reg[j,0:4]=[-1,3,2,1.e6];continue
        reg[j,:6]=[1,96,4,4.,0,95];reg[j,6:]=co.ravel()
        if tick<460:f[j,1]=operators.forecast(co,"H")
        elif tb is None or tick<tb:f[j,1]=operators.forecast(co,"C");op[j,2]=1
        else:
            f[j,1]=channel_preview(co,bits);op[j,2]=1 if bits[0]=="1" else 2
            use[j]=[tick,1,int(bits[0]),int(bits[1])]
    return dict(measurements=measurement,outer=out,regression=reg,operator=op,channel_use=use,forecast=f),dict(motion_started=tb)


def run(path):
    results={}
    for bits in ("00","10","01","11"):
        a,m=fixture(bits);r=factual_contract(a,m,"N"+bits)
        results[bits]=r["max_abs_error"]==0 and r["activation"]==420 and r["recovery"]==460
    a,m=fixture();r=factual_contract(a,m,"N10");state=r["states"]
    results.update(inactive=state["BASELINE_INACTIVE"]==21,rejected_both_stages=state["BASELINE_FIT_REJECTED"]==2,
                   valid_H_zero_applied=state["VALID_H_BEFORE_RECOVERY"]==1,
                   recovered_and_tD_C=state["VALID_C_AFTER_RECOVERY_BEFORE_CHANNEL_SWITCH"]==2,
                   tB_uses_assigned=state["VALID_POST_BRANCH_10"]==5)
    for label,key,tick,col in (("reject_wrong_H","forecast",420,0),("reject_wrong_fallback","forecast",520,0),
                              ("reject_marker","channel_use",500,1),("reject_missing_coefficient","regression",420,6),
                              ("reject_outside_frozen_precision","forecast",500,0)):
        arr,meta=fixture();j=tick//20
        if key=="forecast":arr[key][j,1,0,0,0]+=1.e-8
        elif key=="regression":arr[key][j,col]=np.nan
        else:arr[key][j,col]=0
        try:factual_contract(arr,meta,"N10")
        except (ValueError,AssertionError):results[label]=True
        else:results[label]=False
    a,m=fixture(branch=False);r=factual_contract(a,m,"N10")
    results["no_trigger"]=not any(k.startswith("VALID_POST_BRANCH") for k in r["states"])
    c=np.array([[1.,2.],[3.,4.],[5.,6.],[0.,0.]])
    results["zero_acceleration"]=all(np.array_equal(channel_preview(c,b),operators.forecast(c,"V")) for b in ("00","10","01","11"))
    p=path/"predicate_fixtures.json";p.write_text(json.dumps(results,indent=2,allow_nan=False),encoding="utf8")
    assert all(results.values()) and json.loads(p.read_text(encoding="utf8"))==results
    return {"cases":len(results)+1,"json_roundtrip":True}

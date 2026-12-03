"""Separate immutable same-input shadow prediction from later truth evaluation."""
import numpy as np

from known111 import anchors,preview
from prepare108 import ROOT,digest,read,write

MODELS=("C","V","K")
H=(20,120,240)
METHODS=("NC","NK","LC","LK")


def archive(tag):
    p=ROOT/"raw"/(tag+".npz")
    return p,read(p.with_suffix(".json"))


def preseal(roster):
    records=[]
    evaluated=0
    for block in roster["blocks"]:
        for arm in METHODS:
            p=ROOT/"raw"/(block["tags"][arm]+".npz")
            if not p.is_file() or not p.with_suffix(".json").is_file():
                continue
            p,m=archive(block["tags"][arm])
            assert digest(p)==m["raw_sha256"]
            with np.load(p,allow_pickle=False) as z:
                operator=z["operator"]
                fit=z["regression"]
            tB=m["motion_started"]
            for offset in (0,20,40,60,80,100):
                tick=tB+offset if tB is not None else None
                prepared=dict(base=block["base"],contract=block["contract"],arm=arm,tag=m["episode"],
                              offset=offset,tick=tick,source_SHA256=m["raw_sha256"])
                if tick is None or tick//20>=len(operator):
                    prepared["missing"]="NO_ACTUAL_POST_LANDMARK"
                elif not (operator[tick//20,3]>=0 and fit[tick//20,0]==1):
                    prepared["missing"]="ORIGINAL_NUMERIC_FALLBACK_OR_UNAVAILABLE_FIT"
                else:
                    i=tick//20
                    b=fit[i,6:].reshape(4,2)
                    h=np.array(H)/240.
                    v,a=anchors(b,h)
                    c=v.copy()
                    c[:,0]+=.5*h[:,None]**2*a
                    c[:,1]+=h[:,None]*a
                    k=preview(b,tick,h,m["phase"],arm[0],tB)
                    linear,_=anchors(b,[0.])
                    prepared.update(current_linear=linear[0].tolist(),predictions=dict(C=c.tolist(),V=v.tolist(),K=k.tolist()))
                    evaluated+=9
                records.append(prepared)
    assert len(records)<=480 and evaluated<=4320
    path=ROOT/"results/shadow_predictions_preregistered.json"
    write(path,dict(landmarks=records,n_declared=len(records),model_horizon_evaluations=evaluated,
                    future_observed_state_reads=0,optimizations=0))
    return path,digest(path)


def assess(shadow_path, expected_sha):
    assert digest(shadow_path)==expected_sha
    source=read(shadow_path)
    archives={}
    output=[]
    for record in source["landmarks"]:
        tag=record["tag"]
        if tag not in archives:
            p,m=archive(tag)
            assert m["raw_sha256"]==record["source_SHA256"] and digest(p)==m["raw_sha256"]
            with np.load(p,allow_pickle=False) as z:
                states=z["states"]
            archives[tag]=m,states
        m,s=archives[tag]
        t=record["tick"]
        if record.get("missing"):
            output.append({**record,"horizon_errors":{str(h):{"missing":record["missing"]} for h in H}})
            continue
        values=np.array([record["predictions"][model] for model in MODELS])
        anchor=np.array(record["current_linear"])
        errors={}
        for idx,h in enumerate(H):
            k=t+h
            raw_touch=m["contact_trigger_tick"]
            if k>2724:
                errors[str(h)]=dict(missing="PAST_ORIGINAL_DEADLINE")
            elif raw_touch is not None and k>=raw_touch:
                errors[str(h)]=dict(missing="COMPETING_PLATFORM_CONTACT")
            elif k>=len(s) or not np.isfinite(s[[t,k]][:,13:19]).all():
                errors[str(h)]=dict(missing="MISSING_STATE_OR_COMPETING_TERMINATION")
            else:
                now,actual=np.stack((s[[t,k],13:15],s[[t,k],16:18]),axis=1)
                prediction=values[:,idx]
                full=np.linalg.norm(prediction-actual,axis=2)
                recentered=prediction-anchor+now
                recentered[:,0]+=h/240*(now[1]-anchor[1])
                shape=np.linalg.norm(recentered-actual,axis=2)
                errors[str(h)]=dict(models={name:dict(position=float(full[j,0]),velocity=float(full[j,1]),
                  normalized=float(.5*((full[j,0]/.18)**2+(full[j,1]/.30)**2)),
                  residual_position=float(shape[j,0]),residual_velocity=float(shape[j,1]))
                  for j,name in enumerate(MODELS)})
        summary={k:record[k] for k in ("base","contract","arm","tag","offset","tick")}
        output.append(dict(summary,horizon_errors=errors))
    write(ROOT/"results/shadow_truth_evaluation.json",dict(frozen_prediction_SHA256=expected_sha,rows=output))
    return output

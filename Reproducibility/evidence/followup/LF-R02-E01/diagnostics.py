"""Compare each real eight-arm block on its own physical clock. No physics or optimization calls."""
import hashlib
import json
import numpy as np
from event_clock import EventClock
from prefix_comparison import recorded_fields
from factorial import ARMS,SPLITS
from landing_repro import operators
from channel_driver import channel_preview


def digest_prefix(a,end):
    h=hashlib.sha256()
    for key,(ticks,val) in sorted(recorded_fields(a,end).items()):
        h.update(key.encode());h.update(str((val.shape,val.dtype)).encode())
        h.update(ticks.tobytes());h.update(np.ascontiguousarray(val).tobytes())
    # Exogenous reading and the fit at the branch precede the first branched control command.
    for key,sel in (("measurements",a["measurements"][:,0]==end),("kalman",a["measurements"][:,0]==end),
                    ("bank",a["measurements"][:,0]==end),("regression",a["outer"][:,0]==end)):
        h.update(np.ascontiguousarray(a[key][sel]).tobytes())
    return h.hexdigest()


def first(mask,times):
    x=np.flatnonzero(mask)
    return int(times[x[0]]) if x.size else None


def maxabs(x):return float(np.max(np.abs(x),initial=0.))


def paired(first_arm,other_arm,raw,runs,start,end):
    a,b=raw[first_arm],raw[other_arm];r,s=runs[first_arm],runs[other_arm]
    t=np.arange(start,end,20,dtype=int)
    # Outer commands stop at first native contact. Both arms have full clocks before it.
    oa=a["outer"][np.isin(a["outer"][:,0],t)];ob=b["outer"][np.isin(b["outer"][:,0],t)]
    assert np.array_equal(oa[:,0],ob[:,0])
    t=oa[:,0].astype(int)
    applied=np.max(np.abs(oa[:,14:16]-ob[:,14:16]),axis=1)
    first_cmd=first(applied>1e-9,t)
    actual=np.arange(start,end,dtype=int)
    first_rpm=first(np.any(np.abs(a["motor_rpm"][actual]-b["motor_rpm"][actual])>1e-6,axis=1),actual)
    states=np.arange(start,end+1,dtype=int)
    xa=a["states"][states,:2]-a["states"][states,13:15]
    xb=b["states"][states,:2]-b["states"][states,13:15]
    rel_v=(a["states"][states,3:5]-a["states"][states,16:18])-(b["states"][states,3:5]-b["states"][states,16:18])
    first_phys=first((np.max(np.abs(xa-xb),axis=1)>1e-10)|(np.max(np.abs(rel_v),axis=1)>1e-10),states)
    sup_tick=first(np.any(oa[:,1:4]!=ob[:,1:4],axis=1),t)
    z=maxabs(oa[:,16]-ob[:,16]);weights=np.minimum(20,end-t)
    nondesc=int(abs(np.dot(weights,(oa[:,1]!=1).astype(int)-(ob[:,1]!=1).astype(int))))
    ea=sum(start<=e["tick"]<end for e in r["clocks"]["exits"]);eb=sum(start<=e["tick"]<end for e in s["clocks"]["exits"])
    contact_boundary=min(x for x in (r["contact"],s["contact"],2724) if x is not None)
    strict=(r["Q"]!=s["Q"] and r["Y"]!=s["Y"] and r["Q"]==r["Y"] and s["Q"]==s["Y"] and
            first_cmd is not None and first_rpm is not None and first_phys is not None and
            first_cmd<first_phys<contact_boundary and first_rpm<contact_boundary and
            (sup_tick is None or first_cmd<sup_tick) and r["consumed"] and s["consumed"])
    return dict(arms=[first_arm,other_arm],start=start,end=end,common_ticks=end-start,first_horizontal_command=first_cmd,
                first_applied_rpm_difference=first_rpm,first_horizontal_state=first_phys,first_supervisory_difference=sup_tick,
                max_command_difference=maxabs(applied),max_relative_position=maxabs(xa-xb),max_relative_velocity=maxabs(rel_v),
                max_reference_z_difference=z,non_descent_tick_difference=nondesc,common_exits=[ea,eb],
                full_exits=[len(r["clocks"]["exits"]),len(s["clocks"]["exits"])],restricted_contact_ticks=[r["restricted_contact_tick"],s["restricted_contact_tick"]],
                strict_task_contact_witness=bool(strict),qualifying_recovery_witness=bool(strict and (ea or eb) and (nondesc>=60 or z>=.0625)),
                different_commands_same_outcomes=bool(first_cmd is not None and r["Q"]==s["Q"] and r["Y"]==s["Y"]),
                reduced_exits_still_late=bool((ea<eb and not r["Q"]) or (eb<ea and not s["Q"])))


def examine(directory,cases,base,schedule):
    raw={};metas={};runs={};digests={}
    for arm in ARMS:
        cid=cases[arm];q=directory/cid
        receipt=json.loads((q/"result.json").read_text(encoding="utf8"))
        meta=json.loads((q/"raw"/(cid+".json")).read_text(encoding="utf8"))
        p=q/"raw"/(cid+".npz")
        with p.open("rb") as stream: digest=hashlib.file_digest(stream,"sha256").hexdigest()
        assert meta["raw_sha256"]==receipt["raw_sha256"]==digest
        with np.load(p,allow_pickle=False) as arr:raw[arm]={k:arr[k] for k in arr.files}
        a=raw[arm];metas[arm]=meta;ck=EventClock(a,meta);score=ck.score(2880)
        assert score==receipt["score"] and ck.n==2880
        c=ck.contact;Q=int(ck.qualified and c<=2724);Y=int(score["success"])
        tb=ck.tb;use=a["channel_use"];mask=use[:,1]==1
        assert np.array_equal(use[:,0],a["outer"][:,0])
        if tb is None:assert not mask.any()
        assert not np.any(mask & (use[:,0]<(tb if tb is not None else 2881)))
        assert np.all(use[mask,2:]==np.array(list(map(int,arm[1:]))))
        expected=(a["regression"][:,0]==1)&(a["operator"][:,3]>=0)&(use[:,0]>=(tb if tb is not None else 2881))
        assert np.array_equal(mask,expected)
        fallback=(a["operator"][:,2]==0)
        assert np.array_equal(a["forecast"][fallback,0],a["forecast"][fallback,1],equal_nan=True)
        digests[arm]=digest_prefix(a,tb if tb is not None else 2880)
        runs[arm]=dict(case=cid,raw_sha256=digest,Y=Y,Q=Q,qualified=ck.qualified,contact=c,
                       restricted_contact_tick=c if Q else 2724,completion=score["completion_tick"],
                       failure=score["failure"],severe=any(score["severe"].values()),severe_flags=score["severe"],
                       physical_first_contact=meta["original_score"]["first_touch"],clocks=ck.clocks(),
                       first_consuming_tick=first(mask,use[:,0]),consumed=bool(mask.any()),consumed_slots=int(mask.sum()),
                       solver_fallbacks=int((a["outer"][:,18]==0).sum()),fit_fallbacks=int((a["regression"][:,0]<0).sum()),
                       iterations=int(a["outer"][:,20].sum()),operations=meta["operations"])
    assert len(set(digests.values()))==1
    tds={m["latch_tick"] for m in metas.values()};tbs={m["motion_started"] for m in metas.values()}
    assert len(tds)==len(tbs)==1
    tb=tbs.pop();td=tds.pop();assert tb is None or tb==td+20
    for a in ARMS:
        assert np.array_equal(raw[a]["noise"],raw["N00"]["noise"])
        assert np.array_equal(raw[a]["measurement_released"],raw["N00"]["measurement_released"])
        ref=raw[a[0]+"00"];assert np.array_equal(raw[a]["physical_speed"],ref["physical_speed"]) and np.array_equal(raw[a]["drive_phase"],ref["drive_phase"])
    end=min([2724]+[r["contact"] for r in runs.values() if r["contact"] is not None])
    start=min(tb,end) if tb is not None else end
    window=np.arange(start,end,20,dtype=int);a=raw["N00"]["states"][window];b=raw["L00"]["states"][window]
    material=(np.linalg.norm(a[:,13:15]-b[:,13:15],axis=1)>=.01)|(np.linalg.norm(a[:,16:18]-b[:,16:18],axis=1)>=.02)
    motion=bool(np.any(material[1:]&material[:-1]));cut={}
    pair_data={};witnesses={};nonzero={};common={};shadow=None
    for m in "NL":
        cutoff=min([2724]+[runs[m+k]["contact"] for k in ("00","10","01","11") if runs[m+k]["contact"] is not None])
        cut[m]=dict(start=min(tb,cutoff) if tb is not None else cutoff,end=cutoff,per_arm={})
        for bits in ("00","10","01","11"):
            rr=runs[m+bits];aa=raw[m+bits];o=aa["outer"];wm=(o[:,0]>=cut[m]["start"])&(o[:,0]<cutoff)
            cut[m]["per_arm"][bits]=dict(exits=sum(cut[m]["start"]<=e["tick"]<cutoff for e in rr["clocks"]["exits"]),
                count_outer_updates=int(wm.sum()),initial_reference_z=float(o[wm][0,16]) if wm.any() else None,
                final_reference_z=float(o[wm][-1,16]) if wm.any() else None,
                true_final_relative_altitude=float(aa["states"][cutoff,2]-aa["states"][cutoff,15]))
        for k,l in SPLITS:
            aa,bb=m+k,m+l
            stop=min(x for x in (runs[aa]["contact"],runs[bb]["contact"],2724) if x is not None)
            pair_data[aa+"-"+bb]=paired(aa,bb,raw,runs,min(tb,stop) if tb is not None else stop,stop)
        witnesses[m]=pair_data[m+"10-"+m+"11"]["strict_task_contact_witness"]
        slot=np.flatnonzero(raw[m+"00"]["outer"][:,0]==tb) if tb is not None else np.array([],int)
        nonzero[m]=False
        if len(slot) and all(runs[m+bits]["first_consuming_tick"]==tb for bits in ("00","10","01","11")):
            j=int(slot[0]);sample=raw[m+"00"];coef=sample["regression"][j,6:].reshape(4,2)
            actual={bits:raw[m+bits]["forecast"][j,1] for bits in ("00","10","01","11")}
            if shadow is None:
                shadow={bits:channel_preview(coef,bits) for bits in actual}
                common["targets_and_gradients"]=gradient_witness(coef,shadow,sample,tb,j)
            for bits,value in actual.items():
                assert np.array_equal(value,shadow[bits])
            nonzero[m]=maxabs(actual["11"][:,0]-actual["00"][:,0])>1e-12 and maxabs(actual["11"][:,1]-actual["00"][:,1])>1e-12
            common[m]=dict(outer_tick=tb,actual_commands={bits:raw[m+bits]["outer"][j,14:16].tolist() for bits in actual},
                           solver_status={bits:raw[m+bits]["outer"][j,18:22].tolist() for bits in actual})
    def changed(pair):return any(pair_data[m+k+"-"+m+l]["first_horizontal_command"] is not None for m in "NL" for k,l in pair)
    return dict(base=base,schedule=schedule,runs=runs,integrity=True,tD=td,tB=tb,triggered=tb is not None,
                full_transition=bool(tb is not None and tb+120<=end),material_motion=motion,
                nonzero_both_motions=all(nonzero.values()),position_commands=changed((("01","11"),("00","10"))),
                velocity_commands=changed((("10","11"),("00","01"))),witnesses=witnesses,pairs=pair_data,
                prefix_sha256=digests,common_eight_end=end,within_motion=cut,branch=common)


def gradient_witness(coef,targets,a,tb,j):
    from control7 import P,V,W,bound_velocity
    fit_a=-(operators.OMEGA**2)*coef[3];p0=coef[0]+coef[3];v0=coef[1]/4+operators.OMEGA*coef[2]
    dp=targets["11"][:,0]-targets["00"][:,0];dv=targets["11"][:,1]-targets["00"][:,1]
    lo,hi=bound_velocity(a["states"][tb,3:5])
    obs=np.flatnonzero(a["measurements"][:,0]==tb)
    return dict(tick=tb,p=p0.tolist(),v=v0.tolist(),a=fit_a.tolist(),targets={k:v.tolist() for k,v in targets.items()},
                position_gradient=(-8*P.T@(W*dp)).tolist(),velocity_gradient=(-4*V.T@(W*dv)).tolist(),
                kalman_saved=a["kalman"][obs[0]].tolist(),velocity_lower=lo.tolist(),velocity_upper=hi.tolist(),
                fit_indices=a["regression"][j,4:6].tolist())

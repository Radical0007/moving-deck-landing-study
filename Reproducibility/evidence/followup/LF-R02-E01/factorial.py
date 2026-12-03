"""Prespecified scenario-level binary factorial and common-index descriptive uncertainty."""
from collections import Counter
import numpy as np

ARMS=tuple(m+b for m in ("N","L") for b in ("00","10","01","11"))
SPLITS=(("10","11"),("00","01"),("01","11"),("00","10"),("00","11"))


def contrast(y):
    result={}
    for m in "NL":
        z,p,v,b=(y[m+k] for k in ("00","10","01","11"))
        result.update({f"D_{m}":z-b,f"V_{m}_1":p-b,f"V_{m}_0":z-v,f"V_{m}":(p-b+z-v)/2,
                       f"P_{m}_1":v-b,f"P_{m}_0":z-p,f"P_{m}":(v-b+z-p)/2,f"J_{m}":b-p-v+z})
    for name,field in (("full","D"),("v","V"),("p","P"),("joint","J")):
        result["I_"+name]=result[f"{field}_L"]-result[f"{field}_N"]
    for field in "VP":
        for k in (0,1):result[f"I_{field.lower()}_{k}"]=result[f"{field}_L_{k}"]-result[f"{field}_N_{k}"]
    result["I_v_minus_p"]=result["I_v"]-result["I_p"]
    assert result["I_full"]==result["I_v"]+result["I_p"]
    return result


def average(rows):
    return {k:sum(x[k] for x in rows)/len(rows) for k in rows[0]}


def summarize(blocks,ids):
    fields=("Y","Q")
    estimates=[];identity=[];loo=[];gross=Counter()
    for block in blocks:
        rec=dict(base=block["base"],schedule=block["schedule"])
        for f in fields:
            y={a:block["runs"][a][f] for a in ARMS};rec[f]=contrast(y)
            for m in "NL":
                for a,b in SPLITS:
                    label={(1,0):"gain",(0,1):"loss",(0,0):"both_fail",(1,1):"both_complete"}[y[m+a],y[m+b]]
                    for sc in ("all",rec["schedule"]):gross[f,sc,m,a+"-"+b,label]+=1
        estimates.append(rec)
    for i in ids:
        rs=[row for row in estimates if row["base"]==i]
        assert len(rs)==2
        identity.append({"base":i,**{f:average([x[f] for x in rs]) for f in fields}})
    all_mean={f:average([x[f] for x in identity]) for f in fields}
    by_schedule={sc:{f:average([x[f] for x in estimates if x["schedule"]==sc]) for f in fields} for sc in ("EE","LL")}
    for i in ids:loo.append({"dropped":i,**{f:average([x[f] for x in identity if x["base"]!=i]) for f in fields}})
    ix=np.random.default_rng(2026113002).integers(0,len(ids),size=(10000,len(ids)))
    ci={};sign={}
    for f in fields:
        ci[f]={};sign[f]={}
        for k in all_mean[f]:
            x=np.array([r[f][k] for r in identity])
            sign[f][k]=[int((x>0).sum()),int((x<0).sum()),int((x==0).sum())]
            if k in ("I_full","I_p","I_v","I_v_minus_p","I_joint"):
                ci[f][k]=np.percentile(x[ix].mean(axis=1),[2.5,97.5]).tolist()
    def dominance(key,other):
        y=all_mean["Y"]; val=y["I_"+key];opp=y["I_"+other]
        return dict(material=val>=.15,share=y["I_full"]>0 and val>=.75*y["I_full"],
                    difference=val-opp>=.1-1e-12,other_bounded=abs(opp)<=.1+1e-12,
                    background_present=y["I_"+key+"_1"]>=.15-1e-12,
                    background_absent=y["I_"+key+"_0"]>=.1-1e-12,
                    independent_directions=sign["Y"]["I_"+key][0]>=8,
                    all_leave_one=all(v["Y"]["I_"+key]>0 and v["Y"]["I_"+key]>v["Y"]["I_"+other] for v in loo))
    y=all_mean["Y"]; vd=dominance("v","p");pd=dominance("p","v")
    candidates=dict(position_dominance=all(pd.values()),both_channels_material=min(y["I_v"],y["I_p"])>=.1 and not any([all(vd.values()),all(pd.values())]),
                    background_dependence=any(y[f"I_{k}_1"]*y[f"I_{k}_0"]<0 and min(abs(y[f"I_{k}_1"]),abs(y[f"I_{k}_0"]))>=.1 for k in ("v","p")),
                    cancellation=y["I_v"]*y["I_p"]<0 and min(abs(y["I_p"]),abs(y["I_v"]))>=.1)
    def nattr(key):return len({b["base"] for b in blocks if b[key]})
    wit={m:{b["base"] for b in blocks if b["witnesses"][m]} for m in "NL"}
    g3=dict(trigger=sum(b["triggered"] for b in blocks)>=32 and nattr("triggered")>=16,
            full_transition=sum(b["full_transition"] for b in blocks)>=24,material_motion=nattr("material_motion")>=15,
            target_differences=nattr("nonzero_both_motions")>=15,
            leg_position_commands=nattr("position_commands")>=12,leg_velocity_commands=nattr("velocity_commands")>=12)
    g4=dict(original=y["I_full"]>=.20,nominal=y["D_N"]<=-.10,transition=y["D_L"]>=0,
            positive_identities=sign["Y"]["I_full"][0]>=10)
    g6=dict(timely=all_mean["Q"]["I_v"]>=.15 and y["I_v"]>0,witnesses=len(wit["N"]|wit["L"])>=4,
            nominal=len(wit["N"])>=2,transition=len(wit["L"])>=2)
    gates=dict(G0=True,G1=len(blocks)==40 and len(ids)==20,G2=all(b["integrity"] for b in blocks),
               G3=all(g3.values()),G4=all(g4.values()),G5=all(vd.values()),G6=all(g6.values()),
               G7=all(not r["severe"] for b in blocks for r in b["runs"].values()))
    if not all(gates[k] for k in ("G1","G2","G7")): status="INCONCLUSIVE_CHANNEL_FACTORIAL_EXECUTION_OR_INTEGRITY"
    elif not gates["G3"]:status="INSUFFICIENT_ACTUAL_CHANNEL_INTERVENTION_EXPOSURE"
    elif not gates["G4"]:status="ORIGINAL_MOTION_PREVIEW_EFFECT_INSUFFICIENT_FOR_CHANNEL_ATTRIBUTION"
    elif not gates["G5"]:status="PRIMARY_VELOCITY_CHANNEL_DOMINANCE_NOT_SUPPORTED"
    elif not gates["G6"]:status="CHANNEL_DOMINANCE_WITHOUT_IDENTIFIED_PRECONTACT_TASK_MECHANISM"
    else:status="PASS_VELOCITY_PREVIEW_CHANNEL_CAUSAL_MECHANISM_DEVELOPMENT"
    arms={}
    for a in ARMS:
        rr=[b["runs"][a] for b in blocks]
        arms[a]=dict(n=len(rr),Y=sum(r["Y"] for r in rr),Q=sum(r["Q"] for r in rr),
                     no_contact=sum(r["contact"] is None for r in rr),late_qualified=sum(r["qualified"] and not r["Q"] for r in rr),
                     unqualified=sum(r["contact"] is not None and not r["qualified"] for r in rr),
                     failure_counts=dict(Counter(r["failure"] or "COMPLETE" for r in rr)),
                     restricted_mean_tick=float(np.mean([r["restricted_contact_tick"] for r in rr])))
    counter=[]
    for b in blocks:
        for m in "NL":
            rr=b["runs"];get=lambda bits: rr[m+bits]["Y"]
            tags=[]
            if get("00")==get("10")==get("01")!=get("11") or get("11")==get("10")==get("01")!=get("00"):tags.append("joint_only_binary_outcome")
            if (get("10")-get("11"))*(get("00")-get("01"))<0 or (get("01")-get("11"))*(get("00")-get("10"))<0:tags.append("channel_direction_reversal_by_background")
            if max(get("00"),get("11"))>max(get("01"),get("10")):tags.append("original_beats_both_hybrids")
            if any(q["different_commands_same_outcomes"] for k,q in b["pairs"].items() if k.startswith(m)):tags.append("different_commands_same_timed_contact_and_task")
            if any(rr[m+a]["Q"]==rr[m+c]["Q"] and get(a)!=get(c) for a,c in SPLITS):tags.append("same_timely_qualification_different_completion")
            if any(q["reduced_exits_still_late"] for k,q in b["pairs"].items() if k.startswith(m)):tags.append("fewer_exits_still_not_timely")
            if any(rr[m+a]["fit_fallbacks"] or rr[m+a]["solver_fallbacks"] for a in ("00","10","01","11")):tags.append("fallback")
            if not b["triggered"]:tags.append("no_trigger")
            branch=b["branch"].get("targets_and_gradients",{})
            if branch:
                if max(map(abs,branch["a"]))<=1e-12:tags.append("zero_fitted_acceleration")
                if np.linalg.norm(branch["velocity_gradient"])>np.linalg.norm(branch["position_gradient"]) and b["pairs"][m+"10-"+m+"11"]["first_horizontal_command"] is None:
                    tags.append("larger_direct_gradient_no_observed_command_difference")
            if abs(get("01")-get("11"))>abs(get("10")-get("11")):tags.append("single_position_switch_has_larger_task_change_with_other_channel_on")
            counter.append(dict(base=b["base"],schedule=b["schedule"],motion=m,tags=tags))
    return dict(status=status,gates=gates,g3=g3,g4=g4,g5=vd,g6=g6,position_symmetric=pd,
                candidate_labels=candidates,means=all_mean,by_schedule=by_schedule,intervals=ci,signs=sign,
                counterexample_blocks=counter,
                arms=arms,witness_identities={m:sorted(wit[m]) for m in "NL"},
                exposure={k:nattr(k) for k in ("triggered","material_motion","nonzero_both_motions","position_commands","velocity_commands")},
                exposed_blocks=sum(b["triggered"] for b in blocks),transition_complete_blocks=sum(b["full_transition"] for b in blocks),
                gross=[dict(endpoint=k[0],schedule=k[1],motion=k[2],comparison=k[3],outcome=k[4],n=v) for k,v in sorted(gross.items())],
                per_block=estimates,scenario=identity,leave_one=loo)

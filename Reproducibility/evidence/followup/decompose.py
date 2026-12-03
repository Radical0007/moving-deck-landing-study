"""Finite-population paired accounting. One independent unit is a base scenario."""
from collections import Counter
import numpy as np

ARMS=("NC","NV","LC","LV")
SIGN={"NC":1,"NV":-1,"LC":-1,"LV":1}
PAIRS=((11,12),(12,13),(11,13))


def counts(c,v):
    return ("both_complete" if c else "V_gain") if v else ("V_loss" if c else "both_fail")


def change_label(before,after,changed):
    if before==after:
        return "NEW_COMPLETIONS_CANCEL_WITHIN_INTERACTION" if changed else "PAIR_EFFECT_PERSISTS"
    if before==0:
        return "ORIGINAL_TIE_BECOMES_V_ADVANTAGE" if after>0 else "ORIGINAL_TIE_BECOMES_C_ADVANTAGE"
    if after==0:
        return "V_ADVANTAGE_DISAPPEARS" if before>0 else "C_ADVANTAGE_DISAPPEARS"
    return "PAIR_EFFECT_REVERSES"


def analyze(ids, scores, curves, clocks):
    ticks=np.arange(2640,3121)
    score={(r["base"],r["schedule"],r["arm"],r["horizon"],r["cutoff"]):int(r["success"]) for r in scores}
    def armset(base,schedule,deadline,view):
        h=deadline if view=="actual" else 13
        return {a:score[base,schedule,a,h,deadline] for a in ARMS}
    def interaction(ys):return sum(SIGN[a]*ys[a] for a in ARMS)
    scenarios=[]; blocks=[]; matched=Counter(); classifications=Counter(); shifts=[]; directed=[]
    for base in ids:
        by_deadline={}
        for d in (11,12,13):
            A=[];B=[]
            for schedule in ("EE","LL"):
                actual=armset(base,schedule,d,"actual");long=armset(base,schedule,d,"long")
                A.append(interaction(actual));B.append(interaction(long))
                strata={}
                for name,ys in (("actual",actual),("long",long)):
                    for regime in ("N","L"):
                        label=counts(ys[regime+"C"],ys[regime+"V"])
                        strata[name+"_"+regime]=label
                        for sc in ("all",schedule):matched[name,d,sc,regime,label]+=1
                blocks.append(dict(base=base,schedule=schedule,deadline=d,actual=actual,long=long,
                                   A=A[-1],B=B[-1],residual=A[-1]-B[-1],pair_classes=strata))
            by_deadline[d]=dict(A=sum(A)/2,B=sum(B)/2,R=(sum(A)-sum(B))/2)
        row=dict(base=base,deadlines=by_deadline,changes={})
        for lo,hi in PAIRS:
            row["changes"][f"{lo}_{hi}"]={k:by_deadline[hi][k]-by_deadline[lo][k] for k in ("A","B","R")}
            for sc in ("EE","LL"):
                old,new=armset(base,sc,lo,"long"),armset(base,sc,hi,"long")
                cont={a:SIGN[a]*(new[a]-old[a]) for a in ARMS}
                if sum(cont.values())!=interaction(new)-interaction(old):raise ValueError("Arm identity failure")
                for reg in ("N","L"):
                    c,v=reg+"C",reg+"V"
                    typ=change_label(old[v]-old[c],new[v]-new[c],new[c]!=old[c] or new[v]!=old[v])
                    classifications[lo,hi,reg,typ]+=1
                    shifts.append(dict(base=base,schedule=sc,lo=lo,hi=hi,regime=reg,old=[old[c],old[v]],
                                       new=[new[c],new[v]],classification=typ,signed_units=cont[c]+cont[v]))
                for a,delta in cont.items():
                    if delta:
                        ck=clocks[base,sc,a]
                        ct=ck["first_contact"]
                        contact_band="qualified_before_or_at_lower_deadline" if ct is not None and ct<=lo*240 and ck["qualified"] else "first_contact_in_added_time" if ct is not None and lo*240<ct<=hi*240 else "other_or_revoked"
                        directed.append(dict(base=base,schedule=sc,arm=a,lo=lo,hi=hi,old=old[a],new=new[a],
                                             signed_units=delta,contact_band=contact_band,first_contact=ct,
                                             zero_after_contact=ck["first_zero_rpm_command_after_contact"],
                                             stable_120=ck["stable_120"],td=ck["tD"],tb=ck["tB"],
                                             exits=ck["exits"],entries=ck["descent_entries"],altitude_evidence=ck["altitude_evidence"]))
        scenarios.append(row)
    effects={d:{k:sum(r["deadlines"][d][k] for r in scenarios)/len(ids) for k in ("A","B","R")} for d in (11,12,13)}
    changes={};loo={str(i):{} for i in ids}
    for lo,hi in PAIRS:
        band=f"{lo}_{hi}"; units={a:sum(r["signed_units"] for r in directed if (r["lo"],r["hi"],r["arm"])==(lo,hi,a)) for a in ARMS}
        vals=[s["changes"][band]["B"] for s in scenarios]; net=sum(vals)*2
        if sum(units.values())!=net:raise ValueError("Incomplete event attribution")
        gross=sum(abs(x) for x in vals)
        mx=max(map(abs,vals))
        largest=[s["base"] for s,v in zip(scenarios,vals) if abs(v)==mx]
        for ident,value in zip(ids,vals):
            loo[str(ident)][band]=(sum(vals)-value)/(len(ids)-1)
        changes[band]=dict(net_units=int(net),arm_units=units,positive=sum(x>0 for x in vals),negative=sum(x<0 for x in vals),
                           tied=sum(x==0 for x in vals),largest_absolute_scenarios=largest,largest_abs_share=mx/gross if gross else None,
                           largest_abs_units=mx*2,largest_abs_over_abs_net=mx*2/abs(net) if net else None,
                           loo_range=[min(loo[str(i)][band] for i in ids),max(loo[str(i)][band] for i in ids)],
                           actual_change=sum(r["changes"][band]["A"] for r in scenarios)/len(ids),
                           clock_change=sum(vals)/len(ids),residual_change=sum(r["changes"][band]["R"] for r in scenarios)/len(ids))
    sweep_rows=[];previous=None
    for j,tick in enumerate(ticks):
        totals={a:int(sum(int(curves[i,sc,a][j]) for i in ids for sc in ("EE","LL"))) for a in ARMS}
        n=totals["NV"]-totals["NC"];l=totals["LV"]-totals["LC"]
        sweep_rows.append(dict(tick=int(tick),NC=totals["NC"],NV=totals["NV"],LC=totals["LC"],LV=totals["LV"],
                               delta_N_units=n,delta_L_units=l,Delta_units=l-n,blocks=2*len(ids),
                               delta_N=n/(2*len(ids)),delta_L=l/(2*len(ids)),B=(l-n)/(2*len(ids)),
                               changed=previous is not None and l-n!=previous))
        previous=l-n
    patterns=[]
    for row in scenarios:
        if row["deadlines"][11]["A"]==0:
            hit=[b for b in blocks if b["base"]==row["base"] and b["deadline"]==11]
            ys=[v for b in hit for v in b["actual"].values()]
            different=any(b["A"] for b in hit)
            label="all_eight_fail" if not any(ys) else "all_eight_complete" if all(ys) else "between_schedule_cancellation" if different else "within_schedule_equal_contrasts"
            patterns.append(dict(base=row["base"],label=label,records=hit))
    band_names=Counter()
    for ck in clocks.values():
        t=ck["stable_120"] if ck["qualified"] else None
        band="none" if t is None else "by_11" if t<=2640 else "11_to_12" if t<=2880 else "12_to_13"
        band_names[band]+=1
    summary=dict(effects=effects,changes=changes,completion_bands=dict(band_names),zero_at_11=dict(Counter(p["label"] for p in patterns)),
                 stratified_gross=[dict(view=k[0],deadline=k[1],schedule=k[2],regime=k[3],classification=k[4],count=v) for k,v in sorted(matched.items())],
                 pair_transitions=[dict(lo=k[0],hi=k[1],regime=k[2],label=k[3],n=v) for k,v in sorted(classifications.items())],
                 n_steps_where_interaction_changes=sum(x["changed"] for x in sweep_rows))
    return summary,dict(scenarios=scenarios,matched_blocks=blocks,zero_at_11=patterns,
                        pair_changes=shifts,individual_contributions=directed,leave_one=loo,sweep=sweep_rows)

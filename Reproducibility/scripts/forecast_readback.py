"""Compare the frozen C3/sensitivity loss inputs and C3 all-node scores with native future states."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from common import Archives, BASE, REPRO, ROOT, forecast, readrows, write

def run(raw):
    archive = Archives(raw)
    with (BASE/"statistics/extension_forecast_cells.csv").open(encoding="utf-8-sig") as stream:
        original = {(r["config"],int(r["base"]),r["schedule"],r["source"],int(r["tick"])):r for r in csv.DictReader(stream)}
    seen=set()
    windows=[]
    max_error=0.
    for cid,task in archive.erows.items():
        cfg,arm=task["configuration"],task["method"]
        if cfg!="Baseline" and arm[-1]!="C":continue
        a,m,_,s=archive.load(cid)
        end,contact=m["deadline_ticks"],s["contact_tick"]
        assert contact==m["contact_trigger_tick"] and end==m["steps"]
        branch=m["motion_started"]
        slots={int(t):j for j,t in enumerate(a["outer"][:,0])}
        for offset in range(0,101,20):
            tick=None if branch is None else branch+offset
            j=slots.get(tick)
            valid_fit=j is not None and a["regression"][j,0]==1
            if not valid_fit: continue
            fit=a["regression"][j,6:].reshape(4,2)
            h=tick+120
            if arm[-1]=="C" and h<=end and (contact is None or h<contact):
                k=cfg,task["base"],task["contract"],arm,tick
                assert k not in seen
                old=original[k];seen.add(k)
                truth=a["states"][h,[13,14,16,17]].reshape(2,2)
                for method,column in (("C","CA"),("V","CV")):
                    d=forecast(fit,method,np.array([.5]))[0]-truth
                    ep,ev=np.linalg.norm(d,axis=1)
                    score=.5*((ep/.18)**2+(ev/.30)**2)
                    max_error=max(max_error,abs(score-float(old[column])))
            if cfg!="Baseline" or tick+240>end or (contact is not None and tick+240>=contact): continue
            hs=np.arange(20,241,20)
            truth=a["states"][tick+hs][:,[13,14,16,17]].reshape(12,2,2)
            for op in "CV":
                error=forecast(fit,op)-truth
                values=(error[:,0]**2).sum(axis=1)*4+(error[:,1]**2).sum(axis=1)*2
                score=(values.sum()+values[-1])/13
                windows.append(dict(source_case=cid,scenario=task["base"],schedule=task["contract"],arm=arm,
                                    issue_tick=tick,operator="CA" if op=="C" else "CV",
                                    **{"node_"+str(i+1):x for i,x in enumerate(values)},weighted_mean=score))
    assert seen==original.keys() and max_error<1e-12
    write("c3_node_windows.csv",windows)
    targets={(r["regime"],r["source"],r["operator"]):float(r["tracking_weighted_score"]) for r in readrows("forecast_scores.csv")
             if r["cohort"]=="C3" and r["mask"]=="precontact" and r["horizon_ticks"]=="0"}
    errors=[]
    for (reg,src,op),value in targets.items():
        arm=("L" if reg=="T" else "N")+src[-1] if src=="CV" else ("L" if reg=="T" else "N")+"C"
        groups=defaultdict(lambda:defaultdict(list))
        for r in windows:
            if r["arm"]==arm and r["operator"]==op:groups[r["scenario"]][r["schedule"]].append(r["weighted_mean"])
        mean=np.mean([np.mean([np.mean(v) for v in schedules.values()]) for schedules in groups.values()])
        errors.append(abs(mean-value))
    assert len(errors)==8 and max(errors)<1e-12
    metadata={"original_single_horizon_cells":len(original),"one_horizon_max_abs_error":max_error,
              "complete_window_operator_rows":len(windows),"pooled_cells_checked":len(errors),"node_aggregate_max_abs_error":max(errors)}
    (REPRO/"provenance/forecast_readback.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
    print(metadata)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--raw",type=Path,default=ROOT/"Raw")
    run(parser.parse_args().raw)


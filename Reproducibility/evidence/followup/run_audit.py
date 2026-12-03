"""One registered, read-only execution of LF-R01-A01 on already public-to-project records."""
import argparse
from collections import Counter
import csv
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"
import numpy as np
from archive_inputs import HERE,PACKAGE,ExistingArchive,parse_json,sha256
from decompose import ARMS,analyze
from event_clock import EventClock
from fixtures import run_fixtures
from prefix_comparison import compare_records

JOB="LF-R01-A01-J0001"
CONFIG={11:"S3",12:"Baseline",13:"S4"}
ORIGIN=datetime.fromisoformat("2026-11-30T04:45:24+00:00")
COST_LIMIT=240.
FILES=["archive_inputs.py","run_audit.py","event_clock.py","prefix_comparison.py",
       "decompose.py","fixtures.py","protocol.json","source_admission.md","web/LF_DECISION_001.txt"]


def utc():return datetime.now(timezone.utc)


def write(path,value):
    with path.open("w",encoding="utf-8",newline="\n") as stream:
        json.dump(value,stream,allow_nan=False,ensure_ascii=False,indent=2)
        stream.write("\n")


def log(path,value):
    with path.open("a",encoding="utf-8",newline="\n") as stream:
        stream.write(json.dumps(value,ensure_ascii=False,allow_nan=False)+"\n")


def disk_bytes():return sum(p.stat().st_size for p in HERE.rglob("*") if p.is_file())


class Memory(ctypes.Structure):
    _fields_=[("cb",wintypes.DWORD),("PageFaultCount",wintypes.DWORD)] + [
        (k,ctypes.c_size_t) for k in ("PeakWorkingSetSize","WorkingSetSize","QuotaPeakPagedPoolUsage",
          "QuotaPagedPoolUsage","QuotaPeakNonPagedPoolUsage","QuotaNonPagedPoolUsage","PagefileUsage","PeakPagefileUsage")]


def peak_rss():
    out=Memory();out.cb=ctypes.sizeof(out)
    fn=ctypes.windll.psapi.GetProcessMemoryInfo
    fn.argtypes=[wintypes.HANDLE,ctypes.POINTER(Memory),wintypes.DWORD]
    if not fn(wintypes.HANDLE(-1),ctypes.byref(out),out.cb):raise OSError("GetProcessMemoryInfo failed")
    return out.PeakWorkingSetSize


def guard(start):
    if time.process_time()>=COST_LIMIT or time.monotonic()-start>=1800 or utc()>=ORIGIN+timedelta(hours=1):
        raise TimeoutError("Registered CPU or wall limit")
    if peak_rss()>=2**31 or disk_bytes()>=500_000_000:
        raise TimeoutError("Memory or storage limit")


def roster(archive):
    sealed=parse_json(PACKAGE/"protocols/extension/seal.json")["sha256"]
    for rel in ("extension/run.py","extension/episode_driver.py","extension/flight.py","extension/storage.py",
                "landing_repro/operators.py","landing_repro/score_native.py","source/native/motion110.py",
                "source/native/control7.py","source/native/native8.py","source/native/filters7.py"):
        if sha256(PACKAGE/rel)!=sealed[rel]:raise ValueError("Historical source hash mismatch: "+rel)
    old=parse_json(PACKAGE/"data/archived/trace_manifest.json")
    tasks=archive.plan["tasks"];scenario_ids=[s["fixed_seed"] for s in archive.plan["scenarios"]]
    old_ids={t["base"] for t in old}; ext_keys={t["case_id"] for t in tasks}; old_keys={t["case_id"] for t in old}
    assert (len(old),len(old_keys),len(old_ids),len(tasks),len(ext_keys),len(set(scenario_ids)))==(1144,1144,118,1280,1280,40)
    assert not old_ids.intersection(scenario_ids) and not old_keys.intersection(ext_keys)
    configs={c["id"]:c for c in archive.plan["configurations"]}
    for h,name in CONFIG.items():
        assert (configs[name]["ticks"],configs[name]["margin"],configs[name]["height"])==(h*240,.18,.70)
    ids=scenario_ids[:20]
    fields={(t["base"],t["contract"],t["method"],t["configuration"]):t for t in tasks if t["base"] in ids and t["configuration"] in CONFIG.values()}
    assert len(fields)==480 and len({t["case_id"] for t in fields.values()})==480
    counted=Counter(t["configuration"] for t in fields.values())
    assert all(counted[c]==160 for c in CONFIG.values())
    return ids,fields,dict(historical_unique=len(old_keys),historical_ids=len(old_ids),extension_unique=len(ext_keys),
                           extension_ids=len(scenario_ids),total_unique=len(old_keys|ext_keys),distinct_base_ids=len(old_ids|set(scenario_ids)),
                           reference_C3_all=sum(t["configuration"]=="Baseline" for t in tasks),shared_reference_160_counted_once=True)


def altitude_record(raw,ck):
    # Every real supervisory decision that changed mode, plus the last available reference at the three evaluation cutoffs and actual events.
    outer=raw["outer"]
    times=outer[:,0].astype(int)
    selections={"11s":2640,"12s":2880,"13s":3120,"first_contact":ck.contact,"stable120":ck.support_complete,
                "branch":ck.tb,"zero_command":ck.zero_after_contact}
    vals={}
    for key,t in selections.items():
        if t is None:continue
        j=int(np.searchsorted(times,t,side="right")-1)
        if j>=0:
            r=outer[j];vals[key]={"event_tick":int(t),"last_recorded_outer_tick":int(r[0]),"reference_z_m":float(r[16]),"mode":int(r[1])}
    vals["actual_gate_changes"]=[dict(tick=int(x[0]),state_before=int(x[1]),state_after=int(x[6]),
                                  zref_before_m=float(x[2]),zref_after_m=float(x[7]),reason=int(x[-2]))
                                  for x in raw["gate"] if x[1]!=x[6]]
    return vals


def run(out,start,progress):
    archive=ExistingArchive();ids,index,account=roster(archive);write(out/"unique_task_accounting.json",account)
    write(out/"fixtures_passed.json",run_fixtures(out))
    scores=[];curves={};clocks={};agreements=Counter();prefixes=Counter();costs=[];pairs=[]
    ticks=np.arange(2640,3121); inputs=[]
    for j,base in enumerate(ids):
        begin_cpu=time.process_time();begin_wall=time.monotonic()
        for sc in ("EE","LL"):
            for arm in ARMS:
                guard(start);arr={};meta={};yy={}
                for h,conf in CONFIG.items():
                    task=index[base,sc,arm,conf];cid=task["case_id"]
                    raw,m,receipt,previous=archive.read_case(cid)
                    assert receipt["case_id"]==cid and receipt["method"]==arm and receipt["contract"]==sc
                    assert m["deadline_ticks"]==h*240 and m["factorial"]==arm and previous["config"]==conf
                    arr[h]=raw;meta[h]=m;clock=EventClock(raw,m)
                    progress["records"]+=1;progress["physical_steps"]+=m["steps"]
                    progress["observation_rows"]+=len(raw["measurements"]);progress["actual_inner_calls"]+=len(raw["inner"])
                    progress["actual_outer_calls"]+=len(raw["outer"])
                    inputs.append(dict(base=base,schedule=sc,arm=arm,horizon=h,case=cid,raw_sha256=m["raw_sha256"],steps=m["steps"],
                                       stopped="numerical" if m["numerical_termination"] else "assigned_deadline",
                                       initial_y=m["initial_y"],phase=m["phase"],source_metadata=task["configuration"]))
                    for d in CONFIG:
                        if d>h:continue
                        result=clock.score(d*240); yy[h,d]=int(result["success"]);progress["endpoint_cells"]+=1
                        same=None
                        if d==h:
                            same=(result==receipt["score"] and int(previous["success"])==yy[h,d] and
                                  (previous["complete_tick"] or None)==(str(result["completion_tick"]) if result["completion_tick"] is not None else None))
                            if not same:
                                write(out/"diagonal_counterexample.json",dict(case=cid,computed=result,receipt=receipt["score"],table=previous))
                                raise ValueError("Original diagonal endpoint mismatch: "+cid)
                        scores.append(dict(base=base,schedule=sc,arm=arm,case=cid,horizon=h,cutoff=d,diagonal_matches=same,**result))
                        log(out/"endpoint_journal.jsonl",scores[-1])
                    if h==13:
                        key=(base,sc,arm);curves[key]=clock.sweep(ticks)
                        clocks[key]=dict(**clock.clocks(),altitude_evidence=altitude_record(raw,clock))
                        progress["sweep_indicators"]+=len(ticks)
                        assert all(int(curves[key][(d-11)*240])==yy[13,d] for d in CONFIG)
                for lo,hi in ((11,12),(11,13),(12,13)):
                    same_identity=all(meta[lo][k]==meta[hi][k] for k in ("id","initial_y","phase","motion","condition","physical","factorial"))
                    if not same_identity:raise ValueError("Exogenous identity or configuration mismatch")
                    pair=compare_records(arr[lo],arr[hi],meta[lo],meta[hi],lo*240)
                    delta=yy[hi,lo]-yy[lo,lo]
                    agreements[lo,hi,delta]+=1;prefixes[pair["label"]]+=1
                    row=dict(base=base,schedule=sc,arm=arm,lo=lo,hi=hi,short_native_y=yy[lo,lo],
                             long_truncated_y=yy[hi,lo],outcome_residual=delta,
                             actual_stop_ticks=[meta[lo]["steps"],meta[hi]["steps"]],**pair)
                    log(out/"prefix_pairs.jsonl",row);pairs.append((lo,hi,delta,pair["label"]))
                    progress["comparisons"]+=1;progress["paired_physics_steps"]+=pair["common_end_tick"]
                del arr,meta,raw
        progress["scenarios"]+=1
        used_cpu=time.process_time();used_wall=time.monotonic()
        costs.append(dict(base=base,cpu_s=used_cpu-begin_cpu,wall_s=used_wall-begin_wall))
        n=len(ids)-j-1
        cpu_projection=1.5*n*max(r["cpu_s"] for r in costs)+8+30
        wall_projection=1.5*n*max(r["wall_s"] for r in costs)+120
        log(out/"progress.jsonl",dict(**costs[-1],remaining=n,total_cpu_s=used_cpu,remaining_cpu_proxy=cpu_projection,
                                     remaining_wall_proxy=wall_projection,peak_rss=peak_rss(),**progress))
        if used_cpu+cpu_projection>COST_LIMIT or used_wall-start+wall_projection>1800 or (utc()+timedelta(seconds=wall_projection))>ORIGIN+timedelta(hours=1):
            raise TimeoutError("Frozen remaining resource projection does not fit")
        if j==0:print("Integrated smoke",costs[-1],progress,flush=True)
    assert (progress["records"],progress["comparisons"],progress["endpoint_cells"],progress["sweep_indicators"])==(480,480,960,76960)
    assert (progress["physical_steps"],progress["paired_physics_steps"],progress["observation_rows"])==(1382400,1305600,138240)
    summary,products=analyze(ids,scores,curves,clocks)
    for d,expected in ((11,.05),(12,.325),(13,.4)):
        assert math.isclose(summary["effects"][d]["A"],expected,abs_tol=1e-13)
    write(out/"input_cases.json",inputs);write(out/"triangular_scores.json",scores)
    write(out/"long_trajectory_clocks.json",[dict(base=i,schedule=s,arm=a,**x) for (i,s,a),x in clocks.items()])
    for key,items in products.items():
        if key=="sweep":
            with (out/"interaction_by_tick.csv").open("w",newline="",encoding="utf-8") as stream:
                writer=csv.DictWriter(stream,fieldnames=items[0]);writer.writeheader();writer.writerows(items)
        else:write(out/(key+".json"),items)
    complete_prefix=(prefixes["EXACT_RECORDED_PREFIX_MATCH"]==480)
    endpoint_matches=sum(n for (lo,hi,d),n in agreements.items() if d==0)
    assert all(len(curves[i,sc,a])==481 for i in ids for sc in ("EE","LL") for a in ARMS)
    g4=(len(products["zero_at_11"])==18 and len(products["scenarios"])==20 and len(products["leave_one"])==20 and
        all(abs(v["clock_change"]+v["residual_change"]-v["actual_change"])<1e-12 for v in summary["changes"].values()))
    gates=dict(G0=True,G1=True,G2=complete_prefix,G3=endpoint_matches==480,G4=g4)
    gates["G5"]=all(parse_json(out/f) is not None for f in ("fixtures.json","scenarios.json","input_cases.json","triangular_scores.json","individual_contributions.json"))
    status="PASS_DEADLINE_ONLY_EXPLANATION_WITH_EVENT_LOCALIZATION" if all(gates.values()) else ("CROSS_DEADLINE_CLOSED_LOOP_INVARIANCE_REFUTED" if not complete_prefix else "INCOMPLETE_OR_PARTIAL_LOCALIZATION")
    summary.update(job=JOB,status=status,gates=gates,prefix_classifications=prefixes,off_diagonal_agreements=endpoint_matches,
                   off_diagonal_counts=[dict(lo=k[0],hi=k[1],long_minus_actual=k[2],n=v) for k,v in agreements.items()],
                   unique_task_accounting=account,independent_scenarios=20,denominators=progress)
    write(out/"metrics.json",summary)
    assert parse_json(out/"metrics.json")["status"]==status
    guard(start)
    return status


def main():
    parser=argparse.ArgumentParser();parser.add_argument("action",choices=("freeze","execute","status"));args=parser.parse_args()
    seal_path=HERE/"freeze.json";out=HERE/JOB
    if args.action=="status":
        print((out/"resource_receipt.json").read_text(encoding="utf8") if (out/"resource_receipt.json").is_file() else str(out.exists()));return
    if utc()>ORIGIN+timedelta(seconds=600):raise TimeoutError("Preparation and registration deadline reached")
    fingerprints={p:sha256(HERE/p) for p in FILES}
    if args.action=="freeze":
        with seal_path.open("x",encoding="utf8") as stream:
            json.dump(dict(job=JOB,utc=utc().isoformat(),program_sha256=fingerprints,earliest_window_origin=ORIGIN.isoformat()),stream,indent=2)
        print("Frozen",sha256(seal_path));return
    if parse_json(seal_path)["program_sha256"]!=fingerprints:raise ValueError("Changed frozen program")
    if out.exists():
        print("Existing registration. Use status.");return
    out.mkdir(exist_ok=False);start=time.monotonic();start_utc=utc()
    lineage=dict(job=JOB,pid=os.getpid(),freeze_sha256=sha256(seal_path),registered_utc=start_utc.isoformat())
    log(HERE/"jobs.jsonl",dict(state="REGISTERED",**lineage))
    progress=dict(scenarios=0,records=0,physical_steps=0,observation_rows=0,actual_inner_calls=0,actual_outer_calls=0,
                  comparisons=0,paired_physics_steps=0,endpoint_cells=0,sweep_indicators=0)
    status="INTERRUPTED"
    try:
        status=run(out,start,progress)
    except BaseException as exc:
        status="STOP_LF_R01_RESOURCE_OR_DEADLINE" if isinstance(exc,TimeoutError) else "BLOCKED_LF_R01"
        (out/"failure.log").write_text(traceback.format_exc(),encoding="utf8")
        raise
    finally:
        receipt=dict(**lineage,status=status,finished_utc=utc().isoformat(),process_cpu_seconds=time.process_time(),
                     registered_wall_seconds=time.monotonic()-start,peak_process_rss_bytes=peak_rss(),
                     retained_bytes_at_sampling=disk_bytes(),admin_cpu_seconds_measured=None,
                     admin_ceiling_reserved_core_seconds=15,world_initializations=0,new_physics_steps=0,training=0,GPU=0,
                     additional_registration_or_retry=0,**progress)
        write(out/"resource_receipt.json",receipt);log(HERE/"resources.jsonl",receipt);log(HERE/"jobs.jsonl",dict(state="FINISHED",**receipt))
        print(json.dumps(receipt,ensure_ascii=False),flush=True)


if __name__=="__main__":main()

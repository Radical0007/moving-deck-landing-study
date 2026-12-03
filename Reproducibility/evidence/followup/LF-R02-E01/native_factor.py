"""Sealed single-process LF-R02 entry. Historical directories are read-only."""
from contextlib import ExitStack,redirect_stdout
from datetime import datetime,timedelta,timezone
import hashlib
import inspect
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time
import traceback

for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[key]="1"
ROOT=Path(__file__).resolve().parent
PARENT=ROOT.parent
PROJECT=PARENT.parent
PACKAGE=PROJECT/"Drones_Final_Submission"/"Reproducibility"
sys.path[:0]=[str(PARENT),str(PACKAGE)]
import numpy as np
from archive_inputs import sha256
from run_audit import peak_rss,log,write,utc
from landing_repro import runtime,operators
from landing_repro.records import STREAMS,stream_seed
from landing_repro.simulation import bind
from extension.run import supervisor
from channel_driver import channel_preview,run_episode
from factorial import ARMS,contrast,summarize
from diagnostics import examine,digest_prefix

JOB="LF-R02-E01-J0001"
START=datetime.fromisoformat("2026-11-30T05:03:33.872+00:00")
ASSETS=Path("D:/UAV_Drones_C3_assets_v1")
NS="LANDING_FOLLOWUP_20261130|R02|CHANNEL_FACTORIAL_V1"
ROLE="mechanism_development"
CFG=dict(id="LF02_12s",margin=.18,height=.70,ticks=2880)
CAP=1_800_000_000
OUT=ROOT/JOB
SEAL=ROOT/"execution_freeze.json"


def read(path):return json.loads(path.read_text(encoding="utf-8-sig"))


def unique(path,value):
    with path.open("x",encoding="utf8") as f:json.dump(value,f,indent=2,allow_nan=False,ensure_ascii=False)


def hashes():
    files=[ROOT/x for x in ("native_factor.py","factorial.py","diagnostics.py","channel_driver.py","protocol.json","admission.md")]
    files += [PARENT/x for x in ("event_clock.py","prefix_comparison.py","run_audit.py","archive_inputs.py","web/LF_DECISION_002.txt")]
    return {os.path.relpath(p,ROOT):sha256(p) for p in files}


def certified_sources():
    sealed=read(PACKAGE/"protocols/extension/seal.json")["sha256"]
    for rel,expected in sealed.items():
        if sha256(PACKAGE/rel)!=expected:raise ValueError("Changed historical source: "+rel)
    for name,source in runtime.ASSETS.items():
        if not (ASSETS/name).is_file() or sha256(ASSETS/name)!=sha256(source):
            raise ValueError("Original ASCII asset staging is not available read-only")
    return sealed


def all_numbers(obj):
    if isinstance(obj,dict):
        for value in obj.values():yield from all_numbers(value)
    elif isinstance(obj,list):
        for value in obj:yield from all_numbers(value)
    elif type(obj) is int:yield obj
    elif isinstance(obj,str) and obj.isdecimal():yield int(obj)


def freeze():
    assert utc()<START+timedelta(seconds=600)
    code=hashes();source=certified_sources()
    unique(ROOT/"design_before_ids.json",dict(utc=utc().isoformat(),sha256=code,namespace=NS,role=ROLE,
          source_seal=sha256(PACKAGE/"protocols/extension/seal.json"),seed_encoding="decimal index without leading zero, UTF-8"))
    old=PROJECT/"DISCOVERY_M04"
    indices={PACKAGE/"config/rosters.json",PACKAGE/"protocols/extension/plan.json",old/"inputs/frozen_identities.json"}
    for round_dir in old.glob("r[0-9]*"):
        for pattern in ("*/protocol/roster.json","*/protocol/identity_exclusion.json","*/inputs/frozen*identities.json"):
            indices.update(round_dir.glob(pattern))
    historical=set()
    for p in sorted(indices):historical.update(all_numbers(read(p)))
    used=set();scenarios=[];blocks=[];routes=[]
    for i in range(1,21):
        identity=int.from_bytes(hashlib.sha256(f"{NS}|{i}".encode()).digest()[:4],"big") & 0x7fffffff
        row=dict(id=f"LF02-{i:02d}",role=ROLE,index=identity,fixed_seed=identity,motion="NONUNIFORM",frequency=.25)
        row["seeds"]={s:stream_seed(NS,row,s) for s in STREAMS}
        numbers={identity,*row["seeds"].values()}
        assert identity!=0 and len(numbers)==1+len(STREAMS) and not numbers.intersection(historical|used)
        used.update(numbers);scenarios.append(row)
        for sc in ("EE","LL"):
            shift=len(blocks)%8;order=ARMS[shift:]+ARMS[:shift];block=[]
            for a in order:
                t=dict(case_id=f"{row['id']}_{sc}_{a}",base=identity,contract=sc,method=a,order=len(routes)+1)
                routes.append(t);block.append(t)
            blocks.append(block)
    assert len(routes)==len({r["case_id"] for r in routes})==320
    unique(ROOT/"roster.json",dict(scenarios=scenarios,blocks=blocks,identity_index_hashes={str(p.relative_to(PROJECT)):sha256(p) for p in sorted(indices)}))
    # Maximum uncompressed array storage at 2880 ticks, including contacts and the added channel-use trace.
    fixed=2881*19*8 + 2880*(1+4+6+5+11+2)*8 + 2880*4 + 288*(3+3+6+32+36)*8 + 288 + 576*(4+17)*8 + 144*(22+23+13+96+14+5+4)*8
    contacts=2880*8*17*8
    per_case=fixed+contacts+64000
    storage=320*per_case+100_000_000
    assert storage<CAP and shutil.disk_usage(ROOT).free>storage+2_000_000_000
    unique(SEAL,dict(job=JOB,utc=utc().isoformat(),sha256=code,roster_sha256=sha256(ROOT/"roster.json"),
                     first_freeze=sha256(ROOT/"design_before_ids.json"),storage_bytes_bound=storage,
                     fixed_bytes_per_case=fixed,contact_bytes_per_case=contacts,per_case_with_container_and_logs=per_case,
                     original_source_pins=source,absolute_deadline=(START+timedelta(seconds=3600)).isoformat()))
    print("Frozen",sha256(SEAL),"storage upper bound",storage,flush=True)


def native_case(native,flight,io,task,row,directory,dry=False):
    # Same call chain as extension.run.run_task, using the guarded local preview assignment.
    dest=directory/task["case_id"]
    dest.mkdir(exist_ok=False)
    for name in ("raw","ledger","tmp"):(dest/name).mkdir()
    with (dest/"execution.log").open("w",encoding="utf8") as stream,redirect_stdout(stream),ExitStack() as stack:
        stack.enter_context(bind(io,dict(ROOT=dest,AUTH=OUT/"run.json",NS=NS)))
        stack.enter_context(bind(native,dict(ROOT=dest)))
        stack.enter_context(bind(flight,dict(ROOT=dest,DURATION=2880,Supervisor=supervisor(native.Supervisor,CFG))))
        if dry:
            def inspect_bound_entry(row,condition,method,trace_id,count):
                assert flight.DURATION==2880 and io.ROOT==dest and flight.PhysicalDeck is not native.PhysicalDeck
                assert condition=="EE" and method==io.PRIMARY and trace_id==task["case_id"]
                assert callable(flight.deck_command) and callable(flight.MPC.solve) and not count
                return None,dict(no_world=True,adapter_bound=True)
            stack.enter_context(bind(flight,dict(one_episode=inspect_bound_entry)))
        result=run_episode(flight,io,row,task,CFG)
        unique(dest/"result.json",result)
    return result


def preflight(native,flight,io,roster):
    from control7 import P,V,W,objective_factory,N,AX,H,bound_velocity
    from motion110 import warp
    assert N==12 and H==1/12 and np.array_equal(W[:,0],[1]*11+[2]) and '4*perr**2+2*verr**2' in inspect.getsource(objective_factory)
    coeff=np.array([[.1,-.1],[.8,.1],[.2,-.5],[.4,.2]])
    vals={b:channel_preview(coeff,b) for b in ("00","10","01","11")}
    ref_c=operators.forecast(coeff,"C");ref_v=operators.forecast(coeff,"V")
    tests=dict(original_C=np.array_equal(ref_c,vals["11"]),original_V=np.array_equal(ref_v,vals["00"]),
               isolated_position=np.array_equal(vals["10"][:,0],ref_c[:,0]) and np.array_equal(vals["10"][:,1],ref_v[:,1]),
               isolated_velocity=np.array_equal(vals["01"][:,0],ref_v[:,0]) and np.array_equal(vals["01"][:,1],ref_c[:,1]))
    zero=coeff.copy();zero[3]=0
    tests["zero_accel"]=all(np.array_equal(channel_preview(zero,b),operators.forecast(zero,"V")) for b in vals)
    tests["zero_time"]=np.array_equal(operators.forecast(coeff,"C",np.array([0.])),operators.forecast(coeff,"V",np.array([0.])))
    delta=ref_c-ref_v;gpos=-8*P.T@(W*delta[:,0]);gvel=-4*V.T@(W*delta[:,1]);state=(np.zeros(2),np.zeros(2),np.zeros(2))
    def gradient(target):return objective_factory(np.zeros(2),np.zeros(2),state,np.zeros(2),(target[:,0],target[:,1]))(np.zeros(24))[1].reshape(12,2)
    tests["gradient"]=np.allclose(gradient(vals["10"])-gradient(ref_v),gpos,atol=1e-12,rtol=0) and np.allclose(gradient(vals["01"])-gradient(ref_v),gvel,atol=1e-12,rtol=0)
    ratios=[P[j,i]/V[j,i]*((j+1)*H) for j in range(12) for i in range(j+1)]
    tests["ratio"]=abs(max(ratios)-23/24)<1e-12 and all(0<x<1 for x in ratios)
    tests["weights_constraints"]=AX>0 and np.all(bound_velocity(np.zeros(2))[0]<=0) and 'maxiter' in inspect.getsource(native.MPC.solve)
    code=inspect.getsource(run_episode)
    tests["unchanged_fallback"]='used, detail, applied = raw' in code and 'detail[0] == 1' in code
    tests["latch"]=operators.selected_operator("R110","NV",500,500,400)=="C" and operators.selected_operator("R110","NV",520,500,400)=="V"
    tests["no_relatch"]=not operators.first_descent(400,2,1,500,800)
    tests["native_motion"]=warp(1.,1.)==(1.,1.) and abs(warp(1.5,1.)[1]-.9)<1e-12
    for mask in (0,1,2,85,170,255):
        example={a:(mask>>j)&1 for j,a in enumerate(ARMS)};v=contrast(example)
        assert v["I_full"]==v["I_p"]+v["I_v"]
    tests["factorial"]=True;tests["support_clock"]=(2724+native.RAMP,2724+native.RAMP+120)==(2760,2880)
    tests["wall_column_excluded"]="[:,:22]" in code
    tests["entry_no_world"]=bool(native_case(native,flight,io,roster["blocks"][0][0],roster["scenarios"][0],OUT/"preflight",True)["no_world"])
    unique(OUT/"fixtures.json",{k:bool(v) for k,v in tests.items()})
    assert all(read(OUT/"fixtures.json").values())
    return dict(tests=len(tests)+1,ratio_max=max(ratios),solver_fixture_calls=0,worlds=0)


def guard(t0,n,c,w,audit=True):
    cpu=time.process_time();wall=time.monotonic()-t0
    projected=n*(1.35*max(c,1.)+.16)+8+(50 if audit else 0)
    projected_wall=n*(1.35*max(w,1.6753)+.20)+(240 if audit else 0)
    if cpu+projected>600 or wall+projected_wall>1800 or utc()+timedelta(seconds=projected_wall)>START+timedelta(seconds=3600):
        raise TimeoutError(f"Frozen projection not affordable: {cpu=} {projected=} {wall=} {projected_wall=}")
    if peak_rss()>2**31:raise TimeoutError("Process RSS")
    return dict(elapsed_cpu=cpu,remaining_cpu_bound=projected,remaining_wall_bound=projected_wall)


def execute():
    if OUT.exists():
        print("Found existing registration",JOB);return
    if utc()>START+timedelta(seconds=600):raise TimeoutError("Preparation deadline expired")
    freeze_doc=read(SEAL)
    assert freeze_doc["sha256"]==hashes() and sha256(ROOT/"roster.json")==freeze_doc["roster_sha256"]
    roster=read(ROOT/"roster.json");OUT.mkdir(exist_ok=False)
    cases=OUT/"cases";cases.mkdir();(OUT/"preflight").mkdir()
    stamp=utc();mono=time.monotonic();line=dict(job=JOB,pid=os.getpid(),registered_utc=stamp.isoformat(),seal=sha256(SEAL))
    log(PARENT/"jobs.jsonl",dict(state="REGISTERED",**line));unique(OUT/"run.json",dict(hard_utc=(START+timedelta(seconds=3600)).isoformat()))
    tasks=0;starts=0;audited=0;used_bytes=0;max_c=max_w=0.;g0=False;counts={};status="INTERRUPTED"
    try:
        source=certified_sources();native,version=runtime.load(ASSETS)
        from extension import flight
        import io8
        admission=preflight(native,flight,io8,roster);admission.update(cpu=time.process_time(),wall=time.monotonic()-mono,versions=version)
        unique(OUT/"preflight.json",admission)
        assert admission["cpu"]<=12 and admission["wall"]<=90
        g0=True;guard(mono,320,1.,1.6753);dynamic={}
        for j,block in enumerate(roster["blocks"]):
            row=roster["scenarios"][j//2];pref={};drives={};noises=set()
            for task in block:
                c0=time.process_time();w0=time.monotonic();starts+=1
                result=native_case(native,flight,io8,task,row,cases)
                tasks+=1;cid=task["case_id"];d=cases/cid
                meta=read(d/"raw"/(cid+".json"));rawfile=d/"raw"/(cid+".npz")
                with np.load(rawfile,allow_pickle=False) as z:
                    # Only the required integrity admission is used to continue; no direction gates here.
                    arr={k:z[k] for k in z.files};tb=meta["motion_started"]
                    pref[task["method"]]=(tb,digest_prefix(arr,tb if tb is not None else 2880))
                    motion=task["method"][0];dh=hashlib.sha256(arr["physical_speed"].tobytes()+arr["drive_phase"].tobytes()).hexdigest()
                    if motion in drives:assert drives[motion]==dh
                    drives[motion]=dh;noises.add(hashlib.sha256(arr["noise"].tobytes()).hexdigest())
                    used=arr["channel_use"];active=used[:,1]>0
                    assert not active.any() if tb is None else all(used[active,0]>=tb)
                    assert np.all(used[active,2:]==np.array(list(map(int,task["method"][1:]))))
                    numbytes=sum(v.nbytes for v in arr.values());assert numbytes<=freeze_doc["per_case_with_container_and_logs"]
                    assert len(arr["contacts"])<=8*2880
                    del arr
                for k,v in meta["operations"].items():counts[k]=counts.get(k,0)+int(v)
                size=sum(p.stat().st_size for p in d.rglob("*") if p.is_file());used_bytes+=size
                cc=time.process_time()-c0;ww=time.monotonic()-w0;max_c=max(max_c,cc);max_w=max(max_w,ww)
                log(OUT/"flights.jsonl",dict(case=cid,order=tasks,process_cpu_seconds=cc,wall_seconds=ww,bytes=size,
                                             original_loop_cpu=meta["process_CPU"],original_loop_wall=meta["wall"],raw_sha256=meta["raw_sha256"]))
                if any(result["score"]["severe"].values()):raise RuntimeError("Native severe safety event: "+cid)
                if used_bytes+100_000_000>CAP or peak_rss()>2**31 or time.process_time()>550 or time.monotonic()-mono>1560:
                    raise TimeoutError("Native phase resource cap")
            assert len(set(pref.values()))==1 and len(noises)==1
            if j%2==1:
                g=guard(mono,320-tasks,max_c,max_w)
                log(OUT/"cost_blocks.jsonl",dict(index=j//2+1,tasks=tasks,max_task_cpu=max_c,max_task_wall=max_w,peak_RSS=peak_rss(),**g))
                if j==1 or j%8==7:print("Cost checkpoint",tasks,g,flush=True)
        assert starts==tasks==320
        t_a=time.monotonic();c_a=time.process_time();blocks=[];allids=[r["fixed_seed"] for r in roster["scenarios"]]
        for block in roster["blocks"]:
            lookup={t["method"]:t["case_id"] for t in block}
            result=examine(cases,lookup,block[0]["base"],block[0]["contract"])
            blocks.append(result);audited+=8
            log(OUT/"independent_blocks.jsonl",result)
            if time.process_time()-c_a>50 or time.monotonic()-t_a>240:raise TimeoutError("Independent audit reserve")
        metrics=summarize(blocks,allids);unique(OUT/"metrics.json",metrics)
        assert read(OUT/"metrics.json")==metrics
        cpu_a=time.process_time()-c_a;wall_a=time.monotonic()-t_a
        assert cpu_a<=50 and wall_a<=240
        unique(OUT/"audit_receipt.json",dict(independent_native_scores=audited,worlds=0,extra_optimizations=0,
               original_fits_rerun=0,shadow_blocks=sum("targets_and_gradients" in b["branch"] for b in blocks),
               cpu_seconds=cpu_a,wall_seconds=wall_a,bootstrap=10000,leave_one=20))
        status=metrics["status"]
    except BaseException as exc:
        status=("STOP_LF_R02_RESOURCE_OR_DEADLINE" if isinstance(exc,TimeoutError) else "FAIL_NATIVE_SAFETY_OR_INTERVENTION_CONTRACT"
                if "Native severe safety event" in str(exc) else "INCONCLUSIVE_CHANNEL_FACTORIAL_EXECUTION_OR_INTEGRITY"
                if g0 else "BLOCKED_OR_DUPLICATE_PREVIEW_CHANNEL_MECHANISM")
        (OUT/"failure.log").write_text(traceback.format_exc(),encoding="utf8");raise
    finally:
        receipt=dict(**line,finished_utc=utc().isoformat(),status=status,g0=g0,physical_task_starts=starts,completed=tasks,
                     audited=audited,maximum_tasks=320,operations=counts,training=0,GPU=0,additional_retries=0,
                     scientific_process_cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-mono,
                     process_peak_rss_bytes=peak_rss(),retained_before_receipt_bytes=sum(p.stat().st_size for p in ROOT.rglob("*") if p.is_file()),
                     administrative_cpu_total_measured=None,administrative_ceiling_reserved=15)
        unique(OUT/"resource_receipt.json",receipt);log(PARENT/"jobs.jsonl",dict(state="FINISHED",**receipt));log(PARENT/"resources.jsonl",receipt)
        print(json.dumps(receipt,ensure_ascii=False),flush=True)


if __name__=="__main__":
    if sys.argv[1:]==["freeze"]:freeze()
    elif sys.argv[1:]==["execute"]:execute()
    elif sys.argv[1:]==["status"]:print(read(OUT/"resource_receipt.json") if (OUT/"resource_receipt.json").exists() else OUT.exists())
    else:raise SystemExit("Use freeze, execute or status")

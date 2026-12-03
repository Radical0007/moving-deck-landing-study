"""Independent read-only completion of LF-R02. No native backend or optimization calls."""
from collections import Counter
from datetime import datetime,timedelta,timezone
import difflib
import hashlib
import importlib.abc
import json
import os
from pathlib import Path
import sys
import time
import traceback

for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):os.environ[name]="1"
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
OLD=BASE/"LF-R02-E01"
NATIVE=OLD/"LF-R02-E01-J0001"
PKG=BASE.parent/"Drones_Final_Submission"/"Reproducibility"
sys.path[:0]=[str(BASE),str(OLD),str(PKG),str(PKG/"source/native")]


class NoPhysics(importlib.abc.MetaPathFinder):
    def find_spec(self,fullname,path,target=None):
        if fullname.split(".")[0] in ("pybullet","native8","native_bullet","gym_pybullet_drones"):
            raise RuntimeError("Attempted native physics import in read-only audit: "+fullname)


sys.meta_path.insert(0,NoPhysics())
import numpy as np
from archive_inputs import sha256
from run_audit import log,utc,peak_rss
from corrected_diagnostics import examine
from factorial import summarize
from audit_fixtures import run as run_fixtures

JOB="LF-R02-A01-J0001"
OUT=ROOT/JOB
SEAL=ROOT/"audit_freeze.json"
FROZEN="781d6b75851b80645cb925bdf994753c98a7d9279db08d1eecbb843d4faec697"
REGISTRY="4ac9f389f18bdfe57ca5759742e83f78803dfb6b39be3105e2d55e3e575c068a"
STORED_RECEIPT="98b6f9c59043bdd3905d83fead2007e0e60efb3bc91bdcd8ad10c615ac7cd355"


def read(p):return json.loads(p.read_text(encoding="utf-8-sig"))


def save(p,obj):
    with p.open("x",encoding="utf-8",newline="\n") as s:json.dump(obj,s,indent=2,allow_nan=False,ensure_ascii=False)


def paths():
    selected=[ROOT/n for n in ("complete_audit.py","corrected_diagnostics.py","preview_states.py","audit_fixtures.py","protocol.json")]
    selected += [BASE/"web/LF_DECISION_003.txt",BASE/"event_clock.py",BASE/"prefix_comparison.py",
                 OLD/"diagnostics.py",OLD/"factorial.py",OLD/"channel_driver.py",OLD/"protocol.json",OLD/"roster.json",
                 NATIVE/"resource_receipt.json",NATIVE/"failure.log",NATIVE/"flights.jsonl",OLD/"execution_freeze.json"]
    return {os.path.relpath(p,ROOT):sha256(p) for p in selected}


def start():
    return datetime.fromisoformat(read(BASE/"web/R02_decision_receipt.json")["first_full_utc"].replace("Z","+00:00"))


def freeze():
    assert utc()<=start()+timedelta(seconds=300)
    assert sha256(OLD/"execution_freeze.json")==FROZEN and sha256(NATIVE/"flights.jsonl")==REGISTRY and sha256(NATIVE/"resource_receipt.json")==STORED_RECEIPT
    req=read(ROOT/"protocol.json");assert req["decision_id"]=="LF_DECISION_003"
    old=(OLD/"diagnostics.py").read_text(encoding="utf8").splitlines(keepends=True)
    new=(ROOT/"corrected_diagnostics.py").read_text(encoding="utf8").splitlines(keepends=True)
    diff="".join(difflib.unified_diff(old,new,fromfile="LF-R02-E01/diagnostics.py",tofile="channel-audit/corrected_diagnostics.py"))
    changed=[l[1:].strip() for l in diff.splitlines() if l.startswith("-") and not l.startswith("---")]
    assert len(changed)==3 and changed[0].startswith("fallback=") and "equal_nan=True" in changed[1] and changed[2].startswith("runs[arm]=dict(")
    (ROOT/"audit.patch").write_text(diff,encoding="utf8")
    origseal=read(OLD/"execution_freeze.json");assert sha256(OLD/"roster.json")==origseal["roster_sha256"]
    for p,expected in origseal["sha256"].items():assert sha256(OLD/p)==expected
    save(SEAL,dict(job=JOB,sha256=paths(),utc=utc().isoformat(),diff_sha256=sha256(ROOT/"audit.patch"),
                    original_statistic_sha256=sha256(OLD/"factorial.py"),read1=start().isoformat(),
                    original_flight_freeze_sha256=FROZEN))
    print("Frozen",sha256(SEAL),flush=True)


def sizes():
    return sum(p.stat().st_size for p in ROOT.rglob("*") if p.is_file())


def verify_budget(t0,n,maximum_cpu,maximum_wall):
    c=time.process_time();w=time.monotonic()-t0
    # A single process owns all work. Round up observed CPU to whole core seconds for charging.
    charged=float(np.ceil(c));ceiling=1.5*n*maximum_cpu+4+10;reserve=1.5*n*maximum_wall+90
    if charged+ceiling>60 or w+reserve>600 or utc()+timedelta(seconds=reserve)>start()+timedelta(seconds=1800):
        raise TimeoutError(f"Projected limit charge={charged} CPU_remaining={ceiling} wall_remaining={reserve}")
    if peak_rss()>2**30 or sizes()>=50_000_000:raise TimeoutError("Memory or storage cap")
    return dict(cpu_process=c,cpu_conservative_charge=charged,remaining_cpu_bound=ceiling,remaining_wall_bound=reserve)


def audit():
    if OUT.exists():print("Existing registration. Use status.");return
    assert utc()<=start()+timedelta(seconds=300) and read(SEAL)["sha256"]==paths()
    OUT.mkdir();origin=utc();mono=time.monotonic()
    line=dict(job=JOB,pid=os.getpid(),utc=origin.isoformat(),freeze_sha256=sha256(SEAL))
    log(BASE/"jobs.jsonl",dict(state="REGISTERED",**line))
    totals=Counter();blocks=[];max_c=max_w=0.;stats_batches=0;status="INTERRUPTED";by_state=Counter()
    try:
        prior=read(NATIVE/"resource_receipt.json")
        assert prior["completed"]==320 and prior["audited"]==0 and prior["status"]=="INCONCLUSIVE_CHANNEL_FACTORIAL_EXECUTION_OR_INTEGRITY"
        assert not (NATIVE/"metrics.json").exists() and not (NATIVE/"independent_blocks.jsonl").exists()
        tasks=read(OLD/"roster.json");lines=[json.loads(s) for s in (NATIVE/"flights.jsonl").read_text(encoding="utf8").splitlines()]
        assert [r["case"] for r in lines]==[t["case_id"] for b in tasks["blocks"] for t in b] and len(lines)==320
        hashes={r["case"]:r["raw_sha256"] for r in lines};manifest={}
        cases=NATIVE/"cases"
        for cid in hashes:
            ps=[cases/cid/"raw"/(cid+".npz"),cases/cid/"raw"/(cid+".json"),cases/cid/"result.json"]
            manifest[cid]=[[p.stat().st_size,p.stat().st_mtime_ns] for p in ps]
        save(OUT/"entry.json",dict(original_failure_untouched=True,independent_scores_before=0,
                 original_bootstrap_batches=0,static_physics_import_block=True,fixtures=run_fixtures(OUT),
                 historical_metadata_pins_inferred=False,source_file_sizes_and_mtime_ns=manifest))
        assert time.process_time()<=8 and time.monotonic()-mono<=60
        for j,row in enumerate(tasks["scenarios"]):
            c0=time.process_time();w0=time.monotonic()
            for b in tasks["blocks"][2*j:2*j+2]:
                lookup={t["method"]:t["case_id"] for t in b}
                result=examine(cases,lookup,row["fixed_seed"],b[0]["contract"])
                for arm,r in result["runs"].items():
                    cid=r["case"];assert hashes[cid]==r["raw_sha256"]
                    ps=[cases/cid/"raw"/(cid+".npz"),cases/cid/"raw"/(cid+".json"),cases/cid/"result.json"]
                    assert manifest[cid]==[[p.stat().st_size,p.stat().st_mtime_ns] for p in ps]
                    receipt=read(ps[-1]);assert receipt["base"]==row["fixed_seed"] and receipt["method"]==arm and receipt["contract"]==b[0]["contract"]
                    f=r["factual_contract"];assert f["outer_records"]==sum(f["states"].values())
                    for k,v in f["states"].items():by_state[k]+=v
                    if cid=="LF02-01_EE_N00":
                        known=f["known_witness"];assert f["pre_H_difference_from_raw"]==9 and known["tick"]==1500 and known["used_rows"]==96 and known["rank"]==4
                        assert known["fitted_consumed_max_abs"]==0 and abs(known["base_consumed_max_abs"]-.2997030921403508)<1e-14
                        save(OUT/"known_failure_resolved.json",known)
                    totals.update(dict(records=1,physical_steps=2880,measurement_opportunities=288,outer=f["outer_records"],
                                       consumed_nodes=f["outer_records"]*12,inner=r["operations"]["inner"],existing_fits=r["operations"].get("fits",0),
                                       factual_nodes_from_saved_coefficients=f["factual_nodes_from_saved_fit"]))
                log(OUT/"independent_blocks.jsonl",result);blocks.append(result)
                totals["shadow_reference_nodes"]+=48*int("targets_and_gradients" in result["branch"])
            cc=time.process_time()-c0;ww=time.monotonic()-w0;max_c=max(max_c,cc);max_w=max(max_w,ww)
            budget=verify_budget(mono,19-j,max_c,max_w)
            log(OUT/"progress.jsonl",dict(index=j+1,cpu=cc,wall=ww,records=totals["records"],peak_rss=peak_rss(),**budget))
            if j==0:print("Integrated first scenario",budget,flush=True)
        assert (totals["records"],len(blocks),totals["physical_steps"],totals["measurement_opportunities"],totals["outer"],
                totals["consumed_nodes"],totals["inner"],totals["existing_fits"])==(320,40,921600,92160,42336,508032,169262,15456)
        assert totals["shadow_reference_nodes"]<=1920
        tstats=time.monotonic();cstats=time.process_time();stats_batches=1
        metrics=summarize(blocks,[r["fixed_seed"] for r in tasks["scenarios"]])
        save(OUT/"metrics.json",metrics);assert read(OUT/"metrics.json")==metrics
        sig={b["base"] for b in blocks};assert len(sig)==20 and len(metrics["scenario"])==20 and len(metrics["leave_one"])==20
        phases=dict(status_counts=by_state,unknown_rows=0,original_registration_preserved=True,
                    fixed_formula_max_abs=max(r["factual_contract"]["max_abs_error"] for b in blocks for r in b["runs"].values()),
                    old_raw_written=0,science_status=metrics["status"])
        save(OUT/"state_partition.json",phases)
        assert (time.process_time()-cstats)<=10 and (time.monotonic()-tstats)<=90
        assert time.process_time()<60 and (time.monotonic()-mono)<600 and sizes()<50_000_000 and peak_rss()<=2**30
        status=metrics["status"]
    except BaseException as exc:
        status="STOP_READ_ONLY_AUDIT_BUDGET" if isinstance(exc,TimeoutError) else "INCONCLUSIVE_READ_ONLY_AUDIT"
        (OUT/"failure.log").write_text(traceback.format_exc(),encoding="utf8");raise
    finally:
        receipt=dict(**line,status=status,finished=utc().isoformat(),process_cpu_seconds=time.process_time(),
                     charged_core_seconds_conservative=int(np.ceil(time.process_time())),wall_seconds=time.monotonic()-mono,
                     peak_rss_bytes=peak_rss(),storage_bytes_before_receipt=sizes(),completed_eight_arm_blocks=len(blocks),
                     bootstrap_batches=stats_batches,leave_one_batches=stats_batches,physics_starts=0,optimization_calls=0,
                     SVD_fits=0,QR_fits=0,training=0,GPU=0,admin_core_seconds_measured=None,admin_reserved_core_seconds=5,**totals)
        save(OUT/"resource_receipt.json",receipt);log(BASE/"jobs.jsonl",dict(state="FINISHED",**receipt));log(BASE/"resources.jsonl",receipt)
        print(json.dumps(receipt,ensure_ascii=False),flush=True)


if __name__=="__main__":
    if sys.argv[1:]==["freeze"]:freeze()
    elif sys.argv[1:]==["execute"]:audit()
    elif sys.argv[1:]==["status"]:print(read(OUT/"resource_receipt.json") if (OUT/"resource_receipt.json").exists() else OUT.exists())
    else:raise SystemExit("Use freeze, execute or status")

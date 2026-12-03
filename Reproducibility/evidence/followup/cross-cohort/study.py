"""Frozen, label-separated contact timing decomposition of two already observed cohorts."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta
import json,math,os,sys,time,traceback
from pathlib import Path
for var in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS"): os.environ[var]="1"
import numpy as np
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
sys.path.insert(0,str(BASE))
from archive_inputs import PACKAGE,RAW_ROOT,PLAN,MANIFEST,TRIALS,INPUT_PINS,parse_json,rows,sha256
from run_audit import utc,peak_rss,log
from event_clock import EventClock
R02=BASE/"LF-R02-E01"
NATIVE=R02/"LF-R02-E01-J0001"
AUD=BASE/"channel-audit"
JOB="LF-R03-A01-J0001"
OUT=ROOT/JOB
def save(p,d):
    with p.open("x",encoding="utf8") as f:json.dump(d,f,ensure_ascii=False,indent=2,allow_nan=False)
def origin():return datetime.fromisoformat(parse_json(BASE/"web/R02_A01_decision_receipt.json")["first_full_utc"].replace("Z","+00:00"))
def pins():
    pp=[ROOT/"study.py",ROOT/"protocol.json",BASE/"web/LF_DECISION_004.txt",BASE/"event_clock.py",PLAN,MANIFEST,TRIALS,
        R02/"roster.json",R02/"execution_freeze.json",R02/"channel_driver.py",AUD/"file_identities.jsonl",AUD/"LF-R02-A01-J0001/independent_blocks.jsonl"]
    pp += [PACKAGE/s for s in ("extension/run.py","extension/flight.py","extension/episode_driver.py","extension/storage.py","source/native/control6.py","source/native/control7.py","source/native/motion110.py","landing_repro/operators.py")]
    return {os.path.relpath(p,ROOT):sha256(p) for p in pp}
def check_clock():assert utc()<=origin()+timedelta(seconds=300)
def seal():
    check_clock()
    for p,hashval in INPUT_PINS.items():assert sha256(p)==hashval
    assert parse_json(ROOT/"protocol.json")["decision_id"]=="LF_DECISION_004"
    save(ROOT/"freeze.json",dict(sha256=pins(),utc=utc().isoformat(),source="original StudySupervisor.choose descent floor and post-command gate[7]",matching="R02 and C3 IDs ascending; adjacency by max distance, sum, then fixed C3 ID; augmenting paths."))
def map_arm(method):
    return method if len(method)==2 else method[0]+{"00":"V","11":"C"}[method[1:]]
def manifest():
    c3=parse_json(PLAN); r2=parse_json(R02/"roster.json")
    inventory={r["path"]:r for r in rows(MANIFEST)}
    side={x["case"]:x for x in map(json.loads,(AUD/"file_identities.jsonl").read_bytes().splitlines())}
    sc={c:[int(s["fixed_seed"]) for s in x["scenarios"]] for c,x in (("C3",c3),("R02",r2))}
    assert len(sc["C3"])==40 and len(sc["R02"])==20 and not set(sc["C3"])&set(sc["R02"])
    tasks=[("C3",t) for t in c3["tasks"] if t["configuration"]=="Baseline"] + [("R02",t) for b in r2["blocks"] for t in b if t["method"][1:] in ("00","11")]
    index={}
    for cohort,t in tasks:
        cid=t["case_id"]; stem=f"cases/{cid}/raw/{cid}"
        rel=[stem+".npz",stem+".json",f"cases/{cid}/result.json"]
        if cohort=="C3": root=RAW_ROOT; hashes=[inventory[p]["sha256"] for p in rel]
        else:
            root=NATIVE; ent=side[cid];hashes=[ent[k] for k in ("npz_sha256_verified_in_registered_job","metadata_sha256_at_export","native_result_sha256_at_export")]
        key=(cohort,t["base"],t["contract"],map_arm(t["method"]))
        assert key not in index
        index[key]=(cid,[(root/p,h) for p,h in zip(rel,hashes)])
    assert len(index)==480
    order=[(c,sc[c][0]) for c in sc]+[(c,i) for c in sc for i in sc[c][1:]]
    return index,order
def remaining_updates(z):
    if not math.isfinite(z) or not .2625-1e-12<=z<=1.051:raise ValueError("Nonphysical reference")
    # Exact source-float arithmetic of the scalar reference only; no supervisor, label or controller.
    steps=0
    while z>.2625:
        z=max(.2625,z-.25*(1/12));steps+=1
    return steps
def margin(path):
    with np.load(path,allow_pickle=False) as a:
        op=a["operator"];seen=op[op[:,4]>=0]
        if not len(seen):return None
        td=int(seen[0,4]);tb=int(seen[0,0]);g=a["gate"];row=g[g[:,0]==td]
        assert tb==td+20 and len(row)==1 and row[0,1]!=1 and row[0,6]==1
        z=float(row[0,7]);steps=remaining_updates(z);assert abs(steps-(z-.2625)*48)<=1.000000001
        return dict(tD=td,tB=tb,z_after=z,updates=steps,T_ref=td+20*steps,M=2724-td-20*steps,
                    ref_segment_end_tick=td+20*(steps+1))
def match(pre):
    candidates={}
    for r,rv in sorted(pre["R02"].items()):
        ds=[]
        for c,cv in pre["C3"].items():
            if any(x[s] is None for x in (rv,cv) for s in ("EE","LL")):continue
            dif=[abs(cv[s]["M"]-rv[s]["M"]) for s in ("EE","LL")]
            if max(dif)<=60:ds.append((max(dif),sum(dif),c))
        candidates[r]=sorted(ds)
    owner={}
    def augment(r,visited):
        for _,_,c in candidates[r]:
            if c in visited:continue
            visited.add(c)
            if c not in owner or augment(owner[c],visited):
                owner[c]=r;return True
        return False
    for r in sorted(candidates):augment(r,set())
    return candidates,sorted((r,c) for c,r in owner.items())
def classify(c,qualified):
    return "NONE" if c is None else ("UNQUALIFIED" if not qualified else "LATE" if c>2724 else "TIMELY")
def effects(allrows):
    groups=defaultdict(dict);arms={};paired={}
    for r in allrows:groups[r["base"],r["schedule"]][r["arm"]]=r
    for arm in ("NC","NV","LC","LV"):
        rs=[b[arm] for b in groups.values()];arms[arm]={k:sum(x[k] for x in rs) for k in ("Y","Z","E","U")}
        arms[arm].update(n=len(rs),categories=dict(Counter(x["category"] for x in rs)))
    for m in "NL":
        vals={}
        for k in ("Y","Z","E","U"):
            xy=Counter((b[m+"V"][k],b[m+"C"][k]) for b in groups.values())
            vals[k]=dict(gain=xy[1,0],loss=xy[0,1],both_1=xy[1,1],both_0=xy[0,0],D=(xy[1,0]-xy[0,1])/len(groups))
        vals["contact_pairs_V_C"]=dict(Counter(b[m+"V"]["category"]+"/"+b[m+"C"]["category"] for b in groups.values()))
        paired[m]=vals
    return dict(arms=arms,paired=paired)
def analyze(records,matches):
    full={c:effects([r for r in records if r["cohort"]==c]) for c in ("C3","R02")}
    schedule={c:{s:effects([r for r in records if r["cohort"]==c and r["schedule"]==s]) for s in ("EE","LL")} for c in full}
    def gap(view,m):
        return {k:view["R02"]["paired"][m][k]["D"]-view["C3"]["paired"][m][k]["D"] for k in ("Y","Z","E","U")}
    gs={m:gap(full,m) for m in "NL"};g=gs["L"];assert abs(g["Y"]+.2)<1e-10
    for row in gs.values():assert abs(row["Y"]-row["Z"]+row["E"]+row["U"])<1e-10
    timing=abs(g["Z"])<=.05+1e-12 and g["E"]>=.15-1e-12 and abs(g["U"])<=.05+1e-12
    matched={};decomp={};support=len(matches)>=16
    if matches:
        for c,j in (("C3",1),("R02",0)):
            ids={p[j] for p in matches};matched[c]=effects([r for r in records if r["cohort"]==c and r["base"] in ids])
        for k,v in g.items():
            dc,dr=[full[c]["paired"]["L"][k]["D"] for c in ("C3","R02")]
            cm,rm=[matched[c]["paired"]["L"][k]["D"] for c in ("C3","R02")]
            components=[dr-rm,rm-cm,cm-dc];assert abs(sum(components)-v)<1e-10
            decomp[k]=dict(components=components,composition=components[0]+components[2],residual=components[1])
    y=decomp.get("Y",{}); margin_ok=support and abs(y["residual"])<=.05+1e-12 and y["composition"]<=-.15+1e-12
    outcome=read_protocol["outcome_policy"]
    status=outcome["timing_not_supported" if not timing else "insufficient_information" if not support else "timing_and_margin_supported" if margin_ok else "timing_supported_margin_not_supported"]["status"]
    return dict(status=status,full=full,by_schedule=schedule,gaps=gs,matched=matched,decomposition=decomp,matched_identities=len(matches),
                margin_result="NOT_IDENTIFIABLE" if not support else "COMPATIBLE" if margin_ok else "INSUFFICIENT" if abs(y["residual"])>=.1-1e-12 else "MIXED",
                gates=dict(G0=True,G1=True,G2=True,G3=timing,G4=support,G5=margin_ok if support else None,G6=True))
read_protocol=parse_json(ROOT/"protocol.json")
def run():
    if OUT.exists():raise SystemExit("Registration already exists. Read receipt.")
    check_clock();assert parse_json(ROOT/"freeze.json")["sha256"]==pins()
    OUT.mkdir();t0=time.monotonic();start=utc();log(BASE/"jobs.jsonl",dict(job=JOB,state="REGISTERED",pid=os.getpid(),utc=start.isoformat()))
    records=[];pre={"C3":{},"R02":{}};status="INCONCLUSIVE_LF_R03_EXECUTION";checks=0;count=0;smoke={}
    def guard():
        if time.process_time()>59 or time.monotonic()-t0>595 or utc()>origin()+timedelta(seconds=1795) or peak_rss()>2**30:raise TimeoutError("Hard cap")
        if sum(p.stat().st_size for p in ROOT.rglob("*") if p.is_file())>29_000_000:raise TimeoutError("Evidence limit")
    try:
        assert remaining_updates(.2625)==0 and remaining_updates(.27)==1 and classify(2724,True)=="TIMELY" and classify(2725,True)=="LATE"
        ix,order=manifest();seal2=parse_json(R02/"execution_freeze.json");seal3=parse_json(PACKAGE/"protocols/extension/seal.json")["sha256"]
        for n in ("extension/run.py","extension/flight.py","extension/episode_driver.py","extension/storage.py","source/native/motion110.py","landing_repro/operators.py"):
            assert sha256(PACKAGE/n)==seal3[n]
            assert sha256(PACKAGE/n)==seal2["original_source_pins"][n]
        assert sha256(R02/"channel_driver.py")==seal2["sha256"]["channel_driver.py"]
        index=[]
        for j,(c,i) in enumerate(order):
            pre[c][i]={}
            for s in ("EE","LL"):
                margins=[]
                for a in ("NC","NV","LC","LV"):
                    cid,files=ix[c,i,s,a]
                    for p,h in files:assert sha256(p)==h
                    margins.append(margin(files[0][0]));count+=1
                    index.append(dict(case=cid,cohort=c,base=i,schedule=s,arm=a,files=[[os.path.relpath(p,ROOT),h] for p,h in files]))
                assert margins.count(margins[0])==4
                pre[c][i][s]=margins[0]
            guard()
            if j==1:
                smoke["prefix_first16_cpu"]=time.process_time();smoke["prefix_first16_wall"]=time.monotonic()-t0
                assert smoke["prefix_first16_cpu"]*30+10<60 and smoke["prefix_first16_wall"]*30+90<600
        edges,pairs=match(pre);save(OUT/"inputs.json",index);save(OUT/"blind_matching.json",dict(margins=pre,edges=edges,pairs=pairs,code_sha256=sha256(Path(__file__))))
        matchhash=sha256(OUT/"blind_matching.json");save(OUT/"before_outcomes.json",dict(utc=utc().isoformat(),matching_sha256=matchhash,labels_read=0))
        trials={r["case_id"]:r for r in rows(TRIALS)};ind={r["case"]:r for line in (AUD/"LF-R02-A01-J0001/independent_blocks.jsonl").read_bytes().splitlines() for r in json.loads(line)["runs"].values()}
        c0=time.process_time();w0=time.monotonic()
        for j,(c,i) in enumerate(order):
            for s in ("EE","LL"):
                for a in ("NC","NV","LC","LV"):
                    cid,files=ix[c,i,s,a];meta=parse_json(files[1][0]);orig=parse_json(files[2][0])["score"]
                    cfg=meta["config"];assert cfg["margin"]==.18 and cfg["height"]==.70 and cfg["ticks"]==2880
                    with np.load(files[0][0],allow_pickle=False) as aa:
                        ck=EventClock(aa,meta);checks+=len(aa["outer"])
                    y=int(orig["success"]);ct=ck.contact;q=ck.qualified
                    assert ck.n==2880 and orig["contact_tick"]==ct and orig["qualifying_contact"]==q
                    assert ck.td==(pre[c][i][s] or {}).get("tD") and ck.tb==(pre[c][i][s] or {}).get("tB")
                    if c=="C3":assert int(trials[cid]["success"])==y
                    else:assert ind[cid]["Y"]==y and ind[cid]["contact"]==ct and ind[cid]["qualified"]==q
                    late=int(q and ct>2724);u=int(q and ct<=2724 and not y);assert y==int(q)-late-u
                    if y:assert orig["completion_tick"]==ck.support_complete and not any(orig["severe"].values())
                    records.append(dict(case=cid,cohort=c,base=i,schedule=s,arm=a,Y=y,Z=int(q),E=late,U=u,contact_tick=ct,
                        category=classify(ct,q),completion_tick=orig["completion_tick"],zero_after_contact=ck.zero_after_contact,
                        support_start=ck.support_start,original_failure=orig["failure"]))
            guard()
            if j==1:
                smoke["endpoint_first16_cpu"]=time.process_time()-c0;smoke["endpoint_first16_wall"]=time.monotonic()-w0
                assert time.process_time()+smoke["endpoint_first16_cpu"]*29*1.5+10<60 and time.monotonic()-t0+smoke["endpoint_first16_wall"]*29*1.5+90<600
        assert len(records)==count==480 and checks<=69120 and sha256(OUT/"blind_matching.json")==matchhash
        save(OUT/"events.json",records);result=analyze(records,pairs);save(OUT/"metrics.json",result)
        assert parse_json(OUT/"events.json")==records and parse_json(OUT/"metrics.json")==result
        guard();status=result["status"]
    except BaseException:
        (OUT/"failure.log").write_text(traceback.format_exc(),encoding="utf8");raise
    finally:
        receipt=dict(job=JOB,pid=os.getpid(),started=start.isoformat(),finished=utc().isoformat(),status=status,
            prefix_records=count,endpoints=len(records),outer_rows=checks,physics_records_seen=len(records)*2880,
            first16=smoke,process_cpu=time.process_time(),rounded_proxy=math.ceil(time.process_time()),wall=time.monotonic()-t0,
            peak_RSS=peak_rss(),physical_starts=0,optimizer=0,fits=0,new_bootstrap=0,training=0,gpu=0,admin_cpu=None,
            sampled_storage=sum(p.stat().st_size for p in ROOT.rglob("*") if p.is_file()))
        save(OUT/"receipt.json",receipt);log(BASE/"jobs.jsonl",dict(state="FINISHED",**receipt));log(BASE/"resources.jsonl",receipt);print(json.dumps(receipt),flush=True)
if __name__=="__main__":
    if sys.argv[1:]==["freeze"]:seal()
    elif sys.argv[1:]==["execute"]:run()
    elif sys.argv[1:]==["status"]:print(parse_json(OUT/"receipt.json") if (OUT/"receipt.json").exists() else OUT.exists())
    else:raise SystemExit("Use freeze, execute or status.")

"""Re-evaluate the three follow-up studies from recorded flights. No acquisition entry point is called."""
import argparse
import csv
import hashlib
import io
import itertools
import json
import os
import sys
import tempfile
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from common import Archives, BASE, REPRO, ROOT, read, readrows, write
from internal_states import replay

EVIDENCE = REPRO / "evidence" / "followup"
R01 = EVIDENCE / "LF-R01-A01-J0001"
R02 = EVIDENCE / "LF-R02-E01"
CASES = R02 / "LF-R02-E01-J0001" / "cases"
AUDIT = EVIDENCE / "channel-audit"
R03 = EVIDENCE / "cross-cohort"
for folder in (EVIDENCE, R02, AUDIT, R03, BASE / "source/native"):
    sys.path.insert(0, str(folder))
from corrected_diagnostics import examine
from event_clock import EventClock
from factorial import summarize
from prefix_comparison import compare_records
from study import margin, match
from verify_exports import verify
from landing_repro import runtime

def lines(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def keyed(rows, fields):
    rows = list(rows)
    index = {tuple(r[k] for k in fields): r for r in rows}
    assert len(rows) == len(index), fields
    return index

def r01(archive):
    inputs = read(R01 / "input_cases.json")
    native = keyed(inputs, ("base", "schedule", "arm", "horizon"))
    original = keyed(read(R01 / "triangular_scores.json"), ("case", "cutoff"))
    prefixes = keyed(lines(R01 / "prefix_pairs.jsonl"), ("base", "schedule", "arm", "lo", "hi"))
    changed = keyed(read(R01 / "individual_contributions.json"), ("base", "schedule", "arm", "lo", "hi"))
    with (R01 / "interaction_by_tick.csv").open(encoding="utf-8") as handle:
        old_curve = list(csv.DictReader(handle))
    pairs, totals = [], defaultdict(Counter)
    sweep = defaultdict(Counter)
    triangular = 0
    for base, schedule, arm in sorted({k[:3] for k in native}):
        records = {}
        for horizon in (11, 12, 13):
            row = native[base, schedule, arm, horizon]
            cid = row["case"]
            arr, meta, _, score = archive.load(cid)
            assert meta["raw_sha256"] == row["raw_sha256"]
            clock = EventClock(arr, meta)
            assert score == clock.score(240 * horizon)
            for cutoff in range(11, horizon + 1):
                scored = clock.score(240 * cutoff)
                saved = original[cid, cutoff]
                assert all(scored[k] == saved[k] for k in scored)
                triangular += 1
            records[horizon] = arr, meta, clock, cid
        for tick in range(2640, 3121):
            sweep[tick][arm] += records[13][2].prefix_success(tick)
        for lo, hi in ((11, 12), (12, 13), (11, 13)):
            key = base, schedule, arm, lo, hi
            a, m, short, sc = records[lo]
            b, n, long, lc = records[hi]
            audited = compare_records(a, b, m, n, lo * 240)
            assert all(audited[k] == prefixes[key][k] for k in audited)
            assert audited["label"] == "EXACT_RECORDED_PREFIX_MATCH"
            y0, y1 = short.prefix_success(lo*240), long.prefix_success(hi*240)
            assert y0 == long.prefix_success(lo*240)
            ct = long.contact
            band = ""
            if y0 != y1:
                band = "by_short" if long.qualified and ct <= lo*240 else "in_extension" if long.qualified and lo*240 < ct <= hi*240 else "other"
                frozen = changed[key]
                assert (y0, y1, ct) == (frozen["old"], frozen["new"], frozen["first_contact"])
                assert band == {"qualified_before_or_at_lower_deadline":"by_short","first_contact_in_added_time":"in_extension","other_or_revoked":"other"}[frozen["contact_band"]]
            else:
                assert key not in changed
            for group in (arm, "All"):
                c = totals[lo, hi, group]
                c["Y"+str(y0)+str(y1)] += 1
                if band: c[band] += 1
            pairs.append(dict(scenario=base, schedule=schedule, arm=arm, short_s=lo, long_s=hi,
                              short_case=sc, long_case=lc, short_Y=y0, long_Y=y1,
                              long_first_contact_tick="" if ct is None else ct, qualified=int(long.qualified),
                              contact_band=band, recorded_prefix_exact=1, long_at_short_Y=y0))
    assert len(pairs)==480 and triangular==960 and len(old_curve)==481
    for row in old_curve:
        assert all(sweep[int(row["tick"])][arm] == int(row[arm]) for arm in ("NC","NV","LC","LV"))
    rows = []
    for (lo, hi, arm), c in sorted(totals.items()):
        rows.append(dict(short_s=lo, long_s=hi, arm=arm, pairs=sum(c[k] for k in ("Y00","Y01","Y10","Y11")),
                         **{k:c[k] for k in ("Y00","Y01","Y10","Y11","by_short","in_extension","other")}))
    write("r01_deadline_pairs.csv", pairs)
    write("r01_transitions.csv", rows)
    return {"native":len(native), "exact_pairs":len(pairs), "triangular_scores":triangular,
            "tick_by_flight_scores":len(sweep)*160, "recorded_groups":list(next(iter(prefixes.values()))["fields"])}

def r02(archive, assets):
    roster = read(R02 / "roster.json")
    ids = [r["fixed_seed"] for r in roster["scenarios"]]
    known = {int(r["scenario"]) for r in readrows("flight_outcomes.csv")}
    assert len(ids)==len(set(ids))==20 and known.isdisjoint(ids)
    index = keyed(lines(CASES.parent / "flights.jsonl"), ("case",))
    fingerprints = keyed(lines(AUDIT / "file_identities.jsonl"), ("case",))
    jdir = AUDIT / "LF-R02-A01-J0001"
    frozen_blocks = keyed(lines(jdir / "independent_blocks.jsonl"), ("base","schedule"))
    flight, _ = runtime.load(assets)
    blocks, flights, prefix = [], [], []
    for tasks in roster["blocks"]:
        base, schedule = tasks[0]["base"], tasks[0]["contract"]
        lookup = {t["method"]:t["case_id"] for t in tasks}
        block = examine(CASES, lookup, base, schedule)
        stored = frozen_blocks[base, schedule]
        # The registration also exports the factual-state partition in a separate ledger.
        for key in block:
            assert json.loads(json.dumps(block[key])) == stored[key], (base,schedule,key)
        blocks.append(block)
        for task in tasks:
            cid, arm = task["case_id"], task["method"]
            directory = CASES / cid
            result = read(directory / "result.json")
            pins = fingerprints[cid,]
            npz = directory / "raw" / (cid+".npz")
            meta_path = npz.with_suffix(".json")
            meta = read(meta_path)
            assert sha(npz.read_bytes()) == pins["npz_sha256_verified_in_registered_job"] == index[cid,]["raw_sha256"] == result["raw_sha256"]
            assert sha(meta_path.read_bytes()) == pins["metadata_sha256_at_export"]
            assert sha((directory/"result.json").read_bytes()) == pins["native_result_sha256_at_export"]
            s = result["score"]
            native = meta["original_score"]
            assert (native["success"],native["touchdown_valid"],native["failure"],native["severe"],native["stable_ticks"]) == (s["success"],s["qualifying_contact"],s["failure"],s["severe"],s["stable_ticks"])
            assert meta["contact_trigger_tick"] == s["contact_tick"]
            row = block["runs"][arm]
            assert row["Y"] == int(s["success"])
            flights.append(dict(case_id=cid,scenario=base,schedule=schedule,arm=arm,Y=row["Y"],qualified=int(row["qualified"]),
                                timely=row["Q"],first_contact_tick=s["contact_tick"],completion_tick=s["completion_tick"],
                                failure=s["failure"],severe=int(any(s["severe"].values())),branch_tick=block["tB"],raw_sha256=result["raw_sha256"]))
        first = lookup["N00"]
        path = CASES / first / "raw" / (first+".npz")
        with np.load(path, allow_pickle=False) as ar:
            # One deterministic reconstruction per eight equal saved input prefixes.
            result = replay(flight, dict(ar), read(path.with_suffix(".json")), block["tB"] if block["tB"] is not None else "")
        digests = set(block["prefix_sha256"].values())
        assert len(digests) == 1
        prefix.append(dict(scenario=base,schedule=schedule,source_case=first,linked_arms=len(tasks),
                           recorded_digest=digests.pop(),**result))
    assert len(flights)==len(index)==len(fingerprints)==320
    metrics = summarize(blocks, ids)
    assert json.loads(json.dumps(metrics)) == read(jdir/"metrics.json")
    write("r02_flights.csv", flights)
    write("r02_prefixes.csv", prefix)
    arms = [dict(arm=a,assigned=r["n"],completed=r["Y"],qualified=r["n"]-r["no_contact"]-r["unqualified"],
                 timely=r["Q"],late=r["late_qualified"],unqualified=r["unqualified"],no_contact=r["no_contact"]) for a,r in metrics["arms"].items()]
    write("r02_arm_counts.csv", arms)
    contrasts = []
    for k, v in metrics["means"]["Y"].items():
        ci = metrics["intervals"]["Y"].get(k,(None,None))
        loo = [z["Y"][k]*100 for z in metrics["leave_one"]]
        signs = metrics["signs"]["Y"][k]
        contrasts.append(dict(effect=k,mean_pp=v*100,lower_pp=None if ci[0] is None else ci[0]*100,
                              upper_pp=None if ci[1] is None else ci[1]*100,positive=signs[0],negative=signs[1],tied=signs[2],
                              loo_min_pp=min(loo),loo_max_pp=max(loo)))
    write("r02_contrasts.csv",contrasts)
    write("r02_scenario_effects.csv",[dict(scenario=r["base"],**r["Y"]) for r in metrics["scenario"]])
    write("r02_gates.csv",[dict(gate=g,passed=int(v)) for g,v in metrics["gates"].items()])
    return flights, {"blocks":len(prefix), "native_agreement":len(flights),"severe":sum(r["severe"] for r in flights),
                     "gates":metrics["gates"],"max_replay_errors":{k:max(r[k] for r in prefix) for k in ("max_bank_abs","max_accel_or_flag_abs","max_rpm_abs")}}


def r03(archive):
    job = R03 / "LF-R03-A01-J0001"
    frozen = keyed(read(job/"events.json"),("case",))
    pre = {"C3":{}, "R02":{}}
    rows = []
    for item in read(job/"inputs.json"):
        cid, cohort, sid, sc = (item[k] for k in ("case","cohort","base","schedule"))
        zpath = "cases/"+cid+"/raw/"+cid
        if cohort == "C3":
            payload = archive.ext.read(zpath+".npz")
            meta = json.loads(archive.ext.read(zpath+".json"))
            score = json.loads(archive.ext.read("cases/"+cid+"/result.json"))["score"]
        else:
            path = CASES/cid/"raw"/(cid+".npz")
            payload = path.read_bytes()
            meta = read(path.with_suffix(".json"))
            score = read(CASES/cid/"result.json")["score"]
        assert sha(payload) == item["files"][0][1]
        m = margin(io.BytesIO(payload))
        current = pre[cohort].setdefault(sid,{})
        if sc in current: assert m == current[sc]
        current[sc] = m
        with np.load(io.BytesIO(payload),allow_pickle=False) as arr:
            clock = EventClock(arr,meta)
        assert clock.score(2880) == score
        c, q, y = clock.contact, int(clock.qualified), clock.prefix_success(2880)
        late = int(q and c>2880-156)
        other = int(q and not late and not y)
        assert y == q-late-other
        old = frozen[cid,]
        assert (old["Y"],old["Z"],old["E"],old["U"],old["contact_tick"],old["completion_tick"],old["support_start"],old["zero_after_contact"]) == (y,q,late,other,c,score["completion_tick"],clock.support_start,clock.zero_after_contact)
        rows.append(dict(case_id=cid,cohort=cohort,scenario=sid,schedule=sc,arm=item["arm"],Q=q,L=late,
                         R_other=other,Y=y,first_contact_tick=c,zero_command_tick=clock.zero_after_contact,
                         support_start_tick=clock.support_start,completion_tick=score["completion_tick"],
                         severe=int(any(score["severe"].values())),failure=score["failure"]))
    saved=read(job/"blind_matching.json")
    assert json.loads(json.dumps(pre)) == saved["margins"]
    edges,pairs=match(pre)
    assert json.loads(json.dumps(edges))==saved["edges"] and [list(p) for p in pairs]==saved["pairs"]
    stamp=read(job/"before_outcomes.json")
    assert stamp["labels_read"]==0 and sha((job/"blind_matching.json").read_bytes())==stamp["matching_sha256"]
    assert len({r for r,c in pairs})==len({c for r,c in pairs})==len(pairs)
    verify()  # The archived independent verifier also checks the minimum vertex cover.
    cert=read(R03/"independent_export_check.json")
    assert cert["certified_size"]==len(pairs)
    matched={c:set(p[k] for p in pairs) for c,k in [("C3",1),("R02",0)]}
    table=[]
    for cohort,arm,pop in itertools.product(("C3","R02"),("NC","NV","LC","LV"),("all","matched")):
        group=[r for r in rows if r["cohort"]==cohort and r["arm"]==arm and (pop=="all" or r["scenario"] in matched[cohort])]
        table.append(dict(cohort=cohort,arm=arm,population=pop,scenarios=len({r["scenario"] for r in group}),
                          n=len(group),**{k:sum(r[k] for r in group) for k in ("Q","L","R_other","Y","severe")}))
    matching=[]
    for r,c in pairs:
        row=dict(r02_scenario=r,c3_scenario=c)
        for s in ("EE","LL"):
            row["r02_"+s+"_ticks"]=pre["R02"][r][s]["M"]
            row["c3_"+s+"_ticks"]=pre["C3"][c][s]["M"]
            row["abs_"+s+"_ticks"]=abs(row["r02_"+s+"_ticks"]-row["c3_"+s+"_ticks"])
        matching.append(row)
    write("r03_events.csv",rows)
    write("r03_arm_endpoints.csv",table)
    write("r03_matches.csv",matching)
    margins=[]
    for cohort,items in pre.items():
        for sid,ss in sorted(items.items()):
            for sc,m in ss.items():
                if cohort=="R02": degree=len(edges[sid])
                else: degree=sum(any(c==sid for _,_,c in e) for e in edges.values())
                outcome="matched" if sid in matched[cohort] else "no_edge" if degree==0 else "unmatched_with_edge"
                margins.append(dict(cohort=cohort,scenario=sid,schedule=sc,eligible_edges=degree,selection=outcome,**m))
    write("r03_margins.csv",margins)
    return {"flights":len(rows),"other":sum(r["R_other"] for r in rows),"pairs":len(pairs),
            "eligible_edges":sum(len(e) for e in edges.values()),"certificate_size":cert["certified_size"],
            "maximum_distance_ticks":max(max(r["abs_EE_ticks"],r["abs_LL_ticks"]) for r in matching),
            "selection":dict(Counter((r["cohort"]+"_"+r["selection"]) for r in margins if r["schedule"]=="EE"))}

def ledger(flights):
    ledger=[]
    for r in readrows("flight_outcomes.csv"):
        ledger.append({k:r[k] for k in ("case_id","cohort","setting","scenario","schedule","preview","motion","Y","qualified","severe")})
    assert len(ledger)==2424
    for r in flights:
        ledger.append(dict(case_id=r["case_id"],cohort="R02",setting="LF02_12s",scenario=r["scenario"],
                           schedule=r["schedule"],preview=r["arm"][1:],motion=r["arm"][0],Y=r["Y"],qualified=r["qualified"],severe=r["severe"]))
    assert len(keyed(ledger,("case_id",)))==2744 and len({str(r["scenario"]) for r in ledger})==178
    write("all_flights.csv",ledger)

def run(raw):
    archive=Archives(raw)
    counts={"r01":r01(archive)}
    print("R01 raw deadline pairs and tick grid verified.",flush=True)
    warnings.filterwarnings("ignore",message="Values in x were outside bounds.*",category=RuntimeWarning)
    with tempfile.TemporaryDirectory(prefix="landing_review_",dir=os.environ.get("PUBLIC")) as folder:
        flights,counts["r02"]=r02(archive,Path(folder))
    print("R02 scores, eight-arm prefixes, factorial statistics and failed gates verified.",flush=True)
    counts["r03"]=r03(archive)
    ledger(flights)
    (REPRO/"provenance/followup_checks.json").write_text(json.dumps(counts,indent=2)+"\n",encoding="utf-8")
    print("R03 event clocks, exclusive accounting and maximum matching verified.",flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw",type=Path,default=ROOT/"Raw")
    run(ap.parse_args().raw)


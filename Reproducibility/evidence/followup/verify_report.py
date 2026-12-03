"""Verify published R01 counts from derived tables only. Does not open flight archives."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

HERE=Path(__file__).resolve().parent
OUT=HERE/"LF-R01-A01-J0001"


def load(name):
    return json.loads((OUT/name).read_text(encoding="utf-8"))


def main():
    m=load("metrics.json");s=load("triangular_scores.json");p=load("individual_contributions.json")
    recorded=[json.loads(l) for l in (OUT/"prefix_pairs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(recorded)==480 and all(v["label"]=="EXACT_RECORDED_PREFIX_MATCH" and v["outcome_residual"]==0 for v in recorded)
    coeff={"NC":1,"NV":-1,"LC":-1,"LV":1}
    assert len(s)==960 and sum(r["diagonal_matches"] is True for r in s)==480
    groups=Counter()
    for r in s:
        groups[r["horizon"],r["cutoff"]]+=coeff[r["arm"]]*int(r["success"])
    assert {k:v for k,v in groups.items()}=={(11,11):2,(12,11):2,(12,12):13,(13,11):2,(13,12):13,(13,13):16}
    checks={}
    for lo,hi in ((11,12),(12,13)):
        part=[r for r in p if r["lo"]==lo and r["hi"]==hi]
        signed=Counter();schedules=Counter(); touched=Counter()
        for row in part:
            signed[row["arm"]]+=row["signed_units"]
            schedules[row["schedule"]]+=row["signed_units"]
            touched[row["contact_band"]]+=1
        assert signed==m["changes"][f"{lo}_{hi}"]["arm_units"] and sum(signed.values())==groups[13,hi]-groups[13,lo]
        checks[f"{lo}_{hi}"]=dict(newly_complete=len(part),by_contract=schedules,by_contact_band=touched,signed=signed)
    clk=load("long_trajectory_clocks.json")
    holds=[r["stable_120"]-r["first_contact"] for r in clk if r["stable_120"] is not None]
    assert len(holds)==110 and set(holds)=={156}
    files=("metrics.json","resource_receipt.json","input_cases.json","prefix_pairs.jsonl","triangular_scores.json",
           "individual_contributions.json","interaction_by_tick.csv","long_trajectory_clocks.json","scenarios.json","zero_at_11.json")
    pins={f:hashlib.sha256((OUT/f).read_bytes()).hexdigest() for f in files}
    print(json.dumps(dict(verified=True,checks=checks,completion_lags=Counter(holds),
                     output_sha256=pins,UTC=datetime.now(timezone.utc).isoformat(),process_cpu_seconds=time.process_time()),indent=2))


if __name__=="__main__":main()

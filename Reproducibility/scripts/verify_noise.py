"""Check the complete potential measurement-noise arrays, including withheld draws."""
import argparse
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from common import Archives, REPRO, ROOT, read

def signature(payload):
    with np.load(io.BytesIO(payload),allow_pickle=False) as z:
        noise=z["noise"]
        return noise.shape,noise.dtype.str,hashlib.sha256(noise.tobytes()).hexdigest()
def run(raw):
    ar=Archives(raw)
    groups=defaultdict(list)
    for t in ar.plan["tasks"]:
        if t["configuration"]=="Baseline":
            cid=t["case_id"]
            groups["C3",t["base"],t["contract"]].append(signature(ar.ext.read(f"cases/{cid}/raw/{cid}.npz")))
    ev=REPRO/"evidence/followup/LF-R02-E01"
    for block in read(ev/"roster.json")["blocks"]:
        for t in block:
            cid=t["case_id"]
            p=ev/f"LF-R02-E01-J0001/cases/{cid}/raw/{cid}.npz"
            groups["R02",t["base"],t["contract"]].append(signature(p.read_bytes()))
    counts={"C3":0,"R02":0}
    for (c,_,_),sigs in groups.items():
        assert len(set(sigs))==1 and sigs[0][0]==(288,3)
        assert len(sigs)=={"C3":4,"R02":8}[c]
        counts[c]+=1
    assert counts=={"C3":80,"R02":40}
    result={"equal_full_noise_blocks":counts,"samples_per_flight":288,"axes":3,"equality":"dtype, shape and SHA256 of all realized sample bytes"}
    (REPRO/"provenance/noise_checks.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(result)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--raw",type=Path,default=ROOT/"Raw");run(p.parse_args().raw)


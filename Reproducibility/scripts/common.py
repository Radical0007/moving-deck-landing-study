"""Portable paths, native archives and helpers shared by the revision analyses."""
import csv
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import numpy as np

REPRO = Path(__file__).resolve().parents[1]
ROOT = REPRO.parent
BASE = REPRO / "baseline"
DATA = ROOT / "Supplement" / "data"
DATA.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(BASE))
from landing_repro.records import archived_trials, checked_rosters
from landing_repro.score_archive import scorer as historical_score
from extension.storage import scorer as extension_score
from landing_repro.operators import forecast

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def write(name, rows):
    rows = list(rows)
    if not rows:
        raise ValueError("No records for " + name)
    with (DATA / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def readrows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))

def npz(payload):
    with np.load(io.BytesIO(payload), allow_pickle=False) as ar:
        return {k: ar[k] for k in ar.files}

def number(value):
    return "" if value is None else value

def shortarm(rd, method):
    if rd == "R88":
        return "Full" if method == "FULL_HISTORY_SUSTAINED" else "Truncated"
    if rd == "R91":
        return {"HARMONIC_PREVIEW": "H", "MATCHED_STATE_CA_PREVIEW": "CA", "MATCHED_STATE_CV_PREVIEW": "CV"}[method]
    return method

def study(rd, arm):
    if rd == "R111":
        return "D" if arm.endswith("K") else "C2"
    return {"R88":"A1","R91":"A2","R108":"B0","R109":"B1","R110":"C1","C3":"C3"}[rd]

class Archives:
    def __init__(self, raw):
        self.hist = zipfile.ZipFile(raw / "Historical_Raw.zip")
        self.ext = zipfile.ZipFile(raw / "New_Experiment_Raw.zip")
        self.tel = zipfile.ZipFile(raw / "A_telemetry.zip")
        self.plan = read(BASE / "protocols/extension/plan.json")
        self.rosters = checked_rosters()
        self.hrows = {r["case_id"]: r for r in archived_trials()}
        self.erows = {r["case_id"]: r for r in self.plan["tasks"]}
        self.manifest = []
        for ar, name in [(self.hist,"historical_raw_files.csv"), (self.ext,"new_raw_files.csv")]:
            raw_inv = ar.read("manifest/" + name)
            assert raw_inv == (BASE/"manifest"/name).read_bytes()
            for line in csv.DictReader(io.StringIO(raw_inv.decode("utf-8-sig"))):
                self.manifest.append((ar, line))

    def verify(self):
        for archive, row in self.manifest:
            b = archive.read(row["path"])
            assert len(b) == int(row["bytes"]) and hashlib.sha256(b).hexdigest() == row["sha256"], row["path"]

    def load(self, case):
        if case in self.hrows:
            r = self.hrows[case]; m = json.loads(self.hist.read(r["metadata_archive"]))
            a = npz(self.hist.read(r["raw_archive"]))
            tel = None
            if r["round"] in ("R88","R91"):
                payload = self.tel.read(r["round"].lower()+"/"+case+".npz")
                assert hashlib.sha256(payload).hexdigest() == m["R83"]["sha256"]
                tel = npz(payload)
            return a,m,tel,r["expected_score"]
        d = "cases/" + case + "/"
        m = json.loads(self.ext.read(d+"raw/"+case+".json"))
        return npz(self.ext.read(d+"raw/"+case+".npz")),m,None,json.loads(self.ext.read(d+"result.json"))["score"]


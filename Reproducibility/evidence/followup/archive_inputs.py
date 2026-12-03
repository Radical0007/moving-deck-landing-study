"""Read existing landing archives. No simulator imports or writes to the source tree."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent / "Drones_Final_Submission" / "Reproducibility"
RAW_ROOT = HERE.parent / "Drones_Revision_Work" / "native_extension"
PLAN = PACKAGE / "protocols" / "extension" / "plan.json"
MANIFEST = PACKAGE / "manifest" / "new_raw_files.csv"
TRIALS = PACKAGE / "statistics" / "extension_trials.csv"
INPUT_PINS = {
    PLAN: "a071a6b3632cbd6d189d83cc2ea6b16c8f6ebe04302b016b4a2fbfbc38710ac8",
    MANIFEST: "80ab31d5b5245973851aab91d34f6746e4411eae8d1369fce4e89604463442f1",
    TRIALS: "6f2b59239eb0df4a5f652b9860ee49144e114666708798cf430688e8e417ac46",
}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parse_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class ExistingArchive:
    def __init__(self):
        for path, expected in INPUT_PINS.items():
            if sha256(path) != expected:
                raise ValueError(f"Changed frozen input {path.name}")
        self.plan = parse_json(PLAN)
        self.inventory = {r["path"]: r for r in rows(MANIFEST)}
        self.trials = {r["case_id"]: r for r in rows(TRIALS)}

    def checked_file(self, relative):
        item = self.inventory[relative]
        path = RAW_ROOT / relative
        if path.stat().st_size != int(item["bytes"]) or sha256(path) != item["sha256"]:
            raise ValueError(f"Archive integrity failure: {relative}")
        return path

    def read_case(self, case_id):
        stem = f"cases/{case_id}/raw/{case_id}"
        archive = self.checked_file(stem + ".npz")
        metadata = parse_json(self.checked_file(stem + ".json"))
        receipt = parse_json(self.checked_file(f"cases/{case_id}/result.json"))
        digest = self.inventory[stem + ".npz"]["sha256"]
        if not (metadata["raw_sha256"] == receipt["raw_sha256"] == digest):
            raise ValueError(f"Conflicting recorded hashes for {case_id}")
        with np.load(archive, allow_pickle=False) as container:
            arrays = {name: container[name] for name in container.files}
        return arrays, metadata, receipt, self.trials[case_id]

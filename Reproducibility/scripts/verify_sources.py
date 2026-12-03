"""Check the published scientific inputs against the four original registration files."""
import hashlib
import json
from common import BASE, REPRO, read

EVIDENCE = REPRO / "evidence/followup"
LOCAL_RECORDS = {
    "AUTHORIZATION.md", "decision.json", "evidence_index.md", "jobs.jsonl",
    "resources.jsonl", "STATE.md",
}
SEALS = (
    "freeze.json", "LF-R02-E01/execution_freeze.json",
    "channel-audit/audit_freeze.json", "cross-cohort/freeze.json",
)

def check(path, expected):
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(f"Registered hash mismatch for {path}")

def run():
    rows = []
    for relative in SEALS:
        freeze = EVIDENCE / relative
        doc = read(freeze)
        pins = doc.get("program_sha256", doc.get("sha256"))
        checked = 0
        excluded = []
        for original, expected in pins.items():
            name = original.replace("\\", "/")
            alias = "Drones_Final_Submission/Reproducibility/"
            path = BASE / name.split(alias, 1)[1] if alias in name else (freeze.parent / name).resolve()
            if path.parent == EVIDENCE / "web":
                excluded.append(name)
                continue
            check(path, expected)
            checked += 1
        original_source_pins = doc.get("original_source_pins", {})
        for name, expected in original_source_pins.items():
            check(BASE / name, expected)
        rows.append(dict(seal=relative, utc=doc["utc"], sha256=hashlib.sha256(freeze.read_bytes()).hexdigest(),
                         checked_pins=checked + len(original_source_pins), omitted_administrative_pins=excluded))
    old = read(EVIDENCE / "LF-R02-E01/execution_freeze.json")
    audit = read(EVIDENCE / "channel-audit/audit_freeze.json")
    check(EVIDENCE / "LF-R02-E01/roster.json", old["roster_sha256"])
    check(EVIDENCE / "LF-R02-E01/factorial.py", audit["original_statistic_sha256"])
    check(EVIDENCE / "LF-R02-E01/execution_freeze.json", audit["original_flight_freeze_sha256"])
    check(EVIDENCE / "channel-audit/audit.patch", audit["diff_sha256"])
    index = read(EVIDENCE / "evidence_manifest.json")["files"]
    omitted = []
    for name, item in index.items():
        if name.startswith("web/") or name in LOCAL_RECORDS:
            omitted.append(name)
            continue
        path = EVIDENCE / name
        if path.stat().st_size != item["bytes"]:
            raise ValueError(f"Registered size mismatch: {path}")
        check(path, item["sha256"])
    report = dict(seals=rows, additional_cross_checks=4, delivered_index_entries=len(index)-len(omitted),
                  original_index_entries=len(index), omitted_administrative_entries=omitted)
    (REPRO / "provenance/followup_source_checks.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {sum(r['checked_pins'] for r in rows)} registered pins and {len(index)-len(omitted)} indexed files.")

if __name__ == "__main__":
    run()


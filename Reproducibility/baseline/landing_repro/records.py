"""Frozen plans, export identity, and read-only archive access."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
ARCHIVED = ROOT / "data" / "archived"
ROUNDS = ("R88", "R91", "R108", "R109", "R110", "R111")
COUNTS = dict(zip(ROUNDS, (144, 480, 80, 240, 80, 120)))
STREAMS = ("identity", "phase", "noise", "initial_y", "replay")
SCHEDULES = {
    "EE": ((360, 720), (1320, 1680)),
    "EL": ((360, 720), (1680, 2040)),
    "LE": ((840, 1200), (1320, 1680)),
    "LL": ((840, 1200), (1680, 2040)),
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, document):
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(document, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def sha_file(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def relative_path(root, name):
    relative = PurePosixPath(name)
    if relative.is_absolute() or any(part == ".." or ":" in part for part in relative.parts):
        raise ValueError(f"Invalid manifest path: {name}")
    result = Path(root).joinpath(*relative.parts).resolve()
    if not result.is_relative_to(Path(root).resolve()):
        raise ValueError(f"Manifest path escapes the supplied root: {name}")
    return result


def stream_seed(namespace, identity, stream):
    fields = (namespace, identity["role"], identity["motion"], identity["index"], stream)
    return int.from_bytes(sha256(":".join(map(str, fields)).encode()).digest()[:8], "big")


def is_released(contract, tick):
    return not any(start <= tick < end for start, end in SCHEDULES[contract])


def rosters():
    return read_json(ROOT / "config" / "rosters.json")


def archived_trials():
    return read_json(ARCHIVED / "trace_manifest.json")


def decision(round_id):
    source = "R92" if round_id == "R91" else round_id
    return read_json(ARCHIVED / source / "decision.json")


def checked_rosters():
    plans = rosters()
    archive = archived_trials()
    index = {row["case_id"]: row for row in archive}
    if len(index) != len(archive) or Counter(row["round"] for row in archive) != COUNTS:
        raise ValueError("The saved trial manifest has wrong counts or repeated cases.")
    used_streams, used_identities = set(), set()
    ordered = set()
    for round_id in ROUNDS:
        plan = plans[round_id]
        ids = {row["fixed_seed"]: row for row in plan["identities"]}
        for row in ids.values():
            if row["fixed_seed"] in used_identities:
                raise ValueError(f"Base identity reused: {row['fixed_seed']}")
            used_identities.add(row["fixed_seed"])
            actual = {name: stream_seed(plan["namespace"], row, name) for name in STREAMS}
            if actual != row["seeds"] or set(actual.values()) & used_streams:
                raise ValueError(f"Frozen streams do not match for {row['id']}")
            used_streams.update(actual.values())
        if len(plan["tasks"]) != COUNTS[round_id]:
            raise ValueError(f"Wrong frozen denominator: {round_id}")
        for task in plan["tasks"]:
            cid = task["case_id"]
            row = index[cid]
            if row["round"] != round_id or any(row[k] != task[k] for k in ("base", "contract", "method")):
                raise ValueError(f"Roster and outcome identity disagree: {cid}")
            if task["base"] not in ids or task["contract"] not in SCHEDULES or cid in ordered:
                raise ValueError(f"Invalid frozen case: {cid}")
            ordered.add(cid)
    if ordered != index.keys():
        raise ValueError("Cases absent from frozen experimental rosters.")
    return plans


def archive_files(row, archive_root=None):
    """Return a verified raw path and its metadata, without opening sealed assets."""
    if archive_root is None:
        if "bundled_raw" not in row:
            raise FileNotFoundError("This case requires --archive-root pointing at the authorized DISCOVERY_M04 archive.")
        raw = relative_path(ROOT, row["bundled_raw"])
        meta = relative_path(ROOT, row["bundled_metadata"])
        if sha_file(meta) != row["bundled_metadata_sha256"]:
            raise ValueError(f"Bundled metadata mismatch: {meta}")
    else:
        raw = relative_path(archive_root, row["raw_archive"])
        meta = relative_path(archive_root, row["metadata_archive"])
    info = read_json(meta)
    raw_digest = sha_file(raw)
    if raw_digest != row["recorded_raw_sha256"] or info["raw_sha256"] != raw_digest:
        raise ValueError(f"Archive hash mismatch: {raw}")
    if info["episode"] != row["case_id"]:
        raise ValueError(f"Archive metadata identity mismatch: {meta}")
    return raw, meta, info

"""Export the completed audit for the reader. Uses standard-library I/O only."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
JOB = ROOT / "LF-R02-A01-J0001"
ORIG = ROOT.parent / "LF-R02-E01"
RUN = ORIG / "LF-R02-E01-J0001"
ARMS = ("N00", "N10", "N01", "N11", "L00", "L10", "L01", "L11")


def read(path):
    return json.loads(path.read_bytes())


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def write_stable(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Existing export differs: {path.name}")
        return
    with path.open("xb") as output:
        output.write(data)


def historical_numbers(obj):
    if isinstance(obj, dict):
        for value in obj.values():
            yield from historical_numbers(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from historical_numbers(value)
    elif type(obj) is int or isinstance(obj, str) and obj.isdecimal():
        yield int(obj)


def export():
    m = read(JOB / "metrics.json")
    blocks = [json.loads(s) for s in (JOB / "independent_blocks.jsonl").read_bytes().splitlines()]
    roster = read(ORIG / "roster.json")
    first = read(JOB / "entry.json")["source_file_sizes_and_mtime_ns"]
    source = {r["case"]: r["raw_sha256"] for r in map(json.loads, (RUN / "flights.jsonl").read_bytes().splitlines())}
    assert len(blocks) == 40 and len(source) == 320
    manifest, grid, witnesses = [], {}, []
    counts = Counter()
    for block in blocks:
        base, schedule = block["base"], block["schedule"]
        runs = block["runs"]
        bits = "".join(str(int(runs[a]["Y"])) for a in ARMS)
        assert bits == "".join(str(int(runs[a]["Q"])) for a in ARMS)
        grid.setdefault(base, {})[schedule] = bits
        for arm in ARMS:
            r = runs[arm]
            case = r["case"]
            folder = RUN / "cases" / case
            mpath = folder / "raw" / (case + ".json")
            rpath = folder / "result.json"
            npz = folder / "raw" / (case + ".npz")
            assert [ [p.stat().st_size, p.stat().st_mtime_ns] for p in (npz, mpath, rpath)] == first[case]
            raw_meta, rr = read(mpath), read(rpath)
            assert rr["case_id"] == raw_meta["episode"] == case and source[case] == r["raw_sha256"] == rr["raw_sha256"] == raw_meta["raw_sha256"]
            assert rr["score"]["success"] == bool(r["Y"]) and rr["base"] == base and rr["method"] == arm
            counts[arm] += r["Y"]
            manifest.append(dict(case=case, npz_sha256_verified_in_registered_job=source[case],
                                 metadata_sha256_at_export=fingerprint(mpath), native_result_sha256_at_export=fingerprint(rpath)))
        for motion, hit in block["witnesses"].items():
            if hit:
                p = block["pairs"][motion+"10-"+motion+"11"]
                witnesses.append([base, schedule, motion, bits[ARMS.index(motion+"10")]+bits[ARMS.index(motion+"11")],
                                  p["first_horizontal_command"],p["first_applied_rpm_difference"],
                                  p["first_horizontal_state"],p["restricted_contact_ticks"]])
    assert len(manifest) == len({x["case"] for x in manifest}) == 320
    assert all(m["arms"][a]["Y"] == counts[a] for a in ARMS)
    ids = [r["fixed_seed"] for r in roster["scenarios"]]
    identities = set(ids)
    for row in roster["scenarios"]:
        identities.update(row["seeds"].values())
    pins = roster["identity_index_hashes"]
    for rel, pin in pins.items():
        p = ROOT.parent.parent / rel
        assert fingerprint(p) == pin and not identities.intersection(historical_numbers(read(p)))
    assert len(ids) == len(grid) == 20 and len(identities) == 120
    lines = [f"{i} {grid[i]['EE']} {grid[i]['LL']}" for i in ids]
    ranges = {k: [min(r["Y"][k] for r in m["leave_one"]), max(r["Y"][k] for r in m["leave_one"])]
              for k in ("I_full","I_v","I_p","I_joint","I_v_minus_p")}
    gross = {}
    for r in m["gross"]:
        if r["schedule"] == "all" and r["endpoint"] == "Y":
            gross.setdefault(r["motion"]+r["comparison"], {})[r["outcome"]] = r["n"]
    assert all(sum(r.values())==40 for r in gross.values())
    totals = Counter(r["failure"] or "COMPLETE" for b in blocks for r in b["runs"].values())
    all_tags = Counter(t for r in m["counterexample_blocks"] for t in r["tags"])
    summary = dict(independent_scenarios=len(ids), blocks=len(blocks), tasks=len(manifest), arm_order=ARMS,
                   outcomes_EE_LL=lines, Y_and_Q_match_all=320, identity_indices_in_original_freeze_checked=len(pins),
                   new_random_values_disjoint_from_checked_history=len(identities), arm_success=counts,
                   all_terminal_outcomes=totals, leave_one_Y_range=ranges, paired_gross_Y_and_Q=gross,
                   strict_velocity_witnesses=witnesses, descriptive_tags_in_80_motion_blocks=all_tags)
    write_stable(ROOT/"file_identities.jsonl",b"".join((json.dumps(r,sort_keys=True)+"\n").encode() for r in manifest))
    write_stable(ROOT/"report_summary.json",(json.dumps(summary,ensure_ascii=False,indent=2)+"\n").encode("utf8"))
    print(json.dumps(summary,ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1:]:
        raise SystemExit("Run without arguments")
    export()

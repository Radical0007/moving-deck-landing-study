"""Integrity and numerical checks on already recorded evidence."""

from collections import Counter
from importlib import import_module
import sys
from time import perf_counter, process_time

import numpy as np

from . import operators
from .metrics import check_expected, recompute
from .records import ROOT, archive_files, archived_trials, checked_rosters, read_json, relative_path, sha_file
from .score_archive import scorer


def verify_sources():
    manifest = read_json(ROOT/"provenance"/"source_manifest.json")
    for row in manifest["exact_copies"]:
        file = relative_path(ROOT, row["path"])
        if file.stat().st_size != row["bytes"] or sha_file(file) != row["sha256"]:
            raise ValueError(f"Historical byte identity mismatch: {row['path']}")
    for row in manifest["adapted_source"]:
        if sha_file(relative_path(ROOT, row["path"])) != row["packaged_sha256"]:
            raise ValueError(f"Adapted source changed: {row['path']}")
    return dict(exact_copies=len(manifest["exact_copies"]), adapted_sources=len(manifest["adapted_source"]))


def rescore(row, archive_root=None):
    file, _, meta = archive_files(row, archive_root)
    with np.load(file, allow_pickle=False) as raw:
        result = scorer(raw, meta)
    if result != row["expected_score"]:
        raise ValueError(f"Saved independent result disagrees: {row['case_id']}")
    return {"case_id":row["case_id"],"round":row["round"],"raw_sha256":row["recorded_raw_sha256"],"score":result}


def paired_witnesses(rows):
    # Import only the analytic K fixture. No physics or estimator module is imported.
    source = str(ROOT/"source"/"native")
    sys.path.insert(0, source)
    try:
        known = import_module("known111")
    finally:
        sys.path.remove(source)
    counts, evidence = Counter(), {}
    for schedule in ("EE", "LL"):
        baseline = None
        evidence[schedule] = {}
        for arm in ("LC","LV","LK"):
            row = next(x for x in rows if (x["round"],x["base"],x["contract"],x["method"])==
                       ("R111",111204,schedule,arm))
            file, _, meta = archive_files(row)
            t = meta["motion_started"]
            assert t == meta["latch_tick"]+20
            with np.load(file, allow_pickle=False) as raw:
                prefix = (raw["states"][:t+1], raw["motor_rpm"][:t],
                          raw["measurement_xyz"][:t//10+1], raw["measurement_released"][:t//10+1])
                if baseline is None:
                    baseline = t, prefix
                assert t == baseline[0] and all(np.array_equal(a,b) for a,b in zip(prefix,baseline[1]))
                control = raw["operator"]
                code = {"LC":1,"LV":2,"LK":3}[arm]
                forecast, regression = raw["forecast"], raw["regression"]
                for i in np.flatnonzero((control[:,0]>=t)&(control[:,2]==code)):
                    b = regression[i,6:].reshape(4,2)
                    if arm=="LK":
                        predicted = known.preview(b,int(control[i,0]),operators.H,meta["phase"],"L",t)
                    else:
                        predicted = operators.forecast(b,arm[1])
                    np.testing.assert_allclose(predicted,forecast[i,1],atol=1e-14,rtol=1e-14)
                    counts[arm] += 1
                evidence[schedule][arm] = dict(last_common_state_tick=t,contact_tick=meta["contact_trigger_tick"],
                                                complete=row["expected_score"]["success"])
    assert all(counts[k]>0 for k in ("LC","LV","LK"))
    return dict(state_and_command_prefix=evidence,forecast_rows_matching=dict(counts),
                coefficients="existing saved fits",new_fits=0)


def run(archive_root=None):
    start, cpu = perf_counter(), process_time()
    plans = checked_rosters()
    rows = archived_trials()
    bundled = [r for r in rows if "bundled_raw" in r]
    assert len(bundled)==10
    result = dict(source_integrity=verify_sources(), archive_metrics_match=check_expected(recompute()),
                  roster_counts={key:len(value["tasks"]) for key,value in plans.items()},
                  bundled_scores=[rescore(r) for r in bundled], two_saved_R111_forks=paired_witnesses(rows),
                  historical_archive_check=None, simulation_worlds_created=0, solver_calls=0, optimizer_updates=0)
    if archive_root is not None:
        counts = Counter()
        for r in rows:
            rescore(r, archive_root)
            counts[r["round"]] += 1
        result["historical_archive_check"] = dict(status="PASS", raw_hashes_and_scores=sum(counts.values()),
                                                  round_counts=dict(counts),logical_bytes=sum(r["raw_bytes"] for r in rows))
    return dict(status="PASS", **result, measured_wall_seconds=perf_counter()-start,
                measured_process_CPU_seconds=process_time()-cpu)

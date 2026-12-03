"""Verify the row identifiers and record provenance and sha256 for every supplementary CSV."""
import csv
import hashlib
import json
from common import DATA, ROOT

def run():
    specs={}
    def add(names,keys,source):
        for name in names.split(): specs[name]=(keys.split(),source)
    raw="scripts/reanalyze.py; original native archives in Raw/"
    summary="scripts/summarize.py; verified per-flight and fixed-input exports"
    follow = "scripts/followup.py; evidence/followup"
    r01 = follow + " and Raw/New_Experiment_Raw.zip"
    r02 = follow + " and Raw/R02_Native_Flights.zip"
    r03 = follow + " and paired cohorts from Raw/New_Experiment_Raw.zip and Raw/R02_Native_Flights.zip"
    add("all_flights","case_id","scripts/followup.py; flight_outcomes.csv and rescored R02 flights")
    add("allocation_exposure","cohort setting motion schedule preview",summary)
    add("arm_counts","cohort arm",summary)
    add("c3_node_windows","source_case issue_tick operator","scripts/forecast_readback.py; native C3 fits and 12 realized future deck states")
    add("c3_scenarios scenario_interactions","cohort scenario",summary)
    add("cohort_effects","cohort effect",summary)
    add("deadline_curve","horizon_tick","scripts/summarize.py; deadline_scenario_grid.csv")
    add("deadline_prefix_fields","comparison field",raw)
    add("deadline_prefix_pairs","scenario schedule arm comparison",raw)
    add("deadline_scenario_grid","scenario schedule horizon_tick",raw)
    add("drive_tracking solver_by_arm","cohort motion preview",summary)
    add("execution_times","case_id","provenance/catalog/execution_times.csv; native start ledgers")
    add("flight_event_solver flight_outcomes","case_id",raw)
    add("flight_event_summary","cohort motion preview measure",summary)
    base="cohort regime source mask horizon_ticks"
    add("forecast_coverage",base,"scripts/forecasts.py, called by reanalyze.py")
    add("forecast_scores",base+" operator","scripts/forecasts.py, called by reanalyze.py")
    add("forecast_ordering",base,"scripts/check_claims.py; forecast_scores.csv")
    add("historical_nodes_forecast_coverage",base,"scripts/historical_nodes.py; matched native targets")
    add("historical_nodes_forecast_scores",base+" operator","scripts/historical_nodes.py; matched native targets")
    add("historical_control_pairs","cohort base schedule regime contrast","baseline/statistics/historical_control_pairs.csv")
    add("historical_control_timeseries","cohort base schedule arm tick","baseline/statistics/historical_control_timeseries.csv")
    add("historical_F2_counts","grouping group trigger","baseline/statistics/historical_F2_counts.csv")
    add("historical_F2_events","case_id event","baseline/statistics/historical_F2_events.csv; native F2 exits verified by check_claims.py")
    add("historical_F2_trials","case_id","baseline/statistics/historical_F2_trials.csv")
    add("historical_gate_definitions","cohort gate","provenance/catalog/historical_gate_definitions.csv")
    add("historical_paired_counts","protocol stratum contrast","baseline/statistics/historical_paired_counts.csv")
    add("historical_shadow_validation","","scripts/historical_nodes.py; single validation record")
    add("prefix_blocks","cohort config scenario schedule approach",raw)
    add("prefix_fields","cohort field",raw)
    add("protocol_decisions","round gate","scripts/summarize.py; baseline/statistics/historical_audit.json")
    add("protocol_inventory","file","provenance/catalog/protocol_inventory.csv")
    add("reconstructed_prefix_states","cohort setting scenario schedule approach","scripts/internal_states.py; deterministic replay on linked common-prefix inputs")
    add("reference_verification","key","provenance/catalog/reference_verification.csv; baseline primary-source records")
    add("sensitivity_paired_change","setting",summary)
    add("r01_deadline_pairs","short_s long_s scenario schedule arm",r01)
    add("r01_transitions","short_s long_s arm",r01)
    add("r02_flights","case_id",r02)
    add("r02_arm_counts","arm",r02)
    add("r02_contrasts","effect",r02)
    add("r02_gates","gate",r02)
    add("r02_prefixes","scenario schedule",r02)
    add("r02_scenario_effects","scenario",r02)
    add("r03_events","case_id",r03)
    add("r03_arm_endpoints","cohort population arm",r03)
    add("r03_matches","r02_scenario",r03)
    add("r03_margins","cohort scenario schedule",r03)
    assert set(specs)=={p.stem for p in DATA.glob("*.csv")}
    catalog={}
    for name,(keys,source) in sorted(specs.items()):
        p=DATA/(name+".csv")
        with p.open(encoding="utf-8-sig",newline="") as f: rows=list(csv.DictReader(f))
        assert len({tuple(r[k] for k in keys) for r in rows})==len(rows),(name,keys)
        if name=="r03_matches":assert len({r["c3_scenario"] for r in rows})==len(rows)
        catalog[p.name]=dict(keys=keys or ["singleton"],rows=len(rows),columns=list(rows[0]),source=source,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
    doc=dict(unit_and_missingness_guide="DATA_DICTIONARY.md",tables=catalog)
    (ROOT/"Supplement/data_catalog.json").write_text(json.dumps(doc,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(len(catalog),"CSV tables verified")
if __name__=="__main__":run()


"""Reproduce the three post hoc checks in the manuscript review from frozen records."""

import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean


ARCHIVE = Path(__file__).resolve().parents[1] / "data" / "archived"


def read_json(name):
    return json.loads((ARCHIVE / name).read_text(encoding="utf-8"))


def deadline_check(trials, tick_rate, deadlines):
    """Score recorded zero-RPM completion at an earlier deadline on the same flight."""
    cohorts = {"R110": "C1", "R111": "C2"}
    blocks = defaultdict(dict)
    for run in trials:
        if run["round"] not in cohorts:
            continue
        key = run["round"], run["base"], run["contract"]
        assert run["method"] not in blocks[key]
        blocks[key][run["method"]] = run["expected_score"]

    result = []
    for tick in deadlines:
        for study, cohort in cohorts.items():
            paired = [arms for (s, _, _), arms in blocks.items() if s == study]
            bases = {b for s, b, _ in blocks if s == study}
            assert len(paired) == 20 and len(bases) == 10
            assert all((study, b, schedule) in blocks for b in bases for schedule in ("EE", "LL"))
            counts = {
                arm: sum(s[arm]["success"] and s[arm]["completion_tick"] <= tick for s in paired)
                for arm in ("NC", "NV", "LC", "LV")
            }
            nominal = 100 * (counts["NV"] - counts["NC"]) / len(paired)
            transition = 100 * (counts["LV"] - counts["LC"]) / len(paired)
            result.append(dict(cohort=cohort, deadline_s=tick/tick_rate, blocks=len(paired),
                               counts=counts, nominal_pp=nominal, transition_pp=transition,
                               interaction_pp=transition-nominal))
    return result


def sign_check():
    result = {}
    with (ARCHIVE / "figure2_identity_values.csv").open(newline="", encoding="utf-8") as f:
        by_study = defaultdict(list)
        for row in csv.DictReader(f):
            by_study[row["study"]].append(float(row["interaction"]))
    for study, values in by_study.items():
        positive = sum(x > 0 for x in values)
        negative = sum(x < 0 for x in values)
        assert positive and not negative
        # All informative signs were positive in these two specific cohorts.
        result[study] = dict(positive=positive, negative=negative, ties=values.count(0),
                             p_one_sided=2.0**(-positive), p_two_sided=min(1., 2.0**(1-positive)))
    return result


def persistent_cases():
    cases = read_json("figure3_factual_losses_and_opportunities.json")["opportunities"]
    rows = read_json("R111/shadow_truth_evaluation.json")["rows"]
    result = []
    for case in cases:
        if case["actual"]["LK"]["score"]["success"]:
            continue
        models = [r["horizon_errors"]["120"]["models"] for r in rows
                  if (r["base"], r["contract"], r["arm"]) == (case["base"], case["contract"], "LC")
                  and "models" in r["horizon_errors"]["120"]]
        lost = {m: mean(e[m]["normalized"] for e in models) for m in ("V", "K")}
        result.append(dict(base=case["base"], schedule=case["contract"], landmarks=len(models),
                           mean_loss=lost, ratio_cv_k=lost["V"]/lost["K"]))
    return result


def review():
    contract = read_json("figure1_contract.json")
    hz = contract["rates_Hz"]["physics"]
    end = contract["task"]["final_tick"]
    return dict(deadlines=deadline_check(read_json("trace_manifest.json"), hz, (end, end-hz//4, end-hz//2)),
                sign_tests=sign_check(), persistent_cases=persistent_cases())


if __name__ == "__main__":
    print(json.dumps(review(), indent=2))

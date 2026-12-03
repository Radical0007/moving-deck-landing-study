"""Numerical readout of the frozen outcomes. No simulator or resampling is imported."""

from collections import defaultdict
from math import comb, isclose
from statistics import fmean

from .records import ARCHIVED, COUNTS, ROUNDS, archived_trials, decision, read_json, rosters


H = "HARMONIC_PREVIEW"
C = "MATCHED_STATE_CA_PREVIEW"
V = "MATCHED_STATE_CV_PREVIEW"
ALL_HISTORY = "FULL_HISTORY_SUSTAINED"
NO_EARLY = "FULL_PRE_FIXED_EARLY_HISTORY_EXCLUSION_POST"
FREQUENCIES = {0.225: "LOW", 0.25: "NOMINAL", 0.275: "HIGH", None: "CONSTANT"}


def strata(plans):
    result = {}
    for run, plan in plans.items():
        groups = defaultdict(list)
        for identity in plan["identities"]:
            f = identity["frequency"]
            name = "ALL" if run in ("R110", "R111") else FREQUENCIES[f]
            groups[name].append(identity["fixed_seed"])
        result[run] = groups
    return result


def trial_blocks(rows):
    blocks = defaultdict(dict)
    for row in rows:
        key = row["round"], row["base"], row["contract"]
        if row["method"] in blocks[key]:
            raise ValueError(f"Repeated arm for {key}: {row['method']}")
        blocks[key][row["method"]] = bool(row["expected_score"]["success"])
    return blocks


def pairing(blocks, candidate, reference, *, sign_check=False):
    by_identity = defaultdict(list)
    gains, losses, common_success, common_failure = [], [], 0, 0
    for (base, contract), arms in blocks.items():
        a, b = arms[candidate], arms[reference]
        delta = int(a) - int(b)
        by_identity[base].append(delta)
        if delta == 1:
            gains.append((base, contract))
        elif delta == -1:
            losses.append((base, contract))
        elif a:
            common_success += 1
        else:
            common_failure += 1
    means = {base: fmean(values) for base, values in by_identity.items()}
    positive = sum(x > 0 for x in means.values())
    negative = sum(x < 0 for x in means.values())
    informative = positive + negative
    summary = dict(
        n=len(blocks), bases=len(means), success_candidate=len(gains)+common_success,
        success_reference=len(losses)+common_success, gross_gain=len(gains), gross_loss=len(losses),
        net=len(gains)-len(losses), same_success=common_success, same_failure=common_failure,
        gain_identities=len({x[0] for x in gains}), loss_identities=len({x[0] for x in losses}),
        mean=fmean(means.values()), positive_identities=positive, negative_identities=negative,
        tied_identities=len(means)-informative,
        identity_values=means,
    )
    if sign_check:
        summary["frozen_sign_arithmetic_p_one_sided"] = sum(
            comb(informative,k) for k in range(positive,informative+1))/2**informative
    return summary


def prediction88():
    records = read_json(ARCHIVED / "R88" / "paired_results.json")
    nominal = [q for x in records if x["family"] == "NONUNIFORM"
               for q in x["predictive_common_endpoints"] if q["h"] == 180]
    loss = {m: fmean(x[m] for x in nominal) for m in "AB"}
    return dict(loss=loss, endpoints=len(nominal), relative_loss_reduction=1-loss["A"]/loss["B"],
                horizon_ticks=180, provenance="saved common endpoint losses, no new fits")


def prediction91(original):
    raw = original["CV_CA_nominal_prediction"]["contrasts"]["all_common"]
    identity = raw["identity"]
    loss = {m: fmean(x[m] for x in identity.values()) for m in (H, C, V)}
    if not all(isclose(loss[k], x, abs_tol=1e-14, rel_tol=0) for k, x in raw["equal_identity_average"].items()):
        raise ValueError("Original R91 identity-averaged losses could not be reproduced.")
    return dict(loss=loss, bases=len(identity), horizon_ticks=180, relative_loss_reduction=1-loss[H]/loss[C],
                provenance="saved identity losses in the R92 read-only result, no new fits")


def prediction111():
    rows = read_json(ARCHIVED / "R111" / "shadow_truth_evaluation.json")["rows"]
    pools = defaultdict(list)
    dropped = defaultdict(int)
    for row in rows:
        errors = row["horizon_errors"].get("120", {})
        if "models" not in errors:
            dropped[row["arm"]] += 1
            continue
        norm = {}
        for m, q in errors["models"].items():
            # Replay the frozen scalar loss formula on already saved position/velocity errors.
            loss = .5*((q["position"]/.18)**2+(q["velocity"]/.30)**2)
            if not isclose(loss,q["normalized"],abs_tol=1e-14,rel_tol=0):
                raise ValueError(f"Saved scalar loss differs: {row['tag']}, {row['tick']}, {m}")
            norm[m] = loss
        pools[row["arm"],row["base"],row["contract"]].append(norm)
    output = {}
    for arm in ("LC","LK","NC","NK"):
        relevant = {k:v for k,v in pools.items() if k[0] == arm}
        ids = sorted({k[1] for k in relevant})
        contract_means = {k:{m:fmean(q[m] for q in v) for m in "CVK"} for k,v in relevant.items()}
        means = {m:fmean(fmean(v[m] for k,v in contract_means.items() if k[1]==b) for b in ids) for m in "CVK"}
        output[arm] = {"120":dict(
            landmarks=sum(len(x) for x in relevant.values()), missing_landmarks=dropped[arm],
            blocks=len(relevant), identities=len(ids), model_metrics={m:dict(normalized=v) for m,v in means.items()},
            absolute_improvement=means["C"]-means["K"], relative_improvement=1-means["K"]/means["C"])}
    return output, pools


def interactions(run, selected, original, ids):
    N = pairing(selected, "NV", "NC")
    L = pairing(selected, "LV", "LC")
    kind = "Delta" if run == "R110" else "legal_interaction"
    field = "identities" if run == "R110" else "rows"
    rows = [dict(base=b,delta_N=N["identity_values"][b],delta_L=L["identity_values"][b],
                 **{kind:L["identity_values"][b]-N["identity_values"][b]}) for b in ids]
    means = dict(delta_N=N["mean"], delta_L=L["mean"], **{kind:fmean(q[kind] for q in rows)})
    stats = original["statistics"]
    if not isclose(means[kind],stats["mean"][kind],rel_tol=0,abs_tol=1e-14):
        raise ValueError(f"Paired interaction differs from the frozen original: {run}")
    methods = {m:dict(success=sum(x[m] for x in selected.values()), n=len(selected)) for m in original["methods"]}
    return dict(methods=methods, statistics={field:rows, "mean":means,
                "descriptive_intervals_95":{kind:stats["descriptive_intervals_95"][kind]}},
                nominal=N, transition=L, original_gates=original["gates"])


def recompute(trials=None, *, include_archived_predictions=True, rounds=None):
    rows = archived_trials() if trials is None else trials
    include = list(ROUNDS if rounds is None else rounds)
    by_block, plans = trial_blocks(rows),rosters()
    grouping = strata(plans)
    scores = {
        "denominators":{run:sum(r["round"]==run for r in rows) for run in include},
        "provenance": "saved registered trial scores" if trials is None else "portable simulator trial scores",
        "original_intervals_reused": trials is None,
        "clinical_or_hardware_data": False,
    }
    if trials is None and scores["denominators"] != {k:COUNTS[k] for k in include}:
        raise ValueError("Archived denominator mismatch")
    for run in include:
        select = lambda ids: {(b,c):v for (r,b,c),v in by_block.items() if r==run and b in ids}
        original = decision(run)
        if run in ("R110","R111"):
            ids=grouping[run]["ALL"]
            sub=select(ids)
            if trials is None:
                scores[run] = interactions(run,sub,original,ids)
            else:
                N,L=pairing(sub,"NV","NC"),pairing(sub,"LV","LC")
                scores[run]=dict(nominal=N,transition=L,interaction=L["mean"]-N["mean"])
            if run=="R111":
                info=scores[run]
                info["K_minus_C"]={letter:pairing(sub,letter+"K",letter+"C") for letter in ("N","L")}
                info["K_minus_V"]={letter:pairing(sub,letter+"K",letter+"V") for letter in ("N","L")}
                if trials is None and include_archived_predictions:
                    info["prediction"],pools=prediction111()
                    figure = read_json(ARCHIVED / "figure3_factual_losses_and_opportunities.json")
                    fixed={(b,c):v for (arm,b,c),v in pools.items() if arm=="LC"}
                    opportunities=[k for k,arm in sub.items() if arm["LV"] and not arm["LC"]
                        and k in fixed and fmean(x["K"] for x in fixed[k])<fmean(x["C"] for x in fixed[k])]
                    assert set(opportunities)=={(x["base"],x["contract"]) for x in figure["opportunities"]}
                    info["opportunities"]=dict(keys=opportunities,repaired=sum(sub[k]["LK"] for k in opportunities),
                                                persistent=sum(not sub[k]["LK"] for k in opportunities))
            continue
        if run=="R88":
            comparisons=((ALL_HISTORY,NO_EARLY,"full_minus_fixed_drop"),)
        elif run=="R91":
            comparisons=((H,C,"H_minus_C"),(H,V,"H_minus_V"),(C,V,"C_minus_V"))
        else:
            comparisons=(("CV","CC","C_pre"),("VV","VC","V_pre"))
        scores[run]=dict(panels={tag:{key:pairing(select(ids),a,b,sign_check=trials is None and run=="R109" and tag=="LOW")
                                      for a,b,key in comparisons}
                         for tag,ids in grouping[run].items()})
        if trials is None:
            scores[run]["original_gates"]=original.get("gates",original.get("g",original.get("G")))
        if trials is None and include_archived_predictions and run in ("R88","R91"):
            scores[run]["prediction"]=prediction88() if run=="R88" else prediction91(original)
    return scores


def check_expected(result):
    """Match fixed published values; no new draws or protocol gates."""
    assert result["denominators"] == COUNTS
    r88 = result["R88"]["panels"]["NOMINAL"]["full_minus_fixed_drop"]
    assert (r88["n"],r88["bases"],r88["success_candidate"],r88["success_reference"],r88["gross_gain"],r88["gross_loss"]) == (48,12,31,31,0,0)
    assert result["R88"]["prediction"]["endpoints"] == 432
    r91 = result["R91"]["panels"]["NOMINAL"]["H_minus_C"]
    assert (r91["n"],r91["bases"],r91["success_candidate"],r91["success_reference"]) == (96,24,57,55)
    assert isclose(result["R91"]["prediction"]["relative_loss_reduction"],.968774390944498,rel_tol=0,abs_tol=1e-12)
    for run, expected in (("R108",(3,4)),("R109",(8,8))):
        low=result[run]["panels"]["LOW"]
        assert tuple(low[k]["net"] for k in ("C_pre","V_pre"))==expected
    r109=result["R109"]["panels"]["LOW"]
    assert tuple(r109[k]["frozen_sign_arithmetic_p_one_sided"] for k in ("C_pre","V_pre"))==(.0078125,.015625)
    assert tuple(result["R109"]["panels"]["NOMINAL"][k]["net"] for k in ("C_pre","V_pre"))==(-2,-5)
    assert result["R110"]["statistics"]["mean"]["Delta"]==.45
    assert result["R111"]["statistics"]["mean"]["legal_interaction"]==.35
    last=result["R111"]
    assert (last["opportunities"]["repaired"],last["opportunities"]["persistent"])==(3,2)
    assert isclose(last["prediction"]["LC"]["120"]["relative_improvement"],.9325747480777158,rel_tol=0,abs_tol=1e-12)
    assert all(v["120"]["landmarks"]==115 for v in last["prediction"].values())
    assert last["K_minus_C"]["N"]["gross_gain"]==last["K_minus_C"]["N"]["gross_loss"]==0
    assert not any(result["R109"]["original_gates"][k] for k in ("F4","F5","U"))
    assert not any(result["R110"]["original_gates"][k] for k in ("G4","G5"))
    assert not any(last["original_gates"][k] for k in ("G6","P"))
    return True

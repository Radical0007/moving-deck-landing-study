"""Run archive checks and, when separately authorized, the historical simulator."""

from argparse import ArgumentParser
import json
from pathlib import Path

from .records import ARCHIVED, ROUNDS, archived_trials, checked_rosters, read_json, sha_file, write_json


def report(document, out=None):
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        write_json(out, document)
        print(out.resolve())
    else:
        print(json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False))


def make_figures(output):
    from . import plotting
    from .metrics import check_expected, recompute
    import numpy as np

    metrics = recompute()
    check_expected(metrics)
    output.mkdir(parents=True, exist_ok=False)
    plotting.OUT = output
    diagnostic = read_json(ARCHIVED/"figure3_factual_losses_and_opportunities.json")
    traces = {}
    for key, row in read_json(ARCHIVED/"figure3_111204_native_trace.json")["traces"].items():
        schedule, arm = key.split("_")
        traces.setdefault(schedule, {})[arm] = {
            k: np.asarray(v) if isinstance(v, list) else v for k, v in row.items()
        }
    plotting.figure1(read_json(ARCHIVED/"figure1_contract.json"))
    plotting.figure2(metrics["R110"], metrics["R111"])
    plotting.figure3(metrics["R111"], diagnostic["opportunities"], traces)
    figures = sorted(output.glob("figure[1-3]*"))
    assert len(figures) == 6 and all(p.stat().st_size > 10_000 for p in figures)
    result = dict(source="recomputed archive metrics and fixed published traces",
                  figures={p.name:dict(bytes=p.stat().st_size,sha256=sha_file(p)) for p in figures})
    write_json(output/"figure_manifest.json", result)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    metrics = commands.add_parser("metrics", help="Recompute paired results from the archived scores.")
    metrics.add_argument("--out", type=Path)
    verify = commands.add_parser("verify", help="Check frozen inputs and independently rescore raw archives.")
    verify.add_argument("--out", type=Path)
    verify.add_argument("--archive-root", type=Path, help="Optional DISCOVERY_M04 root for all 1144 existing traces.")
    raw = commands.add_parser("raw-score", help="Verify SHA256 and score one existing compact trajectory.")
    raw.add_argument("--case", required=True)
    raw.add_argument("--archive-root", type=Path)
    figures = commands.add_parser("figures", help="Render three figures using archived data.")
    figures.add_argument("--out", type=Path, required=True, help="New output directory.")
    plan = commands.add_parser("plan", help="Read the immutable trial roster without launching a world.")
    plan.add_argument("--round", choices=("all",*ROUNDS), default="all")
    plan.add_argument("--list", action="store_true", help="Include individual case IDs.")
    native = commands.add_parser("native-preflight", help="Check the exact Windows runtime, without a world.")
    native.add_argument("--assets", type=Path, required=True, help="ASCII-only local asset stage.")
    native.add_argument("--out", type=Path)
    simulate = commands.add_parser("simulate", help="Launch the historical Bullet arm(s) explicitly.")
    simulate.add_argument("--round", choices=("all",*ROUNDS), required=True)
    simulate.add_argument("--case", help="Keep only this frozen case in the selected round.")
    simulate.add_argument("--assets", type=Path, required=True)
    simulate.add_argument("--out", type=Path, required=True, help="New run directory. Existing directories are rejected.")
    simulate.add_argument("--wall-minutes", type=float, default=120, help="Deadline checked before each episode.")
    args = parser.parse_args()
    if args.command == "metrics":
        from .metrics import check_expected, recompute
        calculated = recompute()
        check_expected(calculated)
        report(calculated, args.out)
    elif args.command == "verify":
        from .verification import run
        report(run(args.archive_root), args.out)
    elif args.command == "raw-score":
        from .verification import rescore
        rows = {r["case_id"]:r for r in archived_trials()}
        if args.case not in rows:
            parser.error(f"Unknown case: {args.case}")
        report(rescore(rows[args.case], args.archive_root))
    elif args.command == "figures":
        report(make_figures(args.out))
    elif args.command == "plan":
        plans = checked_rosters()
        selected = {k:v for k,v in plans.items() if args.round in ("all",k)}
        rosters = {k:dict(tasks=len(v["tasks"]), independent_identities=len(v["identities"]))
                   for k,v in selected.items()}
        result = dict(rounds=rosters, total=sum(v["tasks"] for v in rosters.values()), simulation_worlds_created=0)
        if args.list:
            result["case_ids"] = {k:[t["case_id"] for t in v["tasks"]] for k,v in selected.items()}
        report(result)
    elif args.command == "native-preflight":
        from .runtime import load
        _, receipt = load(args.assets)
        report(receipt, args.out)
    else:
        from math import isfinite
        from .simulation import run
        if not isfinite(args.wall_minutes) or args.wall_minutes <= 0:
            parser.error("--wall-minutes must be finite and positive")
        print(run(args.round, args.case, args.out, args.assets, args.wall_minutes))


if __name__ == "__main__":
    main()

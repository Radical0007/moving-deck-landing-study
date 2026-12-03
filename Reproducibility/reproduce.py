"""Reproduce the moving-deck landing analyses, figures, and supplementary PDF."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

REPRO = Path(__file__).resolve().parent
ROOT = REPRO.parent

def restore_input_tables():
    data = ROOT / "Supplement/data"
    data.mkdir(parents=True, exist_ok=True)
    for source in (REPRO / "provenance/catalog").glob("*.csv"):
        shutil.copyfile(source, data / source.name)
    stats = REPRO / "baseline/statistics"
    for name in ("historical_F2_counts", "historical_F2_events", "historical_F2_trials",
                 "historical_control_pairs", "historical_control_timeseries", "historical_paired_counts"):
        shutil.copyfile(stats / (name + ".csv"), data / (name + ".csv"))

def typeset(tex_bin):
    name = "pdflatex.exe" if os.name == "nt" else "pdflatex"
    executable = tex_bin.resolve() / name if tex_bin else shutil.which(name)
    if not executable or not Path(executable).is_file():
        raise FileNotFoundError("Supply --tex-bin or put pdflatex on PATH.")
    args = [executable, "-interaction=nonstopmode", "-halt-on-error", "-file-line-error", "Supplement.tex"]
    for _ in range(2):
        subprocess.run(args, cwd=ROOT / "Supplement", check=True)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("all", "analysis", "followup", "figures", "typeset", "sources", "verify-raw"), default="all")
    parser.add_argument("--raw", type=Path, default=ROOT / "Raw", help="Directory containing the four data-v1 archives")
    parser.add_argument("--tex-bin", type=Path, help="Directory containing the LaTeX executables")
    options = parser.parse_args()
    raw = ["--raw", str(options.raw.resolve())]
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", MPLBACKEND="Agg")
    def run(file, *args):
        subprocess.run([sys.executable, "-B", str(file), *args], cwd=ROOT, env=env, check=True)
    scripts = REPRO / "scripts"
    if options.stage == "verify-raw":
        run(scripts / "prepare_raw.py", *raw, "--verify-only")
    if options.stage in ("all", "analysis", "followup", "sources"):
        run(scripts / "verify_sources.py")
    if options.stage in ("all", "analysis", "followup"):
        run(scripts / "prepare_raw.py", *raw)
    if options.stage in ("all", "analysis"):
        restore_input_tables()
        for name in ("reanalyze", "summarize", "historical_nodes", "internal_states", "check_claims"):
            run(scripts / (name + ".py"), *([] if name == "summarize" else raw))
    if options.stage in ("all", "analysis", "followup"):
        for name in ("verify_noise", "followup", "forecast_readback"):
            run(scripts / (name + ".py"), *raw)
        run(scripts / "catalog.py")
    if options.stage in ("all", "figures"):
        run(scripts / "figures.py")
    if options.stage in ("all", "typeset"):
        typeset(options.tex_bin)

if __name__ == "__main__":
    main()


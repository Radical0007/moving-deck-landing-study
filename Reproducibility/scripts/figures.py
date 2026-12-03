"""Draw the manuscript and supplementary figures from the distributed data."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

import matplotlib
matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Supplement/data"
OUTPUT = ROOT / "Supplement/figures"

sys.path.insert(0, str(ROOT / "Reproducibility/baseline/scripts"))
import generate_figures as original
import extension_figures


def historical_interaction():
    """Draw S2 with the paper's cohort names and slowdown notation."""
    save = original.save
    titles = {"Primary cohort (C1)": "Exploratory cohort C1 (E2a)",
              "Replication cohort (C2)": "Exploratory cohort C2 (E2b)"}

    def save_with_paper_labels(fig, index):
        for label in fig.texts:
            text = label.get_text()
            label.set_text(titles.get(text, text).replace("Y_{L,", "Y_{T,"))
        for axis in fig.axes:
            labels = [tick.get_text() for tick in axis.get_xticklabels()]
            if any(r"\delta_{" in label for label in labels):
                updated = [label.replace(r"\delta_{L}", r"\delta_T")
                                .replace(r"\delta_{N}", r"\delta_N") for label in labels]
                axis.set_xticks(axis.get_xticks(), updated)
        save(fig, index)

    # The frozen renderer calls its writer before closing the figure.
    with patch.object(original, "save", save_with_paper_labels):
        original.motion_interaction()


def deadline_curve():
    with (DATA / "deadline_curve.csv").open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    horizons = [float(row["horizon_s"]) for row in rows]
    fig = original.figure(3.25)
    original.title(fig, .12, .09, "a", "Completion by physical horizon")
    original.title(fig, 3.99, .09, "b", "Paired interaction")

    ax = original.axes(fig, .67, .62, 2.66, 1.95)
    original.style(ax, "y")
    for arm, style in (("NC", "-"), ("NV", "-"), ("LC", "--"), ("LV", "--")):
        rates = [100 * int(row[arm]) / int(row["blocks"]) for row in rows]
        ax.step(horizons, rates, where="post", color=original.COLOR[arm[-1]],
                ls=style, lw=1.25, label=arm.replace("L", "T"))
    ax.set(xticks=[11, 11.5, 12, 12.5, 13], xlabel="Mission horizon (s)",
           ylabel="Completed flights (%)", xlim=(11, 13))
    ax.legend(ncol=2, loc="upper left", frameon=False, fontsize=7)

    ax = original.axes(fig, 4.46, .62, 2.57, 1.95)
    original.style(ax, "y")
    ax.step(horizons, [float(row["Delta_pp"]) for row in rows],
            where="post", color=original.INK, lw=1.3)
    ax.set(xticks=[11, 11.5, 12, 12.5, 13], xlabel="Mission horizon (s)",
           ylabel="Interaction (pp)", xlim=(11, 13))
    for horizon in (11, 12, 13):
        row = next(row for row in rows if float(row["horizon_s"]) == horizon)
        ax.plot(horizon, float(row["Delta_pp"]), "o", color=original.INK, ms=3, clip_on=False)
    return fig


def render(motion_only=False):
    command = [sys.executable, "-B", str(ROOT / "scripts/generate_main_figures.py")]
    if motion_only:
        subprocess.run([*command, "--figures", "3"], check=True)
        return
    # Keep the main paper's Matplotlib settings separate from the supplement.
    subprocess.run(command, check=True)
    names = list(original.FILENAMES)
    names[2] = "figS2_historical_interaction"
    names.append("figS3_deadline_curve")
    with (patch.object(original, "OUTPUT", OUTPUT),
          patch.object(original, "FILENAMES", names),
          patch.object(extension_figures, "STATS", DATA)):
        extension_figures.witnesses()
        historical_interaction()
        original.save(deadline_curve(), len(names))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--motion-only", action="store_true", help="Draw Figure 3 only")
    render(parser.parse_args().motion_only)

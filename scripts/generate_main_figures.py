"""Draw Figures 1–7 from the archived measurements and supplementary tables."""

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import NullLocator
from matplotlib.transforms import Bbox

import architecture_diagram as diagram

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "Reproducibility/baseline"
ARCHIVE = BASELINE / "data/archived"
DATA = ROOT / "Supplement/data"

# Use the same paired-interval and gate checks as the original study.
sys.path.insert(0, str(BASELINE / "scripts"))
import generate_figures as baseline

FILES = {
    1: "fig1_architecture",
    2: "fig2_decoupling_and_taxonomy",
    3: "fig3_motion_interaction",
    4: "fig4_channel_and_endpoint",
    5: "fig5_sensitivity",
    6: "fig6_command_aware_preview",
    7: "fig7_position_gate_traces",
}
P, COLORS, MARKERS = baseline.P, baseline.COLOR, baseline.MARKER
INK, MUTED, GRID, ALERT = "#23282B", "#565E62", "#E1E4E3", "#A53942"
WIDTH = 7.30
mpl.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.serif": ["Times New Roman", "STIXGeneral", "DejaVu Serif"],
        "font.size": 8.9,
        "axes.labelsize": 8.8,
        "axes.labelcolor": INK,
        "xtick.labelsize": 8.1,
        "ytick.labelsize": 8.1,
        "axes.edgecolor": "#949C9E",
        "axes.linewidth": 0.65,
        "mathtext.fontset": "stix",
        "pdf.fonttype": 42,
        "pdf.compression": 8,
        "lines.solid_joinstyle": "round",
        "svg.fonttype": "none",
        "svg.hashsalt": "moving-deck-main-figures",
    }
)


def archived(filename):
    return json.loads((ARCHIVE / filename).read_text(encoding="utf-8"))


def rows(filename):
    with (DATA / filename).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def canvas(height):
    return plt.figure(figsize=(WIDTH, height))


def panel(fig, x, y, letter, title):
    fig.text(
        x,
        y,
        rf"$\mathbf{{({letter})}}$  " + title,
        family="serif",
        fontsize=10.4,
        color=INK,
        va="top",
    )


def frame(ax, grid=None):
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=MUTED, length=2.7, pad=3.2)
    if grid:
        ax.grid(axis=grid, color=GRID, linewidth=0.55)
    ax.set_axisbelow(True)


def policy_handles(keys):
    return [
        Line2D([], [], lw=1.4, color=COLORS[k], marker=MARKERS[k], ms=4.5, label=P[k]) for k in keys
    ]


def legend(fig, handles, x, y, ncol, size=8.4):
    return fig.legend(
        handles=handles,
        loc="center",
        bbox_to_anchor=(x, y),
        ncol=ncol,
        frameon=False,
        fontsize=size,
        columnspacing=1.25,
        handlelength=1.85,
        handletextpad=0.45,
        borderaxespad=0,
    )


def save(fig, out, index, *, crop=None):
    stem = out / FILES[index]
    kw = {"bbox_inches": crop, "pad_inches": 0}
    pdf_info = {"Title": stem.name, "CreationDate": None, "ModDate": None}
    svg_info = {"Title": stem.name, "Date": None}
    fig.savefig(stem.with_suffix(".pdf"), metadata=pdf_info, **kw)
    fig.savefig(stem.with_suffix(".svg"), metadata=svg_info, **kw)
    fig.savefig(
        stem.with_suffix(".png"), dpi=600, metadata={"Description": stem.name}, **kw
    )
    plt.close(fig)


def architecture(out, contract):
    """Separate the horizontal preview path, the vertical supervisor, and the task clock."""
    p = diagram.Sheet()

    def heading(y, letter, name):
        p.label(2.0, y, rf"$\mathbf{{({letter})}}$  " + name, 10.4, ha="left")

    heading(2.8, "a", "Closed-loop control")
    p.box(21, 15, 34, 9, "Relative-position\nmeasurement", 9)
    p.box(66, 15, 32, 9, "State estimator", 9)
    p.box(113, 15, 34, 9, "Motion prediction", 9)
    p.box(163, 15, 35, 9, "Horizontal MPC", 9, bold=True)
    p.box(21, 40, 34, 9, "Quadrotor and deck", 8.85)
    p.box(66, 40, 32, 9, "Motor override (c)", 8.75)
    p.box(113, 40, 34, 9, "Inner-loop control", 8.9)
    p.box(113, 28, 40, 8, "Descent supervisor (b)", 9, bold=True)
    for left, right in [(38, 50), (82, 96), (130, 145.5)]:
        p.wire([(left, 15), (right, 15)])
    p.wire([(21, 35.5), (21, 19.5)])
    p.wire([(66, 19.5), (66, 28), (93, 28)], bend=1.3)
    p.label(79.6, 25.0, "Current estimate", 8.25)
    p.wire([(113, 32), (113, 35.5)], head=1.35)
    p.label(116.2, 33.7, r"$z_{\rm ref}$", 9.0, ha="left")
    p.wire([(163, 19.5), (163, 40), (130, 40)], bend=1.35)
    p.label(147.6, 37.2, r"Acceleration $\mathbf{u}_0$", 8.4)
    p.wire([(96, 40), (82, 40)])
    p.wire([(50, 40), (38, 40)])
    p.wire([(31, 35.5), (31, 29.3), (55, 29.3), (55, 35.5)], bend=1.3)
    p.label(43, 26.5, "Deck contact", 8.25)
    p.label(138, 8.05, r"$p^*(h),\,v^*(h)$", 8.6)

    heading(51.0, "b", "Descent supervisor")
    p.box(24, 65, 36, 9, "Approach / hold", 9)
    p.box(92.5, 65, 34, 9, "Active descent", 9, bold=True)
    p.box(161, 65, 37, 9, "Recovery climb", 9)
    p.wire([(42, 65), (75.5, 65)])
    p.label(58.8, 61.8, "Entry gate held", 8.35)
    p.wire([(109.5, 65), (142.5, 65)])
    p.label(126, 61.8, "One failed check", 8.35)
    p.wire([(161, 69.5), (161, 77), (92.5, 77), (92.5, 69.5)], bend=1.4)
    p.label(126.5, 74.4, "Re-entry gate held", 8.35)

    hz = contract["rates_Hz"]["physics"]
    task = contract["task"]
    contact, end = task["latest_tick"], task["final_tick"]
    stop, stable = task["spin_down_ticks"], task["stable_zero_support_ticks"]
    assert contact + stop + stable == end
    heading(85.0, "c", "Contact and support clock")
    left, right, y = 6, 85, 99
    zero = left + (right - left) * stop / (end - contact)
    for a, b, desc in [
        (left, zero, f"Spin-down\n{stop / hz:.3f} s"),
        (zero, right, f"Stable support\n{stable / hz:.3f} s"),
    ]:
        p.wire([(a, y), (b, y)], arrow=False, width=0.82)
        p.label((a + b) / 2, y - 5, desc, 8.45)
    for x in (left, zero, right):
        p.wire([(x, y - 1.2), (x, y + 1.3)], arrow=False, width=0.85)
    p.label(left, 104.6, f"Latest contact\n{contact / hz:.3f} s", 8.35, ha="left")
    p.label(right, 104.6, f"Deadline\n{end / hz:g} s", 8.35, ha="right")

    p.label(97, 85.0, r"$\mathbf{(d)}$  Shared-prefix branching (E2c)", 10.4, ha="left")
    p.wire([(100, 99), (121, 99)], arrow=False)
    p.label(109, 96, "Shared prefix", 8.5)
    p.dot(121, 99, 2.8)
    p.label(121, 103.2, r"$t_B$", 9.2)
    for target_y, motion in [(93.5, "Nominal"), (104.4, "Slowdown")]:
        p.wire([(121, 99), (126, target_y), (132, target_y)], head=1.5)
        p.label(134, target_y, motion + "    " + P["C"] + "  /  " + P["V"], 8.75, ha="left")
    p.validate()
    bottom_mm = 111.0
    crop = Bbox.from_bounds(0, (diagram.H - bottom_mm) / 25.4, WIDTH, bottom_mm / 25.4)
    save(p.fig, out, 1, crop=crop)


def decoupling(out, contract):
    metrics = json.loads((BASELINE / "results/metrics.json").read_text(encoding="utf-8"))
    manifest = archived("trace_manifest.json")
    hist, order = metrics["R88"], metrics["R91"]
    history_loss = hist["prediction"]["loss"]
    order_loss = order["prediction"]["loss"]
    history_effect = hist["panels"]["NOMINAL"]["full_minus_fixed_drop"]
    nominal = order["panels"]["NOMINAL"]
    comparisons = [
        ("Full history (E1a)", history_loss["B"], history_loss["A"], history_effect),
        (
            "Add acceleration (E1b)",
            order_loss["MATCHED_STATE_CV_PREVIEW"],
            order_loss["MATCHED_STATE_CA_PREVIEW"],
            nominal["C_minus_V"],
        ),
        (
            "Harmonic preview (E1b)",
            order_loss["MATCHED_STATE_CA_PREVIEW"],
            order_loss["HARMONIC_PREVIEW"],
            nominal["H_minus_C"],
        ),
    ]
    categories = [label for label, _, _, _ in comparisons]
    reductions = [100 * (1 - after / before) for _, before, after, _ in comparisons]
    gains = [100 * row["mean"] for _, _, _, row in comparisons]
    np.testing.assert_allclose(
        [reductions[0], reductions[-1]],
        [100 * r["prediction"]["relative_loss_reduction"] for r in (hist, order)],
    )
    assert hist["prediction"]["horizon_ticks"] == order["prediction"]["horizon_ticks"]
    horizon = hist["prediction"]["horizon_ticks"] / contract["rates_Hz"]["physics"]
    fig = canvas(4.35)
    panel(fig, 0.008, 0.981, "a", "Forecast improvement and completion on nominal motion")
    for i, (box, vals, axis_name) in enumerate(
        [
            ([0.200, 0.647, 0.290, 0.240], reductions, f"{horizon:.2f} s loss reduction (%)"),
            ([0.637, 0.647, 0.290, 0.240], gains, "Completion change (pp)"),
        ]
    ):
        ax = fig.add_axes(box)
        frame(ax, "x")
        ax.set(xlim=(-3, 103), xticks=[0, 25, 50, 75, 100], ylim=(2.61, -0.52), xlabel=axis_name)
        ax.set_yticks(range(len(categories)), categories if i == 0 else [])
        ax.tick_params(axis="y", length=0)
        for y, val in enumerate(vals):
            ax.hlines(y, 0, val, color=INK, lw=1.7)
            ax.plot(val, y, "o", color=INK, ms=5)
            ax.annotate(
                f"{val:.1f}",
                (val, y),
                xytext=(-6 if val > 88 else 6, 7 if val > 88 else 0),
                textcoords="offset points",
                ha="right" if val > 88 else "left",
                va="bottom" if val > 88 else "center",
                fontsize=8.2,
            )

    panel(fig, 0.008, 0.499, "b", "Completion after a post-descent switch")
    panel(fig, 0.515, 0.499, "c", "Failure modes in E1, E2a–E2b, and E5")
    ax = fig.add_axes([0.135, 0.160, 0.312, 0.226])
    frame(ax, "x")
    stages = metrics["R109"]["panels"]
    ax.axvline(0, color=MUTED, lw=0.85)
    for i, regime in enumerate(["NOMINAL", "LOW"]):
        for model, dy in [("C", -0.105), ("V", 0.105)]:
            row = stages[regime][model + "_pre"]
            val = 100 * row["mean"]
            lo, hi = baseline.paired_bootstrap_ci(row)
            ax.hlines(i + dy, lo, hi, color=COLORS[model], lw=1.2)
            ax.vlines([lo, hi], i + dy - 0.051, i + dy + 0.051, color=COLORS[model], lw=1.0)
            ax.plot(val, i + dy, marker=MARKERS[model], ms=5.1, color=COLORS[model])
    ax.set(
        xlim=(-63, 55),
        xticks=[-50, -25, 0, 25, 50],
        ylim=(1.4, -0.4),
        yticks=[0, 1],
        yticklabels=["Nominal", "Low freq."],
        xlabel="Completion change (pp)",
    )
    ax.tick_params(axis="y", length=0)
    ax.legend(
        handles=[
            Line2D(
                [], [], ls="", marker=MARKERS[m], color=COLORS[m], ms=4.5, label=P[m] + " approach"
            )
            for m in "CV"
        ],
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.49, -0.37),
        ncol=2,
        handlelength=0.8,
        handletextpad=0.3,
        columnspacing=1.2,
        fontsize=8.0,
    )
    failures = Counter(
        r["expected_score"]["failure"] for r in manifest if not r["expected_score"]["success"]
    )
    names = {"F2": "Interrupted descent", "F5": "Late contact", "F3": "Other no contact"}
    assert set(failures) == set(names) and len(manifest) == sum(metrics["denominators"].values())
    ax = fig.add_axes([0.730, 0.160, 0.220, 0.226])
    frame(ax, "x")
    ys = np.arange(len(names))
    counts = [failures[k] for k in names]
    ax.barh(ys, counts, height=0.47, color=["#505D63", "#849095", "#ADB5B8"])
    ax.set(
        yticks=ys,
        yticklabels=[f"{k}  {label}" for k, label in names.items()],
        ylim=(2.55, -0.55),
        xticks=[0, 200, 400],
        xlim=(0, max(counts) * 1.18),
        xlabel="Incomplete flights",
    )
    ax.tick_params(axis="y", length=0)
    for y, count in zip(ys, counts):
        ax.annotate(
            str(count),
            (count, y),
            xytext=(3.5, 0),
            textcoords="offset points",
            va="center",
            size=8.1,
        )
    save(fig, out, 2)


def horizontal_interval(ax, y, row, color, marker="o"):
    mean, lo, hi = [float(row[k]) for k in ("mean_pp", "lower_pp", "upper_pp")]
    assert lo <= mean <= hi
    ax.errorbar(
        mean,
        y,
        xerr=[[mean - lo], [hi - mean]],
        fmt=marker,
        ms=5.1,
        color=color,
        ecolor=color,
        elinewidth=1.35,
        capsize=2.5,
        capthick=0.9,
    )


def channels(out, contract):
    estimates = {r["effect"]: r for r in rows("r02_contrasts.csv")}
    endpoints = {
        (r["cohort"], r["arm"]): r
        for r in rows("r03_arm_endpoints.csv")
        if r["population"] == "all"
    }
    fig = canvas(2.90)
    panel(fig, 0.008, 0.978, "a", "MPC reference channels")
    panel(fig, 0.516, 0.978, "b", "From qualified contact to completed support")
    ax = fig.add_axes([0.193, 0.214, 0.278, 0.597])
    frame(ax, "x")
    labels = [
        ("I_full", r"Full interaction  $\Delta$"),
        ("I_p", r"Position  $\Delta P$"),
        ("I_v", r"Velocity  $\Delta V$"),
        ("I_joint", r"Coupling  $\Delta J$"),
        ("I_v_minus_p", r"Difference  $\Delta V-\Delta P$"),
    ]
    for y, (key, _) in enumerate(labels):
        horizontal_interval(
            ax,
            y,
            estimates[key],
            INK if key == "I_v_minus_p" else "#596C78",
            marker="D" if key == "I_v_minus_p" else "o",
        )
    ax.axvline(0, color=MUTED, lw=0.8)
    ax.set(
        yticks=range(len(labels)),
        yticklabels=[v for _, v in labels],
        ylim=(4.55, -0.55),
        xticks=[-40, -20, 0, 20, 40],
        xlim=(-42, 42),
        xlabel="Change across motion regimes (pp)",
    )
    ax.tick_params(axis="y", length=0)
    for j, (cohort, label_name) in enumerate([("C3", "E2c"), ("R02", "E3")]):
        ax = fig.add_axes([0.591 + j * 0.205, 0.214, 0.165, 0.525])
        frame(ax, "y")
        for key in "CV":
            row = endpoints[cohort, "L" + key]
            n = int(row["n"])
            q, late, y, other = [int(row[k]) for k in ("Q", "L", "Y", "R_other")]
            assert q - late == y and other == 0
            ax.plot(
                [0, 1],
                100 * np.array([q, y]) / n,
                marker=MARKERS[key],
                ms=5.3,
                color=COLORS[key],
                lw=1.6,
            )
        ax.set(
            xlim=(-0.23, 1.23),
            xticks=[0, 1],
            xticklabels=["Contact", "Support"],
            ylim=(30, 80),
            yticks=[30, 40, 50, 60, 70, 80],
            title=label_name,
        )
        ax.title.set_fontsize(9.2)
        ax.tick_params(axis="x", length=0)
        if j == 0:
            ax.set_ylabel("Flights (%)")
        else:
            ax.tick_params(axis="y", labelleft=False)
    legend(fig, policy_handles("CV"), 0.776, 0.071, 2)
    save(fig, out, 4)


def sensitivity(out, contract):
    settings = ["Reference20", "S1", "S2", "S3", "S4", "S5", "S6"]
    # Use the publication's frozen S6 table for setting names and order.
    table = (ROOT / "Supplement/Supplement.tex").read_text(encoding="utf-8")
    labels = re.findall(
        r"^(Reference[^&\n]*|Position [\d.]+ m|Deadline \d+ s|Recovery [\d.]+ m)\s*&\s*\d+\s*&\s*\d+",
        table,
        re.MULTILINE,
    )
    labels = [v.strip() for v in labels]
    assert len(labels) == len(settings), labels
    delta = {r["cohort"]: r for r in rows("cohort_effects.csv") if r["effect"] == "Delta"}
    gamma = {r["setting"]: r for r in rows("sensitivity_paired_change.csv")}
    fig = canvas(3.28)
    panel(fig, 0.008, 0.978, "a", "Motion-by-preview interaction")
    panel(fig, 0.557, 0.978, "b", "Paired change from reference")
    for j in (0, 1):
        ax = fig.add_axes([[0.210, 0.574][j], 0.175, [0.287, 0.385][j], 0.69])
        frame(ax, "x")
        ax.axvline(0, color=MUTED, lw=0.83)
        for y, setting in enumerate(settings):
            if j and setting == "Reference20":
                continue  # Its paired change is zero by definition, with no interval to estimate.
            row = delta[setting] if j == 0 else gamma[setting]
            horizontal_interval(
                ax,
                y,
                row,
                INK if setting == "S3" else "#536773",
                marker="D" if setting == "S3" else "o",
            )
        for sep in [0.5, 2.5, 4.5]:
            ax.axhline(sep, color=GRID, lw=0.50)
        ax.set_ylim(6.6, -0.6)
        ax.set_yticks(range(7), labels if j == 0 else [])
        ax.tick_params(axis="y", length=0)
        if j == 0:
            ax.set(xlim=(-12, 68), xticks=[0, 20, 40, 60], xlabel=r"Interaction $\Delta$ (pp)")
        else:
            ax.set(
                xlim=(-53, 35), xticks=[-40, -20, 0, 20], xlabel=r"Paired difference $\Gamma$ (pp)"
            )
    save(fig, out, 5)


def diagnostic(out, contract):
    data = archived("figure3_factual_losses_and_opportunities.json")
    predictions, tasks = data["prediction"], data["tasks"]
    examples = sorted(data["opportunities"], key=lambda r: (r["base"], r["contract"]))
    hz = contract["rates_Hz"]["physics"]
    cutoff = contract["task"]["latest_tick"] / hz
    fig = canvas(4.76)
    panel(fig, 0.008, 0.98, "a", "Forecast loss on fixed inputs")
    panel(fig, 0.518, 0.98, "b", "Landing outcomes by policy")
    ax = fig.add_axes([0.098, 0.605, 0.345, 0.262])
    frame(ax, "y")
    ticks = sorted(map(int, predictions["LC"]))
    horizons = np.array(ticks) / hz
    for source, ls in [("NC", "--"), ("LC", "-")]:
        assert sorted(map(int, predictions[source])) == ticks
        for key in "CVK":
            values = [
                predictions[source][str(t)]["model_metrics"][key]["normalized"] for t in ticks
            ]
            ax.plot(
                horizons,
                values,
                ls=ls,
                color=COLORS[key],
                marker=MARKERS[key],
                lw=1.25,
                ms=4.2,
                mfc="white" if source == "NC" else COLORS[key],
                mew=0.8,
            )
    ax.set(
        yscale="log",
        xticks=horizons,
        xticklabels=[f"{v:.3f}" for v in horizons],
        xlabel="Forecast horizon (s)",
        ylabel=r"Normalized loss $\mathcal{L}_{\mathrm{fix}}$",
    )
    ax.yaxis.set_minor_locator(NullLocator())
    # Direct labels identify the prediction curves before the reader reaches panel (c).
    for key, shift in [("V", 2.5), ("C", -2.5), ("K", 0)]:
        last = [
            predictions[source][str(ticks[-1])]["model_metrics"][key]["normalized"]
            for source in ("NC", "LC")
        ]
        ax.annotate(
            P[key],
            xy=(1.0, np.sqrt(last[0] * last[1])),
            xycoords=("axes fraction", "data"),
            xytext=(2.5, shift),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=8.4,
            color=COLORS[key],
            annotation_clip=False,
        )
    legend(
        fig,
        [
            Line2D([], [], color=INK, ls=ls, lw=1.15, label=s)
            for ls, s in [("--", "Nominal"), ("-", "Slowdown")]
        ],
        0.274,
        0.910,
        2,
        8.1,
    )
    ax = fig.add_axes([0.578, 0.605, 0.382, 0.262])
    frame(ax, "y")
    outcome_fields = ["timely", "late_qualifying", "no_contact"]
    fills = ["#526771", "#F1E5D8", "#DBDFDF"]
    edge = ["#526771", "#9A7D63", "#B4BCBE"]
    outcome_names = ["Complete", "Late", "No contact"]
    families = ["N", "L"]
    positions = [0, 1, 2, 3.6, 4.6, 5.6]
    n = tasks["NC"]["n"]
    for i, (regime, model) in enumerate((r, k) for r in families for k in "CVK"):
        row = tasks[regime + model]
        assert (
            row["n"] == n
            and sum(row[f] for f in outcome_fields) == n
            and row["timely"] == row["success"]
        )
        bottom = 0
        for k, field in enumerate(outcome_fields):
            ax.bar(
                positions[i],
                row[field],
                0.67,
                bottom=bottom,
                color=fills[k],
                edgecolor=edge[k],
                lw=0.55,
                hatch="////" if k == 1 else "",
            )
            bottom += row[field]
    ax.set(
        xlim=(-0.55, 6.15),
        ylim=(0, n + 0.6),
        yticks=np.arange(0, n + 1, 5),
        xticks=positions,
        xticklabels=[P[m] for m in "CVKCVK"],
        ylabel="Flights",
    )
    ax.tick_params(axis="x", length=0)
    for x, regime in [(1, "Nominal"), (4.6, "Slowdown")]:
        ax.text(
            x, -0.225, regime, transform=ax.get_xaxis_transform(), ha="center", va="top", size=8.3
        )
    legend(
        fig,
        [
            Patch(
                facecolor=fills[k],
                edgecolor=edge[k],
                linewidth=0.55,
                hatch="////" if k == 1 else "",
                label=s,
            )
            for k, s in enumerate(outcome_names)
        ],
        0.772,
        0.910,
        3,
        8.1,
    )

    panel(fig, 0.008, 0.473, "c", "Qualified touchdown in five slowdown blocks (E5)")
    legend(fig, policy_handles("CVK"), 0.493, 0.411, 3, 8.35)
    ax = fig.add_axes([0.141, 0.138, 0.665, 0.223])
    frame(ax, "x")
    missing = fig.add_axes([0.855, 0.138, 0.103, 0.223], sharey=ax)
    missing.set(xlim=(-1, 1), xticks=[])
    missing.tick_params(axis="y", left=False, labelleft=False)
    missing.spines[:].set_visible(False)
    missing.set_title("No contact", fontsize=8.25, color=MUTED, pad=4)
    ax.set_yticks(
        np.arange(len(examples)), [f"S-{r['base'] % 100:02d} {r['contract']}" for r in examples]
    )
    ax.set_ylim(len(examples) - 0.50, -0.50)
    ax.set_xlabel("Mission time at qualified touchdown (s)")
    ax.set_xlim(9.96, 11.82)
    ax.set_xticks([10, 10.5, 11, 11.5])
    ax.tick_params(axis="y", length=0)
    ax.axvline(cutoff, color=ALERT, ls=(0, (4, 2.2)), lw=1)
    ax.text(
        cutoff,
        1.055,
        f"{cutoff:.3f} s",
        transform=ax.get_xaxis_transform(),
        va="bottom",
        ha="center",
        color=ALERT,
        size=8.0,
    )
    for i, row in enumerate(examples):
        arms = row["actual"]
        assert not arms["LC"]["score"]["success"] and arms["LV"]["score"]["success"]
        if i < len(examples) - 1:
            for surface in [ax, missing]:
                surface.axhline(i + 0.5, color=GRID, lw=0.55, zorder=0)
        for k, offset in [("C", -0.32), ("V", 0), ("K", 0.32)]:
            score = arms["L" + k]["score"]
            tick = score["contact_tick"]
            if tick is None:
                assert score["failure"] == "F2"
                pos, where = 0, missing
            else:
                assert score["qualifying_contact"] and (tick / hz <= cutoff) == score["success"]
                pos, where = tick / hz, ax
                assert ax.get_xlim()[0] < pos < ax.get_xlim()[1]
            where.plot(
                pos,
                i + offset,
                ls="",
                marker=MARKERS[k],
                color=COLORS[k],
                ms=3.9,
                markeredgewidth=0.55,
                markeredgecolor=COLORS[k],
            )
    save(fig, out, 6)


def position_gate_traces(out, contract):
    data = archived("figure3_111204_native_trace.json")
    witnesses = archived("guard_witnesses.json")
    hz, rate = contract["rates_Hz"]["physics"], contract["rates_Hz"]["outer"]
    stride, remainder = divmod(hz, rate)
    assert remainder == 0
    gate = contract["eligibility"]["position_plus_two_sigma_m"]
    native = data["traces"]
    raw = {}
    for entry in data["manifest"]:
        path = BASELINE / "data/examples" / Path(entry["path"]).name
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Trace checksum mismatch for {path.name}")
        key = f"{entry['contract']}_{entry['arm'][-1]}"
        with np.load(path, allow_pickle=False) as file:
            raw[key] = file["outer"]
        np.testing.assert_array_equal(raw[key][:, 0], native[key]["outer_tick"])
    assert len(raw) == len(native) == 6
    fig = canvas(3.09)
    axes = []
    ordinate = []
    for j, schedule in enumerate(["LL", "EE"]):
        axis = fig.add_axes([[0.106, 0.594][j], 0.192, 0.368, 0.550])
        axes.append(axis)
        frame(axis, "y")
        outer = {key: raw[f"{schedule}_{key}"] for key in "CVK"}
        event = witnesses[schedule]["events_loss_C"][0]["exit_tick"]
        ca_trace = native[f"{schedule}_C"]
        mode = np.asarray(ca_trace["mode"])
        ticks = np.asarray(ca_trace["outer_tick"])
        exits = ticks[1:][(mode[:-1] == 1) & (mode[1:] == 2) & (ticks[1:] >= ca_trace["tB"])]
        assert len(exits) and exits[0] == event
        values = baseline.verified_guard_rows(witnesses[schedule], outer, event)
        assert all(v[1] <= contract["eligibility"]["speed_m_s"] for v in values.values())
        selected = np.arange(-5, 2) * stride + event
        panel(fig, [0.008, 0.505][j], 0.978, "ab"[j], f"{schedule} outage schedule")
        axis.axhline(gate, color=ALERT, lw=1.05, ls=(0, (4, 2.3)))
        axis.axvline(0, color=MUTED, lw=0.85, ls=":")
        axis.text(
            0,
            1.035,
            f"Exit at {event / hz:.3f} s",
            transform=axis.get_xaxis_transform(),
            color=MUTED,
            ha="center",
            va="bottom",
            size=8.0,
        )
        for key, arr in outer.items():
            section = arr[np.isin(arr[:, 0], selected)]
            np.testing.assert_array_equal(section[:, 0], selected)
            relative = (section[:, 0] - event) / hz
            ordinate.extend(section[:, 12])
            axis.plot(
                relative,
                section[:, 12],
                lw=1.4,
                marker=MARKERS[key],
                ms=4.5,
                color=COLORS[key],
                mec="white",
                mew=0.42,
            )
        axis.set(xlim=(-0.45, 0.12), xticks=[-0.4, -0.2, 0, 0.1])
        if j == 0:
            axis.set_ylabel(r"$\|\hat p_r\|_2+2\sigma$  (m)")
        else:
            axis.tick_params(axis="y", labelleft=False)
    # Identical linear axes make the threshold crossings comparable across schedules.
    step = 0.05
    low = step * np.floor(min(ordinate) / step)
    high = step * np.ceil(max(ordinate) / step)
    for ax in axes:
        ax.set(yticks=np.arange(low, high + step / 2, step), ylim=(low - 0.006, high + 0.006))
    legend(
        fig,
        policy_handles("CVK")
        + [Line2D([], [], lw=1.05, color=ALERT, ls="--", label=f"Position gate ({gate:.2f} m)")],
        0.51,
        0.85,
        4,
        8.7,
    )
    fig.text(0.535, 0.054, "Time from " + P["C"] + " descent exit (s)", ha="center", fontsize=9)
    save(fig, out, 7)


def motion_interaction(out, contract):
    effects = {(r["cohort"], r["effect"]): r for r in rows("cohort_effects.csv")}
    counts = {(r["cohort"], r["arm"]): r for r in rows("arm_counts.csv")}
    r02 = next(r for r in rows("r02_contrasts.csv") if r["effect"] == "I_full")

    def fmt_num(v):
        return f"{float(v):.2f}".rstrip("0").rstrip(".").replace("-", "\u2212")

    def fmt_iv(r):
        return fmt_num(r["mean_pp"]) + " [" + fmt_num(r["lower_pp"]) + ", " + fmt_num(r["upper_pp"]) + "]"

    def draw_forest(fig, box, row_list, ylabs, xlim, ticks, printing, highlight):
        x, y, w, h = box
        ax = baseline.axes(fig, x, y, w, h)
        baseline.style(ax, "x")
        ax.spines["left"].set_visible(False)
        ax.set(
            xlim=xlim,
            ylim=(len(row_list) - 0.5, -0.5),
            yticks=range(len(row_list)),
            yticklabels=ylabs,
            xticks=ticks,
        )
        ax.tick_params(axis="y", length=0, labelsize=7.55)
        ax.tick_params(axis="x", labelsize=7.1)
        ax.axvline(0, ls=(0, (3, 2)), color="#868f93", lw=0.78, zorder=1)
        for i, r in enumerate(row_list):
            m, lo, hi = [float(r[k]) for k in ("mean_pp", "lower_pp", "upper_pp")]
            col = "#263e4b" if i in highlight else "#68777e"
            ax.errorbar(
                m,
                i,
                xerr=[[m - lo], [hi - m]],
                fmt="D" if i in highlight else "o",
                mfc=col if i in highlight else "white",
                mec=col,
                ms=4.7,
                lw=1.14,
                capsize=2.5,
                color=col,
            )
            ax.text(
                printing,
                i,
                fmt_iv(r),
                va="center",
                ha="left",
                size=7.4,
                transform=ax.get_yaxis_transform(),
                clip_on=False,
            )
        ax.set_xlabel("Percentage points", fontsize=7.8)
        return ax

    fig = baseline.figure(4.92)
    baseline.title(fig, 0.12, 0.11, "a", "E2c completion after a shared descent history")
    baseline.label(
        fig, 7.15, 0.15, "40 scenarios   \u00b7   80 blocks   \u00b7   4 flights per block", ha="right", size=7.5, color=MUTED
    )
    ax = baseline.axes(fig, 0.79, 0.68, 6.05, 1.53)
    baseline.style(ax, "y")
    ax.set(ylim=(0, 78), xlim=(-0.68, 3.68), yticks=[0, 20, 40, 60], ylabel="Completed flights (%)")
    xx = [0, 0.78, 2.13, 2.91]
    ax.set_xticks(xx, [P[a] for a in "CVCV"])
    for x, a in zip(xx, ["NC", "NV", "LC", "LV"]):
        r = counts["C3", a]
        pct = float(r["percentage"])
        baseline.completion_bar(ax, x, pct, a[-1], 0.52)
        ax.text(x, pct + 2.2, f"{r['completed']}/{r['assigned']}  ({pct:.2f}%)", ha="center", va="bottom", fontsize=8)
    ax.axvline(1.46, color=GRID, lw=0.7)
    for x, s in [(0.39, "Nominal motion"), (2.52, "Phase slowdown")]:
        ax.text(x, 78, s, va="bottom", ha="center", fontsize=8.4, fontweight="bold")
    baseline.divider(fig, 0.12, 7.14, 2.65)
    baseline.title(fig, 0.12, 2.82, "b", "E2c paired completion effects")
    baseline.title(fig, 3.91, 2.82, "c", "Interaction across studies")
    draw_forest(
        fig,
        (0.98, 3.27, 1.39, 0.88),
        [effects["C3", e] for e in ["delta_N", "delta_T", "Delta"]],
        [r"Nominal  $\delta_N$", r"Slowdown  $\delta_T$", r"Interaction  $\Delta$"],
        (-45, 55),
        [-40, 0, 40],
        1.07,
        {2},
    )
    rowlabels = ["E2a  (10)", "E2b  (10)", "E2c  (40)", "E3  (20)"]
    draw_forest(
        fig,
        (4.75, 3.20, 1.27, 1.20),
        [effects[g, "Delta"] for g in ("C1", "C2", "C3")] + [r02],
        rowlabels,
        (-5, 80),
        [0, 35, 70],
        1.06,
        {2},
    )
    save(fig, out, 3)


PLOTS = {
    1: architecture,
    2: decoupling,
    3: motion_interaction,
    4: channels,
    5: sensitivity,
    6: diagnostic,
    7: position_gate_traces,
}


def render(output, numbers):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    contract = archived("figure1_contract.json")
    for number in numbers:
        PLOTS[number](output, contract)
        print(f"Figure {number}: {FILES[number]}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "figures")
    parser.add_argument(
        "--figures",
        nargs="+",
        type=int,
        choices=sorted(PLOTS),
        default=sorted(PLOTS),
        help="Render these manuscript figure numbers (default: 1 through 7).",
    )
    args = parser.parse_args()
    render(args.output, args.figures)

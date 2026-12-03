"""Render the five manuscript figures from the frozen moving-deck landing archive.

Run with Moving-Platform-Landing-Repro/.venv/Scripts/python.exe from any directory.
An optional list of figure numbers selects individual figures for regeneration.
"""

import argparse
import csv
import hashlib
import json
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import matplotlib as mpl

mpl.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Ellipse, FancyArrowPatch, Polygon, Rectangle
from matplotlib.ticker import NullLocator
from PIL import Image


REPRO = Path(__file__).resolve().parents[1]
ARCHIVE = REPRO / "data" / "archived"
OUTPUT = REPRO / "figures"
WIDTH = 7.30  # Inches, matched to the full-width MDPI figure environment.
DPI = 600

INK = "#222629"
MUTED = "#51595D"
RULE = "#ABB0B2"
GRID = "#E6E7E6"
ALERT = "#A53942"
COLOR = {"C": "#2E4A62", "V": "#B85A2A", "K": "#1B7F79", "H": "#5E4FA2"}
MARKER = {"C": "s", "V": "^", "K": "D", "H": "o"}
P = {k: rf"$\mathcal{{P}}_{{\mathrm{{{name}}}}}$"
     for k, name in {"C": "CA", "V": "CV", "K": "K", "H": "H"}.items()}
M = {k: rf"$\mathcal{{M}}_{{\mathrm{{{k}}}}}$"
     for k in ("nom", "low", "trans", "const", "high")}
MARGIN = r"$\|\hat{p}_r\|+2\sigma$"
SPEED = r"$\|\hat{v}_r\|$"
COHORT = {"R110": "#31434D", "R111": "#815E50"}
FILENAMES = [
    "fig1_architecture", "fig2_decoupling_and_taxonomy", "fig3_motion_interaction",
    "fig4_diagnostic_repair", "fig5_microscopic_dissection",
]

mpl.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
    "font.size": 8, "mathtext.fontset": "stix",
    "axes.labelsize": 8, "axes.labelcolor": INK, "axes.edgecolor": RULE,
    "axes.linewidth": .65, "axes.unicode_minus": True, "text.color": INK,
    "xtick.labelsize": 7.4, "ytick.labelsize": 7.4,
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.major.size": 2.3,
    "ytick.major.size": 2.3, "xtick.major.width": .65, "ytick.major.width": .65,
    "lines.solid_capstyle": "round", "lines.dash_capstyle": "butt",
    "axes.axisbelow": True, "path.simplify": False,
    "pdf.fonttype": 42, "svg.fonttype": "path", "svg.hashsalt": "mdpi-drones-moving-platform",
    "figure.facecolor": "white", "savefig.facecolor": "white",
})


def read_json(path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def archive(name):
    return read_json(ARCHIVE / name)


def number(value, digits=1, signed=False):
    """Decimal half-up at the display boundary, including 6.25% and −31.25 pp."""
    rounded = Decimal(str(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return format(rounded, f"{'+' if signed and rounded else ''}.{digits}f").replace("-", "−")


def seconds(tick, hz, digits=3):
    return number(Decimal(int(tick)) / Decimal(int(hz)), digits)


def percent(count, n, digits=1):
    return number(Decimal(int(count)) * 100 / Decimal(int(n)), digits) + "%"


def figure(height):
    return plt.figure(figsize=(WIDTH, height))


def axes(fig, left, top, width, height):
    """Place axes in print inches measured from the upper left of the artwork."""
    fw, fh = fig.get_size_inches()
    return fig.add_axes([left / fw, 1 - (top + height) / fh, width / fw, height / fh])


def drawing(fig, left, top, width, height):
    ax = axes(fig, left, top, width, height)
    ax.set(xlim=(0, width), ylim=(height, 0))
    ax.set_axis_off()
    return ax


def label(fig, x, y, value, *, size=8, color=INK, bold=False, **options):
    fw, fh = fig.get_size_inches()
    return fig.text(x / fw, 1 - y / fh, value, fontsize=size, color=color,
                    fontweight="bold" if bold else "normal", va="top", **options)


def title(fig, x, y, letter, value):
    label(fig, x, y, f"({letter})", bold=True, size=10, fontfamily="STIXGeneral")
    label(fig, x + .25, y, value, size=10, fontfamily="STIXGeneral")


def divider(fig, x1, x2, y):
    fw, fh = fig.get_size_inches()
    fig.add_artist(Line2D([x1 / fw, x2 / fw], [1 - y / fh] * 2,
                          color=GRID, lw=.42, transform=fig.transFigure))


def style(ax, grid="y"):
    ax.spines[["top", "right"]].set_visible(False)
    if grid:
        ax.grid(axis=grid, which="major", color=GRID, lw=.40)
    ax.tick_params(pad=3)


def key(ax, handles, ncol, size=7.5, loc="center left"):
    ax.legend(handles=handles, loc=loc, frameon=False, ncol=ncol, fontsize=size,
              borderaxespad=0, borderpad=0, handlelength=1.6, handletextpad=.40,
              columnspacing=1.1, labelspacing=.30)


def policy_key(models, markers=False):
    return [Line2D([], [], color=COLOR[m], lw=1.7, marker=MARKER[m] if markers else None,
                   ms=3.2, label=P[m]) for m in models]


def completion_bar(ax, x, value, model, width):
    """A colored edge identifies the policy and a sparse fill leaves labels legible."""
    edge = COLOR[model]
    fill = .20 * np.array(mpl.colors.to_rgb(edge)) + .80
    ax.bar(x, value, width, facecolor=fill, edgecolor=edge, linewidth=.55, zorder=2)
    ax.hlines(value, x-width/2, x+width/2, color=edge, linewidth=1.65, zorder=3)


def arrow(ax, start, end, color=MUTED, size=6.6, lw=.85):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=size,
                                 color=color, lw=lw, shrinkA=0, shrinkB=0))


def diagram_text(ax, x, y, text, size=7.5, *, color=INK, bold=False, **kw):
    ax.text(x, y, text, ha=kw.pop("ha", "center"), va=kw.pop("va", "center"),
            fontsize=size, color=color, fontweight="bold" if bold else "normal", **kw)


def save(fig, index):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    stem = OUTPUT / FILENAMES[index - 1]
    fig.set_dpi(DPI)
    fig.canvas.draw()
    # Opaque RGB avoids a redundant full-page alpha mask in the compiled PDF.
    Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:, :, :3]).save(
        stem.with_suffix(".png"), dpi=(DPI, DPI), compress_level=8)
    fig.savefig(stem.with_suffix(".svg"), metadata={"Date": None})
    fig.savefig(stem.with_suffix(".pdf"), metadata={"CreationDate": None, "ModDate": None})
    plt.close(fig)
    print(f"Rendered {stem.name} (600 dpi RGB, SVG and vector PDF)")


def plant(ax, rates):
    # Orthographic schematic only. Box dimensions and rail direction are the
    # exact experimental design labels requested in the manuscript specification.
    diagram_text(ax, .78, .10, f"CF2X + deck · {rates['physics']} Hz", 8, bold=True)
    ax.plot([.71,.71], [.34,.55], color=RULE, lw=.55, ls=(0,(2,2)), zorder=0)
    for dx, dy in ((-.23, -.065), (.23, -.065), (-.23, .065), (.23, .065)):
        x, y = .71 + dx, .38 + dy
        ax.plot([.71, x, x], [.39, y+.017, y-.010], lw=1.2, color=INK)
        ax.add_patch(Ellipse((x, y-.012), .25, .052, facecolor="white", edgecolor=INK, lw=.66))
    ax.add_patch(Ellipse((.71, .392), .16, .079, facecolor="#676F72", edgecolor=INK, lw=.65))
    ax.add_patch(Polygon([[.35, .555], [.49, .50], [1.12, .50], [.98, .555]],
                         closed=True, facecolor="#C7D6DA", edgecolor=MUTED, lw=.8))
    ax.add_patch(Polygon([[.35, .555], [.98, .555], [.98, .596], [.35, .596]],
                         closed=True, facecolor="#839BA6", edgecolor=MUTED, lw=.7))
    ax.plot([.25, 1.04], [.64, .64], lw=.8, color=MUTED)
    for x in np.arange(.34,1.05,.13):
        ax.plot([x-.035,x], [.680,.644], color=RULE, lw=.55)
    arrow(ax, (.25,.64), (.25,.31), size=4.7, lw=.6)
    diagram_text(ax, .22, .26, r"$z$", 7.3)
    arrow(ax, (1.00, .64), (1.30, .64), size=6)
    diagram_text(ax, 1.42, .64, r"$+x$", 8)
    diagram_text(ax, .78, .80, "0.50 × 0.50 × 0.05 m", 7.4)
    diagram_text(ax, .78, .95, "Deck top  0.25 m", 7.2, color=MUTED)


def architecture(contract):
    rates = contract["rates_Hz"]
    hz = rates["physics"]
    gate, ref, clock = (contract[k] for k in ("eligibility", "reference", "task"))
    nodes = contract["MPC_nodes"]
    end, latest = clock["final_tick"], clock["latest_tick"]
    spin, support = clock["spin_down_ticks"], clock["stable_zero_support_ticks"]
    zero = latest + spin
    assert zero + support == end and contract["motion"]["rail_axis"] == [1, 0, 0]
    fig = figure(6.43)
    title(fig, .12, .08, "a", "Closed-loop testbed")
    a = drawing(fig, .14, .34, 7.02, 1.18)
    plant(a, rates)
    # These fixed method labels (outages, MMAE bank, entry time, deck and
    # reference floor) are design annotations specified in the figure brief.
    # All measured quantities and all fields available in the contract are read.
    modules = [
        (1.69, 1.23, "Relative position", f"{rates['measurement']} Hz\n"
         + rf"$\sigma_{{\mathrm{{meas}}}}={contract['noise_per_coordinate_m']:.3f}$ m"
         + "\n2 × 1.50 s outages\nEE, EL, LE, LL"),
        (3.10, 1.16, "State estimation", "Six-model MMAE\n+ harmonic\nregression"),
        (4.45, 1.14, "Preview MPC", f"{rates['outer']} Hz\n{nodes} nodes\n"
         f"{nodes/rates['outer']:.1f} s horizon"),
        (5.78, 1.22, "Inner control", f"{rates['inner']} Hz\nPID + force\nfeedforward"),
    ]
    for left, width, name, detail in modules:
        a.add_patch(Rectangle((left, .10), width, .81, facecolor="white", edgecolor=MUTED, lw=.65))
        diagram_text(a, left + width / 2, .235, name, 8.2, bold=True)
        diagram_text(a, left + width / 2, .59, detail, 7.8, linespacing=1.14)
    for start, stop in [(1.51, 1.68)] + [
            (left + width, modules[i + 1][0] - .012)
            for i, (left, width, *_) in enumerate(modules[:-1])]:
        arrow(a, (start, .48), (stop, .48))
    a.plot([6.39, 6.39, .78], [.91, 1.107, 1.107], color=MUTED, lw=.85)
    arrow(a, (.78, 1.109), (.78, 1.027), size=5.5)
    diagram_text(a, 3.69, 1.107, "Motor commands (rpm)", 7.6, color=MUTED,
                 bbox=dict(facecolor="white", edgecolor="none", pad=2))

    divider(fig, .12, 7.16, 1.57)
    title(fig, .12, 1.66, "b", "Descent supervisor")
    b = drawing(fig, .14, 1.93, 7.02, 1.24)
    climb = ref["slope_m_s"]
    height = ref["recover_m"]
    states = [
        (.00, 1.55, "Approach / hold", "Accumulate dwell"),
        (2.55, 1.79, "Active descent", f"−{climb:.2f} m/s to 0.2625 m"),
        (5.44, 1.56, "Recovery climb", f"+{climb:.2f} m/s to {height:.2f} m"),
    ]
    for x, w, name, detail in states:
        b.add_patch(Rectangle((x, .09), w, .43, facecolor="white", edgecolor=MUTED, lw=.65))
        diagram_text(b, x + w / 2, .215, name, 8.2, bold=True)
        diagram_text(b, x + w / 2, .397, detail, 7.35)
    arrow(b, (1.55, .33), (2.54, .33))
    diagram_text(b, 2.055, .17, "Entry gate", 7.3)
    arrow(b, (4.34, .33), (5.43, .33), ALERT)
    diagram_text(b, 4.885, .14, "Breach at\none update", 7.1, color=ALERT, linespacing=1.0)
    diagram_text(b, 4.89, .43, "Reset dwell", 6.9, color=ALERT)
    b.plot([6.21, 6.21, 3.44], [.52, .655, .655], lw=.85, color=MUTED)
    arrow(b, (3.44, .656), (3.44, .53))
    diagram_text(b, 4.86, .655, "Re-enter on the same gate", 7.2, color=MUTED,
                 bbox=dict(facecolor="white", edgecolor="none", pad=1.2))
    dwell = gate["dwell_ticks"]
    diagram_text(b, .02, .888, "Entry gate", 7.8, bold=True, ha="left")
    diagram_text(b, .81, .888, r"$t\geq 3.0$ s" + f"     Continuous dwell ≥ {seconds(dwell,hz,2)} s "
                 + f"({dwell} ticks)     " + rf"$z_{{\mathrm{{ref}}}}\geq {height:.2f}$ m", 7.9, ha="left")
    diagram_text(b, .81, 1.120, MARGIN + f" ≤ {gate['position_plus_two_sigma_m']:.2f} m"
                 + "       " + SPEED + f" ≤ {gate['speed_m_s']:.2f} m/s"
                 + f"       Observation age ≤ {gate['age_s']:.2f} s", 7.9, ha="left")

    divider(fig, .12, 7.16, 3.18)
    title(fig, .12, 3.27, "c", "Latest feasible touchdown")
    c = drawing(fig, .14, 3.55, 7.02, 1.06)
    start_x, total_w = .05, 1.29
    c.plot([start_x, start_x + total_w], [.565] * 2, color=RULE, lw=3.6)
    c.plot(start_x + total_w * np.array([latest, end]) / end, [.565] * 2, color=ALERT, lw=3.6)
    diagram_text(c, .69, .33, "Full mission", 7.8, bold=True)
    diagram_text(c, start_x, .75, "0 s", 7.3, ha="left")
    diagram_text(c, start_x + total_w, .75, f"{seconds(end,hz,2)} s", 7.3, ha="right")
    arrow(c, (1.43, .565), (1.69, .565), lw=.75, size=6)
    x0, xend = 1.85, 6.88
    xzero = x0 + (xend - x0) * spin / (spin + support)
    for x, tick, name, align in ((x0, latest, "Latest contact", "left"),
                                 (xzero, zero, "First zero RPM", "left"),
                                 (xend, end, "Deadline", "right")):
        diagram_text(c, x, .075, name, 7.5, ha=align)
        diagram_text(c, x, .249, seconds(tick, hz) + " s", 8.2, ha=align, bold=True,
                     color=ALERT if tick != zero else INK)
        diagram_text(c, x, .408, f"{'Command' if tick == zero else 'Tick'} {tick:,}",
                     7.1, color=MUTED, ha=align)
        c.plot([x] * 2, [.515, .65], lw=.8, color=INK, zorder=4)
    c.add_patch(Rectangle((x0, .55), xzero-x0, .082, fc="#DBDDDB", ec=MUTED, lw=.45, hatch="////"))
    c.add_patch(Rectangle((xzero, .55), xend-xzero, .082, fc="#7B878A", ec=MUTED, lw=.45))
    diagram_text(c, x0, .755, f"Spin-down  {seconds(spin,hz)} s", 7.4, ha="left")
    diagram_text(c, x0, .935, f"{spin} cmds  {latest:,}–{zero-1:,}", 7, color=MUTED, ha="left")
    diagram_text(c, xzero+.20, .755, f"Stable support  {seconds(support,hz)} s", 7.4, ha="left")
    diagram_text(c, xzero+.20, .935, f"{support} post-step states  {zero+1:,}–{end:,}", 7, color=MUTED, ha="left")

    divider(fig, .12, 7.16, 4.61)
    title(fig, .12, 4.70, "d", "Intervention points in protocols A–D")
    label(fig, 7.15, 4.72, rf"$t_B=t_D+1/{rates['outer']}$ s", size=8.3, ha="right")
    d = drawing(fig, .14, 4.99, 7.02, 1.34)
    for center, name, prefix, instant, arms in [
        (.120, "Protocol A1", "Common observation history", r"$t_R$",
         [(-.065, "Retain full history", INK),
          (.071, r"Keep observations from $t_R-4$ s", MUTED)]),
        (.475, "Protocol A2", "Matched fit at second reacquisition", r"$t_R$",
         [(-.132, P["H"] + "   Harmonic", COLOR["H"]),
          (0, P["C"] + "   Constant acceleration", COLOR["C"]),
          (.132, P["V"] + "   Constant velocity", COLOR["V"])]),
        (.813, "Protocol B", r"Common approach policy through $t_D$", r"$t_B$",
         [(-.073, P["C"] + "   Descent with acceleration", COLOR["C"]),
          (.073, P["V"] + "   Descent with velocity", COLOR["V"])]),
        (1.158, "Protocols C / D", M["nom"] + " and " + P["C"] + r" through $t_D$", r"$t_B$",
         [(-.073, M["nom"] + "   ×   " + P["C"] + " / " + P["V"] + "   (D adds " + P["K"] + ")", INK),
          (.073, M["trans"] + "   ×   " + P["C"] + " / " + P["V"] + "   (D adds " + P["K"] + ")", INK)]),
    ]:
        diagram_text(d, .01, center, name, 8, bold=True, ha="left")
        diagram_text(d, 1.25, center-.086, prefix, 7.55, ha="left")
        d.plot([1.25, 3.81], [center+.025] * 2, lw=1, color=RULE)
        d.plot(3.81, center+.025, marker="o", ms=3.2, color=INK)
        diagram_text(d, 3.66, center+.103, instant, 7.7)
        for offset, desc, col in arms:
            y = center + offset
            d.plot([3.82, 4.10, 4.26], [center+.025, y, y], color=col, lw=.82)
            diagram_text(d, 4.33, y, desc, 7.6, ha="left", color=col)
    save(fig, 1)


def paired_bootstrap_ci(panel):
    """Exact percentile bootstrap of the scenario mean for balanced B1 blocks.

    Each scenario contributes an integer net gain over its paired schedules.
    Convolution enumerates the distribution from iid resampling of scenarios.
    There is no Monte Carlo seed or trial-level independence assumption.
    """
    values = np.asarray(list(panel["identity_values"].values()))
    n = len(values)
    per_scenario, remainder = divmod(panel["n"], n)
    assert remainder == 0 and np.isclose(values.mean(), panel["mean"])
    net = np.rint(values * per_scenario).astype(int)
    np.testing.assert_allclose(net / per_scenario, values)
    mass = np.bincount(net - net.min()) / n
    distribution = np.array([1.0])
    for _ in range(n):
        distribution = np.convolve(distribution, mass)
    quantiles = np.searchsorted(np.cumsum(distribution), [.025, .975])
    return 100 * (quantiles / n + net.min()) / per_scenario


def decoupling(contract):
    metrics = read_json(REPRO / "results" / "metrics.json")
    manifest = archive("trace_manifest.json")
    a1, a2 = metrics["R88"], metrics["R91"]
    a1_pred, a2_pred = a1["prediction"], a2["prediction"]
    hz = contract["rates_Hz"]["physics"]
    assert a1_pred["horizon_ticks"] == a2_pred["horizon_ticks"]
    history = a1["panels"]["NOMINAL"]["full_minus_fixed_drop"]
    loss_fields = ["MATCHED_STATE_CV_PREVIEW", "MATCHED_STATE_CA_PREVIEW", "HARMONIC_PREVIEW"]
    hist_loss = [a1_pred["loss"][k] for k in ("B", "A")]
    order_loss = [a2_pred["loss"][k] for k in loss_fields]
    for loss_pair, pred in [(hist_loss, a1_pred), (order_loss[-2:], a2_pred)]:
        assert np.isclose(1 - loss_pair[1] / loss_pair[0], pred["relative_loss_reduction"])

    fig = figure(5.13)
    title(fig, .12, .07, "a", "Forecast loss and landing completion")
    label(fig, 7.14, .095, "Protocol A", size=8, color=MUTED, ha="right")
    horizon = seconds(a1_pred["horizon_ticks"], hz, 2)
    label(fig, .54, .365, r"Normalized loss $\mathcal{L}_{\mathrm{A}}$" + f" at {horizon} s", size=8.15)
    label(fig, 4.05, .365, "Complete landings", size=8.15)
    a = axes(fig, .55, .70, 2.71, 1.00)
    style(a)
    a.set(yscale="log", ylim=(.0026, 1.8), xlim=(-.43, 4.95),
          yticks=[.01, .1, 1], yticklabels=["0.01", "0.1", "1"],
          xticks=[0, 1, 2.5, 3.5, 4.5],
          xticklabels=["Truncated\nhistory", "Full\nhistory", P["V"], P["C"], P["H"]])
    a.yaxis.set_minor_locator(NullLocator())
    a.axvline(1.75, color=GRID, ls=(0, (2, 3)), lw=.7)
    for x, name in [(.17, "A1  History"), (.72, "A2  Propagation")]:
        a.text(x, 1.095, name, transform=a.transAxes, ha="center", va="bottom",
               color=MUTED, fontsize=6.9)
    for xs, vals, colors, markers in [
        ([0, 1], hist_loss, [MUTED, MUTED], ["o", "o"]),
        ([2.5, 3.5, 4.5], order_loss, [COLOR[m] for m in "VCH"], [MARKER[m] for m in "VCH"]),
    ]:
        for left, right, yl, yr in zip(xs[:-1], xs[1:], vals[:-1], vals[1:]):
            a.add_patch(FancyArrowPatch((left, yl), (right, yr), arrowstyle="-|>",
                                        mutation_scale=7, lw=.85, color=RULE, shrinkA=2, shrinkB=3))
        for x, val, color, marker in zip(xs, vals, colors, markers):
            a.plot(x, val, color=color, marker=marker, ms=4.3)
            below = x == xs[-1] and len(xs) == 3
            a.annotate(number(val, 5 if x <= 1 else 4), (x, val), (-4, -3) if below else (0, 6),
                       textcoords="offset points", ha="right" if below else "center",
                       va="top" if below else "bottom", size=7.3, color=color,
                       bbox=dict(fc="white", ec="none", pad=.15))
    label(fig, .55, 2.105, f"History retention   −{number(100*a1_pred['relative_loss_reduction'])}%",
          size=7.7)
    label(fig, .55, 2.306, P["H"] + " vs. " + P["C"]
          + f"   −{number(100*a2_pred['relative_loss_reduction'])}%", size=7.7)

    b = axes(fig, 4.05, .70, 2.99, 1.00)
    style(b)
    b.set(ylim=(0, 82), xlim=(-.64, 5.92), yticks=[0, 25, 50, 75],
          yticklabels=["0%", "25%", "50%", "75%"])
    centers = []
    for start, regime in [(0, "NOMINAL"), (3.3, "LOW")]:
        comparisons = a2["panels"][regime]
        n = comparisons["H_minus_C"]["n"]
        counts = [comparisons["C_minus_V"]["success_reference"],
                  comparisons["H_minus_C"]["success_reference"],
                  comparisons["H_minus_C"]["success_candidate"]]
        for j, (model, k) in enumerate(zip("VCH", counts)):
            x = start + j
            centers.append(x)
            y = 100 * k / n
            completion_bar(b, x, y, model, .65)
            b.annotate(f"{percent(k,n)}\n{k}/{n}", (x, y), (0, 3.5), textcoords="offset points",
                       ha="center", fontsize=7.1, linespacing=1.08,
                       bbox=dict(fc="white", ec="none", pad=.2))
    b.set_xticks(centers, [P[m] for m in "VCHVCH"])
    for x, motion, frequency in [(1, "nom", "0.250 Hz"), (4.3, "low", "0.225 Hz")]:
        b.text(x, -.222, M[motion] + "  " + frequency, transform=b.get_xaxis_transform(),
               ha="center", va="top", fontsize=7.7)
    nominal = a2["panels"]["NOMINAL"]["H_minus_C"]
    label(fig, 4.05, 2.105, f"History retention   {number(100*history['mean'])} pp"
          f"  ({history['success_reference']}/{history['n']} in both)", size=7.7)
    label(fig, 4.05, 2.306, P["H"] + " vs. " + P["C"]
          + f"   {number(100*nominal['mean'],signed=True)} pp in " + M["nom"], size=7.7)

    divider(fig, .12, 7.14, 2.57)
    title(fig, .12, 2.69, "b", "Effect of switching after descent onset")
    title(fig, 3.78, 2.69, "c", "Outcomes of incomplete trials")
    label(fig, .55, 3.005, "B1 completion effect   " + P["V"] + " − " + P["C"] + " (pp)", size=8)
    stage = metrics["R109"]["panels"]
    b1 = axes(fig, .55, 3.29, 2.78, 1.00)
    style(b1)
    b1.set(xlim=(-.56, 3.70), ylim=(-73, 71), yticks=[-50, -25, 0, 25, 50],
           xticks=[0, 1, 2.15, 3.15], xticklabels=[P[m] for m in "CVCV"])
    b1.axhline(0, lw=.95, color=MUTED, zorder=1)
    for x, regime, model in [(0, "LOW", "C"), (1, "LOW", "V"),
                             (2.15, "NOMINAL", "C"), (3.15, "NOMINAL", "V")]:
        row = stage[regime][model + "_pre"]
        y = 100 * row["mean"]
        if regime == "LOW":
            low, high = paired_bootstrap_ci(row)
            b1.vlines(x, low, high, lw=1.15, color=COLOR[model])
            b1.hlines([low, high], x-.078, x+.078, lw=1.15, color=COLOR[model])
            anchor, shift, va = high, 3, "bottom"
            detail = f"[{number(low)}, {number(high)}]"
        else:
            anchor, shift, va = y, -3, "top"
            detail = f"({number(row['net'],0,signed=True)}/{row['n']})"
        b1.plot(x, y, marker=MARKER[model], ms=4.7, color=COLOR[model])
        b1.annotate(number(y, signed=True) + "\n" + detail, (x, anchor), (0, shift),
                    textcoords="offset points", ha="center", va=va, linespacing=1.06, fontsize=7.0,
                    bbox=dict(fc="white", ec="none", pad=.22))
    for x, motion in [(0.5, "low"), (2.65, "nom")]:
        b1.text(x, -.210, M[motion] + " approach policies", transform=b1.get_xaxis_transform(),
                ha="center", va="top", fontsize=7.1)
    label(fig, .18, 4.72, "Whiskers show 95% scenario-bootstrap intervals for " + M["low"] + ".", size=7.15)
    boundary = []
    for regime, motion in [("CONSTANT", "const"), ("HIGH", "high")]:
        panels = stage[regime].values()
        rates = {percent(p[k], p["n"], 0) for p in panels
                 for k in ("success_candidate", "success_reference")}
        assert len(rates) == 1
        boundary.append(M[motion] + "  " + rates.pop())
    label(fig, .18, 4.911, "Boundary completion    " + "     ".join(boundary), size=7.15)

    failures = Counter(r["expected_score"]["failure"] for r in manifest
                       if not r["expected_score"]["success"])
    assert set(failures) <= {f"F{i}" for i in range(1, 7)}
    total = sum(failures.values())
    assert len(manifest) == sum(metrics["denominators"].values())
    label(fig, 3.81, 3.005, f"{total:,} incomplete trials out of {len(manifest):,}", size=8)
    c = drawing(fig, 3.83, 3.28, 3.26, 1.63)
    colors = {"F2": "#536168", "F5": "#A6A7A0", "F3": "#DBDEDD"}
    two = failures["F2"] + failures["F5"]
    covered = two / total * 3.22
    diagram_text(c, covered/2, .05, f"F2 + F5    {two}/{total}  ({percent(two,total)})",
                 7.7, bold=True)
    c.plot([0, 0, covered, covered], [.205, .152, .152, .205], color=MUTED, lw=.72)
    left = 0
    for code, col in colors.items():
        w = failures[code] / total * 3.22
        c.add_patch(Rectangle((left, .24), w, .14, fc=col, ec="white", lw=.7))
        left += w
    names = {"F2": "Eligibility-interrupted no contact", "F5": "Late contact, truncated support",
             "F3": "Residual no contact", "F1": "Never descended",
             "F4": "Unqualified touchdown", "F6": "Severe safety event"}
    for i, (code, desc) in enumerate(names.items()):
        y = .542 + i * .186 + (.066 if i >= 3 else 0)
        if code in colors:
            c.add_patch(Rectangle((.005, y-.034), .058, .068, fc=colors[code], ec="none"))
        diagram_text(c, .13, y, code, 7.7, bold=True, ha="left")
        diagram_text(c, .41, y, desc, 7.45, ha="left")
        k = failures[code]
        diagram_text(c, 3.22, y, f"{k}  ({percent(k,total,1 if k else 0)})",
                     7.6, ha="right", color=INK if k else MUTED)
    c.plot([0, 3.22], [1.04, 1.04], color=RULE, lw=.55)
    save(fig, 2)


def motion_interaction():
    data = archive("figure2_complete_counts_and_intervals.json")
    with (ARCHIVE / "figure2_identity_values.csv").open(encoding="utf-8", newline="") as f:
        identities = list(csv.DictReader(f))
    fig = figure(4.99)
    summaries = []
    for study, cohort, letter, origin, keyname, leave in [
        ("R110", "C1", "a", .12, "Delta", "leave"),
        ("R111", "C2", "b", 3.82, "legal_interaction", "leave_one"),
    ]:
        prefix = "Primary cohort (C1)" if cohort == "C1" else "Replication cohort (C2)"
        title(fig, origin, .08, letter, prefix)
        methods = data[study]["methods"]
        stats = data[study]["statistics"]
        rows = sorted((r for r in identities if r["study"] == study),
                      key=lambda r: int(r["within_cohort_index"]))
        individual = {int(r["base"]): float(r["interaction"]) for r in rows}
        for r in rows:
            assert np.isclose(float(r["delta_L"]) - float(r["delta_N"]), float(r["interaction"]))
        assert len(individual) == len(rows)
        mean = stats["mean"][keyname]
        assert np.isclose(np.mean(list(individual.values())), mean)
        deletions = {r["omitted"]: r[keyname] for r in stats[leave]}
        assert deletions.keys() == individual.keys()
        for omitted, value in deletions.items():
            assert np.isclose(value, np.mean([v for k, v in individual.items() if k != omitted]))
        interval = 100 * np.array(stats["descriptive_intervals_95"][keyname])
        loo = 100 * np.array([min(deletions.values()), max(deletions.values())])
        summaries.append((study, cohort, rows, 100 * mean, interval, loo))

        n = methods["NC"]["n"]
        label(fig, origin+.42, .355, f"{len(rows)} scenarios, {n} paired blocks. Brackets give 95% CIs.",
              size=7.2, color=MUTED)
        ax = axes(fig, origin+.43, .64, 2.75, 1.17)
        style(ax)
        ax.set(ylim=(0, 100), xlim=(-.55, 3.03), yticks=[0, 25, 50, 75, 100])
        ax.set_ylabel("Completion (%)", labelpad=3)
        ticks = []
        xlabels = []
        for ix, (regime, motion, delta) in enumerate([("N", "nom", "N"), ("L", "trans", "L")]):
            cx = .34 + ix * 1.82
            ticks.append(cx)
            effect = stats["mean"]["delta_" + delta] * 100
            ci = 100 * np.array(stats["descriptive_intervals_95"]["delta_" + delta])
            xlabels.append(M[motion] + "\n" + rf"$\delta_{{{delta}}}$ = "
                           + number(effect, 0, signed=True) + " pp\n"
                           + f"[{number(ci[0],0)}, {number(ci[1],0)}]")
            for offset, model in [(-.34, "C"), (.34, "V")]:
                x = cx + offset
                arm = methods[regime + model]
                k = arm["success"]
                assert arm["n"] == n
                y = 100 * k / n
                completion_bar(ax, x, y, model, .56)
                ax.text(x, y*.25, P[model], color=COLOR[model], ha="center", va="center", size=9.0)
                ax.annotate(f"{percent(k,n,0)}\n({k}/{n})", (x, y), (0, 3.5),
                            textcoords="offset points", ha="center", size=7.6, linespacing=1.07,
                            bbox=dict(fc="white", ec="none", pad=.15))
        ax.set_xticks(ticks, xlabels)
        ax.tick_params(axis="x", length=0, pad=3, labelsize=7.0)

    divider(fig, .12, 7.14, 2.285)
    title(fig, .12, 2.405, "c", "Scenario-level interactions")
    title(fig, 3.82, 2.405, "d", "Cohort means and leave-one-out ranges")
    a = axes(fig, .65, 3.064, 2.70, 1.09)
    style(a)
    a.set(xlim=(.5, 10.5), ylim=(-10, 160), yticks=[0, 50, 100, 150],
          xticks=np.arange(1, 11), ylabel=r"Interaction $\Delta_i$ (pp)")
    a.axhline(0, color=MUTED, lw=.85)
    legend = drawing(fig, .59, 2.739, 2.83, .24)
    handles = []
    sign_text = []
    total_negative = 0
    for shift, shape, (study, cohort, rows, mean, interval, loo) in zip(
            (-.15, .15), ("o", "D"), summaries):
        color = COHORT[study]
        x = np.array([int(r["within_cohort_index"]) for r in rows])
        y = 100 * np.array([float(r["interaction"]) for r in rows])
        face = color if cohort == "C1" else "white"
        a.scatter(x + shift, y, marker=shape, s=18, facecolors=face, edgecolors=color,
                  linewidths=.8, zorder=3)
        handles.append(Line2D([], [], marker=shape, ls="", color=color, mfc=face, ms=4.2, label=cohort))
        total_negative += int(sum(y < 0))
        sign_text.append(f"{cohort}   {sum(y>0)} positive, {sum(y==0)} zero")
    key(legend, handles, 2)
    label(fig, 1.50, 2.803, r"$\Delta_i=(Y_{L,\mathrm{CV}}-Y_{L,\mathrm{CA}})"
          r"-(Y_{N,\mathrm{CV}}-Y_{N,\mathrm{CA}})$", size=7.55)
    a.set_xlabel("Scenario index within each independent cohort", labelpad=4)
    label(fig, .18, 4.588, "     ".join(sign_text), size=7.35)
    label(fig, .18, 4.758, f"{total_negative} negative. A difference of two effects can exceed 100 pp.", size=7.05)

    d = axes(fig, 4.25, 3.08, 2.74, 1.07)
    style(d, "x")
    d.set(xlim=(-4, 78), ylim=(-.64, 1.61), yticks=[1, 0], yticklabels=["C1", "C2"],
          xticks=[0, 20, 40, 60], xlabel=r"Mean interaction $\Delta$ (pp)")
    d.spines["left"].set_visible(False)
    d.tick_params(axis="y", length=0)
    d.axvline(0, lw=.88, color=MUTED)
    for y, (study, cohort, rows, mean, interval, loo) in zip([1, 0], summaries):
        color = COHORT[study]
        d.plot(loo, [y, y], color=color, lw=7.3, alpha=.29, solid_capstyle="butt", zorder=2)
        d.hlines(y, *interval, color=color, lw=1.05, zorder=3)
        d.vlines(interval, y-.078, y+.078, color=color, lw=1.05)
        d.plot(mean, y, marker="D", color=color, mec="white", mew=.5, ms=5.2, zorder=4)
        d.annotate(number(mean,signed=True) + " pp", (mean, y), (0, 7),
                   textcoords="offset points", ha="center", size=8.0, weight="bold", color=color,
                   bbox=dict(fc="white", ec="none", pad=.18))
    key(drawing(fig, 4.01, 2.739, 3.16, .24), [
        Line2D([], [], color=MUTED, lw=1, marker="|", label="95% bootstrap CI"),
        Line2D([], [], color="#B8C5CA", lw=6, solid_capstyle="butt", label="Leave-one-out range"),
    ], 2, size=7.15)
    for i, (_, cohort, _, mean, ci, loo) in enumerate(summaries):
        label(fig, 3.98, 4.59+i*.168, cohort + f"    CI [{number(ci[0])}, {number(ci[1])}]"
              + f"     Leave-one-out [{number(loo[0])}, {number(loo[1])}]", size=7.25)
    save(fig, 3)


def diagnostic(contract):
    data = archive("figure3_factual_losses_and_opportunities.json")
    pred, tasks = data["prediction"], data["tasks"]
    opportunities = sorted(data["opportunities"], key=lambda r: (r["base"], r["contract"]))
    hz = contract["rates_Hz"]["physics"]
    end = contract["task"]["final_tick"] / hz
    latest = contract["task"]["latest_tick"] / hz
    ticks = sorted(map(int, pred["LC"]))
    h = np.array(ticks) / hz
    fig = figure(5.83)
    title(fig, .12, .08, "a", "Forecast loss on fixed inputs")
    title(fig, 3.84, .08, "b", "Landing outcomes by policy")
    label(fig, 3.33, .575, "Source " + P["C"], size=7.0, color=MUTED, ha="right")
    key(drawing(fig, .51, .36, 2.93, .20), policy_key("CVK", markers=True), 3, size=8.0)
    # Both regimes use CA-sourced factual trajectories, as in the manuscript.
    a = axes(fig, .62, .78, 2.64, 1.15)
    style(a)
    for source, ls in [("LC", "-"), ("NC", (0, (4, 2.1)))]:
        assert sorted(map(int, pred[source])) == ticks
        for model in "VCK":
            values = [pred[source][str(t)]["model_metrics"][model]["normalized"] for t in ticks]
            ms = 4.4 if source == "LC" else (5.0 if model == "C" else 3.1)
            a.plot(h, values, color=COLOR[model], ls=ls, lw=1.35, marker=MARKER[model],
                   ms=ms, mec=COLOR[model], mew=.82, zorder=4,
                   mfc=COLOR[model] if source == "LC" else "white")
    ticklabels = []
    for t in ticks:
        node, remainder = divmod(t * contract["rates_Hz"]["outer"], hz)
        assert remainder == 0
        ticklabels.append(seconds(t,hz) + f"\n{node} " + ("node" if node == 1 else "nodes"))
    a.set(yscale="log", ylim=(.00083, 1.12), xlim=(h[0]-.045, h[-1]+.055),
          ylabel=r"Normalized loss $\mathcal{L}_{\mathrm{D}}$", xticks=h, xticklabels=ticklabels,
          xlabel="Forecast horizon (s)")
    a.yaxis.set_minor_locator(NullLocator())
    key(drawing(fig, .51, .555, 2.93, .175), [
        Line2D([], [], color=MUTED, lw=1.2, label=M["trans"]),
        Line2D([], [], color=MUTED, lw=1.2, ls=(0, (4, 2.1)), label=M["nom"]),
    ], 2, size=7.65)
    middle, last = ticks[-2], ticks[-1]
    def reduction(source, tick):
        item = pred[source][str(tick)]
        losses = item["model_metrics"]
        assert np.isclose(1 - losses["K"]["normalized"] / losses["C"]["normalized"],
                          item["relative_improvement"])
        return "−" + number(100 * item["relative_improvement"]) + "%"

    label(fig, .18, 2.445, P["K"] + " vs. " + P["C"] + "   " + seconds(middle,hz)
          + " s   " + reduction("LC",middle) + " in " + M["trans"], size=7.65)
    label(fig, .18, 2.647, seconds(last,hz) + " s    " + reduction("LC",last) + " in "
          + M["trans"] + "    " + reduction("NC",last) + " in " + M["nom"], size=7.65)

    b = axes(fig, 4.30, .78, 2.79, 1.15)
    style(b)
    legend = [Rectangle((0,0), 1, 1, fc=MUTED, ec="none", label="Complete"),
              Rectangle((0,0), 1, 1, fc="#F8F4EC", ec="#8F7960", hatch="////", lw=.5, label="Late (F5)"),
              Rectangle((0,0), 1, 1, fc="#D8DFE2", ec=RULE, lw=.5, label="No contact (F2)")]
    key(drawing(fig, 4.00, .405, 3.16, .25), legend, 3, size=7.3)
    positions = []
    for x0, regime in [(0, "N"), (3.6, "L")]:
        for i, model in enumerate("CVK"):
            row = tasks[regime + model]
            complete, late, missing = (row[k] for k in ("timely", "late_qualifying", "no_contact"))
            assert complete == row["success"] and complete + late + missing == row["n"]
            x = x0 + i
            positions.append(x)
            b.bar(x, complete, .70, color=COLOR[model], zorder=2)
            b.bar(x, late, .70, bottom=complete, color="#F8F4EC", edgecolor="#97816A",
                  lw=.4, hatch="////", zorder=2)
            b.bar(x, missing, .70, bottom=complete+late, color="#D8DFE2", edgecolor=RULE, lw=.4, zorder=2)
            b.text(x, complete/2, str(complete), ha="center", va="center", color="white", fontsize=8.0)
            b.text(x, complete+late/2, str(late), ha="center", va="center", fontsize=7.5,
                   bbox=dict(boxstyle="square,pad=.02", fc="#F8F4EC", ec="none"))
            b.text(x, row["n"]-missing/2 if missing > 1 else row["n"]+.85, str(missing),
                   ha="center", va="center", fontsize=7.5)
    n = tasks["NC"]["n"]
    b.set(xlim=(-.60, 6.20), ylim=(0, n*1.10), yticks=np.arange(0,n+1,5), ylabel="Paired blocks",
          xticks=positions, xticklabels=[P[m] for m in "CVKCVK"])
    b.tick_params(axis="x", length=0)
    for cx, motion in [(1, "nom"), (4.6, "trans")]:
        b.text(cx, -.238, M[motion], transform=b.get_xaxis_transform(), ha="center", va="top", size=8.2)
    # The paired nominal agreement is the manuscript's interpretation. The
    # six stacked bars use the marginal counts in the designated task archive.
    label(fig, 4.00, 2.445, M["nom"] + "   " + P["C"] + " and " + P["K"]
          + f" agree in all {n} pairs.", size=7.65)
    label(fig, 4.00, 2.647, M["trans"] + "   " + P["C"] + " → " + P["K"] +
          f"    {tasks['LC']['success']} → {tasks['LK']['success']} completions", size=7.65)

    divider(fig, .12, 7.15, 2.885)
    title(fig, .12, 3.005, "c", "Event times after the motion transition")
    label(fig, 7.10, 3.025, f"{len(opportunities)} paired blocks, "
          f"{len({r['base'] for r in opportunities})} scenarios", size=7.1, ha="right", color=MUTED)
    key(drawing(fig, .23, 3.273, 6.86, .22), [
        Line2D([], [], color=MUTED, ls="", marker="s", ms=4, label=r"Branch $t_B$"),
        Line2D([], [], color=MUTED, ls="", marker="x", ms=4.8, label="First eligibility exit"),
        Line2D([], [], color=MUTED, ls="", marker="o", ms=4.1, label="Timely touchdown"),
        Line2D([], [], color=MUTED, ls="", marker="o", mfc="white", ms=4.1, label="Late touchdown"),
    ], 4, size=7.45)
    key(drawing(fig, 4.83, 3.273, 2.25, .22), policy_key("CVK"), 3, size=7.45)
    timeline = axes(fig, .87, 3.88, 4.73, 1.32)
    style(timeline, "x")
    timeline.spines["left"].set_visible(False)
    timeline.tick_params(axis="y", length=0, pad=5)
    timeline.set(xlim=(7, end+.03), ylim=(len(opportunities)-.50, -.50),
                 yticks=range(len(opportunities)),
                 yticklabels=[f"S-{r['base']%100:02d} ({r['contract']})" for r in opportunities],
                 xticks=np.arange(7,end+.01), xlabel="Mission time (s)")
    for x, align, txt in [(latest, "right", f"Latest feasible contact\n{latest:.3f} s"),
                          (end, "center", f"Deadline\n{end:.2f} s")]:
        timeline.axvline(x, color=ALERT, ls=(0, (4, 2.4)), lw=.9, zorder=1)
        timeline.text(x, 1.035, txt, transform=timeline.get_xaxis_transform(), color=ALERT,
                      va="bottom", ha=align, fontsize=7.15, linespacing=1.03)
    verdict = drawing(fig, 5.85, 3.88, 1.27, 1.32)
    verdict.set_ylim(timeline.get_ylim())
    label(fig, 5.90, 3.616, P["K"] + " outcome", size=7.9, bold=True)
    repaired = 0
    for i, row in enumerate(opportunities):
        arms = row["actual"]
        assert not arms["LC"]["score"]["success"] and arms["LV"]["score"]["success"]
        timeline.hlines(i, 7, end, lw=.6, color=GRID)
        timeline.plot(row["tB"]/hz, i, marker="s", color=MUTED, ms=4.0)
        for dy, model in [(-.295, "C"), (0, "V"), (.295, "K")]:
            arm = arms["L" + model]
            score = arm["score"]
            first_exit = min((t for t in arm["exits"] if t >= row["tB"]), default=None)
            if first_exit is not None:
                timeline.plot(first_exit/hz, i+dy, marker="x", mew=1.15, ms=4.5, color=COLOR[model])
            if score["contact_tick"] is not None:
                assert score["qualifying_contact"]
                timeline.plot(score["contact_tick"]/hz, i+dy, marker="o", ms=4.2, mew=.9,
                              mfc=COLOR[model] if score["success"] else "white", mec=COLOR[model])
        success = arms["LK"]["score"]["success"]
        repaired += success
        diagram_text(verdict, .04, i, "Repaired" if success else "Persistent failure",
                     7.8, ha="left", color=COLOR["K"] if success else MUTED, bold=success)
    label(fig, 5.89, 5.28, f"{repaired}/{len(opportunities)} repaired\n"
          f"{len(opportunities)-repaired}/{len(opportunities)} persistent", size=7.5, linespacing=1.27)
    late_row = next(r for r in opportunities if r["actual"]["LK"]["score"]["failure"] == "F5")
    late_case = f"S-{late_row['base']%100:02d} ({late_row['contract']})"
    late_labels = [P[m] + "  " + seconds(late_row["actual"]["L"+m]["score"]["contact_tick"],hz) + " s"
                   for m in ("C", "K")]
    label(fig, .16, 5.61, late_case + " late touchdowns     " + "      ".join(late_labels), size=7.4)
    save(fig, 4)


def verified_guard_rows(witness, raw, tick):
    """Cross-check the position and speed witnesses against the exact NPZ rows."""
    comparisons = {"events_repair": ("K", "C"), "events_loss_C": ("V", "C"),
                   "events_loss_K": ("V", "K")}
    at_exit = {}
    for field, (winner, loser) in comparisons.items():
        for event in witness[field]:
            assert event["exit_tick"] == tick
            for model, keyname in [(winner, "win_guard"), (loser, "lose_guard")]:
                match = raw[model][raw[model][:, 0] == tick]
                assert len(match) == 1
                position, speed = match[0, 12:14]
                np.testing.assert_allclose([position, speed], event[keyname][2:4], rtol=1e-12)
                at_exit[model] = (position, speed)
    assert set(at_exit) == set("CVK")
    return at_exit


def guard_detail(fig, top, outer, tick, stride, gate):
    """Magnify the five native controller updates surrounding the first exit."""
    inset = axes(fig, 5.30, top+1.115, 1.75, .42)
    style(inset, None)
    inset.set(xlim=(-3.18, 1.18), ylim=(.073, .224), xticks=[-3, -2, -1, 0, 1],
              yticks=[.10, gate], yticklabels=["0.10", number(gate,2)])
    inset.tick_params(pad=1.2, labelsize=6.4, length=1.8)
    inset.axhline(gate, color=ALERT, lw=.7, ls=(0,(4,2.5)))
    inset.axvline(0, color=MUTED, ls=":", lw=.6)
    for m, arr in outer.items():
        position = (arr[:,0] - tick) / stride
        take = (position >= -3) & (position <= 1)
        assert sum(position[take] == 0) == 1
        inset.plot(position[take], arr[take,12], lw=.95, marker=MARKER[m],
                   ms={"C":3.5,"V":3.0,"K":2.5}[m], color=COLOR[m],
                   mec="white", mew=.28, zorder=3)
    inset.set_xlabel("Outer updates from exit", fontsize=6.5, labelpad=1.4)


def microscopic(contract):
    data = archive("figure3_111204_native_trace.json")
    witnesses = archive("guard_witnesses.json")
    hz = contract["rates_Hz"]["physics"]
    end_tick = contract["task"]["final_tick"]
    gate = contract["eligibility"]["position_plus_two_sigma_m"]
    speed_gate = contract["eligibility"]["speed_m_s"]
    native = data["traces"]
    raw = {}
    for entry in data["manifest"]:
        path = REPRO / "data" / "examples" / Path(entry["path"]).name
        assert hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"], path.name
        k = entry["contract"] + "_" + entry["arm"][-1]
        with np.load(path, allow_pickle=False) as source:
            raw[k] = source["outer"]
        np.testing.assert_array_equal(raw[k][:, 0], native[k]["outer_tick"])
    assert len(raw) == len(native) == 6
    bases = {r["base"] for r in data["manifest"]}
    assert len(bases) == 1
    base = bases.pop()
    fig = figure(6.73)
    key(drawing(fig, .18, .39, 6.92, .20), policy_key("CVK", markers=True) + [
        Line2D([], [], color=MUTED, lw=1.45, label=r"Actual $z$"),
        Line2D([], [], color=MUTED, lw=1.25, ls=(0, (4, 2.3)), label=r"Reference $z_{\mathrm{ref}}$"),
        Line2D([], [], color=MUTED, marker="o", ls="", mfc="white", ms=4.6, label="Touchdown"),
        Line2D([], [], color=MUTED, marker="*", ls="", ms=6.8, label="Complete"),
    ], 7, size=7.55)
    label(fig, 5.14, .422, "High = eligible", size=7.1, color=MUTED)
    label(fig, 7.11, .422, f"Speed gate  {speed_gate:.2f} m/s", size=7.1, ha="right", color=MUTED)
    for schedule, letter, header, top in [("LL", "a", .075, .78), ("EE", "b", 3.60, 4.06)]:
        tr = {m: native[f"{schedule}_{m}"] for m in "CVK"}
        outer = {m: raw[f"{schedule}_{m}"] for m in "CVK"}
        branch_tick = tr["C"]["tB"]
        assert all(v["tB"] == branch_tick for v in tr.values())
        exit_tick = witnesses[schedule]["events_loss_C"][0]["exit_tick"]
        vals = verified_guard_rows(witnesses[schedule], outer, exit_tick)
        branch, exit_time = branch_tick / hz, exit_tick / hz
        outcome = "Repair" if tr["K"]["completion"] is not None else "Persistent failure"
        title(fig, .12, header, letter, f"S-{base%100:02d}, {schedule} schedule. {outcome} under " + P["K"])
        label(fig, 7.11, header+.025, f"Scenario {base}   ·   " + M["trans"], size=8, color=MUTED, ha="right")
        altitude = axes(fig, .68, top+.125, 3.99, .64)
        margin = axes(fig, .68, top+.91, 3.99, .61)
        eligible = axes(fig, .68, top+1.67, 3.99, .397)
        left, right = 7.5, end_tick/hz
        for ax in (altitude, margin, eligible):
            style(ax, "y" if ax != eligible else None)
            ax.set_xlim(left, right)
            ax.set_xticks([7.5, 8, 9, 10, 11, 12], ["7.5", "8", "9", "10", "11", "12"])
            ax.axvline(branch, color=MUTED, lw=.8, ls=(0, (3, 2.5)), zorder=1)
            ax.axvline(exit_time, color="#8C7270", lw=.85, ls=(0, (1.2, 1.7)), zorder=1)
            if ax != eligible:
                ax.tick_params(axis="x", length=0, labelbottom=False)
        altitude.set(ylim=(.19, 1.14), yticks=[.25, .60, 1.0], yticklabels=["0.25", "0.60", "1.00"],
                     ylabel="Altitude (m)")
        for x, txt in [(branch, r"$t_B$ " + seconds(branch_tick,hz) + f" s  (tick {branch_tick:,})"),
                       (exit_time, "Exit " + seconds(exit_tick,hz) + " s")]:
            altitude.text(x, 1.09, txt, transform=altitude.get_xaxis_transform(),
                          ha="center", va="bottom", size=7.3, color=MUTED)
        margin.set(yscale="log", ylim=(.025, 1.20), yticks=[.03,.10,.30,1],
                   yticklabels=["0.03", "0.10", "0.30", "1.00"], ylabel=MARGIN + " (m)")
        margin.yaxis.set_minor_locator(NullLocator())
        eligible.set(ylim=(-.22, 2.87), yticks=[.26, 1.26, 2.26], yticklabels=[P[m] for m in "CVK"],
                     ylabel="Eligibility", xlabel="Mission time (s)" if schedule == "EE" else "")
        eligible.tick_params(axis="y", length=0)
        eligible.tick_params(axis="x", pad=2)
        for ticklabel, m in zip(eligible.get_yticklabels(), "CVK"):
            ticklabel.set_color(COLOR[m])

        # The physical states are bit-identical to tB. Draw the shared prefix
        # once. Staggered native sample markers identify coincident later lines.
        for i, m in enumerate("CVK"):
            v = tr[m]
            col = COLOR[m]
            physical = np.asarray(v["physical_tick"], dtype=int)
            z = np.asarray(v["actual_z"])
            inner = np.array(v["inner_tick"])
            zref = np.array(v["reference_z"])
            for t, levels, ls, lw, ref in [(physical, z, "-", 1.90-.22*i, False),
                                           (inner, zref, (0, (3.3, 2.4)), .91, True)]:
                # A lighter dashed stroke stays legible when the reference and
                # physical altitude coincide. Neither time nor altitude is offset.
                color = np.asarray(mpl.colors.to_rgb(col)) * .50 + .50 if ref else col
                if m == "C":
                    prefix = (t >= left*hz) & (t <= branch_tick)
                    altitude.plot(t[prefix]/hz, levels[prefix], color="#B8C2C6" if ref else MUTED,
                                  ls=ls, lw=lw, zorder=3 if ref else 2)
                after = t >= branch_tick
                altitude.plot(t[after]/hz, levels[after], color=color, ls=ls, lw=lw,
                              zorder=3 if ref else 2)
            np.testing.assert_array_equal(z[physical <= branch_tick],
                                          np.asarray(tr["C"]["actual_z"])[physical <= branch_tick])
            markers = (physical > branch_tick) & ((physical-branch_tick) % hz == int((i+1)*hz/4))
            altitude.plot(physical[markers]/hz, z[markers], ls="", marker=MARKER[m], ms=2.6,
                          color=col, mec="white", mew=.27, zorder=4)
            t, guard = outer[m][:, 0], outer[m][:, 12]
            assert np.all(guard > 0)
            if m == "C":
                prefix = (t >= left*hz) & (t <= branch_tick)
                margin.plot(t[prefix]/hz, guard[prefix], color=MUTED, lw=1.17)
            after = t >= branch_tick
            margin.plot(t[after]/hz, guard[after], color=col, lw=1.15, marker=MARKER[m],
                        markevery=(i+1,8), ms=2.35)
            ms = {"C": 5.55, "V": 4.35, "K": 3.60}[m]
            margin.plot(exit_time, vals[m][0], marker=MARKER[m], ms=ms, mec="white", mew=.45,
                        color=col, zorder=5)
            state = np.asarray(v["eligible"])
            assert np.isin(state, [0, 1]).all()
            # The binary supervisor state is held until the next outer update,
            # ending at the physical touchdown tick or the mission deadline.
            stop = v["first_contact"] if v["first_contact"] is not None else end_tick
            times = np.append(t[t < stop], stop) / hz
            level = state[t < stop]
            level = np.append(level, level[-1])
            eligible.hlines(i, left, right, color=GRID, lw=.55)
            eligible.fill_between(times, i, i+.64*level, step="post", color=col, alpha=.12)
            eligible.step(times, i+.64*level, where="post", color=col, lw=1.15)
        margin.axhline(gate, color=ALERT, lw=1.0, ls=(0, (4, 2.6)), zorder=3)

        # A ring and a nested star preserve both true event coordinates when two
        # operators touch one physics tick apart at practically identical z.
        landed = [m for m in "CVK" if tr[m]["first_contact"] is not None]
        for i, m in enumerate(landed):
            for event, shape, size in [("first_contact","o",6.0), ("completion","*",8.5)]:
                tick = tr[m][event]
                pos = np.flatnonzero(np.asarray(tr[m]["physical_tick"]) == tick).item()
                altitude.plot(tick/hz, tr[m]["actual_z"][pos], marker=shape,
                              ms=size*(.66 if i else 1), mec=COLOR[m], mew=1.0,
                              mfc="white" if len(landed)>1 and not i else COLOR[m], zorder=5+i)

        tab = drawing(fig, 4.91, top-.02, 2.21, 2.57)
        diagram_text(tab, .00, .07, f"Guard at {seconds(exit_tick,hz)} s", 8.25, bold=True, ha="left")
        diagram_text(tab, 2.20, .07, f"tick {exit_tick:,}", 7.15, color=MUTED, ha="right")
        diagram_text(tab, .00, .325, "Arm", 7.3, ha="left", color=MUTED)
        diagram_text(tab, 1.16, .325, "Margin (m)", 7.3, ha="right", color=MUTED)
        diagram_text(tab, 2.20, .325, "Speed (m/s)", 7.3, ha="right", color=MUTED)
        tab.plot([0,2.20], [.407,.407], color=RULE, lw=.55)
        for i, m in enumerate("CVK"):
            y = .525 + .181*i
            position, speed = vals[m]
            diagram_text(tab, .00, y, P[m], 8.7, color=COLOR[m], ha="left")
            diagram_text(tab, 1.16, y, number(position,4), 7.9, ha="right", bold=position>gate,
                         color=ALERT if position>gate else INK)
            diagram_text(tab, 2.20, y, number(speed,4), 7.9, ha="right")
        diagram_text(tab, .00, 1.015, "Margin (m)", 7.35, ha="left")
        diagram_text(tab, 2.20, 1.015, f"Gate {gate:.2f} m", 7.1, ha="right", color=ALERT)
        guard_detail(fig, top, outer, exit_tick, hz//contract["rates_Hz"]["outer"], gate)
        diagram_text(tab, .00, 1.90, "Time in seconds (ticks)", 7.9, bold=True, ha="left")
        diagram_text(tab, 1.23, 2.09, "Touchdown", 7.25, ha="right", color=MUTED)
        diagram_text(tab, 2.20, 2.09, "Complete", 7.25, ha="right", color=MUTED)
        tab.plot([0,2.20], [2.172,2.172], color=RULE, lw=.55)
        for i, m in enumerate("CVK"):
            y = 2.273 + .15*i
            diagram_text(tab, .00, y, P[m], 8.5, color=COLOR[m], ha="left")
            for x, field in [(1.23,"first_contact"), (2.20,"completion")]:
                tick = tr[m][field]
                event_label = "—" if tick is None else f"{seconds(tick,hz)} ({tick:,})"
                diagram_text(tab, x, y, event_label, 7.4, ha="right")
        if schedule == "LL":
            divider(fig, .12, 7.14, 3.46)
    save(fig, 5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("figures", nargs="*", type=int, metavar="N", help="figure numbers (1–5)")
    selected = parser.parse_args().figures or list(range(1, 6))
    if any(i < 1 or i > 5 for i in selected):
        parser.error("Figure numbers must be between 1 and 5.")
    contract = archive("figure1_contract.json")  # Shared clock, units and gate definitions.
    render = {1: lambda: architecture(contract), 2: lambda: decoupling(contract),
              3: motion_interaction, 4: lambda: diagnostic(contract), 5: lambda: microscopic(contract)}
    for i in dict.fromkeys(selected):
        render[i]()


if __name__ == "__main__":
    main()

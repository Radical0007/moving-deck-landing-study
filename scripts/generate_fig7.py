"""Rebuild the reference-channel plot, now Figure 4 in the paper."""
from generate_main_figures import ROOT, render

if __name__ == "__main__":
    print(
        "The reference-channel plot is now Figure 4. "
        "Use generate_main_figures.py --figures 7 for the position-gate traces.",
        flush=True,
    )
    render(ROOT / "figures", [4])

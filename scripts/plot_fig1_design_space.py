"""Fig 1 — the design space the field has explored (P1, main figure).

A coverage map of the sandbox design space, 2 x 2 layout. The story is
structural empty cells, not random sparsity. No on-figure titles (skill rule):
all panel descriptions live in figure_captions.md; only (a)-(d) labels are drawn.

  Panel (a): spatial scale x experimental duration, 45-paper pool. 2D occupancy
             heatmap; empty cells (count 0) outlined in rose. Cells sum to the
             duration-codable subset (38 of 45).
  Panel (b): apparatus physical footprint, length x height on log-log, 45 pool,
             coloured by scale class, with the 2 m roadmap floor marked. Shows
             how tightly the built apparatus clusters at small physical size.
  Panel (c): monitoring-method coverage, 45 pool. Conventional methods dominate;
             advanced/spatially dense techniques are the near-empty tail (rose).
  Panel (d): target-contaminant breadth, 123-paper corpus, named classes only
             (62 of 123 carry a named class).

Headline numbers (scale 28/16/1; under-30 d 60.5%) read from manuscript_stats.json.
Cross-tab, footprint, method, and contaminant counts are figure-internal
derivations exported to fig1_data_summary.csv for the R10 caption cross-check.

Output: PNG only @ 300 DPI (user pref). Run: python scripts/plot_fig1_design_space.py
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
STATS = json.loads((ROOT / "manuscript_stats.json").read_text())
PAPER_CSV = ROOT / "data/gold_standard/extraction/extraction_paper_v2.csv"
SCOPING = ROOT / "data/extracted/scoping_full_v1.json"

# truth-table numbers that also appear in prose
SCALE = STATS["p3_realism_audit"]["scale_distribution"]  # pilot 28 / bench 16 / large 1
UNDER30 = STATS["p3_realism_audit"]["per_axis_prevalence"]["timescale_under_30d"]["pct_departing"]

# advanced / spatially dense monitoring (the near-empty tail in panel b)
ADVANCED = {"ERT", "fiber_optic", "X-ray_CT", "TDR"}
# "other" is a catch-all triggered by every paper; uninformative, excluded
MON_EXCLUDE = {"other"}

SCALE_ORDER = ["bench", "pilot", "large"]
SCALE_LABEL = {"bench": "Bench", "pilot": "Pilot", "large": "Large"}
DUR_BINS = ["<1 d", "1-7 d", "7-30 d", "30-90 d", ">=90 d"]


def dur_bin(v):
    try:
        d = float(v)
    except (TypeError, ValueError):
        return None
    if d < 1:
        return "<1 d"
    if d < 7:
        return "1-7 d"
    if d < 30:
        return "7-30 d"
    if d < 90:
        return "30-90 d"
    return ">=90 d"


def load_pool():
    with open(PAPER_CSV) as f:
        rows = list(csv.DictReader(f))
    return [r for r in rows if r["pool_status"] in ("HIGH", "CONTINGENT")]


def main():
    pc.apply_plot_style()
    pool = load_pool()

    # ---- panel (a) scale x duration crosstab ----
    grid = np.zeros((len(SCALE_ORDER), len(DUR_BINS)), dtype=int)
    for r in pool:
        b = dur_bin(r["study_duration_days"])
        s = r["scale_class"]
        if b is not None and s in SCALE_ORDER:
            grid[SCALE_ORDER.index(s), DUR_BINS.index(b)] += 1

    # ---- panel (b) monitoring methods (45 pool) ----
    mc = Counter()
    for r in pool:
        for m in r["monitoring_methods"].split(";"):
            m = m.strip()
            if m and m not in MON_EXCLUDE:
                mc[m] += 1
    methods = mc.most_common()

    # ---- panel (b) apparatus physical footprint (length x height, 45 pool) ----
    def _f(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None
    foot = []
    for r in pool:
        L, H = _f(r["length_cm"]), _f(r["height_cm"])
        if L and H:
            foot.append((L, H, r["scale_class"]))

    # ---- panel (c) monitoring methods (45 pool) ----
    mc = Counter()
    for r in pool:
        for m in r["monitoring_methods"].split(";"):
            m = m.strip()
            if m and m not in MON_EXCLUDE:
                mc[m] += 1
    methods = mc.most_common()

    # ---- panel (d) contaminant classes (123 corpus, named only) ----
    papers = json.loads(SCOPING.read_text())["papers"]
    cc = Counter(p.get("pool_status_block", {}).get("contaminant_class", "?") for p in papers)
    cc.pop("other", None)
    cc.pop("?", None)
    conts = cc.most_common()

    # ================= figure: 2 x 2 =================
    fig = plt.figure(figsize=(7.48, 6.4))
    gs = gridspec.GridSpec(2, 2, hspace=0.55, wspace=0.42)
    axA = fig.add_subplot(gs[0, 0])
    axB = fig.add_subplot(gs[0, 1])
    axC = fig.add_subplot(gs[1, 0])
    axD = fig.add_subplot(gs[1, 1])

    # --- (a) heatmap ---
    cmap = pc.SANDBOX_GRADIENTS["seq_pink_navy"]
    vmax = grid.max()
    im = axA.imshow(grid, cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
    axA.set_xticks(range(len(DUR_BINS)))
    axA.set_xticklabels(DUR_BINS, rotation=35, ha="right", fontsize=10.2)
    axA.set_yticks(range(len(SCALE_ORDER)))
    axA.set_yticklabels([SCALE_LABEL[s] for s in SCALE_ORDER], fontsize=11.6)
    axA.set_xlabel("Experimental duration")
    axA.set_ylabel("Spatial scale")
    for i in range(len(SCALE_ORDER)):
        for j in range(len(DUR_BINS)):
            v = grid[i, j]
            if v == 0:
                # flag empty cells: rose outline + light fill reads as "unoccupied"
                axA.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False,
                                            edgecolor=pc.WARNING, linewidth=1.4, hatch="///"))
            else:
                axA.text(j, i, str(v), ha="center", va="center", fontsize=11.6,
                         color="white" if v > vmax * 0.55 else "#0F2B55", fontweight="bold")
    n_dur_codable = int(grid.sum())
    cb = fig.colorbar(im, ax=axA, fraction=0.046, pad=0.04)
    cb.set_label("studies", fontsize=9.4)
    cb.ax.tick_params(labelsize=6)
    pc.add_panel_label(axA, "(a)")

    # --- (b) apparatus physical footprint: length x height, log-log ---
    SC_COL = {"bench": pc.SANDBOX_COLORS["sky_blue"],
              "pilot": pc.SANDBOX_COLORS["slate_blue"],
              "large": pc.WARNING}
    for sc in ("bench", "pilot", "large"):
        xs = [L for L, H, s in foot if s == sc]
        ys = [H for L, H, s in foot if s == sc]
        axB.scatter(xs, ys, s=26, c=SC_COL[sc], edgecolor="white", linewidth=0.5,
                    label=f"{SCALE_LABEL[sc]} ({len(xs)})", alpha=0.9, zorder=3)
    axB.axvline(200, color=pc.WARNING, lw=1.1, ls="--", zorder=1)
    axB.text(200, axB.get_ylim()[1], " 2 m roadmap floor", color=pc.WARNING,
             fontsize=9, style="italic", ha="left", va="top")
    axB.set_xscale("log")
    axB.set_yscale("log")
    axB.set_xlabel("Apparatus length (cm)")
    axB.set_ylabel("Apparatus height (cm)")
    axB.legend(fontsize=9, frameon=False, loc="lower right")
    pc.add_panel_label(axB, "(b)")

    # --- (c) monitoring coverage ---
    names = [m for m, _ in methods]
    vals = [c for _, c in methods]
    colors = [pc.WARNING if m in ADVANCED else pc.SANDBOX_COLORS["slate_blue"] for m in names]
    disp = {"discrete_sampling": "Discrete sampling", "visual": "Visual front",
            "tracer": "Tracer", "ERT": "ERT", "fiber_optic": "Fiber-optic",
            "X-ray_CT": "X-ray CT", "TDR": "TDR"}
    ypos = range(len(names))
    axC.barh(list(ypos), vals, color=colors, edgecolor="white", linewidth=0.6, height=0.7)
    axC.set_yticks(list(ypos))
    axC.set_yticklabels([disp.get(m, m) for m in names], fontsize=10.2)
    axC.invert_yaxis()
    axC.set_xlabel("Studies using method (of 45)")
    for y, v in zip(ypos, vals):
        axC.text(v + 0.6, y, str(v), va="center", fontsize=9.4, color="#0F2B55")
    axC.set_xlim(0, max(vals) * 1.18)
    axC.text(0.98, 0.04, "rose = spatially dense /\nadvanced (near-empty tail)",
             transform=axC.transAxes, ha="right", va="bottom", fontsize=9,
             color=pc.WARNING, style="italic")
    pc.add_panel_label(axC, "(c)")

    # --- (d) contaminant breadth ---
    cdisp = {"petroleum_hydrocarbon": "Petroleum HC", "chlorinated_solvent": "Chlor. solvent",
             "heavy_metal": "Heavy metal", "nitroaromatic": "Nitroaromatic",
             "AMD_acid_mine_drainage": "AMD", "antibiotic": "Antibiotic",
             "uranium_radionuclide": "Uranium", "nutrient_N_P": "Nutrient N/P"}
    cnames = [c for c, _ in conts]
    cvals = [v for _, v in conts]
    ypos2 = range(len(cnames))
    # gradient by count (same seq_pink_navy ramp as panel a), darker = more studies
    dmax = max(cvals)
    dcmap = pc.SANDBOX_GRADIENTS["seq_pink_navy"]
    dcolors = [dcmap(0.25 + 0.7 * (v / dmax)) for v in cvals]
    axD.barh(list(ypos2), cvals, color=dcolors,
             edgecolor="white", linewidth=0.6, height=0.7)
    axD.set_yticks(list(ypos2))
    axD.set_yticklabels([cdisp.get(c, c) for c in cnames], fontsize=10.2)
    axD.invert_yaxis()
    axD.set_xlabel("Studies (named contaminant class)")
    n_named = int(sum(cvals))
    for y, v in zip(ypos2, cvals):
        axD.text(v + 0.4, y, str(v), va="center", fontsize=9.4, color="#0F2B55")
    axD.set_xlim(0, max(cvals) * 1.18)
    pc.add_panel_label(axD, "(d)")

    pc.save_figure(fig, "fig2_design_space.png")

    # ---- data summary for R10 cross-check ----
    out = ROOT / "figures" / "fig1_data_summary.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["panel", "row", "col", "value"])
        for i, s in enumerate(SCALE_ORDER):
            for j, d in enumerate(DUR_BINS):
                w.writerow(["a_scale_x_duration", s, d, int(grid[i, j])])
        for sc in ("bench", "pilot", "large"):
            w.writerow(["b_footprint_n_by_scale", sc, "", sum(1 for _, _, s in foot if s == sc)])
        for m, v in methods:
            w.writerow(["c_monitoring", m, "", v])
        for c, v in conts:
            w.writerow(["d_contaminant_123", c, "", v])
        w.writerow(["meta", "scale_pilot/bench/large", "",
                    f"{SCALE['pilot']}/{SCALE['bench']}/{SCALE['large']}"])
        w.writerow(["meta", "under_30d_pct", "", UNDER30])
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()

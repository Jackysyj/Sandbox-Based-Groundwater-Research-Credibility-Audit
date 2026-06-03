"""Fig 3 — how far from the field? A multi-axis realism audit (promoted to main).

EXPLORATORY, post-hoc (NOT pre-registered). Anchored to the H3 claim-validation
result of Fig 2. Four ORTHOGONAL field-departure axes, each on its own disclosed
denominator, NEVER merged into a composite score and never regressed on removal
(D3/D5 red-lines). No on-figure titles or banner (skill rule): the exploratory
disclosure and all panel descriptions live in figure_captions.md.

  Panel (a): per-paper departure heatmap, 45-paper pool x 4 axes, full width.
             Cells = departs (rose) / no departure coded (blue) / not codable
             (grey). Rows carry their own denominator; sorted by departures.
  Panel (b): co-occurrence distribution (n=38 codable on the 3 near-complete
             axes timescale/water/scale); the 60.5% depart-on->=2 headline.
  Panel (c): concentration exceedance, the 9 paper-contaminant cells whose
             initial concentration exceeds the realistic dissolved-plume max,
             as a multiple (log scale; benchmarks NRC/FRTR/USGS/USEPA).

Counts read from manuscript_stats.json + p3_realism_audit.json + p3_concentration_
realism.json.

Output: PNG only @ 300 DPI. Run: python scripts/plot_fig3_realism.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.patches as mpatches
from matplotlib.colors import ListedColormap, BoundaryNorm
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
STATS = json.loads((ROOT / "manuscript_stats.json").read_text())
AUDIT = json.loads((ROOT / "data/extracted/p3_realism_audit.json").read_text())
CONC = json.loads((ROOT / "data/extracted/p3_concentration_realism.json").read_text())

REAL = STATS["p3_realism_audit"]
AXES = REAL["per_axis_prevalence"]
CVA = REAL["claim_validation_asymmetry"]
COOC = REAL["multi_axis_cooccurrence_3axis"]
FLAGS = AUDIT["paper_level_flags"]

# axis order top->bottom = most prevalent departure first (matches §5 prose)
AXIS_DEFS = [
    ("synthetic_water_matrix", "Synthetic water\nmatrix", "water_codable", "synthetic_water"),
    ("timescale_under_30d", "Timescale\n< 30 d", "timescale_codable", "timescale_short"),
    ("concentration_above_plume", "Conc. above\nfield plume", "conc_benchmarked", "conc_exceeds_plume"),
    ("bench_scale_reference_only", "Bench scale", "scale_codable", "bench_scale"),
]

# cell states: 0 not-codable (grey), 1 within field reality (blue), 2 departs (rose)
STATE_GREY, STATE_WITHIN, STATE_DEPART = 0, 1, 2
CMAP = ListedColormap(["#E5E5E5", pc.SANDBOX_COLORS["slate_blue"], pc.WARNING])
NORM = BoundaryNorm([-0.5, 0.5, 1.5, 2.5], CMAP.N)


def cell_state(flag, codable_key, depart_key):
    if not flag.get(codable_key):
        return STATE_GREY
    return STATE_DEPART if flag.get(depart_key) else STATE_WITHIN


def main():
    pc.apply_plot_style()

    # build the 4 x N matrix
    n = len(FLAGS)
    M = np.zeros((len(AXIS_DEFS), n), dtype=int)
    for j, fl in enumerate(FLAGS):
        for i, (_, _, ck, dk) in enumerate(AXIS_DEFS):
            M[i, j] = cell_state(fl, ck, dk)
    # sort papers by total departures (desc) so the stacking reads left->right
    dep_count = (M == STATE_DEPART).sum(axis=0)
    order = np.argsort(-dep_count)
    M = M[:, order]

    fig = plt.figure(figsize=(7.48, 5.8))
    gs = gridspec.GridSpec(2, 2, height_ratios=[1.05, 1.0], width_ratios=[1.0, 1.0],
                           hspace=0.5, wspace=0.34)
    axA = fig.add_subplot(gs[0, :])     # top row, full width
    axB = fig.add_subplot(gs[1, 0])     # bottom-left: co-occurrence
    axC = fig.add_subplot(gs[1, 1])     # bottom-right: concentration exceedance

    # --- (a) per-paper departure heatmap ---
    axA.imshow(M, cmap=CMAP, norm=NORM, aspect="auto", interpolation="nearest")
    axA.set_yticks(range(len(AXIS_DEFS)))
    ylabels = []
    for key, lab, _, _ in AXIS_DEFS:
        ax = AXES[key]
        ylabels.append(f"{lab}\n{ax['n_departing']}/{ax['n_codable']} ({ax['pct_departing']:.1f}%)")
    axA.set_yticklabels(ylabels, fontsize=10.2)
    axA.set_xticks([])
    axA.set_xlabel(f"Individual studies (45-paper pool, sorted by departures)", fontsize=11.6)
    # thin white gridlines between cells
    for x in range(n + 1):
        axA.axvline(x - 0.5, color="white", lw=0.3)
    for y in range(len(AXIS_DEFS) + 1):
        axA.axhline(y - 0.5, color="white", lw=0.5)
    pc.add_panel_label(axA, "(a)", x=-0.06, y=1.16)

    # legend for cell states (neutral coded/not-coded language, D3 red-line:
    # blue is "no departure coded", NOT a positive claim that the study is realistic)
    handles = [
        mpatches.Patch(color=pc.WARNING, label="Departure coded on this axis"),
        mpatches.Patch(color=pc.SANDBOX_COLORS["slate_blue"], label="No departure coded on this axis"),
        mpatches.Patch(color="#E5E5E5", label="Not codable on axis"),
    ]
    axA.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.10),
               ncol=3, frameon=False, fontsize=9.4)

    # --- (b) co-occurrence distribution ---
    dist = COOC["distribution_n_axes_departed"]
    keys = ["0", "1", "2", "3"]
    vals = [dist[k] for k in keys]
    # colour gradient: more departures -> deeper rose
    bar_colors = ["#9CC6E6", "#D8D4EA", "#D79AB7", pc.WARNING]
    bars = axB.bar(range(len(keys)), vals, color=bar_colors,
                   edgecolor="white", linewidth=0.8, width=0.74)
    axB.set_xticks(range(len(keys)))
    axB.set_xticklabels(keys, fontsize=11.6)
    axB.set_xlabel("Axes departed, of 3 near-complete\n(timescale, water, scale; conc. excluded)", fontsize=10.2)
    axB.set_ylabel(f"Studies (of {COOC['n_codable_all3']})", fontsize=11.6)
    for x, v in zip(range(len(keys)), vals):
        axB.text(x, v + 0.3, str(v), ha="center", va="bottom", fontsize=10.9, color="#0F2B55")
    axB.set_ylim(0, max(vals) * 1.25)
    pc.add_panel_label(axB, "(b)", x=-0.16, y=1.14)

    # --- (c) concentration exceedance over realistic plume max (log scale) ---
    exc = sorted([c for c in CONC["cells"] if c.get("exceeds_realistic_plume")],
                 key=lambda x: x["x_vs_plume_max"])
    clabels = [f"{c['contaminant'][:12]} ({c['paper_id']})" for c in exc]
    cmult = [c["x_vs_plume_max"] for c in exc]
    CLASS_COL = {"antibiotic": pc.WARNING, "heavy_metal": pc.SANDBOX_COLORS["rose_mauve"],
                 "chlorinated": pc.SANDBOX_COLORS["slate_blue"], "other": pc.SANDBOX_COLORS["sky_blue"]}
    ccols = [CLASS_COL.get(c["class"], pc.SANDBOX_COLORS["sky_blue"]) for c in exc]
    yc = range(len(exc))
    axC.barh(list(yc), cmult, color=ccols, edgecolor="white", linewidth=0.6, height=0.72)
    axC.axvline(1, color="#0F2B55", lw=1.0, ls="--")
    axC.set_xscale("log")
    axC.set_yticks(list(yc))
    axC.set_yticklabels(clabels, fontsize=9)
    axC.set_xlabel("Initial conc. / realistic plume max (x)", fontsize=10.9)
    for y, v in zip(yc, cmult):
        axC.text(v * 1.15, y, f"{v:.0f}x" if v >= 10 else f"{v:.1f}x",
                 va="center", fontsize=9, color="#0F2B55")
    axC.set_xlim(0.8, max(cmult) * 3)
    pc.add_panel_label(axC, "(c)", x=-0.16, y=1.14)

    pc.save_figure(fig, "fig4_realism.png")

    # data summary for R10
    out = ROOT / "figures" / "fig3_data_summary.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["axis", "n_codable", "n_departing", "pct_departing"])
        for key, _, _, _ in AXIS_DEFS:
            ax = AXES[key]
            w.writerow([key, ax["n_codable"], ax["n_departing"], ax["pct_departing"]])
        w.writerow(["cooccurrence_n_axes_departed_0/1/2/3", COOC["n_codable_all3"], "",
                    "/".join(str(dist[k]) for k in keys)])
        w.writerow(["depart_ge2_pct", "", "", CVA["pct_departing_ge2_axes"]])
        w.writerow(["verified_labfield_pct_of_38", "", "", CVA["pct_with_verified_labfield"]])
        for c in exc:
            w.writerow([f"c_conc_exceed_{c['paper_id']}_{c['contaminant'][:10]}", "", "",
                        round(c["x_vs_plume_max"], 1)])
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()

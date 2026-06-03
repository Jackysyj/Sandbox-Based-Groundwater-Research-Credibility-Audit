"""Fig 5 — the methodological rigor landscape (P4, main figure).

Purely DESCRIPTIVE. The rigor score is never composited and regressed on removal
(that pre-registered test is reported as a null in Section 7, not here). This
figure shows where the field's reported practice sits, nothing causal.

  Panel (a): radar / spider plot of per-dimension coverage (R1-R5). Five-
             vertex polygon shows the coverage "fingerprint"; gaps are
             immediately visible as indentations toward the centre.
  Panel (b): paper-by-dimension heatmap (45 papers x 5 dimensions), rows
             sorted by composite score. Each cell is 1 (met) or 0 (missed),
             colour-coded. Marginal bars at right show the composite-score
             distribution. This replaces the old horizontal bar chart.
  Panel (c): strip / dot plot of composite rigor by topic cluster, with
             individual paper dots jittered vertically and cluster means
             marked. Shows full within-cluster spread, not just a mean bar.
  Panel (d): mean composite rigor by publication year (2021-2026), pool mean
             marked. Flat over time: rigor is not improving, reinforcing the
             maturity reading. Marker size scales with the year's paper count.

2 x 2 layout. No on-figure titles or descriptive banner (skill rule);
descriptions live in figure_captions.md. All numbers read from
manuscript_stats.json + the 45-paper pool CSV (cluster and year means).

Output: PNG only @ 300 DPI. Run: python scripts/plot_fig5_rigor.py
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
STATS = json.loads((ROOT / "manuscript_stats.json").read_text())

HOMOG = STATS["p2_metaregression_h4b"]["homogeneity"]
RD = STATS["p4_rigor_dimensions"]
DIMS = RD["dimensions"]
DIST = RD["rigor_score_distribution"]
N = RD["n_pool_papers"]
OUTCOME_UNC = STATS["p2_metaregression_h4b"]["uncertainty_reported_in_pool"]

RMEAN = HOMOG["rigor_mean_of_5"]
RLE2 = HOMOG["rigor_pct_le_2"]
RMAX = HOMOG["rigor_max_observed"]

GRAD = pc.SANDBOX_GRADIENTS["seq_pink_navy"]

R1_DIMS = [
    ("R1_reports_uncertainty", "Uncertainty\n(SD/SE/CI)"),
    ("R2_n_replicates_geq_3", "Replicates\n\u2265 3"),
    ("R3_controls_included", "Controls"),
    ("R4_long_term_geq_30d", "Long-term\n\u2265 30 d"),
    ("R5_field_validation_or_real_water", "Field valid./\nreal groundwater"),
]
DIM_KEYS = [k for k, _ in R1_DIMS]
DIM_LABELS = [lab for _, lab in R1_DIMS]


def _load_pool_papers():
    """Return list of dicts for the 45-paper pool."""
    csv_path = ROOT / "data/gold_standard/extraction/extraction_paper_v2.csv"
    rows = []
    with open(csv_path) as f:
        for r in csv.DictReader(f):
            if r["pool_status"] not in ("HIGH", "CONTINGENT"):
                continue
            rows.append(r)
    return rows


def _rigor_by_cluster():
    """Per-cluster composite-rigor means + individual scores from the pool CSV."""
    from collections import defaultdict
    csv_path = ROOT / "data/gold_standard/extraction/extraction_paper_v2.csv"
    dims = [(1, "reports_uncertainty"), (2, "n_replicates_geq_3"), (3, "controls_included"),
            (4, "long_term_geq_30d"), (5, "field_validation_or_real_water")]
    by = defaultdict(list)
    with open(csv_path) as f:
        for r in csv.DictReader(f):
            if r["pool_status"] not in ("HIGH", "CONTINGENT"):
                continue
            score = sum(int(r[f"R{i}_{n}"]) for i, n in dims)
            by[r["primary_cluster"]].append(score)
    disp = {"C2_remediation": "Remediation", "C6_thermal": "Thermal",
            "C5_transport": "Transport", "C4_inversion": "Inversion",
            "C1_NAPL": "NAPL", "C3_coastal": "Coastal"}
    rows = sorted(by.items(), key=lambda kv: -len(kv[1]))
    return [(disp.get(c, c), len(v), v) for c, v in rows]


def _rigor_by_year():
    """Per-year composite-rigor means from the pool CSV."""
    from collections import defaultdict
    csv_path = ROOT / "data/gold_standard/extraction/extraction_paper_v2.csv"
    dims = [(1, "reports_uncertainty"), (2, "n_replicates_geq_3"), (3, "controls_included"),
            (4, "long_term_geq_30d"), (5, "field_validation_or_real_water")]
    by = defaultdict(list)
    with open(csv_path) as f:
        for r in csv.DictReader(f):
            if r["pool_status"] not in ("HIGH", "CONTINGENT"):
                continue
            y = r["year"].strip()
            if not y.isdigit():
                continue
            by[int(y)].append(sum(int(r[f"R{i}_{n}"]) for i, n in dims))
    return [(y, len(by[y]), sum(by[y]) / len(by[y])) for y in sorted(by)]


# ── Panel (a) radar ──────────────────────────────────────────────────────────

def _plot_radar(ax):
    """Five-vertex radar/spider of per-dimension coverage."""
    pcts = [DIMS[key]["pct_yes"] for key in DIM_KEYS]
    nyes = [DIMS[key]["n_yes"] for key in DIM_KEYS]
    n_vars = len(DIM_KEYS)
    angles = np.linspace(0, 2 * np.pi, n_vars, endpoint=False).tolist()
    pcts_closed = pcts + [pcts[0]]
    angles_closed = angles + [angles[0]]

    # Filled polygon
    ax.fill(angles_closed, pcts_closed, color=GRAD(0.7), alpha=0.35)
    ax.plot(angles_closed, pcts_closed, color="#5B77AF", lw=2, zorder=3)

    # Vertex dots + value labels (pushed outward, with a floor so low-coverage
    # vertices near the centre do not collide with each other or the mean text)
    for i, (ang, p, ny) in enumerate(zip(angles, pcts, nyes)):
        ax.plot(ang, p, "o", color="#0F2B55", markersize=7, zorder=4)
        r_lab = max(p + 15, 30)
        ax.text(ang, r_lab, f"{p:.0f}%", ha="center", va="center",
                fontsize=9.6, color="#0F2B55", fontweight="bold", zorder=5)
    # Dimension labels at perimeter (short, single-line, clear of the ring)
    short = ["Uncertainty", "Replicates", "Controls", "Long-term", "Field valid."]
    for ang, lab in zip(angles, short):
        ha = "center"
        if 0.1 < ang < np.pi - 0.1:
            ha = "left"
        elif np.pi + 0.1 < ang < 2 * np.pi - 0.1:
            ha = "right"
        ax.text(ang, 128, lab, ha=ha, va="center",
                fontsize=8.8, color="#5B77AF")

    ax.set_theta_zero_location("N")
    ax.set_theta_direction(-1)
    ax.set_xticks(angles)
    ax.set_xticklabels([])            # hide the 0/45/90 degree ring labels
    ax.set_ylim(0, 120)
    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_yticklabels(["20", "40", "60", "80", "100"], fontsize=7.5, color="#9090A0")
    ax.tick_params(pad=2)
    ax.grid(True, linestyle="--", linewidth=0.4, color="#D8D4EA")


# ── Panel (b) paper x dimension heatmap ──────────────────────────────────────

def _plot_heatmap(ax):
    """45-paper x 5-dimension binary heatmap, rows sorted by composite score."""
    papers = _load_pool_papers()
    scores = []
    matrix = []
    for p in papers:
        row = [int(p[k]) for k in DIM_KEYS]
        scores.append(sum(row))
        matrix.append(row)
    # sort descending by score, stable keep paper-id order within score
    order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    matrix = np.array([matrix[i] for i in order])
    n_papers = matrix.shape[0]  # 45
    n_dims = matrix.shape[1]    # 5

    # colour: 1 = slate blue (met), 0 = light blue-grey (missed) — gentle contrast
    met = "#5B77AF"
    miss = "#E8EDF4"
    from matplotlib.colors import ListedColormap
    cmap = ListedColormap([miss, met])
    ax.imshow(matrix, aspect="auto", cmap=cmap, vmin=0, vmax=1,
              extent=(-0.5, n_dims - 0.5, n_papers - 0.5, -0.5))

    # white gridlines break the sorted dark runs into discrete cells
    for x in range(n_dims + 1):
        ax.axvline(x - 0.5, color="white", lw=1.1)
    for y in range(0, n_papers + 1, 1):
        ax.axhline(y - 0.5, color="white", lw=0.5)

    # x-axis: short codes only; the R1-R5 key lives in the caption (sparse on-figure text)
    ax.set_xticks(np.arange(n_dims))
    ax.set_xticklabels(["R1", "R2", "R3", "R4", "R5"], fontsize=9.5)
    ax.set_yticks([])
    ax.tick_params(top=False, bottom=True, labeltop=False, labelbottom=True)

    # per-column coverage count, placed just above the top of the stack (clear of cells)
    for j in range(n_dims):
        ny = int(matrix[:, j].sum())
        ax.text(j, -1.4, f"{ny}/{n_papers}", ha="center", va="bottom",
                fontsize=8.4, color="#3A4A6B", fontweight="bold")
    ax.set_ylim(n_papers - 0.5, -4.0)   # invert so row 0 (highest score) on top, headroom for counts

    ax.set_xlabel("Rigor dimension (R1-R5)")


# ── Panel (c) strip plot by cluster ──────────────────────────────────────────

def _plot_strip(ax):
    """Dot / strip plot of composite rigor by topic cluster."""
    clusters = _rigor_by_cluster()
    n_clusters = len(clusters)
    CAT = pc.PALETTE

    abbrevs = ["Rem.", "Th.", "Tr.", "Inv.", "NAPL", "Co."]
    rng = np.random.default_rng(0)

    for ci, ((nm, n_c, vals), ab) in enumerate(zip(clusters, abbrevs)):
        xs = rng.normal(ci, 0.10, size=len(vals))
        ax.scatter(xs, vals, c=[CAT[ci % len(CAT)]], s=42, edgecolor="white",
                   linewidth=0.7, alpha=0.85, zorder=3)
        m = float(np.mean(vals))
        ax.scatter(ci, m, s=130, c=[CAT[ci % len(CAT)]], edgecolor="#0F2B55",
                   linewidth=1.5, zorder=4, marker="D")

    # pool mean line
    ax.axhline(RMEAN, color=pc.WARNING, lw=1.1, ls="--")
    ax.text(0.5, 0.95, f"pool mean {RMEAN:.2f}", color=pc.WARNING,
            fontsize=9.0, style="italic", ha="center", va="top",
            transform=ax.transAxes, fontweight="bold")

    # abbreviation x-ticks; full cluster-name key lives in the caption
    ax.set_xticks(range(n_clusters))
    ax.set_xticklabels([f"{ab}\n(n={n_c})" for (_, n_c, _), ab in zip(clusters, abbrevs)],
                       fontsize=8.4, color="#0F2B55")
    ax.set_xlim(-0.6, n_clusters - 0.4)
    ax.set_ylim(-0.4, 5)
    ax.set_ylabel("Composite rigor (0-5)")


# ── Panel (d) trend by year (unchanged design) ───────────────────────────────

def _plot_year(ax):
    years = _rigor_by_year()
    yx = [y for y, _, _ in years]
    ym = [m for _, _, m in years]
    yn = [n for _, n, _ in years]
    ax.plot(yx, ym, "-", color="#B9C2D0", lw=1.6, zorder=2)
    dmax = max(ym) or 1
    dcols = [GRAD(0.25 + 0.7 * (m / dmax)) for m in ym]
    ax.scatter(yx, ym, s=[60 + 18 * n for n in yn], c=dcols,
               edgecolor="white", linewidth=0.8, zorder=3)
    ax.axhline(RMEAN, color=pc.WARNING, lw=1.1, ls="--")
    # pool mean — raised to top of axes
    ax.text(0.5, 0.92, f"pool mean {RMEAN:.2f}", color=pc.WARNING,
            fontsize=9.2, style="italic", ha="center", va="top",
            transform=ax.transAxes, fontweight="bold")
    ax.set_xticks(yx)
    ax.set_xticklabels([str(y) for y in yx], rotation=35, ha="right", fontsize=9.4)
    ax.set_xlabel("Publication year")
    ax.set_ylabel("Mean rigor (0-5)")
    ax.set_ylim(0, 5)


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    pc.apply_plot_style()
    fig = plt.figure(figsize=(7.48, 6.6))
    gs = gridspec.GridSpec(2, 2, height_ratios=[1.0, 1.0], width_ratios=[1.0, 1.12],
                           hspace=0.42, wspace=0.5)
    axA = fig.add_subplot(gs[0, 0], projection="polar")
    axB = fig.add_subplot(gs[0, 1])
    axC = fig.add_subplot(gs[1, 0])
    axD = fig.add_subplot(gs[1, 1])

    _plot_radar(axA)
    pc.add_panel_label(axA, "(a)", y=1.12)

    _plot_heatmap(axB)
    pc.add_panel_label(axB, "(b)", y=1.12)

    _plot_strip(axC)
    pc.add_panel_label(axC, "(c)", y=1.12)

    _plot_year(axD)
    pc.add_panel_label(axD, "(d)", y=1.12)

    pc.save_figure(fig, "fig5_rigor.png")

    # data summary for R10
    out = ROOT / "figures" / "fig5_data_summary.csv"
    clusters = _rigor_by_cluster()
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["panel", "key", "value"])
        for key, _ in R1_DIMS:
            w.writerow(["a_radar", key, f"{DIMS[key]['pct_yes']}% ({DIMS[key]['n_yes']}/{N})"])
        for key, _ in R1_DIMS:
            w.writerow(["b_dimension", key, f"{DIMS[key]['pct_yes']} ({DIMS[key]['n_yes']}/{N})"])
        w.writerow(["b_meta", "outcome_level_uncertainty", OUTCOME_UNC.split(" (")[0]])
        for nm, n, vals in clusters:
            w.writerow(["c_rigor_by_cluster", f"{nm} (n={n})", round(np.mean(vals), 2)])
        for y, n, m in _rigor_by_year():
            w.writerow(["d_rigor_by_year", f"{y} (n={n})", round(m, 2)])
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()

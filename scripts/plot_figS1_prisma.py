"""Fig S1 — PRISMA 2020 flow diagram (sandbox-groundwater hybrid critical review).

Moved to SI per user (2026-05-31); main figures are the five pillars + workflow.
All counts read from manuscript_stats.json (schema-first, single source of truth).
Exports figS1_data_summary.csv for validate_manuscript cross-check.

Run: python scripts/plot_figS1_prisma.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
STATS = json.loads((ROOT / "manuscript_stats.json").read_text())
C = STATS["corpus"]

# numbers (single source of truth)
N_ID = C["prisma_identified_n"]          # 123
N_HIGH = C["prisma_pool_high_n"]         # 38
N_CONT = C["prisma_pool_contingent_n"]   # 7
N_UNL = C["prisma_pool_unlikely_n"]      # 78
N_C2 = C["c2_high_contingent_n"]         # 45
N_CROSS = C["c2_cross_cluster_n"]        # 14


def box(ax, x, y, w, h, text, fc, ec="#5B77AF", fs=8, tc="#0F2B55"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                 boxstyle="round,pad=0.02,rounding_size=0.03",
                 linewidth=1.0, edgecolor=ec, facecolor=fc, zorder=2))
    ax.text(x, y, text, ha="center", va="center", fontsize=fs, color=tc, zorder=3, wrap=True)


def arrow(ax, x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                 mutation_scale=11, linewidth=1.0, color="#5B77AF", zorder=1))


def main():
    pc.apply_plot_style()
    cols = pc.SANDBOX_COLORS
    fig, ax = plt.subplots(figsize=(5.0, 6.4))
    ax.set_xlim(0, 10); ax.set_ylim(0, 13); ax.axis("off")

    # Identification
    box(ax, 5, 12, 7.6, 1.1,
        f"Records identified\n(sandbox-groundwater core + supplemental categories A-E)\nn = {N_ID}",
        cols["lavender_mist"])
    arrow(ax, 5, 11.45, 5, 10.75)
    # Screening (full-text via MinerU)
    box(ax, 5, 10.2, 7.6, 1.0,
        f"Full-text screened (MinerU markdown + cluster labeling)\nn = {N_ID}; 0 excluded at screening",
        cols["mist_blue"])
    arrow(ax, 5, 9.7, 5, 9.0)
    # Eligibility — pool-status voting
    box(ax, 5, 8.4, 7.6, 1.0,
        f"Eligibility assessed: pool-status (3-model voting)\nn = {N_ID}",
        cols["mist_blue"])
    arrow(ax, 5, 7.9, 5, 7.1)

    # Three pool-status branches
    box(ax, 2.2, 6.4, 3.0, 1.15, f"HIGH\n(numeric removal)\nn = {N_HIGH}", cols["sky_blue"])
    box(ax, 5.0, 6.4, 2.6, 1.15, f"CONTINGENT\n(qualitative)\nn = {N_CONT}", cols["dusty_pink"])
    box(ax, 7.9, 6.4, 3.0, 1.15, f"UNLIKELY\n(non-remediation)\nn = {N_UNL}", cols["blush_pink"])

    # HIGH + CONTINGENT -> C2 quantitative subset
    arrow(ax, 2.2, 5.82, 3.2, 5.0)
    arrow(ax, 5.0, 5.82, 3.6, 5.0)
    box(ax, 3.3, 4.4, 4.8, 1.2,
        f"C2 quantitative meta-analysis subset\n(HIGH + CONTINGENT)  n = {N_C2}\nof which cross-cluster n = {N_CROSS}",
        cols["slate_blue"], tc="white", fs=8)
    # UNLIKELY -> scoping only
    arrow(ax, 7.9, 5.82, 8.0, 5.0)
    box(ax, 8.0, 4.4, 3.0, 1.2,
        f"Scoping layer only\n(P1/P3/P4)\nn = {N_UNL}", cols["lavender_mist"], fs=8)

    # footer note
    box(ax, 5, 2.7, 8.6, 1.3,
        ("Full corpus (n = %d) feeds scoping pillars P1/P3/P4 + SEM substructure;\n"
         "C2 subset (n = %d) feeds the forest plot (P2) and the full causal SEM (P5)."
         % (N_ID, N_C2)),
        "white", ec="#9CC6E6", fs=7.5)

    ax.set_title("PRISMA 2020 flow — sandbox-groundwater corpus", fontsize=10, color="#0F2B55", pad=6)
    pc.save_figure(fig, "figS1_prisma_flow.png")
    pc.save_figure(fig, "figS1_prisma_flow.pdf")

    # data summary for validate_manuscript cross-check
    out = ROOT / "figures" / "figS1_data_summary.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["stage", "n"])
        for k, v in [("identified", N_ID), ("screened", N_ID), ("HIGH", N_HIGH),
                     ("CONTINGENT", N_CONT), ("UNLIKELY", N_UNL),
                     ("C2_subset", N_C2), ("cross_cluster", N_CROSS)]:
            w.writerow([k, v])
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()

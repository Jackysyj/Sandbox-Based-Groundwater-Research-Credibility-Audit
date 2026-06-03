"""Fig 2 — the credibility gap: claims versus validation (P3 HEADLINE).

A claim-validation Sankey for the 123-paper broad layer. Claim grade (left,
ordinal L0->L3 plus L_none) flows into independently audited validation tier
(right: none / qualitative / quantitative paired). The visual signature is a
near-total drain into the 'none' column: every L3 decision claim and every
L_none terminates unverified, and the only verified ribbons originate from the
generic L2 band.

Built with pure matplotlib (cubic-bezier ribbons), no plotly dependency.

All counts read from manuscript_stats.json (claim_grade_distribution_human_locked,
verified_validation_distribution) and the crosstab in p3_claim_validation.json.
Headline framing numbers (97.6% claim, 4.9% full-corpus paired, 0/12 L3) are
annotated from the truth table. The 42-paper C2 cluster is kept visually and
textually distinct from the 45-paper pool used in Figs 1/3/4.

Output: PNG only @ 300 DPI. Run: python scripts/plot_fig2_claim_sankey.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import numpy as np
from matplotlib.path import Path as MPath
import matplotlib.patches as mpatches

import sys
sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
STATS = json.loads((ROOT / "manuscript_stats.json").read_text())
CV = json.loads((ROOT / "data/extracted/p3_claim_validation.json").read_text())

P3 = STATS["p3_claim_validation_asymmetry"]
CLAIM_DIST = P3["claim_grade_distribution_human_locked"]
VAL_DIST = P3["verified_validation_distribution"]
FRAMING = P3["asymmetry_by_framing"]
CROSSTAB = CV["claim_x_validation_crosstab"]

# claim grades ordered weakest->strongest stakes (top->bottom on the left axis)
CLAIM_ORDER = ["L_none", "L0_disclaimer", "L1_futurework", "L2_generic", "L3_decision"]
CLAIM_LABEL = {
    "L_none": "No codable claim",
    "L0_disclaimer": "Disclaimer",
    "L1_futurework": "Future-work",
    "L2_generic": "Generic relevance",
    "L3_decision": "Decision-grade",
}
VAL_ORDER = ["none", "qualitative", "quantitative_paired"]
VAL_LABEL = {
    "none": "No validation",
    "qualitative": "Qualitative",
    "quantitative_paired": "Quantitative paired",
}
# colour: claim strength deep->light; validation none=rose(gap), verified=blue
CLAIM_COLOR = {
    "L_none": "#D8D4EA", "L0_disclaimer": "#D4E4F2", "L1_futurework": "#9CC6E6",
    "L2_generic": "#5B77AF", "L3_decision": "#0F2B55",
}
VAL_COLOR = {
    "none": pc.WARNING, "qualitative": "#9CC6E6", "quantitative_paired": "#0F2B55",
}

TOTAL = STATS["p3_claim_validation_asymmetry"]["n_broad_layer"]  # 123
GAP = 1.2          # vertical gap units between node boxes
X_LEFT, X_RIGHT = 0.0, 1.0
BAR_W = 0.045


def _stack(order, dist):
    """Return {key: (y0, y1)} stacked top->bottom with gaps, total height ~ TOTAL."""
    pos = {}
    y = float(TOTAL + GAP * (len(order) - 1))
    for k in order:
        h = dist[k]
        pos[k] = (y - h, y)
        y -= h + GAP
    return pos


def ribbon(ax, x0, y0a, y0b, x1, y1a, y1b, color, alpha=0.55):
    """Draw a cubic-bezier flow ribbon from left edge (y0a..y0b) to right (y1a..y1b)."""
    cx = (x0 + x1) / 2.0
    verts = [
        (x0, y0a), (cx, y0a), (cx, y1a), (x1, y1a),       # top edge L->R
        (x1, y1b), (cx, y1b), (cx, y0b), (x0, y0b),       # bottom edge R->L
        (x0, y0a),
    ]
    codes = [MPath.MOVETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4,
             MPath.LINETO, MPath.CURVE4, MPath.CURVE4, MPath.CURVE4, MPath.CLOSEPOLY]
    ax.add_patch(mpatches.PathPatch(MPath(verts, codes), facecolor=color,
                                    edgecolor="none", alpha=alpha))


def main():
    pc.apply_plot_style()
    fig = plt.figure(figsize=(7.48, 9.1))
    gs = gridspec.GridSpec(2, 1, height_ratios=[1.55, 0.82], hspace=0.26)
    ax = fig.add_subplot(gs[0])     # (a) Sankey keeps the transData logic below
    axB = fig.add_subplot(gs[1])    # (b) validation rate by framing (dumbbell)

    left = _stack(CLAIM_ORDER, CLAIM_DIST)
    right = _stack(VAL_ORDER, VAL_DIST)

    # draw flows: consume each node top->bottom in order
    left_cursor = {k: left[k][1] for k in CLAIM_ORDER}    # start at top of each left box
    right_cursor = {k: right[k][1] for k in VAL_ORDER}
    for ck in CLAIM_ORDER:
        row = CROSSTAB.get(ck, {})
        for vk in VAL_ORDER:
            n = row.get(vk, 0)
            if n <= 0:
                continue
            y0b = left_cursor[ck]
            y0a = y0b - n
            y1b = right_cursor[vk]
            y1a = y1b - n
            # verified flows (qualitative/quant) drawn in their validation colour, opaque
            is_verified = vk != "none"
            col = VAL_COLOR[vk] if is_verified else CLAIM_COLOR[ck]
            ribbon(ax, X_LEFT + BAR_W, y0a, y0b, X_RIGHT - BAR_W, y1a, y1b,
                   col, alpha=0.85 if is_verified else 0.45)
            left_cursor[ck] = y0a
            right_cursor[vk] = y1a

    # node bars + labels
    for k in CLAIM_ORDER:
        y0, y1 = left[k]
        ax.add_patch(mpatches.Rectangle((X_LEFT, y0), BAR_W, y1 - y0,
                                        facecolor=CLAIM_COLOR[k], edgecolor="white", lw=0.6))
        ax.text(X_LEFT - 0.012, (y0 + y1) / 2, f"{CLAIM_LABEL[k]}  ({CLAIM_DIST[k]})",
                ha="right", va="center", fontsize=10.9,
                color="#0F2B55", fontweight="bold" if k == "L3_decision" else "normal")
    for k in VAL_ORDER:
        y0, y1 = right[k]
        ax.add_patch(mpatches.Rectangle((X_RIGHT - BAR_W, y0), BAR_W, y1 - y0,
                                        facecolor=VAL_COLOR[k], edgecolor="white", lw=0.6))
        ax.text(X_RIGHT + 0.012, (y0 + y1) / 2, f"{VAL_LABEL[k]}  ({VAL_DIST[k]})",
                ha="left", va="center", fontsize=10.9, color="#0F2B55")

    # column headers (axis labels for the flow, not a descriptive title)
    ax.text(X_LEFT + BAR_W / 2, TOTAL + GAP * 4 + 3.5, "Claim grade",
            ha="center", va="bottom", fontsize=13, fontweight="bold", color="#0F2B55")
    ax.text(X_RIGHT - BAR_W / 2, TOTAL + GAP * 4 + 3.5, "Validation tier (audited)",
            ha="center", va="bottom", fontsize=13, fontweight="bold", color="#0F2B55")

    ax.set_xlim(-0.30, 1.32)
    ax.set_ylim(-12, TOTAL + GAP * 4 + 8)
    ax.axis("off")
    pc.add_panel_label(ax, "(a)", x=-0.13, y=1.04)

    # ===== panel (b): dumbbell — claim vs both validation rates by framing =====
    # different question from the Sankey flow: how BOTH the any-verified and the
    # paired rate collapse toward zero as the claim framing tightens.
    full = FRAMING["A_full_corpus_123"]
    c2 = FRAMING["E_C2_remediation_cluster"]
    l3 = FRAMING["C_strong_decision_claim_L3"]
    frames = [
        ("Full corpus", full["n"], full["pct_any_verified_labfield"], full["pct_quant_paired"]),
        ("Remediation cluster", c2["n"], c2["pct_any_verified_labfield"], c2["pct_quant_paired"]),
        ("Decision-grade claims", l3["n"], l3["pct_any_verified_labfield"], l3["pct_quant_paired"]),
    ]
    ypos = list(range(len(frames)))
    labels = [f"{nm}\n(n={n})" for nm, n, _, _ in frames]
    C_ANY = pc.SANDBOX_COLORS["slate_blue"]
    C_PAIR = pc.WARNING
    for y, (nm, n, any_v, paired) in zip(ypos, frames):
        axB.plot([paired, any_v], [y, y], color="#B9C2D0", lw=2.2, zorder=1)
        same_value = abs(any_v - paired) < 1e-9
        any_y = y - 0.08 if same_value else y
        paired_y = y + 0.08 if same_value else y
        axB.scatter([any_v], [any_y], s=150, color=C_ANY, edgecolor="white", linewidth=1.0, zorder=3)
        axB.scatter([paired], [paired_y], s=150, color=C_PAIR, edgecolor="white", linewidth=1.0, zorder=3)
        any_label = f"{any_v:.1f}%" if any_v > 0 else "0%"
        paired_label = f"{paired:.1f}%" if paired > 0 else "0%"
        axB.text(any_v + 0.25, any_y - 0.14, any_label, va="bottom", ha="left",
                 fontsize=10.2, color=C_ANY, fontweight="bold")
        axB.text(paired - 0.25, paired_y + 0.22, paired_label, va="top", ha="right",
                 fontsize=10.2, color=C_PAIR, fontweight="bold")
    axB.set_yticks(ypos)
    axB.set_yticklabels(labels, fontsize=10.2)
    axB.set_ylim(-0.6, len(frames) - 0.4)
    axB.invert_yaxis()
    axB.set_xlabel("Validation rate (% of papers)")
    axB.set_xlim(-0.4, max(full["pct_any_verified_labfield"], 8) * 1.25)
    # legend distinguishing the two dots (the only on-figure text, kept short)
    from matplotlib.lines import Line2D
    leg = [Line2D([0], [0], marker="o", color="w", markerfacecolor=C_ANY, markersize=11,
                  label="any verified lab-field"),
           Line2D([0], [0], marker="o", color="w", markerfacecolor=C_PAIR, markersize=11,
                  label="quantitative paired")]
    axB.legend(handles=leg, loc="lower right", frameon=False, fontsize=9.6)
    pc.add_panel_label(axB, "(b)", x=-0.13, y=1.06)

    pc.save_figure(fig, "fig3_claim_validation.png")

    # data summary for R10 cross-check
    out = ROOT / "figures" / "fig2_data_summary.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["claim_grade", "validation_tier", "n"])
        for ck in CLAIM_ORDER:
            for vk, n in CROSSTAB.get(ck, {}).items():
                w.writerow([ck, vk, n])
        w.writerow(["_framing", "full_corpus_any/paired",
                    f"{full['pct_any_verified_labfield']}/{full['pct_quant_paired']}"])
        w.writerow(["_framing", "c2_n42_any/paired",
                    f"{c2['pct_any_verified_labfield']}/{c2['pct_quant_paired']}"])
        w.writerow(["_framing", f"L3_n{l3['n']}_any/paired",
                    f"{l3['pct_any_verified_labfield']}/{l3['pct_quant_paired']}"])
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()

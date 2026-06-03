"""Graphical abstract — the sandbox credibility gap (JHM, 5 x 13 cm banner).

Editor-in-10-seconds story, left -> right:
  (1) 123 sandbox studies of groundwater remediation (broad corpus).
  (2) THE GAP: 97.6% claim field relevance, but only 4.9% show paired validation,
      and 0 of 12 decision-grade claims are validated. (P3 headline, pre-registered)
  (3) WHY: experiments sit far from the field. 60.5% depart on >=2 of the 3
      near-complete realism axes (time, water, scale; conc. excluded, codable
      for only 22/45). Exploratory, post-hoc audit.

All numbers read from manuscript_stats.json (truth table). Sized for legibility
at 5 cm x 13 cm. Output: PNG only @ 300 DPI (user pref).
Run: python scripts/plot_graphical_abstract.py
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

import sys
sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
STATS = json.loads((ROOT / "manuscript_stats.json").read_text())

P3 = STATS["p3_claim_validation_asymmetry"]
REAL = STATS["p3_realism_audit"]
CLAIM_PCT = P3["field_relevance_claimed_yes_pct"]            # 97.6
PAIRED_PCT = P3["asymmetry_by_framing"]["A_full_corpus_123"]["pct_quant_paired"]  # 4.9
L3_N = P3["asymmetry_by_framing"]["C_strong_decision_claim_L3"]["n"]              # 12
N_BROAD = P3["n_broad_layer"]                                # 123
GE2_PCT = REAL["claim_validation_asymmetry"]["pct_departing_ge2_axes"]            # 60.5

NAVY = "#0F2B55"
SLATE = pc.SANDBOX_COLORS["slate_blue"]
ROSE = pc.SANDBOX_COLORS["rose_mauve"]
SKY = pc.SANDBOX_COLORS["sky_blue"]
PINK = pc.SANDBOX_COLORS["blush_pink"]


def arrow(ax, x0, x1, y=0.5):
    ax.annotate("", xy=(x1, y), xytext=(x0, y),
                arrowprops=dict(arrowstyle="-|>", color=NAVY, lw=1.6,
                                shrinkA=0, shrinkB=0))


def main():
    pc.apply_plot_style()
    # 13 cm x 5 cm banner
    fig = plt.figure(figsize=(13 / 2.54, 5 / 2.54))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # ---- Zone 1: the corpus ----
    ax.add_patch(mpatches.FancyBboxPatch((0.015, 0.30), 0.20, 0.46,
                 boxstyle="round,pad=0.012,rounding_size=0.02",
                 facecolor=PINK, edgecolor=SLATE, lw=1.0))
    ax.text(0.115, 0.625, f"{N_BROAD}", ha="center", va="center",
            fontsize=22, fontweight="bold", color=NAVY)
    ax.text(0.115, 0.45, "sandbox studies\nof groundwater\nremediation",
            ha="center", va="center", fontsize=10.4, color=NAVY)
    ax.text(0.115, 0.86, "Sandbox literature", ha="center", va="center",
            fontsize=11.3, fontweight="bold", color=SLATE)

    arrow(ax, 0.225, 0.285)

    # CHUNK_2_PLACEHOLDER

    # ---- Zone 2: THE GAP (headline) ----
    ax.text(0.55, 0.92, "The credibility gap", ha="center", va="center",
            fontsize=12.5, fontweight="bold", color=NAVY)

    # claimed bar (tall, slate) vs validated bar (tiny, rose) on a shared baseline
    base_y = 0.22
    max_h = 0.50
    x_claim, x_val = 0.40, 0.56
    bw = 0.085
    h_claim = max_h
    h_val = max_h * (PAIRED_PCT / CLAIM_PCT)  # proportional, ~5% of the claim bar
    ax.add_patch(mpatches.Rectangle((x_claim - bw / 2, base_y), bw, h_claim,
                 facecolor=SLATE, edgecolor="white", lw=0.8))
    ax.add_patch(mpatches.Rectangle((x_val - bw / 2, base_y), bw, max(h_val, 0.012),
                 facecolor=ROSE, edgecolor="white", lw=0.8))
    ax.text(x_claim, base_y + h_claim + 0.05, f"{CLAIM_PCT:.1f}%",
            ha="center", va="bottom", fontsize=14, fontweight="bold", color=SLATE)
    ax.text(x_claim, base_y - 0.04, "claim relevance", ha="center", va="top",
            fontsize=9.3, color=NAVY)
    ax.text(x_val, base_y + max(h_val, 0.012) + 0.05, f"{PAIRED_PCT:.1f}%",
            ha="center", va="bottom", fontsize=14, fontweight="bold", color=ROSE)
    ax.text(x_val, base_y - 0.04, "validated", ha="center", va="top",
            fontsize=9.3, color=NAVY)
    ax.text(0.55, 0.015, f"0 of {L3_N} decision-grade claims validated",
            ha="center", va="bottom", fontsize=9.6, style="italic", color=NAVY)

    arrow(ax, 0.66, 0.715)

    # ---- Zone 3: WHY (realism) ----
    ax.add_patch(mpatches.FancyBboxPatch((0.725, 0.30), 0.26, 0.46,
                 boxstyle="round,pad=0.012,rounding_size=0.02",
                 facecolor=PINK, edgecolor=ROSE, lw=1.0))
    ax.text(0.855, 0.625, f"{GE2_PCT:.0f}%", ha="center", va="center",
            fontsize=20, fontweight="bold", color=ROSE)
    ax.text(0.855, 0.44, "depart from the field\non 2+ of 3 realism axes\n(time, water, scale)",
            ha="center", va="center", fontsize=9.6, color=NAVY)
    ax.text(0.855, 0.86, "Why: far from the field", ha="center", va="center",
            fontsize=11.3, fontweight="bold", color=ROSE)


    pc.save_figure(fig, "graphical_abstract.png")
    print("Saved graphical_abstract.png")


if __name__ == "__main__":
    main()

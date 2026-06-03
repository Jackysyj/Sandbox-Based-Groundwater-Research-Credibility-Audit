"""Fig S2 — journal-tier representativeness (B1 defense vs ml4env R4 critique).

Panel (a): tier distribution, full corpus (123) vs C2 forest-plot subset (45),
as stacked bars — shows the C2 subset is 91% leading_env+specialized, directly
rebutting "corpus dominated by low-impact journals".
Panel (b): tier-stratified sensitivity forest (leading_env subset vs full C2) —
DEFERRED until the P2 meta-analysis (meta_analysis.py) exists.

Counts read from manuscript_stats.json journal_tier block (schema-first).
Exports figS2_data_summary.csv.

Run: python scripts/plot_figS2_journal_tier.py
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
JT = json.loads((ROOT / "manuscript_stats.json").read_text())["journal_tier"]

TIERS = ["leading_env", "specialized", "peripheral"]
TIER_LABEL = {"leading_env": "Leading env.\n(ES&T/WR/JHM...)",
              "specialized": "Specialized\n(J Hydrol/JCH...)",
              "peripheral": "Peripheral"}
# warm->cold: peripheral(pink) ... leading(navy) so "more leading" reads as deeper blue
TIER_COLOR = {"leading_env": "#0F2B55", "specialized": "#5B77AF", "peripheral": "#E8B3C6"}


def main():
    pc.apply_plot_style()
    groups = ["Full corpus\n(n=123)", "C2 forest subset\n(n=45)"]
    data = {
        "leading_env":  [JT["all_leading_env_n"],  JT["c2_leading_env_n"]],
        "specialized":  [JT["all_specialized_n"],  JT["c2_specialized_n"]],
        "peripheral":   [JT["all_peripheral_n"],   JT["c2_peripheral_n"]],
    }
    totals = [JT["all_total_n"], JT["c2_total_n"]]

    fig, ax = plt.subplots(figsize=(4.2, 3.6))
    x = range(len(groups))
    bottom = [0.0, 0.0]
    for t in TIERS:
        vals = data[t]
        pcts = [100 * v / tot for v, tot in zip(vals, totals)]
        ax.bar(x, pcts, bottom=bottom, width=0.55, color=TIER_COLOR[t],
               edgecolor="white", linewidth=0.8, label=TIER_LABEL[t])
        for xi, (p, v, b) in enumerate(zip(pcts, vals, bottom)):
            if p > 5:
                ax.text(xi, b + p / 2, f"{v}\n({p:.0f}%)", ha="center", va="center",
                        fontsize=7, color="white" if t != "peripheral" else "#0F2B55")
        bottom = [b + p for b, p in zip(bottom, pcts)]

    ax.set_xticks(list(x)); ax.set_xticklabels(groups, fontsize=8)
    ax.set_ylabel("Share of corpus (%)"); ax.set_ylim(0, 100)
    ax.set_title("Journal-tier composition", fontsize=10, color="#0F2B55")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3,
              frameon=False, fontsize=6.5)
    # annotate the headline defense number
    ax.text(1, 102, f"{JT['c2_leading_plus_specialized_pct']:.0f}% leading+specialized",
            ha="center", va="bottom", fontsize=7, color="#0F2B55", style="italic")
    pc.save_figure(fig, "figS2a_journal_tier.png")
    pc.save_figure(fig, "figS2a_journal_tier.pdf")

    out = ROOT / "figures" / "figS2_data_summary.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["group", "tier", "n", "pct"])
        for gi, g in enumerate(["all", "c2"]):
            tot = totals[gi]
            for t in TIERS:
                v = data[t][gi]
                w.writerow([g, t, v, round(100 * v / tot, 1)])
    print(f"Saved: {out}")
    print("Panel (b) tier-stratified sensitivity forest: DEFERRED until meta_analysis.py exists.")


if __name__ == "__main__":
    main()

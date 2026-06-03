"""Fig S4 - random-forest moderator importance.

Supporting figure for the moderator prescreen used before the multilevel
meta-regression. All values are read from data/extracted/p2_metareg_h4b.json.

Output: PNG only @ 300 DPI. Run: python scripts/plot_figS4_rf_importance.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt

import sys
sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
META = json.loads((ROOT / "data/extracted/p2_metareg_h4b.json").read_text())

LABELS = {
    "log_init_conc": "Initial concentration",
    "log_duration": "Study duration",
    "log_meas_days": "Measurement time",
    "year": "Publication year",
    "rigor": "Rigor score",
    "validates": "Validation tier",
    "scale_class": "Scale class",
}


def main() -> None:
    pc.apply_plot_style()
    rows = META["rf_prescreen"]["ranked"]
    rows = sorted(rows, key=lambda r: r["perm_importance"])
    labels = [LABELS.get(r["moderator"], r["moderator"]) for r in rows]
    vals = [r["perm_importance"] for r in rows]
    errs = [r["sd"] for r in rows]

    fig, ax = plt.subplots(figsize=(5.2, 4.0))
    maxv = max(vals)
    cmap = pc.SANDBOX_GRADIENTS["seq_pink_navy"]
    colors = [cmap(0.25 + 0.7 * (v / maxv)) for v in vals]
    y = range(len(rows))
    ax.barh(list(y), vals, xerr=errs, color=colors, edgecolor="white",
            linewidth=0.7, capsize=3)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=10.5)
    ax.set_xlabel("Permutation importance")
    ax.set_xlim(0, maxv * 1.28)
    for yi, v in zip(y, vals):
        ax.text(v + maxv * 0.025, yi, f"{v:.3f}", va="center",
                fontsize=9.5, color=pc.SANDBOX_COLORS["deep_navy"])

    ax.text(0.98, 0.08,
            f"OOB R2 = {META['rf_prescreen']['oob_r2']:.3f}; complete cases n = {META['rf_prescreen']['n']}",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=9.5,
            color=pc.SANDBOX_COLORS["deep_navy"],
            bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=2))
    pc.save_figure(fig, "figS4_rf_importance.png")

    out = ROOT / "figures/figS4_data_summary.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["moderator", "perm_importance", "sd"])
        for r in META["rf_prescreen"]["ranked"]:
            w.writerow([r["moderator"], r["perm_importance"], r["sd"]])
        w.writerow(["oob_r2", META["rf_prescreen"]["oob_r2"], ""])
        w.writerow(["n_complete", META["rf_prescreen"]["n"], ""])
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()

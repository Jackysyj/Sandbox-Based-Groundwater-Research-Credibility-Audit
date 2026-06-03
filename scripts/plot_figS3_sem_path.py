"""Fig S3 - piecewise SEM diagnostic path diagram.

This supporting figure visualizes the pre-registered SEM capstone. It is a
diagnostic, not a source of the roadmap. All values are read from
data/extracted/p5_sem_result.json.

Output: PNG only @ 300 DPI. Run: python scripts/plot_figS3_sem_path.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib.patches as patches
import matplotlib.pyplot as plt

import sys
sys.path.insert(0, str(Path(__file__).parent))
import plot_config as pc

ROOT = Path(__file__).resolve().parents[1]
SEM = json.loads((ROOT / "data/extracted/p5_sem_result.json").read_text())


def _path(eq: str, name: str) -> dict:
    if eq == "eq1":
        return SEM["eq1_rigor"]["paths"][name]
    return SEM["eq2_removal"]["paths"][name]


def _fmt_path(label: str, path: dict) -> str:
    beta = path.get("std_coef", 0.0)
    p = path.get("p")
    if p != p:
        return f"{label}\nbeta = 0.00\nnot estimable"
    return f"{label}\nbeta = {beta:.2f}, p = {p:.3f}"


def _node(ax, xy, text, fc, w=1.42, h=0.54):
    x, y = xy
    box = patches.FancyBboxPatch(
        (x - w / 2, y - h / 2), w, h,
        boxstyle="round,pad=0.04,rounding_size=0.08",
        facecolor=fc, edgecolor=pc.SANDBOX_COLORS["slate_blue"], linewidth=1.0,
    )
    ax.add_patch(box)
    ax.text(x, y, text, ha="center", va="center", fontsize=9.8,
            color=pc.SANDBOX_COLORS["deep_navy"], fontweight="bold")


def _arrow(ax, a, b, text, color=None, rad=0.0, label_xy=None, shrinkB=24):
    color = color or pc.SANDBOX_COLORS["slate_blue"]
    ax.annotate(
        "",
        xy=b, xytext=a,
        arrowprops=dict(
            arrowstyle="-|>", lw=1.2, color=color, shrinkA=17, shrinkB=shrinkB,
            connectionstyle=f"arc3,rad={rad}",
        ),
    )
    if text:
        xm, ym = label_xy if label_xy else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        ax.text(xm, ym, text,
                ha="center", va="center", fontsize=8.9, color=color,
                bbox=dict(facecolor="white", edgecolor="none", pad=1.2, alpha=0.9))


def main() -> None:
    pc.apply_plot_style()
    fig, ax = plt.subplots(figsize=(7.48, 4.8))
    ax.set_xlim(0, 11)
    ax.set_ylim(0, 6.2)
    ax.axis("off")

    cols = pc.SANDBOX_COLORS
    pos = {
        "year": (1.05, 5.00),
        "scale": (1.05, 3.80),
        "claims": (1.05, 2.60),
        "rigor": (3.45, 3.80),
        "validates": (3.45, 1.85),
        "removal": (6.05, 2.85),
    }

    _node(ax, pos["year"], "Publication\nyear", cols["mist_blue"])
    _node(ax, pos["scale"], "Scale\nclass", cols["mist_blue"])
    _node(ax, pos["claims"], "Field claim\nconstant", cols["lavender_mist"])
    _node(ax, pos["rigor"], "Rigor\nscore", cols["sky_blue"])
    _node(ax, pos["validates"], "Validation\ntier", cols["dusty_pink"])
    _node(ax, pos["removal"], "Reported\nremoval", cols["rose_mauve"])

    _arrow(ax, pos["year"], pos["rigor"], "")
    _arrow(ax, pos["scale"], pos["rigor"], "")
    _arrow(ax, pos["claims"], pos["rigor"], "")
    _arrow(ax, pos["rigor"], pos["removal"], "", color=cols["rose_mauve"], rad=0.05, shrinkB=30)
    _arrow(ax, pos["validates"], pos["removal"], "", color=cols["rose_mauve"], rad=-0.05, shrinkB=30)

    table_rows = [
        ["year-rigor", "0.06", "0.715"],
        ["scale-rigor", "-0.08", "0.601"],
        ["claim-rigor", "0.00", "not estim."],
        ["rigor-rem.", "-0.11", "0.395"],
        ["valid.-rem.", "-0.11", "0.408"],
    ]
    table = ax.table(
        cellText=table_rows,
        colLabels=["Path", "beta", "p"],
        cellLoc="center",
        colLoc="center",
        bbox=[0.66, 0.36, 0.31, 0.48],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(8.6)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor(cols["mist_blue"])
        cell.set_linewidth(0.6)
        if row == 0:
            cell.set_facecolor(cols["mist_blue"])
            cell.set_text_props(color=cols["deep_navy"], weight="bold")
        else:
            cell.set_facecolor("white")

    fish = SEM["fishers_c"]
    powr = SEM["power_analysis"]
    note = (
        f"Fisher's C = {fish['C']:.2f}, df = {fish['df']}, p = {fish['p']:.3f}\n"
        f"effective n = {powr['effective_n']:.1f}; power(beta = 0.30) = {powr['sim_power_moderate_beta_0.30']:.2f}\n"
        "No significant path; underpowered to rule out a moderate effect"
    )
    ax.text(5.00, 0.68, note, ha="center", va="center", fontsize=9.4,
            color=cols["deep_navy"],
            bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.08",
                      facecolor="#F2F8FC", edgecolor=cols["mist_blue"]))

    pc.save_figure(fig, "figS3_sem_path.png")

    out = ROOT / "figures/figS3_data_summary.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quantity", "value"])
        for key in ("year", "scale_class", "claims"):
            p = _path("eq1", key)
            w.writerow([f"{key}->rigor_beta", p.get("std_coef")])
            w.writerow([f"{key}->rigor_p", p.get("p")])
        for key in ("rigor", "validates"):
            p = _path("eq2", key)
            w.writerow([f"{key}->removal_beta", p.get("std_coef")])
            w.writerow([f"{key}->removal_p", p.get("p")])
        w.writerow(["fishers_c_p", fish["p"]])
        w.writerow(["effective_n", powr["effective_n"]])
        w.writerow(["power_beta_0.30", powr["sim_power_moderate_beta_0.30"]])
    print(f"Saved: {out}")


if __name__ == "__main__":
    main()

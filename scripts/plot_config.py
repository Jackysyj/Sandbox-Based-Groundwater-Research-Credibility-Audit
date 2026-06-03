"""
Plot configuration for sandbox-groundwater hybrid critical review.

Themes available (switch by THEME below):
  - "macaron"      : low-saturation pastels, used in PMS-AOPs (JHM)
  - "nature_water" : Nature colorblind-safe palette, used in ML Water (Nature Water)
  - "pillar"       : 5-pillar mapping, used in ML4Env (ES&T)
  - "sandbox"      : user-specified pink->blue warm/cold palette for THIS project
"""

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from pathlib import Path

THEME = "sandbox"

# =============================================================================
# Color Palettes — switch by THEME
# =============================================================================

# sandbox 8-color core (user-specified 2026-05-31), pink (warm) -> blue (cold):
#   Blush Pink #FCE7EC (bg) / Dusty Pink #E8B3C6 (soft data) / Rose Mauve #D79AB7 (accent/warm)
#   Lavender Mist #D8D4EA (bg) / Mist Blue #D4E4F2 (bg)
#   Sky Blue #9CC6E6 (support) / Slate Blue #5B77AF (main) / Deep Navy #0F2B55 (main/emphasis)
SANDBOX_COLORS = {
    "blush_pink": "#FCE7EC", "dusty_pink": "#E8B3C6", "rose_mauve": "#D79AB7",
    "lavender_mist": "#D8D4EA", "mist_blue": "#D4E4F2",
    "sky_blue": "#9CC6E6", "slate_blue": "#5B77AF", "deep_navy": "#0F2B55",
}

THEMES = {
    "macaron": {
        "categorical": [
            "#FFB6C1", "#87CEEB", "#98D8C8", "#F7DC6F",
            "#BB8FCE", "#85C1E2", "#F8C471", "#82E0AA",
            "#F0B27A", "#AED6F1",
        ],
        "warning": "#E07B6C",
        "positive": "#7CB88A",
        "heatmap": "Blues",
    },
    "nature_water": {
        "categorical": [
            "#0077BB", "#33BBEE", "#009988", "#EE7733",
            "#CC3311", "#EE3377", "#BBBBBB",
        ],
        "warning": "#CC3311",
        "positive": "#009988",
        "heatmap": "Blues",
    },
    "pillar": {
        "categorical": [
            "#7EAAC4", "#A3C9A8", "#E8B87C", "#C49BBB",
            "#D4897C", "#8DBEB5", "#D4B96A", "#9BAFD4",
            "#C7A07C", "#A8C5D6",
        ],
        "warning": "#E07B6C",
        "positive": "#7CB88A",
        "heatmap": LinearSegmentedColormap.from_list(
            "pillar_div", ["#D4897C", "#FFFFFF", "#A3C9A8"]
        ),
    },
    "sandbox": {
        # categorical ordered for max contrast (main -> accent -> support ...)
        "categorical": [
            "#5B77AF",  # slate blue (main data)
            "#D79AB7",  # rose mauve (accent/warm)
            "#9CC6E6",  # sky blue (support)
            "#E8B3C6",  # dusty pink (soft data)
            "#0F2B55",  # deep navy (emphasis)
            "#D8D4EA",  # lavender mist
            "#D4E4F2",  # mist blue
            "#FCE7EC",  # blush pink (lightest)
        ],
        "warning": "#D79AB7",   # rose mauve — used for "empty cell" / flag highlight
        "positive": "#9CC6E6",  # sky blue
        # sequential heatmap (low -> high): blush pink -> lavender -> sky -> navy
        "heatmap": LinearSegmentedColormap.from_list(
            "sandbox_seq", ["#FCE7EC", "#D8D4EA", "#9CC6E6", "#0F2B55"]
        ),
    },
}

# Named gradients for sandbox theme (user-provided 3 schemes). Use per figure:
SANDBOX_GRADIENTS = {
    # sequential, light->dark; good for coverage counts / rigor satisfaction %
    "seq_pink_navy": LinearSegmentedColormap.from_list(
        "seq_pink_navy", ["#FCE7EC", "#D8D4EA", "#9CC6E6", "#0F2B55"]),
    # warm->cold accent sweep; good for emphasis heatmaps
    "rose_to_navy": LinearSegmentedColormap.from_list(
        "rose_to_navy", ["#D79AB7", "#9CC6E6", "#0F2B55"]),
    # main-data heatmap
    "dusty_to_slate": LinearSegmentedColormap.from_list(
        "dusty_to_slate", ["#E8B3C6", "#D4E4F2", "#5B77AF"]),
    # diverging (negative<->positive path coefficients in SEM): rose <-> white <-> slate
    "div_rose_slate": LinearSegmentedColormap.from_list(
        "div_rose_slate", ["#D79AB7", "#FFFFFF", "#5B77AF"]),
}

PALETTE = THEMES[THEME]["categorical"]
WARNING = THEMES[THEME]["warning"]
POSITIVE = THEMES[THEME]["positive"]
HEATMAP_CMAP = THEMES[THEME]["heatmap"]

# =============================================================================
# Figure Sizes (inches; matches Nature/ACS column widths)
# =============================================================================

FIGURE_SIZE_SINGLE = (3.5, 2.8)
FIGURE_SIZE_1_5 = (5.5, 4.0)
FIGURE_SIZE_DOUBLE = (7.48, 5.0)   # 190 mm double-column (JHM) at the chosen DPI
FIGURE_SIZE_FULL = (7.48, 9.0)
DPI = 300

# JHM double-column width is 190 mm = 7.48 in. At DPI below, a full-width
# figure is 190 mm wide on the page. Pixel width = 7.48 * DPI (e.g. 2244 px @ 300).
WIDTH_DOUBLE_MM = 190
WIDTH_DOUBLE_IN = 190 / 25.4   # 7.48 in

# =============================================================================
# Font Sizes — preview vs submission
# =============================================================================
# Enlarged 2026-06-02 for readability on 190 mm double-column figures
# (user directive: bigger fonts across all figures). Inline ax.text() sizes in
# the plot scripts were raised in proportion; keep them >= 9 pt.

FONT_SIZES = {
    "panel_label": 14,
    "title": 14,
    "axis_label": 13,
    "tick_label": 11,
    "legend": 11,
    "annotation": 10,
}

LINE_WIDTHS = {
    "spine": 0.8,
    "grid": 0.5,
    "main": 1.5,
    "secondary": 1.0,
}

# =============================================================================
# Output
# =============================================================================

BASE_DIR = Path(__file__).parent.parent
FIGURE_DIR = BASE_DIR / "figures"
FIGURE_DIR.mkdir(exist_ok=True)


def apply_plot_style(font_sizes=None):
    fs = font_sizes or FONT_SIZES
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
        "font.size": fs["tick_label"],
        "axes.titlesize": fs["title"],
        "axes.labelsize": fs["axis_label"],
        "xtick.labelsize": fs["tick_label"],
        "ytick.labelsize": fs["tick_label"],
        "legend.fontsize": fs["legend"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": LINE_WIDTHS["spine"],
        "axes.grid": False,
        "figure.dpi": DPI,
        "figure.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.bbox": "tight",
        "savefig.dpi": DPI,
    })


def add_panel_label(ax, label, font_sizes=None, x=-0.12, y=1.05):
    fs = font_sizes or FONT_SIZES
    ax.text(x, y, label, transform=ax.transAxes,
            fontsize=fs["panel_label"], fontweight="bold",
            va="top", ha="left")


def save_figure(fig, filename, dpi=None):
    out = FIGURE_DIR / filename
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=dpi or DPI, bbox_inches="tight", facecolor="white")
    print(f"Saved: {out}")
    plt.close(fig)

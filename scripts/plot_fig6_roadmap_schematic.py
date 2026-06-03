"""Fig 6 roadmap schematic source generator.

Creates a draw.io source file for the Section 8 roadmap schematic. The PNG is
exported with tools/drawio/export.sh so the editable draw.io file stays the
authoritative source.

Run:
  python scripts/plot_fig6_roadmap_schematic.py
  ../tools/drawio/export.sh figures/fig6_roadmap_schematic.drawio figures/fig6_roadmap_schematic.png 4
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "figures" / "fig6_roadmap_schematic.drawio"

COL = {
    "navy": "#0F2B55",
    "slate": "#5B77AF",
    "sky": "#9CC6E6",
    "mist": "#D4E4F2",
    "rose": "#D79AB7",
    "dusty": "#E8B3C6",
    "blush": "#FCE7EC",
    "lavender": "#D8D4EA",
    "page": "#FFFFFF",
    "panel": "#F2F8FC",
    "line": "#CBDDEA",
}


@dataclass
class Cell:
    id: str
    value: str
    style: str
    x: float
    y: float
    w: float
    h: float
    vertex: bool = True


class Diagram:
    def __init__(self) -> None:
        self.cells: list[str] = [
            '<mxCell id="0"/>',
            '<mxCell id="1" parent="0"/>',
        ]

    def add_box(self, c: Cell) -> None:
        value = escape(c.value).replace("\n", "&#xa;")
        self.cells.append(
            f'<mxCell id="{c.id}" value="{value}" style="{c.style}" '
            f'vertex="1" parent="1"><mxGeometry x="{c.x}" y="{c.y}" '
            f'width="{c.w}" height="{c.h}" as="geometry"/></mxCell>'
        )

    def add_edge(
        self,
        id_: str,
        source: str,
        target: str,
        style: str,
        value: str = "",
    ) -> None:
        value = escape(value).replace("\n", "&#xa;")
        self.cells.append(
            f'<mxCell id="{id_}" value="{value}" style="{style}" edge="1" '
            f'parent="1" source="{source}" target="{target}">'
            '<mxGeometry relative="1" as="geometry"/></mxCell>'
        )

    def add_edge_abs(
        self,
        id_: str,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        style: str,
        value: str = "",
    ) -> None:
        value = escape(value).replace("\n", "&#xa;")
        self.cells.append(
            f'<mxCell id="{id_}" value="{value}" style="{style}" edge="1" parent="1">'
            '<mxGeometry relative="1" as="geometry">'
            f'<mxPoint x="{x0}" y="{y0}" as="sourcePoint"/>'
            f'<mxPoint x="{x1}" y="{y1}" as="targetPoint"/>'
            '</mxGeometry></mxCell>'
        )

    def render(self) -> str:
        cells = "\n    ".join(self.cells)
        return (
            '<mxGraphModel dx="1200" dy="760" grid="0" gridSize="10" guides="1" '
            'tooltips="1" connect="1" arrows="1" fold="1" page="1" '
            'pageScale="1" pageWidth="560" pageHeight="420" math="0" shadow="0">\n'
            "  <root>\n"
            f"    {cells}\n"
            "  </root>\n"
            "</mxGraphModel>\n"
        )


def style_box(fill: str, stroke: str, font: str = COL["navy"], size: int = 11) -> str:
    return (
        "rounded=1;whiteSpace=wrap;html=1;arcSize=10;"
        f"fillColor={fill};strokeColor={stroke};strokeWidth=1.2;"
        f"fontColor={font};fontSize={size};fontFamily=Arial;"
        "align=center;verticalAlign=middle;spacing=6;"
    )


def style_header(fill: str, stroke: str, font: str = COL["navy"]) -> str:
    return (
        "rounded=1;whiteSpace=wrap;html=1;arcSize=22;"
        f"fillColor={fill};strokeColor={stroke};strokeWidth=1.2;"
        f"fontColor={font};fontSize=11;fontStyle=1;fontFamily=Arial;"
        "align=center;verticalAlign=middle;"
    )


def style_text(font: str = COL["navy"], size: int = 10, bold: bool = False) -> str:
    return (
        "text;html=1;strokeColor=none;fillColor=none;whiteSpace=wrap;"
        f"fontColor={font};fontSize={size};fontFamily=Arial;"
        f"fontStyle={1 if bold else 0};align=center;verticalAlign=middle;"
    )


def style_icon(fill: str, stroke: str, font: str = COL["navy"], size: int = 13) -> str:
    return (
        "ellipse;whiteSpace=wrap;html=1;aspect=fixed;"
        f"fillColor={fill};strokeColor={stroke};strokeWidth=1.1;"
        f"fontColor={font};fontSize={size};fontStyle=1;fontFamily=Arial;"
        "align=center;verticalAlign=middle;"
    )


def main() -> None:
    d = Diagram()

    # Background bands.
    d.add_box(Cell("bg", "", "rounded=0;fillColor=#FFFFFF;strokeColor=none;", 0, 0, 560, 420))
    for cid, x, w, fill, stroke in [
        ("lane_gap", 18, 150, COL["blush"], "#E6D2DB"),
        ("lane_claim", 186, 150, "#FAF6FC", "#DCD6E4"),
        ("lane_burden", 354, 188, COL["panel"], COL["line"]),
    ]:
        d.add_box(Cell(cid, "", f"rounded=1;arcSize=5;fillColor={fill};strokeColor={stroke};strokeWidth=1;", x, 50, w, 346))

    # Column headers.
    d.add_box(Cell("h_gap", "Audit gaps", style_header(COL["dusty"], "#B06A8C"), 28, 64, 132, 28))
    d.add_box(Cell("h_claim", "Claim ladder", style_header(COL["lavender"], "#9C95C0"), 196, 64, 128, 28))
    d.add_box(Cell("h_burden", "Minimum evidence burden", style_header(COL["sky"], COL["slate"]), 364, 64, 168, 28))

    # Small top note replaces a title and keeps caption as the descriptive title.
    d.add_box(Cell("top_note", "from measured gaps to field-claim design rules", style_text(COL["slate"], 9, False), 124, 18, 312, 22))

    # Left: audit gaps.
    gaps = [
        ("g1", "!", "Design-space\nempty cells\nlarge scale 1/45", 112),
        ("g2", "!", "Validation gap\npaired validation\n6/123", 180),
        ("g3", "!", "Realism departures\n2+ axes\n60.5%", 248),
        ("g4", "!", "Reporting rigor\nusable uncertainty\n0/166", 316),
    ]
    for cid, icon, label, y in gaps:
        d.add_box(Cell(f"{cid}_i", icon, style_icon(COL["rose"], "#B06A8C", "#FFFFFF"), 34, y + 7, 24, 24))
        d.add_box(Cell(cid, label, style_box("#FFFFFF", "#E6D2DB", COL["navy"], 10), 66, y, 88, 38))

    # Middle: claim ladder.
    claim_items = [
        ("c1", "Mechanism-only\nstudy", 112, COL["mist"], COL["slate"]),
        ("c2", "Field-relevance\nclaim", 180, COL["sky"], COL["slate"]),
        ("c3", "Remediation-design\nclaim", 248, COL["dusty"], "#B06A8C"),
        ("c4", "Decision-grade\nclaim", 316, COL["rose"], "#B06A8C"),
    ]
    for cid, label, y, fill, stroke in claim_items:
        font = "#FFFFFF" if cid == "c4" else COL["navy"]
        d.add_box(Cell(cid, label, style_box(fill, stroke, font, 10), 206, y, 110, 38))

    # Connector arrows from gaps to ladder and ladder to burdens.
    edge_style = (
        "endArrow=block;html=1;rounded=1;strokeWidth=1.2;"
        f"strokeColor={COL['slate']};edgeStyle=orthogonalEdgeStyle;"
    )
    for i, y in enumerate([131, 199, 267, 335], 1):
        d.add_edge_abs(f"e_gap_{i}", 154, y, 206, y, edge_style)

    # Subtle vertical ladder line.
    for i, (y0, y1) in enumerate([(150, 180), (218, 248), (286, 316)], 1):
        d.add_edge_abs(
            f"e_ladder_{i}",
            261,
            y0,
            261,
            y1,
            "endArrow=block;html=1;rounded=1;strokeWidth=1;"
            f"strokeColor={COL['rose']};edgeStyle=orthogonalEdgeStyle;dashed=1;",
        )

    # Right: evidence burdens in a stable two-column grid.
    burdens = [
        ("b1", "Clear claim scope\nno field overclaim", 366, 106, 162, 34, COL["mist"], COL["slate"], "✓"),
        ("b2", "Real groundwater\nor justified matrix", 366, 157, 76, 46, COL["sky"], COL["slate"], "H2O"),
        ("b3", "Field-level\nconcentration", 452, 157, 76, 46, COL["sky"], COL["slate"], "◎"),
        ("b4", "Run \u2265 90 d", 366, 226, 76, 42, COL["dusty"], "#B06A8C", "◷"),
        ("b5", "Scale \u2265 2 m", 452, 226, 76, 42, COL["dusty"], "#B06A8C", "⌐"),
        ("b6", "Paired field or\npilot validation", 366, 302, 76, 48, COL["rose"], "#B06A8C", "↔"),
        ("b7", "Dense monitoring\nas primary measurement", 452, 302, 76, 48, COL["lavender"], "#9C95C0", "▦"),
    ]
    for cid, label, x, y, w, h, fill, stroke, icon in burdens:
        d.add_box(Cell(cid, label, style_box("#FFFFFF", stroke, COL["navy"], 8), x, y, w, h))
        font = "#FFFFFF" if cid == "b6" else COL["navy"]
        icon_size = 10 if icon == "H2O" else 13
        d.add_box(Cell(f"{cid}_i", icon, style_icon(fill, stroke, font, icon_size), x + 5, y - 11, 22, 22))

    # Claim-to-burden connectors: cumulative burden.
    for i, (y0, y1) in enumerate([(131, 123), (199, 180), (267, 247), (335, 326)], 1):
        d.add_edge_abs(f"e_claim_burden_{i}", 316, y0, 366, y1, edge_style)

    # Bottom caption-like micro-labels inside the figure, kept short.
    d.add_box(Cell("foot_l", "pink = measured gap", style_text("#B06A8C", 8, False), 32, 398, 124, 16))
    d.add_box(Cell("foot_r", "blue = design specification", style_text(COL["slate"], 8, False), 382, 398, 152, 16))

    OUT.write_text(d.render(), encoding="utf-8")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()

"""Brand of the project: colours, fonts and logo for figures, poster and report.

Rules and meaning of the colours: docs/design/README.md. The web app uses the same values in
``web/src/tokens.css``; ``scripts/build_brand_assets.py`` writes the logo files.
Main rule: orange always means "something is missing here", red is only for the 112 notice.
"""

from __future__ import annotations

from pathlib import Path

NAVY = "#10263B"  # logo, text
BLUE = "#14507F"  # covered, buttons
LIGHT = "#E4EDF4"  # surfaces
ORANGE = "#F26A1B"  # gaps only
RED = "#C1121F"  # 112 notice only
MUTED = "#44586B"  # secondary text, axes
MAP_BG = "#F3F6F8"
LINE = "#C9D5DF"  # hairlines, grid lines
WHITE = "#FFFFFF"

# Distance to the next AED, close -> far (≤ 100, 200, 300, 500 m)
NEAR = ("#14507F", "#3D7EB0", "#7AA9CC", "#B5CFE3")
# Share of people reached, low (gap) -> high (covered)
COVERAGE = ("#F26A1B", "#F7B083", "#DCE7F0", "#7AA9CC", "#14507F")
NO_DATA = "#C9D2DA"

# Heart on a 5 x 5 grid (row, column from the top left); one cell is missing
HEART = tuple(
    (r, c) for r, cols in enumerate(((1, 3), range(5), range(5), (1, 2, 3), (2,))) for c in cols
)
MISSING = (1, 3)
CELL = 0.9  # edge length of a cell relative to the grid step

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
HEAD_FONT = "Barlow"
BODY_FONT = "Source Sans 3"


def use_style() -> None:
    """Register the fonts and set matplotlib defaults (call once before drawing)."""
    import matplotlib as mpl
    from matplotlib import font_manager

    for path in sorted(FONT_DIR.glob("*.ttf")):
        font_manager.fontManager.addfont(str(path))
    mpl.rcParams.update(
        {
            "font.family": [BODY_FONT, "DejaVu Sans"],  # DejaVu for signs like ≤ and →
            "font.size": 11,
            "text.color": NAVY,
            "axes.labelcolor": MUTED,
            "axes.edgecolor": LINE,
            "axes.titlecolor": NAVY,
            "axes.titlelocation": "left",
            "axes.titlesize": 15,
            "axes.titleweight": "bold",
            "axes.titlepad": 12,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.axisbelow": True,
            "axes.prop_cycle": mpl.cycler(color=[BLUE, NEAR[2], NAVY, NEAR[3]]),
            "grid.color": LIGHT,
            "grid.linewidth": 1.0,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "legend.frameon": False,
            "figure.facecolor": WHITE,
            "savefig.facecolor": WHITE,
            "savefig.dpi": 200,
            "savefig.bbox": "tight",
        }
    )


def title(ax, text: str, subtitle: str | None = None) -> None:
    """Headline in Barlow Bold (the message of the figure), optional muted second line."""
    ax.set_title(text, fontfamily=HEAD_FONT, fontweight="bold", pad=30 if subtitle else 12)
    if subtitle:
        ax.annotate(
            subtitle,
            (0, 1),
            (0, 10),
            xycoords="axes fraction",
            textcoords="offset points",
            color=MUTED,
            fontsize=10.5,
            va="bottom",
        )


def draw_heart(ax, x: float, y: float, size: float, color: str = NAVY, missing: str = ORANGE):
    """Logo heart in data coordinates; (x, y) = top left corner, y axis pointing up."""
    from matplotlib.patches import Rectangle

    step = size / 5
    for r, c in HEART:
        ax.add_patch(
            Rectangle(
                (x + c * step, y - (r + CELL) * step),
                CELL * step,
                CELL * step,
                facecolor=missing if (r, c) == MISSING else color,
                edgecolor="none",
            )
        )


# ----------------------------------------------------------------- figures for the report

PAGE_WIDTH = 6.3  # inches = 16 cm, text width of the report: 8 pt in a figure are 8 pt in print
_compact = False


def use_print_style(compact: bool = False) -> None:
    """``use_style`` with font sizes for figures that are printed 16 cm wide.

    ``compact``: lower figures without headline, subtitle and source, for a text with captions.
    """
    import matplotlib as mpl

    global _compact
    _compact = compact
    use_style()
    sizes = {"font.size": 9.5, "axes.titlesize": 10.5, "axes.titlepad": 6}
    mpl.rcParams.update(sizes | {"ytick.alignment": "center"})


def page_figure(height: float, rows: int = 1, cols: int = 1, **kwargs):
    """New figure in the text width of the report; returns (figure, axes)."""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    height *= 0.78 if _compact else 1
    fig = Figure(figsize=(PAGE_WIDTH, height), layout="constrained")
    FigureCanvasAgg(fig)
    return fig, fig.subplots(rows, cols, **kwargs)


def _wrap(fig, text: str, **font) -> str:
    """Break ``text`` to the width of the figure, all lines about equally long."""
    from matplotlib.font_manager import FontProperties

    prop, full = FontProperties(**font), fig.get_figwidth() * fig.dpi
    measure = fig.canvas.get_renderer().get_text_width_height_descent

    def lines(limit: float) -> list[str]:
        out = [""]
        for word in text.split(" "):
            longer = f"{out[-1]} {word}".strip()
            if out[-1] and measure(longer, prop, False)[0] > limit:
                out.append(word)
            else:
                out[-1] = longer
        return out

    best = lines(full)
    for share in (0.95, 0.9, 0.85, 0.8, 0.75, 0.7, 0.65, 0.6, 0.55):
        if len(narrower := lines(share * full)) > len(best):
            break
        best = narrower
    return "\n".join(best)


def headline(
    fig, text: str, subtitle: str = "", source: str = "", legend_of: object = None
) -> None:
    """Headline (= message), muted subtitle above and source line below the whole figure.

    ``legend_of``: axes whose legend goes in one row between the subtitle and the plot.
    """
    height, y = fig.get_figheight(), 1.0
    if legend_of is not None:
        place = {"bbox_to_anchor": (0, 1), "bbox_transform": fig.transFigure, "borderaxespad": 0.2}
        entries = legend_of.get_legend_handles_labels()
        fig.legend(*entries, loc="lower left", ncols=3, borderpad=0, handlelength=1.5, **place)
        y += 0.24 / height
    if _compact:
        return
    small = {"family": BODY_FONT, "size": 9.5}
    big = {"family": HEAD_FONT, "size": 13.5, "weight": "bold"}
    for content, gap, color, font in ((subtitle, 0.1, MUTED, small), (text, 0.05, NAVY, big)):
        if content:
            wrapped = _wrap(fig, content, **font)
            place = {"va": "bottom", "linespacing": 0.95}
            t = fig.text(0, y + gap / height, wrapped, color=color, **place, **font)
            y = t.get_window_extent().y1 / fig.bbox.height
    if source:
        font = {"family": BODY_FONT, "size": 8}
        place = {"va": "top", "linespacing": 0.95}
        fig.text(0, -0.07 / height, _wrap(fig, source, **font), color=MUTED, **place, **font)


def number(value: float, digits: int = 0) -> str:
    """German number format: 1562 -> "1.562", 8.17 with one digit -> "8,2"."""
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def percent(share: float, digits: int = 1) -> str:
    """Share of 1 as German percentage: 0.0817 -> "8,2 %" (no-break space)."""
    return f"{number(100 * share, digits)}\u00a0%"


def percent_axis(ax, axis: str = "y", digits: int = 0) -> None:
    """Tick labels in percent for values from 0 to 1."""
    from matplotlib.ticker import FuncFormatter

    getattr(ax, f"{axis}axis").set_major_formatter(FuncFormatter(lambda v, _: percent(v, digits)))


def source_line(detour: float, stand: str | None = None) -> str:
    """Date, data sources and meaning of the distances, for the end of a figure."""
    date = "" if not stand else "Stand {2}.{1}.{0}. ".format(*str(stand).split("-"))
    return (
        f"{date}Daten: OpenStreetMap-Mitwirkende (ODbL), amtliche Listen, Zensus 2022 (Destatis), "
        f"VG250 (BKG). Luftlinie × {number(detour, 1)}."
    )

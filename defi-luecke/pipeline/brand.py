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

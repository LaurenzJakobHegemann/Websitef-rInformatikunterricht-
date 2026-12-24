"""Logo-Dateien aus pipeline/brand.py erzeugen (SVG, Favicon, App-Symbol).

Die Wortmarke wird aus Barlow Bold in Pfade umgewandelt, damit sie ohne Schrift überall gleich
aussieht. Aufruf:  python scripts/build_brand_assets.py
"""

import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import brand as b  # noqa: E402

OUT = ROOT / "web" / "public" / "brand"
STEP = 20  # grid step of the heart in SVG units


def heart(color: str, missing: str, dx: float = 0, dy: float = 0, outline: bool = False) -> str:
    size = b.CELL * STEP
    parts = []
    for r, c in b.HEART:
        x, y = dx + c * STEP, dy + r * STEP
        if (r, c) == b.MISSING and outline:
            w = 2.5  # one-colour version: open cell
            parts.append(
                f'<rect x="{x + w / 2:g}" y="{y + w / 2:g}" width="{size - w:g}" '
                f'height="{size - w:g}" fill="none" stroke="{missing}" stroke-width="{w}"/>'
            )
        else:
            fill = missing if (r, c) == b.MISSING else color
            parts.append(
                f'<rect x="{x:g}" y="{y:g}" width="{size:g}" height="{size:g}" fill="{fill}"/>'
            )
    return "".join(parts)


def wordmark(text: str, x: float, baseline: float, cap_height: float, color: str):
    font = TTFont(ROOT / "assets" / "fonts" / "Barlow-Bold.ttf")
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    scale = cap_height / font["OS/2"].sCapHeight
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for ch in text:
        name = cmap[ord(ch)]
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
        x += glyphs[name].width * scale
    return f'<path fill="{color}" d="{pen.getCommands()}"/>', x


def svg(w: float, h: float, body: str, title: str = "Defi-Lücke") -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:g} {h:g}" role="img" '
        f'aria-label="{title}">{body}</svg>\n'
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    edge = 5 * STEP - (1 - b.CELL) * STEP  # heart without the last gap
    variants = {
        "herz": (b.NAVY, b.ORANGE, False),
        "herz-invers": (b.WHITE, b.ORANGE, False),
        "herz-auf-orange": (b.NAVY, b.WHITE, False),
        "herz-schwarz": ("#000000", "#000000", True),
    }
    for name, (color, missing, outline) in variants.items():
        (OUT / f"{name}.svg").write_text(svg(edge, edge, heart(color, missing, outline=outline)))
    for name, color in (("logo", b.NAVY), ("logo-invers", b.WHITE)):
        mark, right = wordmark("Defi-Lücke", edge + 30, 80, 60, color)
        (OUT / f"{name}.svg").write_text(svg(right, edge, heart(color, b.ORANGE) + mark))
    pad = 22
    icon = f'<rect width="{edge + 2 * pad:g}" height="{edge + 2 * pad:g}" rx="26" fill="{b.NAVY}"/>'
    icon = svg(edge + 2 * pad, edge + 2 * pad, icon + heart(b.WHITE, b.ORANGE, pad, pad))
    (OUT / "favicon.svg").write_text(icon)
    print("Geschrieben:", ", ".join(sorted(p.name for p in OUT.glob("*.svg"))))


if __name__ == "__main__":
    main()

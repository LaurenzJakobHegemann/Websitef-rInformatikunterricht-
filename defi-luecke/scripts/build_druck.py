"""Druckunterlagen im Projektdesign: Langfassung mit Titelblatt und Plakat als PDF.

Aufruf:  python scripts/build_druck.py [langfassung] [plakat]
Ergebnis: docs/druck/langfassung.pdf, docs/druck/plakat.pdf

Braucht pandoc und node mit Playwright (Chromium). Die Karte auf dem Plakat entsteht aus den
echten Zellen in data/interim/de/ (python -m pipeline.national build).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import brand as b  # noqa: E402

DOCS = ROOT / "docs"
OUT = DOCS / "druck"
INTERIM = ROOT / "data" / "interim" / "de"
DE = ROOT / "web" / "public" / "data" / "de"
RADII = (100, 200, 300, 500)
PILOT = "07231"
TOWNS = (("Wittlich", (6.8905, 49.9850)), ("Bernkastel-Kues", (7.0640, 49.9150)))
HEADING_RE = re.compile(r'<h([23])[^>]*? id="([^"]+)"[^>]*>(.*?)</h[23]>')
PROBE_RE = re.compile(r"@@(.+?)@@")
CITE_RE = re.compile(r"\[@(\w+)\]")
SOURCES = "## Quellen- und Literaturverzeichnis"
SVG_RE = re.compile(r'<img\s+src="abbildungen/([\w-]+\.svg)"[^>]*>')
CAPTION_RE = re.compile(r"<p>(?=Tabelle \d+:)")
UNIT_RE = re.compile(r"(?<=\d) (?=(?:%|m/s|m|km|min|Mio\.|Uhr)(?![\w]))")  # no break before units
# Jugend forscht: at most 15 pages from the "Fachliche Kurzfassung" up to the sources; cover,
# overview, table of contents, sources and acknowledgements are not counted
COUNTED = ("fachliche-kurzfassung", "quellen--und-literaturverzeichnis")
MAX_PAGES = 15
PAPER_CSS = """
@page { size: A4; margin: 25mm 25mm 20mm; @bottom-right { content: counter(page);
  font: 10pt Arial, 'Liberation Sans'; color: #44586b; } }
@page cover { margin: 0; @bottom-right { content: none; } }
.cover { page: cover; }
"""


# ------------------------------------------------------------------------------- map


def cell_map(
    center: tuple[float, float], cols: int, rows: int, radius_m: int, sites: list[dict], ags: str
) -> tuple[str, int]:
    """SVG of the populated 100 m cells around ``center`` (lon, lat), one unit = 10 m.

    Also returns how many AEDs of the municipality ``ags`` are inside the map section.
    """
    to_laea = Transformer.from_crs("EPSG:4326", "EPSG:3035", always_xy=True)
    cx, cy = to_laea.transform(*center)
    x0 = np.floor(cx / 100) * 100 - cols // 2 * 100
    y1 = np.floor(cy / 100) * 100 + rows // 2 * 100
    cells, result = np.load(INTERIM / "cells.npz"), np.load(INTERIM / "result.npz")
    x, y, d = cells["x"], cells["y"], result["d_all"]
    inside = (x > x0) & (x < x0 + cols * 100) & (y < y1) & (y > y1 - rows * 100)

    def pos(px: float, py: float) -> tuple[float, float]:
        return (px - x0) / 10, (y1 - py) / 10

    parts = [f'<rect width="{cols * 10}" height="{rows * 10}" fill="{b.MAP_BG}"/>']
    for px, py, dist in zip(x[inside], y[inside], d[inside], strict=True):
        u, v = pos(px - 50, py + 50)
        near = next((c for r, c in zip(RADII, b.NEAR, strict=True) if dist <= r), None)
        if dist <= radius_m and near:
            parts.append(
                f'<rect x="{u + 0.5:g}" y="{v + 0.5:g}" width="9" height="9" fill="{near}"/>'
            )
        else:
            parts.append(
                f'<rect x="{u + 1:g}" y="{v + 1:g}" width="8" height="8" fill="#fff" '
                f'stroke="{b.ORANGE}" stroke-width="1"/>'
            )
    aeds = pd.read_csv(
        INTERIM / "aeds.csv",
        usecols=["x", "y", "is_public", "in_coverage", "gem_ags"],
        dtype={"gem_ags": str},
    )
    aeds = aeds[aeds["is_public"] & aeds["in_coverage"]]
    aeds = aeds[aeds["x"].between(x0, x0 + cols * 100) & aeds["y"].between(y1 - rows * 100, y1)]
    for a in aeds.itertuples():
        u, v = pos(a.x, a.y)
        parts.append(
            f'<circle cx="{u:.1f}" cy="{v:.1f}" r="5.2" fill="{b.NAVY}" stroke="#fff" '
            'stroke-width="1.6"/>'
        )
    for s in sites:
        u, v = pos(*to_laea.transform(s["lon"], s["lat"]))
        if 0 < u < cols * 10 and 0 < v < rows * 10:
            parts.append(
                f'<g transform="translate({u:.1f} {v:.1f})"><rect x="-7.4" y="-7.4" width="14.8" '
                f'height="14.8" fill="{b.ORANGE}" stroke="#fff" stroke-width="1.6"/>'
                f'<text y="3.9" text-anchor="middle" font-family="Barlow, Arial, sans-serif" '
                f'font-weight="700" font-size="11" fill="{b.NAVY}">{s["rank"]}</text></g>'
            )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {cols * 10} {rows * 10}" '
        f'role="img">{"".join(parts)}</svg>'
    )
    return svg, int((aeds["gem_ags"] == ags).sum())


def legend_icons(steps: int) -> tuple[str, str, str, str]:
    """Symbols 14 units high: colour ramp with ``steps`` distances, gap, AED, suggestion."""
    ramp = "".join(
        f'<rect x="{i * 13}" y="1" width="12" height="12" fill="{c}"/>'
        for i, c in enumerate(b.NEAR[:steps])
    )
    gap = (
        f'<rect x="2" y="2" width="10" height="10" fill="#fff" stroke="{b.ORANGE}" '
        'stroke-width="1.4"/>'
    )
    aed = f'<circle cx="7" cy="7" r="5.4" fill="{b.NAVY}" stroke="#fff" stroke-width="1.6"/>'
    site = f'<rect x="1" y="1" width="12" height="12" fill="{b.ORANGE}" stroke="#fff"/>'
    return ramp, gap, aed, site


def town_maps(radius_m: int) -> list[tuple[str, str, str]]:
    """The two example towns: name, short description and map section (30 x 26 cells)."""
    fc = json.loads((DE / "gemeinden" / f"{PILOT[:2]}.geojson").read_text(encoding="utf-8"))
    towns = {
        f["properties"]["name"]: f["properties"]
        for f in fc["features"]
        if f["properties"]["ags"].startswith(PILOT)
    }
    sites, out = district(PILOT)["recs"], []
    for name, center in TOWNS:
        town = towns[name]
        n = town["aeds"]["all"]
        svg, visible = cell_map(center, 30, 26, radius_m, sites, town["ags"])
        text = (
            f"{number(town['pop'])} Einwohner, {n} eingetragene{'r Defi' if n == 1 else ' Defis'}"
            f"{'' if visible == n else f' (im Bild {visible})'}"
        )
        out.append((name, text, svg))
    return out


def build_ortsbild() -> Path:
    """Figure of the paper: both towns next to each other with a legend (300 m)."""
    width, gap, top = 300, 14, 24  # one map = 300 x 260 units
    parts = []
    for i, (name, text, svg) in enumerate(town_maps(300)):
        x = i * (width + gap)
        parts.append(
            f'<text x="{x}" y="8" font-weight="700" font-size="10.5">{name}</text>'
            f'<text x="{x}" y="19" font-size="9" fill="{b.MUTED}">{text}</text>'
            + svg.replace("<svg ", f'<svg x="{x}" y="{top}" width="{width}" height="260" ', 1)
        )
    ramp, hole, aed, site = legend_icons(3)
    entries = (
        (0, ramp, 42, "bis 100, 200, 300 m Fußweg"),
        (190, hole, 17, "Lücke: weiter als 300 m"),
        (345, aed, 17, "eingetragener Defi"),
        (478, site, 17, "berechneter Vorschlag"),
    )
    for x, icon, dx, text in entries:
        parts.append(
            f'<g transform="translate({x} {top + 268})">{icon}'
            f'<text x="{dx}" y="10.5" font-size="9.5">{text}</text></g>'
        )
    target = DOCS / "abbildungen" / "kreis_zellen.svg"
    target.write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {2 * width + gap} {top + 284}" '
        f'font-family="\'Source Sans 3\', Arial, sans-serif" fill="{b.NAVY}" role="img" '
        'aria-label="100-m-Zellen in Wittlich und Bernkastel-Kues">'
        f"{''.join(parts)}</svg>\n",
        encoding="utf-8",
    )
    return target


def district(ags: str) -> dict:
    fc = json.loads((DE / "kreise.geojson").read_text(encoding="utf-8"))
    return next(f["properties"] for f in fc["features"] if f["properties"]["ags"] == ags)


# ---------------------------------------------------------------------------- helpers


def fonts_css() -> str:
    faces = [
        ("Barlow", "Barlow-Medium", 500, "normal"),
        ("Barlow", "Barlow-SemiBold", 600, "normal"),
        ("Barlow", "Barlow-Bold", 700, "normal"),
        ("Source Sans 3", "SourceSans3-Regular", 400, "normal"),
        ("Source Sans 3", "SourceSans3-Italic", 400, "italic"),
        ("Source Sans 3", "SourceSans3-SemiBold", 600, "normal"),
        ("Source Sans 3", "SourceSans3-Bold", 700, "normal"),
    ]
    return "".join(
        f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:{style};"
        f"src:url('{(b.FONT_DIR / file).as_uri()}.ttf')}}"
        for family, file, weight, style in faces
    )


def page(body: str, extra_css: str, title: str) -> str:
    css = (ROOT / "scripts" / "druck.css").read_text(encoding="utf-8")
    return (
        f'<!doctype html><html lang="de"><head><meta charset="utf-8"><title>{title}</title>'
        f"<style>{fonts_css()}{css}{extra_css}</style></head><body>{body}</body></html>"
    )


def to_pdf(html: str, target: Path) -> None:
    """Print one HTML document with Chromium (page size and margins come from the CSS)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "druck.html"
        source.write_text(html, encoding="utf-8")
        script = (
            "const {chromium}=require('playwright');(async()=>{"
            "const [src,out]=process.argv.slice(1);const b=await chromium.launch();"
            "const p=await b.newPage();await p.goto(src);"
            "await p.evaluate(()=>document.fonts.ready);"
            "await p.pdf({path:out,preferCSSPageSize:true,printBackground:true});"
            "await b.close();})().catch(e=>{console.error(e);process.exit(1)})"
        )
        subprocess.run(["node", "-e", script, source.as_uri(), str(target)], check=True)


def brand_file(name: str) -> str:
    return (ROOT / "web" / "public" / "brand" / name).as_uri()


def pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}".replace(".", ",") + " %"


def number(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


# ------------------------------------------------------------------------ Langfassung


def mark_open_points(text: str) -> str:
    """``[…]`` that is no link or citation is highlighted, so the team finds open points."""
    out, i = [], 0
    while i < len(text):
        if text[i] == "`":  # skip code
            j = text.find("`", i + 1)
            j = len(text) if j < 0 else j + 1
            out.append(text[i:j])
            i = j
        elif text[i] == "[" and (i == 0 or text[i - 1] != "!"):
            depth, j = 1, i + 1
            while j < len(text) and depth:
                depth += {"[": 1, "]": -1}.get(text[j], 0)
                j += 1
            inner = text[i + 1 : j - 1]
            if text[j : j + 1] in {"(", "{", ":"} or re.fullmatch(r"[\d, ]+", inner):
                out.append(text[i:j])  # link or citation like [3]
            else:
                out.append(f"[\\[{inner}\\]]{{.todo}}")
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def number_citations(body: str) -> str:
    """Number ``[@key]`` in order of first use and sort the list of sources accordingly.

    An entry of the list is a paragraph that starts with its key.
    """
    text, _, tail = body.partition(SOURCES)
    end = tail.find("\n## ")
    listing, rest = (tail, "") if end < 0 else (tail[:end], tail[end:])
    head, *paragraphs = listing.split("\n\n")
    entries, other = {}, []
    for paragraph in paragraphs:
        match = CITE_RE.match(paragraph)
        if match:
            entries[match.group(1)] = paragraph
        else:
            other.append(paragraph)
    used = list(dict.fromkeys(CITE_RE.findall(text + rest)))
    for key in used:
        if key not in entries:
            print(f"Quelle fehlt im Verzeichnis: {key}")
    unused = [key for key in entries if key not in used]
    if unused:
        print("Quellen ohne Verweis im Text:", ", ".join(unused))
    number = {key: i for i, key in enumerate(used + unused, 1)}
    ordered = [entries[key] for key in number if key in entries]
    body = text + SOURCES + "\n\n".join([head, *ordered, *other]) + rest
    return CITE_RE.sub(lambda m: f"[{number.get(m.group(1), '?')}]", body)


def split_front_matter(text: str) -> tuple[dict, str]:
    import yaml

    _, head, body = text.split("---\n", 2)
    return yaml.safe_load(head), body


def build_langfassung() -> Path:
    build_ortsbild()
    meta, body = split_front_matter((DOCS / "langfassung.md").read_text(encoding="utf-8"))
    run = subprocess.run(
        ["pandoc", "-f", "markdown", "-t", "html5", "--mathml", "--wrap=none"],
        input=mark_open_points(number_citations(body)),
        capture_output=True,
        text=True,
        check=True,
    )
    folder = DOCS / "abbildungen"
    content = SVG_RE.sub(  # inline, so that the figure uses the fonts of the page
        lambda m: (folder / m.group(1)).read_text(encoding="utf-8").strip(), run.stdout
    ).replace('src="abbildungen/', f'src="{folder.as_uri()}/')
    content = UNIT_RE.sub("\u00a0", CAPTION_RE.sub('<p class="table-caption">', content))
    headings = HEADING_RE.findall(content)
    entries = [(int(level), anchor, title) for level, anchor, title in headings]
    entries = [e for e in entries if e[2] != "Inhaltsverzeichnis"]

    def render(pages: dict[str, int], probes: bool) -> str:
        toc = "".join(
            f'<li class="l{level}"><a href="#{anchor}">{title}</a>'
            f'<span class="page">{pages.get(anchor, "")}</span></li>'
            for level, anchor, title in entries
        )
        text = content.replace("<p>{{TOC}}</p>", f'<nav class="toc"><ol>{toc}</ol></nav>')
        if probes:  # invisible marks to find the page of every heading
            text = HEADING_RE.sub(
                lambda m: m.group(0) + f'<span class="probe">@@{m.group(2)}@@</span>', text
            )
        return page(cover(meta) + f'<main class="paper">{text}</main>', PAPER_CSS, "Defi-Lücke")

    target = OUT / "langfassung.pdf"
    to_pdf(render({}, probes=True), target)
    dump = subprocess.run(
        ["pdftotext", "-raw", str(target), "-"], capture_output=True, text=True, check=True
    ).stdout
    pages = {anchor: n for n, p in enumerate(dump.split("\f"), 1) for anchor in PROBE_RE.findall(p)}
    missing = [a for _, a, _ in entries if a not in pages]
    if missing:
        print("Ohne Seitenzahl im Inhaltsverzeichnis:", ", ".join(missing))
    first, end = (pages.get(anchor) for anchor in COUNTED)
    if first and end:
        note = "" if end - first <= MAX_PAGES else f" – ZU LANG, erlaubt sind {MAX_PAGES}"
        print(f"Gezählte Seiten (Kurzfassung bis vor die Quellen): {end - first}{note}")
    to_pdf(render(pages, probes=False), target)
    return target


def cover(meta: dict) -> str:
    foot = "".join(f"<span>{line}</span>" for line in meta["cover_foot"])
    return (
        f'<section class="cover"><div class="cover-top"><img src="{brand_file("logo.svg")}" alt="">'
        f"<span>{meta['wettbewerb']}</span></div>"
        f'<img class="heart" src="{brand_file("herz.svg")}" alt="">'
        f'<h1>{meta["title"]}</h1><p class="question">{meta["subtitle"]}</p>'
        f'<div class="cover-foot">{foot}</div></section>'
    )


# ----------------------------------------------------------------------------- poster

POSTER_CSS = "@page { size: 594mm 841mm; margin: 0; }"


def legend() -> str:
    def icon(body: str, width: int = 14) -> str:
        return f'<svg viewBox="0 0 {width} 14">{body}</svg>'

    ramp, gap, aed, site = legend_icons(len(b.NEAR))
    return (
        f'<div class="legend"><span class="ramp">{icon(ramp, 51)} bis 100, 200, 300, '
        f"500 m Fußweg</span><span>{icon(gap)} Lücke: weiter als 500 m</span>"
        f"<span>{icon(aed)} eingetragener Defi</span>"
        f"<span>{icon(site)} berechneter Vorschlag</span></div>"
    )


def build_plakat() -> Path:
    meta = json.loads((DE / "meta.json").read_text(encoding="utf-8"))
    germany, kreis = meta["totals"], district(PILOT)
    r300 = meta["radii_m"].index(300)
    with_ten = kreis["recs"][-1]["rate"]
    lists = sum(s["kind"] == "official" for s in meta["sources"])
    evaluation = json.loads((DE / "auswertung.json").read_text(encoding="utf-8"))
    lists_osm = evaluation["osm_vollstaendigkeit"]["gepoolt"]
    compared = evaluation["neue_geraete"]["vergleich_alle_kreise"]
    factor = compared["optimiert"]["menschen_je_geraet"]
    factor /= compared["zufall_einwohner"]["menschen_je_geraet"]
    factor = f"{factor:.1f}".replace(".", ",")
    maps = "".join(
        f"<div><h2>{name}<small>{text}</small></h2>{svg}</div>"
        for name, text, svg in town_maps(500)
    )
    facts = [
        (
            pct(germany["cov"]["all"][r300]),
            "der Menschen in Deutschland erreichen in 300 m Fußweg einen eingetragenen Defi",
        ),
        (
            pct(germany["cov"]["night_strict"][r300]),
            "sind es nachts, wenn nur sicher rund um die Uhr zugängliche Geräte zählen",
        ),
        (pct(kreis["cov"]["all"][r300]), "sind es im Landkreis Bernkastel-Wittlich am Tag"),
        (pct(with_ten), "wären es dort mit zehn gut gewählten zusätzlichen Geräten"),
    ]
    numbers = "".join(f"<div><b>{value}</b><span>{text}</span></div>" for value, text in facts)
    columns = {
        "Frage": "<p>Welcher Anteil der Einwohner erreicht zu Fuß rechtzeitig einen öffentlich "
        "zugänglichen Defibrillator? Und wo bringt ein zusätzliches Gerät am meisten?</p>",
        "Methode": f"<p>{number(germany['cells'])} bewohnte 100-m-Zellen, gewichtet mit der "
        f"Einwohnerzahl. Dazu {number(germany['aeds']['all'])} Defis aus OpenStreetMap und "
        f"{lists} amtlichen Listen. Fußweg: Luftlinie mal 1,3. Neue Standorte wählt ein "
        "Greedy-Verfahren.</p>",
        "Ergebnis": "<p>Die meisten Menschen haben keinen eingetragenen Defi in der Nähe. Zum "
        f"Teil liegt das an den Daten: Von {number(lists_osm['standorte'])} Geräten amtlicher "
        f"Listen standen nur {pct(lists_osm['recall'], 0)} in OpenStreetMap. Gut gewählte Orte "
        f"erreichen {factor}-mal so viele Menschen wie zufällige.</p>",
    }
    text = "".join(f"<div><h2>{h}</h2>{p}</div>" for h, p in columns.items())
    body = (
        f'<div class="poster"><header class="poster-head"><div class="top">'
        f'<img src="{brand_file("logo-invers.svg")}" alt=""><span>Jugend forscht 2027</span></div>'
        f"<h1>Wo fehlt der<br>nächste Defi?</h1></header>"
        f'<section class="poster-map"><div class="maps">{maps}</div>{legend()}</section>'
        f'<section class="poster-body"><div class="numbers">{numbers}</div>'
        f'<div class="columns">{text}</div></section>'
        f'<footer class="poster-foot"><small>Echte Daten, Stand 24.12.2026. © OpenStreetMap-'
        "Mitwirkende (ODbL), Städte und Kreise laut Quellenverzeichnis; Zensus 2022, "
        "© Statistisches Bundesamt (Destatis), dl-de/by-2-0; © BKG (2026) dl-de/by-2-0. "
        "Die Abdeckung zeigt eingetragene Geräte, nicht alle vorhandenen.</small>"
        '<div class="names"><span>Team Defi-Lücke</span><span class="todo">[Schule]</span></div>'
        "</footer></div>"
    )
    target = OUT / "plakat.pdf"
    to_pdf(page(body, POSTER_CSS, "Wo fehlt der nächste Defi?"), target)
    return target


def main() -> None:
    parts = {"langfassung": build_langfassung, "plakat": build_plakat}
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("teile", nargs="*", help="langfassung, plakat (ohne Angabe: beide)")
    names = parser.parse_args().teile or list(parts)
    for name in names:
        if name not in parts:
            parser.error(f"unbekannt: {name}")
        target = parts[name]()
        info = subprocess.run(["pdfinfo", str(target)], capture_output=True, text=True).stdout
        pages = re.search(r"Pages:\s+(\d+)", info)
        print(f"{target.relative_to(ROOT)}: {pages.group(1) if pages else '?'} Seite(n)")


if __name__ == "__main__":
    main()

"""Drei Plakate (A1, Hochformat) im Projektdesign als PDF.

Aufruf:  python scripts/build_plakate.py [1] [2] [3] [--schule "Name der Schule"]
Ergebnis: docs/druck/plakat_1_frage.pdf, plakat_2_ergebnisse.pdf, plakat_3_grenzen.pdf; mit
--schule stattdessen im Ordner ausgabe/, der nicht ins öffentliche Repository kommt.

Alle Zahlen kommen aus web/public/data/de/, die Ortskarten aus data/interim/de/. Der QR-Code
(assets/qr_website.svg) führt zur Web-App; bei einer neuen Adresse muss er neu erzeugt werden.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_druck import (  # noqa: E402
    DE,
    OUT,
    PILOT,
    brand_file,
    district,
    legend_icons,
    number,
    page,
    pct,
    to_pdf,
    town_maps,
)

from pipeline import brand as b  # noqa: E402
from pipeline.auswertung import FEW, MAP_CLASSES  # noqa: E402

POSTER_CSS = "@page { size: 594mm 841mm; margin: 0; }"
SITE = "defi-luecke01.netlify.app"
SCHOOL = '<span class="todo">[Schule]</span>'
CLASS_NAMES = ("unter 3 %", "3 bis 6 %", "6 bis 10 %", "10 bis 20 %", "über 20 %")


def read(name: str) -> dict:
    return json.loads((DE / name).read_text(encoding="utf-8"))


def decimal(value: float, digits: int = 1) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


# --------------------------------------------------------------------- parts of a page


def poster(title: str, *sections: str, source: str = "") -> str:
    """Head with logo and question, the sections, foot with sources and names."""
    qr = (ROOT / "assets" / "qr_website.svg").read_text(encoding="utf-8")
    return (
        f'<div class="poster"><header class="poster-head"><div class="top">'
        f'<img src="{brand_file("logo-invers.svg")}" alt=""><span>Jugend forscht 2027</span></div>'
        f"<h1>{title}</h1></header>{''.join(sections)}"
        '<footer class="poster-foot"><div><small>Echte Daten, Stand 24.12.2026. © OpenStreetMap-'
        "Mitwirkende (ODbL), Städte und Kreise laut Quellenverzeichnis; Zensus 2022, "
        "© Statistisches Bundesamt (Destatis), dl-de/by-2-0; © BKG (2026) dl-de/by-2-0. "
        f"{source}Die Abdeckung zeigt eingetragene Geräte, nicht alle vorhandenen.</small>"
        f'<div class="names"><span>Team Defi-Lücke</span>{SCHOOL}</div>'
        f'</div><div class="qr">{qr}<span>Karte für<br>deinen Ort</span></div></footer></div>'
    )


def icon(body: str, width: int = 14) -> str:
    return f'<svg viewBox="0 0 {width} 14">{body}</svg>'


def swatch(fill: str, stroke: str = "none") -> str:
    return icon(f'<rect x="1" y="1" width="12" height="12" fill="{fill}" stroke="{stroke}"/>')


def bars(rows: list[tuple[str, float, str, str]]) -> str:
    """Horizontal bars (label, value, text at the tip, colour), all from the same zero line."""
    top = max(value for _, value, _, _ in rows)
    return "".join(
        f'<div class="bar" style="--w:{value / top:.4f}"><span>{label}</span>'
        f'<i style="background:{color}"></i><b>{text}</b></div>'
        for label, value, text, color in rows
    )


def germany_map() -> tuple[str, list[str]]:
    """Districts by coverage (1 unit = 1 km) and the rows of the legend."""
    kreise = gpd.GeoDataFrame.from_features(read("kreise.geojson")["features"], crs=4326)
    states = gpd.GeoDataFrame.from_features(read("laender.geojson")["features"], crs=4326)
    kreise, states = kreise.to_crs(3035), states.to_crs(3035)
    x0, _, x1, y1 = kreise.total_bounds
    height = (y1 - kreise.total_bounds[1]) / 1000

    def path(geometry) -> str:
        polygons = getattr(geometry, "geoms", [geometry])
        rings = [r for p in polygons for r in (p.exterior, *p.interiors)]
        return "".join(
            "M"
            + "L".join(f"{(x - x0) / 1000:.1f} {(y1 - y) / 1000:.1f}" for x, y in r.coords)
            + "Z"
            for r in rings
        )

    rate = np.array([c["all"][2] or 0 for c in kreise["cov"]])
    few = (kreise["per10k"].fillna(0) < FEW).to_numpy()
    cls = np.digitize(rate, MAP_CLASSES)
    fill = np.where(few, "url(#wenig)", np.array(b.COVERAGE)[cls])
    shapes = "".join(
        f'<path d="{path(g)}" fill="{f}"/>' for g, f in zip(kreise.geometry, fill, strict=True)
    )
    borders = "".join(f'<path d="{path(g)}"/>' for g in states.geometry)
    labels = []
    best = int(np.argmax(np.where(few, 0, rate)))
    pilot = int(np.flatnonzero(kreise["ags"] == PILOT)[0])
    for i, dx, dy, anchor in ((best, 262, 40, "middle"), (pilot, -8, 150, "middle")):
        p = kreise.geometry.iloc[i].representative_point()
        x, y = (p.x - x0) / 1000, (y1 - p.y) / 1000
        first, _, second = kreise["name"].iloc[i].partition("-")
        lines = [f"{first}-", second] if second else [first]
        lines.append(pct(rate[i]))
        text = "".join(
            f'<tspan x="{x + dx:.0f}" dy="{23 if k else 0}">{t}</tspan>'
            for k, t in enumerate(lines)
        )
        labels.append(
            f'<path d="M{x:.0f} {y:.0f}L{x + dx:.0f} {y + dy - 22:.0f}" stroke="{b.NAVY}" '
            f'stroke-width="1.6"/><circle cx="{x:.0f}" cy="{y:.0f}" r="4" fill="{b.NAVY}"/>'
            f'<text x="{x + dx:.0f}" y="{y + dy:.0f}" text-anchor="{anchor}">{text}</text>'
        )
    svg = (
        f'<svg class="germany" viewBox="-4 -4 {(x1 - x0) / 1000 + 8:.0f} {height + 8:.0f}">'
        '<defs><pattern id="wenig" width="9" height="9" patternUnits="userSpaceOnUse" '
        f'patternTransform="rotate(45)"><rect width="9" height="9" fill="{b.NO_DATA}"/>'
        '<rect width="3" height="9" fill="#fff"/></pattern></defs>'
        f'<g stroke="#fff" stroke-width="0.7" stroke-linejoin="round">{shapes}</g>'
        f'<g fill="none" stroke="{b.NAVY}" stroke-width="1.3" stroke-linejoin="round">{borders}</g>'
        f'<g font-family="Source Sans 3" font-size="21" fill="{b.NAVY}">{"".join(labels)}</g></svg>'
    )
    legend = [
        f"{swatch(b.COVERAGE[i])}{CLASS_NAMES[i]} <em>{int((~few & (cls == i)).sum())} Kreise</em>"
        for i in range(len(CLASS_NAMES) - 1, -1, -1)
    ]
    hatch = "".join(f'<path d="M{x} 13L{x + 12} 1"/>' for x in range(-11, 13, 5))
    hatch = (
        '<clipPath id="k"><rect x="1" y="1" width="12" height="12"/></clipPath>'
        f'<rect x="1" y="1" width="12" height="12" fill="{b.NO_DATA}"/>'
        f'<g clip-path="url(#k)" stroke="#fff" stroke-width="1.5">{hatch}</g>'
    )
    legend.append(f"{icon(hatch)}kaum Einträge, keine Aussage <em>{few.sum()} Kreise</em>")
    return svg, legend


def waffle(filled: int) -> str:
    """100 squares: ``filled`` blue ones, the others are gaps."""
    cells = []
    for i in range(100):
        x, y = i % 10 * 10, i // 10 * 10
        cells.append(
            f'<rect x="{x + 0.5}" y="{y + 0.5}" width="9" height="9" fill="{b.BLUE}"/>'
            if i < filled
            else f'<rect x="{x + 1}" y="{y + 1}" width="8" height="8" fill="#fff" '
            f'stroke="{b.ORANGE}"/>'
        )
    return f'<svg class="waffle" viewBox="0 0 100 100">{"".join(cells)}</svg>'


# --------------------------------------------------------------------------- posters


def plakat_1() -> str:
    """Question, method and result in short, with the two example towns."""
    meta, ev = read("meta.json"), read("auswertung.json")
    germany, kreis = meta["totals"], district(PILOT)
    r300 = meta["radii_m"].index(300)
    lists = sum(s["kind"] == "official" for s in meta["sources"])
    lists_osm = ev["osm_vollstaendigkeit"]["gepoolt"]
    compared = ev["neue_geraete"]["vergleich_alle_kreise"]
    factor = compared["optimiert"]["menschen_je_geraet"]
    factor /= compared["zufall_einwohner"]["menschen_je_geraet"]
    maps = "".join(
        f"<div><h2>{name}<small>{text}</small></h2>{svg}</div>"
        for name, text, svg in town_maps(500)
    )
    ramp, gap, aed, site = legend_icons(len(b.NEAR))
    legend = (
        f'<div class="legend"><span class="ramp">{icon(ramp, 51)} bis 100, 200, 300, '
        f"500 m Fußweg</span><span>{icon(gap)} Lücke: weiter als 500 m</span>"
        f"<span>{icon(aed)} eingetragener Defi</span>"
        f"<span>{icon(site)} berechneter Vorschlag</span></div>"
    )
    facts = (
        (
            pct(germany["cov"]["all"][r300]),
            "der Menschen in Deutschland erreichen in 300 m Fußweg einen eingetragenen Defi",
        ),
        (
            pct(germany["cov"]["night_strict"][r300]),
            "sind es nachts, wenn nur sicher rund um die Uhr zugängliche Geräte zählen",
        ),
        (pct(kreis["cov"]["all"][r300]), "sind es im Landkreis Bernkastel-Wittlich am Tag"),
        (
            pct(kreis["recs"][-1]["rate"]),
            "wären es dort mit zehn gut gewählten zusätzlichen Geräten",
        ),
    )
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
        f"erreichen {decimal(factor)}-mal so viele Menschen wie zufällige.</p>",
    }
    text = "".join(f"<div><h2>{h}</h2>{p}</div>" for h, p in columns.items())
    return poster(
        "Wo fehlt der<br>nächste Defi?",
        f'<section class="poster-map"><div class="maps">{maps}</div>{legend}</section>',
        f'<section class="poster-body"><div class="numbers">{numbers}</div>'
        f'<div class="columns">{text}</div></section>',
    )


def plakat_2() -> str:
    """Results for the whole country."""
    ev = read("auswertung.json")
    day, night, maybe = (
        ev["ueberblick"]["szenarien"][k] for k in ("all", "night_strict", "night_optimistic")
    )
    empty = ev["ueberblick"]["gemeinden"]
    small, big = (ev["stadt_land"]["gemeindeklassen"][i] for i in (0, -1))
    new = ev["neue_geraete"]
    people = {
        k: v["menschen_je_geraet"] for k, v in new["vergleich_landkreise"]["strategien"].items()
    }
    svg, legend = germany_map()
    facts = (
        (
            f"{decimal(day['median_m'] / 1000, 2)} km",
            "Für die Hälfte der Menschen ist der nächste eingetragene Defi weiter weg (Fußweg, "
            "am Tag).",
        ),
        (
            f"{decimal(night['median_m'] / 1000, 2)} km",
            "sind es nachts, wenn nur Geräte zählen, die sicher rund um die Uhr zugänglich sind.",
        ),
        (
            f"{number(empty['ohne_erreichte']['300']['gemeinden'])}",
            f"von {number(empty['mit_einwohnern'])} Gemeinden: Dort hat niemand einen "
            "eingetragenen Defi in 300 m.",
        ),
    )
    numbers = "".join(f"<div><b>{value}</b><span>{text}</span></div>" for value, text in facts)
    rows = "".join(f"<li>{row}</li>" for row in legend)
    overview = (
        f'<section class="poster-map split"><div>{svg}</div><div class="side">'
        f'<div class="numbers one">{numbers}</div><h3>Menschen mit eingetragenem Defi in 300 m</h3>'
        f"<ul>{rows}</ul></div></section>"
    )
    day_night = bars(
        [
            ("am Tag", day["anteil"][2], pct(day["anteil"][2]), b.BLUE),
            ("nachts, möglich", maybe["anteil"][2], pct(maybe["anteil"][2]), b.BLUE),
            ("nachts, sicher", night["anteil"][2], pct(night["anteil"][2]), b.BLUE),
        ]
    )
    town = (
        '<table class="compare"><tr><th></th><th>Dorf</th><th>Großstadt</th></tr>'
        f"<tr><td>Defis je 10.000 Einwohner</td><td>{decimal(small['je_10000'])}</td>"
        f"<td>{decimal(big['je_10000'])}</td></tr><tr><td>Menschen im Umkreis je Defi</td>"
        f"<td>{number(small['menschen_im_umkreis_je_geraet'])}</td>"
        f"<td>{number(big['menschen_im_umkreis_je_geraet'])}</td></tr>"
        f"<tr><td>Anteil mit Defi in 300 m</td><td><b>{pct(small['abdeckung'][2])}</b></td>"
        f"<td><b>{pct(big['abdeckung'][2])}</b></td></tr></table>"
    )
    sites = bars(
        [
            ("berechnete Orte", people["optimiert"], number(people["optimiert"]), b.BLUE),
            (
                "Mitte der größten Orte",
                people["groesste_orte"],
                number(people["groesste_orte"]),
                b.NEAR[2],
            ),
            (
                "zufällig, wo Menschen wohnen",
                people["zufall_einwohner"],
                number(people["zufall_einwohner"]),
                b.NEAR[2],
            ),
            (
                "zufälliges bewohntes Feld",
                people["zufall_zelle"],
                number(people["zufall_zelle"]),
                b.NEAR[2],
            ),
        ]
    )
    unknown = ev["listen_zugang"]["osm_ohne_zeitangabe"]
    columns = (
        (
            "Nachts noch weniger",
            "Menschen mit eingetragenem Defi in 300 m",
            day_night,
            f"Bei {pct(unknown, 0)} der Defis in OpenStreetMap steht nicht, wann man "
            "herankommt. Deshalb rechnen wir zwei Grenzen.",
        ),
        (
            "Nicht nur auf dem Dorf",
            "Gemeinden unter 2.000 und über 100.000 Einwohner",
            town,
            "Auf dem Land hängen mehr Defis je Einwohner. Trotzdem erreicht jeder viel weniger "
            "Menschen.",
        ),
        (
            "Der richtige Ort zählt",
            "Neu erreichte Menschen je Defi in den Landkreisen",
            sites,
            f"Unser Greedy-Verfahren schafft {pct(new['exakt']['greedy_anteil'])} der exakt "
            "berechneten besten Lösung.",
        ),
    )
    text = "".join(
        f"<div><h2>{h}<small>{sub}</small></h2>{chart}<p>{p}</p></div>"
        for h, sub, chart, p in columns
    )
    return poster(
        "Wie weit ist es zum<br>nächsten Defi?",
        overview,
        f'<section class="poster-body"><div class="columns charts">{text}</div></section>',
    )


def plakat_3() -> str:
    """How reliable the numbers are, what they do not show and what helps."""
    ev = read("auswertung.json")
    lists, thin = ev["osm_vollstaendigkeit"]["gepoolt"], ev["ausduennung"]
    today = ev["ueberblick"]["szenarien"]["all"]["anteil"][2]
    access, sens = ev["listen_zugang"], ev["empfindlichkeit"]
    night, check = ev["oeffnen_oder_kaufen"]["deutschland"], ev["neue_geraete"]["rueckprobe"]
    stock = {row["geraete"]: row for row in thin["nach_bestand"]}
    rows = [
        (f"{number(ev['ueberblick']['szenarien']['all']['geraete'])} eingetragen", today, today)
    ]
    rows += [
        (f"{number(n)} angenommen", stock[n]["abdeckung"], stock[n]["obergrenze"])
        for n in (34000, 50000, 100000)
    ]
    meters = "".join(
        f'<div class="meter"><span>{label}</span><div><i style="width:{100 * high:.2f}%;'
        f'background:{b.NEAR[3]}"></i><i style="width:{100 * value:.2f}%;background:{b.BLUE}"></i>'
        f"</div><b>{pct(value, 0 if high > value else 1)}</b></div>"
        for label, value, high in rows
    )
    filled = round(100 * lists["recall"])
    found = {
        row["quelle"]: f"{number(row['treffer']['50'])} von {number(row['standorte'])}"
        for row in ev["osm_vollstaendigkeit"]["listen"]
    }
    examples = (
        f"Sehr verschieden je nach Ort: In Moers fanden wir {found['moers']} Geräten, in Oldenburg "
        f"{found['oldenburg']}, in Düsseldorf {found['duesseldorf_herzsicher']} Säulen."
    )
    data = (
        '<section class="poster-map"><div class="maps"><div><h2>Viele Defis fehlen in den Daten'
        f"<small>Von {number(lists['standorte'])} Geräten auf amtlichen Listen standen nur "
        f"{number(lists['treffer'])} in OpenStreetMap, also {filled} von 100.</small></h2>"
        f'<div class="waffle-row">{waffle(filled)}<div class="legend column"><p>{examples}</p>'
        f"<span>{swatch(b.BLUE)} steht in OpenStreetMap</span>"
        f"<span>{swatch('#fff', b.ORANGE)} fehlt "
        "dort</span></div></div></div><div><h2>Das erklärt aber nicht alles<small>Menschen mit "
        "Defi in 300 m, wenn es in Wirklichkeit mehr öffentliche Defis gibt</small></h2>"
        f'{meters}<div class="legend"><span>{swatch(b.BLUE)} geschätzt</span><span>'
        f"{swatch(b.NEAR[3])} höchstens</span><span>{swatch('#fff', b.LINE)} alle Menschen"
        "</span></div><p>So haben wir geschätzt: In den "
        f"{thin['gebiete']['gut_erfasst']['kreise']} am besten erfassten Kreisen haben wir "
        "zufällig Geräte gelöscht. Erst wenn nur noch jedes vierte übrig ist, sieht es dort aus "
        "wie heute in ganz Deutschland.</p></div></div></section>"
    )
    factor, all_open = sens["umwegfaktor"]["300"], sens["nacht_wenn_unbekannte_offen"]["alle"]
    problems = (
        (
            pct(access["osm_ohne_zeitangabe"], 0),
            "der Einträge sind ohne Öffnungszeit. Nachts liegt der Wert deshalb irgendwo zwischen "
            f"{decimal(100 * night['heute'])} und {pct(all_open)}.",
        ),
        (
            pct(sens["zugang"]["nur_ausdruecklich_oeffentlich"]["abdeckung"]),
            f"statt {pct(today)}, wenn nur ausdrücklich öffentliche Geräte zählen. Oft fehlt "
            "diese Angabe.",
        ),
        (
            f"{ev['ueberblick']['kreise']['kaum_daten']['1.0']['kreise']} Kreise",
            "haben kaum Einträge. Eine Rangliste der Kreise wäre deshalb falsch.",
        ),
        (
            f"{decimal(100 * factor[-1])} bis {pct(factor[0])}",
            "je nach angenommenem Umweg. Flüsse, Bahnlinien und Berge kennt unser Modell nicht.",
        ),
        (
            "16,6 %",
            "der Reanimationen geschehen in der Öffentlichkeit. Wir zählen nur, wo Menschen "
            "wohnen.",
        ),
        (
            f"{check['liste_kennt_dort_geraet']} von {check['vorschlaege']}",
            "geprüften Vorschlägen: Dort kannte eine amtliche Liste schon ein Gerät. Vor Ort "
            "nachsehen bleibt nötig.",
        ),
    )
    limits = "".join(f"<div><b>{value}</b><span>{text}</span></div>" for value, text in problems)
    better = ev["neue_geraete"]["vorschlaege"]
    steps = {
        "Eintragen": "Jedes Gerät mit genauem Ort und Zugangszeit. Nur "
        f"{pct(access['osm_in_zwei_jahren_geprueft'], 0)} der Einträge wurden in den letzten zwei "
        "Jahren geprüft.",
        "Öffnen": "Bis zu zehn vorhandene Defis je Kreis rund um die Uhr zugänglich machen: "
        f"nachts sicher {pct(night['oeffnen']['abdeckung'])} statt {pct(night['heute'])}.",
        "Gezielt ergänzen": "Zehn neue Defis je Kreis an den berechneten Orten: am Tag bis zu "
        f"{pct(better['abdeckung_nachher'])} statt {pct(today)}.",
    }
    text = "".join(f"<div><h2>{h}</h2><p>{p}</p></div>" for h, p in steps.items())
    return poster(
        "Wie sicher ist<br>das Ergebnis?",
        data,
        '<section class="poster-body"><h2 class="wide">Was unsere Zahlen nicht zeigen</h2>'
        f'<div class="numbers three">{limits}</div><h2 class="wide">Was jetzt hilft</h2>'
        f'<div class="columns steps">{text}</div></section>',
        source="Reanimationen: Deutsches Reanimationsregister, Jahresbericht 2025. ",
    )


POSTERS = {
    "1": ("plakat_1_frage", "Wo fehlt der nächste Defi?", plakat_1),
    "2": ("plakat_2_ergebnisse", "Wie weit ist es zum nächsten Defi?", plakat_2),
    "3": ("plakat_3_grenzen", "Wie sicher ist das Ergebnis?", plakat_3),
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("nummern", nargs="*", help="1, 2, 3 (ohne Angabe: alle)")
    parser.add_argument("--schule", help="Name der Schule; die PDF-Dateien landen in ausgabe/")
    args = parser.parse_args()
    school = f"<span>{html.escape(args.schule)}</span>" if args.schule else SCHOOL
    folder = ROOT / "ausgabe" if args.schule else OUT
    folder.mkdir(exist_ok=True)
    for key in args.nummern or list(POSTERS):
        if key not in POSTERS:
            parser.error(f"unbekannt: {key}")
        name, title, build = POSTERS[key]
        target = folder / f"{name}.pdf"
        to_pdf(page(build().replace(SCHOOL, school), POSTER_CSS, title), target)
        info = subprocess.run(["pdfinfo", str(target)], capture_output=True, text=True).stdout
        pages = re.search(r"Pages:\s+(\d+)", info)
        print(f"{target.relative_to(ROOT)}: {pages.group(1) if pages else '?'} Seite(n)")


if __name__ == "__main__":
    main()

"""Overview workbook: all AED sources and all finds per district.

Writes docs/tabellen/quellen_und_funde.xlsx from the exported national data.
Totals are Excel formulas so the workbook stays consistent when rows are edited.

Usage: .venv/bin/python scripts/build_source_table.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import brand  # noqa: E402

DE = ROOT / "web/public/data/de"
AEDS = ROOT / "data/interim/de/aeds.csv"
OUT = ROOT / "docs/tabellen/quellen_und_funde.xlsx"

KIND = {"osm": "OpenStreetMap", "official": "amtliche Liste", "web": "Web-Recherche"}
COUNTS = {True: "ja", False: "nein", "verified": "nur geprüfte"}
RADIUS_INDEX = 2  # 300 m

NAVY, LIGHT, LINE = (c.lstrip("#") for c in (brand.NAVY, brand.LIGHT, brand.LINE))
ORANGE_SOFT = "FBE3D5"
FONT = "Arial"


def header(ws, row: int, titles: list[str], widths: list[int]) -> None:
    for col, (title, width) in enumerate(zip(titles, widths, strict=True), start=1):
        cell = ws.cell(row=row, column=col, value=title)
        cell.font = Font(name=FONT, bold=True, color="FFFFFF", size=10)
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.row_dimensions[row].height = 32


def rows(ws, start: int, data: list[list], formats: dict[int, str], wrap: set[int]) -> int:
    line = Border(bottom=Side(style="thin", color=LINE))
    for r, values in enumerate(data, start=start):
        for c, value in enumerate(values, start=1):
            cell = ws.cell(row=r, column=c, value=value)
            cell.font = Font(name=FONT, size=10)
            cell.border = line
            cell.alignment = Alignment(vertical="top", wrap_text=c in wrap)
            if c in formats:
                cell.number_format = formats[c]
            if isinstance(value, str) and value.startswith("https://"):
                cell.hyperlink = value
                cell.font = Font(
                    name=FONT, size=10, color=brand.BLUE.lstrip("#"), underline="single"
                )
    return start + len(data) - 1


def title(ws, text: str, note: str) -> None:
    ws["A1"] = text
    ws["A1"].font = Font(name=FONT, bold=True, size=14, color=NAVY)
    ws["A2"] = note
    ws["A2"].font = Font(name=FONT, size=10, color=brand.MUTED.lstrip("#"))
    ws.sheet_view.showGridLines = False


def finish(ws, first: int, last: int, columns: int) -> None:
    ws.freeze_panes = ws.cell(row=first, column=3)
    ws.auto_filter.ref = f"A{first - 1}:{get_column_letter(columns)}{last}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{first - 1}:{first - 1}"


def load() -> tuple[dict, pd.DataFrame, pd.DataFrame, list[dict], dict[str, str]]:
    meta = json.loads((DE / "meta.json").read_text(encoding="utf-8"))
    hints = json.loads((DE / "hinweise.json").read_text(encoding="utf-8"))
    districts = pd.DataFrame(
        f["properties"] for f in json.loads((DE / "kreise.geojson").read_text("utf-8"))["features"]
    )
    aeds = pd.read_csv(AEDS, dtype={"gem_ags": str}, low_memory=False).dropna(subset=["gem_ags"])
    aeds = aeds[aeds["is_public"]]
    aeds["krs"] = aeds["gem_ags"].str[:5]
    names: dict[str, str] = {}
    for path in (DE / "gemeinden").glob("*.geojson"):
        for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
            names[f["properties"]["ags"]] = f["properties"]["name"]
    return meta, districts, aeds, hints, names


def main() -> int:
    meta, districts, aeds, hints, gem_names = load()
    states = {s["ags"]: s["name"] for s in meta["laender"]}
    sources = {s["key"]: s for s in meta["sources"]}
    wb = Workbook()
    overview = wb.active
    overview.title = "Überblick"

    ws = wb.create_sheet("Quellen")
    title(
        ws,
        "Alle AED-Quellen",
        "Neu = in keiner vorher geladenen Quelle im Umkreis von 50 m enthalten.",
    )
    header(
        ws,
        4,
        [
            "Quelle",
            "Art",
            "Gebiet",
            "Stand",
            "Einträge",
            "davon neu",
            "schon bekannt oder doppelt",
            "zählt mit",
            "Lizenz",
            "Link",
        ],
        [44, 16, 22, 12, 10, 10, 14, 13, 46, 60],
    )
    data = [
        [
            s["name"],
            KIND[s["kind"]],
            s.get("area") or "Deutschland",
            s["snapshot"],
            s["n_raw"],
            s["n_after_dedupe"],
            f"=E{i}-F{i}",
            COUNTS[s["count_in_coverage"]],
            s["license"],
            s["url"],
        ]
        for i, s in enumerate(meta["sources"], start=5)
    ]
    n = "#,##0"
    src_last = rows(ws, 5, data, {5: n, 6: n, 7: n}, {1, 3, 9})
    finish(ws, 5, src_last, 10)

    ws = wb.create_sheet("Je Kreis")
    title(
        ws,
        "Eingetragene Defis je Kreis",
        "Öffentliche Geräte. Orange = weniger als 1 eingetragener Defi je 10.000 Einwohner: "
        "Hier fehlen vermutlich vor allem Einträge.",
    )
    header(
        ws,
        4,
        [
            "Kreis",
            "Land",
            "AGS",
            "Einwohner (Zensus 2022)",
            "OpenStreetMap",
            "amtliche Listen",
            "Web, geprüft",
            "Defis zusammen",
            "je 10.000 Einwohner",
            "Web, ungeprüft (zählt nicht)",
            "Hinweise ohne Standort (zählt nicht)",
            "Abdeckung 300 m, Tag",
            "Abdeckung 300 m, Nacht (24/7)",
        ],
        [30, 24, 8, 13, 14, 11, 10, 11, 12, 14, 16, 13, 14],
    )
    counted = aeds[aeds["in_coverage"]].groupby(["krs", "source_kind"]).size().unstack(fill_value=0)
    unchecked = aeds[~aeds["in_coverage"]].groupby("krs").size()
    data = []
    for i, d in enumerate(
        sorted(districts.to_dict("records"), key=lambda d: (d["ags"][:2], d["name"])), start=5
    ):
        c = counted.loc[d["ags"]] if d["ags"] in counted.index else {}
        kind = "" if d["type"] == "Landkreis" else f" ({d['type']})"
        data.append(
            [
                d["name"] + kind,
                states[d["ags"][:2]],
                d["ags"],
                d["pop"],
                int(c.get("osm", 0)),
                int(c.get("official", 0)),
                int(c.get("web", 0)),
                f"=SUM(E{i}:G{i})",
                f"=IF(D{i}=0,0,H{i}/D{i}*10000)",
                int(unchecked.get(d["ags"], 0)),
                int(d["hints"]),
                d["cov"]["all"][RADIUS_INDEX],
                d["cov"]["night_strict"][RADIUS_INDEX],
            ]
        )
        expected = d["aeds"]["all"]
        found = sum(data[-1][4:7])
        if found != expected:
            raise SystemExit(
                f"{d['ags']}: {found} AEDs im Datenblatt, {expected} in kreise.geojson"
            )
    krs_last = rows(
        ws,
        5,
        data,
        {4: n, 5: n, 6: n, 7: n, 8: n, 9: "0.0", 10: n, 11: n, 12: "0.0%", 13: "0.0%"},
        {1},
    )
    ws.conditional_formatting.add(
        f"I5:I{krs_last}",
        FormulaRule(formula=["I5<1"], fill=PatternFill("solid", bgColor=ORANGE_SOFT)),
    )
    finish(ws, 5, krs_last, 13)

    ws = wb.create_sheet("Zusätzliche Geräte")
    title(
        ws,
        "Geräte, die nicht in OpenStreetMap stehen",
        "Amtliche Listen und Web-Recherche, je Gerät mit Quelle.",
    )
    header(
        ws,
        4,
        ["Kreis", "Gemeinde", "Standort", "Zusatz", "Art", "zählt mit", "Quelle", "Link"],
        [26, 24, 48, 60, 16, 10, 40, 60],
    )
    district_names = dict(zip(districts["ags"], districts["name"], strict=True))
    extra = aeds[aeds["source_kind"] != "osm"].sort_values(["krs", "gem_ags", "source_key"])
    data = [
        [
            district_names[r.krs],
            gem_names.get(r.gem_ags, ""),
            "" if pd.isna(r.defibrillator_location) else str(r.defibrillator_location),
            "" if pd.isna(r.description) else str(r.description).replace("\n", " "),
            KIND[r.source_kind],
            "ja" if r.in_coverage else "nein",
            sources[r.source_key]["name"],
            r.source_url,
        ]
        for r in extra.itertuples()
    ]
    add_last = rows(ws, 5, data, {}, {3, 4, 7})
    finish(ws, 5, add_last, 8)

    ws = wb.create_sheet("Ohne Standort")
    title(
        ws,
        "Hinweise auf Geräte ohne genauen Standort",
        "Zählen in keiner Zahl mit. Diese Kreise sind auf der Karte schraffiert.",
    )
    header(
        ws,
        4,
        [
            "Kreis",
            "Ort",
            "Was die Quelle nennt",
            "Anzahl",
            "Status",
            "Warum nicht auf der Karte",
            "Quellseite gelesen",
            "Link",
        ],
        [24, 24, 52, 9, 13, 44, 12, 70],
    )
    data = [
        [
            h["kreis"],
            h["ort"],
            h["was"],
            h["anzahl"] if h["anzahl"] is not None else "nicht genannt",
            h["status"],
            h["grund"],
            "ja" if h["geprueft"] else "nein, nur Suchtreffer",
            h["quelle"],
        ]
        for h in sorted(hints, key=lambda h: (h["kreis"], h["ort"]))
    ]
    hint_last = rows(ws, 5, data, {}, {3, 6, 7})
    finish(ws, 5, hint_last, 8)

    title(
        overview,
        "Defi-Lücke: Quellen und Funde",
        f"Datenstand {meta['generated_at'][:10]}. Alle Zahlen beschreiben eingetragene Geräte, "
        "nicht die tatsächliche Zahl der Defis.",
    )
    facts = [
        ("Eingetragene öffentliche Defis in Deutschland", f"=SUM('Je Kreis'!H5:H{krs_last})", n),
        ("davon aus OpenStreetMap", f"=SUM('Je Kreis'!E5:E{krs_last})", n),
        ("davon nur aus amtlichen Listen", f"=SUM('Je Kreis'!F5:F{krs_last})", n),
        ("davon nur aus geprüfter Web-Recherche", f"=SUM('Je Kreis'!G5:G{krs_last})", n),
        (
            "Web-Funde ohne gelesene Quellseite (zählen nicht)",
            f"=SUM('Je Kreis'!J5:J{krs_last})",
            n,
        ),
        (
            "Hinweise ohne genauen Standort (zählen nicht)",
            f"=COUNTA('Ohne Standort'!A5:A{hint_last})",
            n,
        ),
        ("Kreise mit solchen Hinweisen", f"=COUNTIF('Je Kreis'!K5:K{krs_last},\">0\")", n),
        (
            "Kreise mit weniger als 1 Defi je 10.000 Einwohner",
            f"=COUNTIF('Je Kreis'!I5:I{krs_last},\"<1\")",
            n,
        ),
        ("Ausgewertete Quellen", f"=COUNTA(Quellen!A5:A{src_last})", n),
    ]
    header(overview, 4, ["Kennzahl", "Wert"], [58, 14])
    rows(overview, 5, [[a, b] for a, b, _ in facts], {2: n}, set())
    notes = [
        ("Quellen", "jede Quelle mit Stand, Zahl der Einträge, Lizenz und Link"),
        ("Je Kreis", "alle 400 Kreise: wie viele Defis aus welcher Quelle, Abdeckung bei 300 m"),
        ("Zusätzliche Geräte", "jedes Gerät, das nicht in OpenStreetMap steht, mit Quelle"),
        (
            "Ohne Standort",
            "Geräte, von denen eine Quelle berichtet, deren Ort wir aber nicht genau kennen",
        ),
    ]
    first = 5 + len(facts) + 2
    header(overview, first, ["Blatt", ""], [58, 14])
    for i, (sheet, text) in enumerate(notes, start=first + 1):
        cell = overview.cell(row=i, column=1, value=f"{sheet}: {text}")
        cell.font = Font(name=FONT, size=10)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        overview.row_dimensions[i].height = 28
    note = overview.cell(
        row=first + 6,
        column=1,
        value="Quellen: © OpenStreetMap-Mitwirkende (ODbL); Städte und Kreise laut Blatt "
        "„Quellen“; Zensus 2022, © Statistisches Bundesamt (Destatis), dl-de/by-2-0; "
        "Gebiete © BKG (2026) dl-de/by-2-0.",
    )
    note.font = Font(name=FONT, size=9, color=brand.MUTED.lstrip("#"))
    note.alignment = Alignment(wrap_text=True, vertical="top")
    overview.row_dimensions[first + 6].height = 52

    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)
    print(
        f"{OUT.relative_to(ROOT)}: {len(meta['sources'])} Quellen, {krs_last - 4} Kreise, "
        f"{add_last - 4} zusätzliche Geräte, {hint_last - 4} Hinweise"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

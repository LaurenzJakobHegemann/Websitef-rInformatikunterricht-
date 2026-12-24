"""Formular für die eigene Zählung vor Ort: Orte zum Absuchen und Tabelle für die Funde.

Aufruf:  python scripts/build_begehung.py   ->  validation/begehung_wittlich.xlsx

Die Suchliste kommt aus den OSM-Orten der Kreisanalyse (python -m pipeline.cli fetch). Das Blatt
„Funde“ liest pipeline/validate.py direkt, die Spaltennamen stehen dort.
"""

from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import brand as b  # noqa: E402
from pipeline.validate import COORDINATES, GERMAN_COLUMNS, NON_PUBLIC, SHEET  # noqa: E402

REGION, AREA, AGS, TOWN = "bernkastel-wittlich", "wittlich", "07231134", "Wittlich"
TARGET = ROOT / "validation" / f"begehung_{AREA}.xlsx"
KINDS = {
    "amenity=townhall": "Rathaus, Verwaltung",
    "amenity=fire_station": "Feuerwehr",
    "amenity=school": "Schule",
    "leisure=sports_hall": "Sporthalle",
    "amenity=community_centre": "Gemeindehaus, Bürgerhaus",
    "amenity=bank": "Bank",
    "amenity=pharmacy": "Apotheke",
    "shop=supermarket": "Supermarkt",
    "amenity=place_of_worship": "Kirche, Moschee, Kapelle",
}
ACCESS = f"24/7,Öffnungszeiten,{NON_PUBLIC}"
ROWS = 60  # empty lines for finds
SAME_PLACE_M = 150  # same name and kind this close together = one place in OSM drawn twice

FONT, HEAD = "Arial", PatternFill("solid", fgColor=b.NAVY.lstrip("#"))
INPUT = PatternFill("solid", fgColor=b.LIGHT.lstrip("#"))
LINE = Border(bottom=Side(style="thin", color=b.LINE.lstrip("#")))


def places() -> gpd.GeoDataFrame:
    """Public places in the town, nearest to the town hall first."""
    gpkg = ROOT / "data" / "interim" / f"{REGION}.gpkg"
    towns = gpd.read_file(gpkg, layer="municipalities")
    found = gpd.read_file(gpkg, layer="candidates")
    found = found[found["category"].isin(KINDS)]
    found = found[found.within(towns[towns["ags"] == AGS].union_all())]
    center = found[found["name"] == f"Rathaus der Stadt {TOWN}"].geometry.iloc[0]
    found = found.assign(far=found.distance(center)).sort_values("far")
    keep: list[int] = []
    for i, row in found.iterrows():
        twins = found.loc[keep]
        twins = twins[(twins["name"] == row["name"]) & (twins["category"] == row["category"])]
        if not (twins.distance(row.geometry) < SAME_PLACE_M).any():
            keep.append(i)
    return found.loc[keep].to_crs(4326)


def head(sheet, names: list[str], widths: list[float]) -> None:
    for i, (name, width) in enumerate(zip(names, widths, strict=True), 1):
        cell = sheet.cell(1, i, name)
        cell.font, cell.fill = Font(name=FONT, size=11, bold=True, color="FFFFFF"), HEAD
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        sheet.column_dimensions[cell.column_letter].width = width
    sheet.row_dimensions[1].height = 46
    sheet.freeze_panes = "A2"


def choice(sheet, values: str, cells: str) -> None:
    rule = DataValidation(type="list", formula1=f'"{values}"', allow_blank=True)
    rule.error, rule.errorTitle = "Bitte einen Wert aus der Liste wählen.", "Nicht möglich"
    sheet.add_data_validation(rule)
    rule.add(cells)


def paper(sheet) -> None:
    sheet.page_setup.orientation, sheet.page_setup.paperSize = "landscape", 9
    sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.print_title_rows = "1:1"


def build() -> int:
    book = Workbook()
    guide, search = book.active, book.create_sheet("Suchliste")
    finds = book.create_sheet(SHEET)
    found = places()

    guide.title = "Anleitung"
    guide.column_dimensions["A"].width, guide.column_dimensions["B"].width = 24, 92
    lines = (
        (f"Defis zählen in {TOWN}", ""),
        ("Ziel", "Alle Defis in der Stadt finden und danach prüfen, wie viele davon auf der Karte "
         "stehen."),
        ("1. Absuchen", "Blatt „Suchliste“: Orte der Reihe nach ansehen oder dort nachfragen. "
         "Ausfüllen: die blauen Spalten."),
        ("2. Weitere Orte", "Auf der Liste fehlen zum Beispiel Krankenhaus, Bahnhof, Schwimmbad, "
         "Stadion, Polizei, DRK, Arztpraxen und Betriebe. Bitte auch dort nachsehen."),
        ("3. Eintragen", f"Jeden gefundenen Defi in das Blatt „{SHEET}“ schreiben, eine Zeile je "
         "Gerät."),
        ("4. Speichern", f"Im Projektordner als validation/surveys/{REGION}_{AREA}.xlsx."),
        ("5. Auswerten", f"python -m pipeline.cli validate --region {REGION}"),
        ("Wichtig", "Neue Funde erst nach der Auswertung in OpenStreetMap eintragen, sonst "
         "vergleicht ihr die Karte mit sich selbst. Schreibt auch auf, wo es keinen Defi gibt."),
        ("", ""),
        ("Beispiel für „Funde“", "So sieht eine ausgefüllte Zeile aus (erfunden):"),
        (COORDINATES, "49.98512, 6.88934   (Google Maps: lange auf den Ort tippen, dann kopieren)"),
        ("Beschreibung", "Eingang der Sporthalle, links neben der Tür"),
        ("Zugang", f"einer von drei Werten: {ACCESS.replace(',', ' | ')}"),
        ("Gefunden am", "02.01.2027"),
        ("Methode", "Begehung | Anruf | Website"),
        ("Foto", "IMG_0123"),
        ("Notiz", "Schild vorhanden, Prüfdatum 11/2026"),
    )  # fmt: skip
    for r, (left, right) in enumerate(lines, 1):
        for c, text in enumerate((left, right), 1):
            cell = guide.cell(r, c, text)
            cell.font = Font(name=FONT, size=16 if r == 1 else 11, bold=c == 1)
            cell.alignment = Alignment(vertical="top", wrap_text=r > 1)

    head(
        search,
        ["Nr.", "Ort", "Art", "Entfernung vom Rathaus (m)", "Karte", "Defi da?", "Geprüft am",
         "Notiz"],
        [6, 46, 28, 18, 12, 14, 14, 42],
    )  # fmt: skip
    for r, row in enumerate(found.itertuples(), 2):
        lat, lon = row.geometry.y, row.geometry.x
        name = row.name if isinstance(row.name, str) else "(ohne Namen in der Karte)"
        values = (r - 1, name, KINDS[row.category], round(row.far, -1), "öffnen", None, None, None)
        for c, value in enumerate(values, 1):
            cell = search.cell(r, c, value)
            cell.font, cell.border = Font(name=FONT, size=11), LINE
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if c > 5:
                cell.fill = INPUT
        link = search.cell(r, 5)
        link.hyperlink = f"https://www.openstreetmap.org/?mlat={lat:.5f}&mlon={lon:.5f}#map=19/{lat:.5f}/{lon:.5f}"
        link.font = Font(name=FONT, size=11, color=b.BLUE.lstrip("#"), underline="single")
        search.cell(r, 4).number_format = "#,##0"
        search.cell(r, 7).number_format = "DD.MM.YYYY"
    last = len(found) + 1
    search.auto_filter.ref = f"A1:H{last}"
    choice(search, "ja,nein,nicht geprüft", f"F2:F{last}")

    names = ["Nr.", COORDINATES, *GERMAN_COLUMNS]
    head(finds, names, [6, 24, 46, 17, 14, 14, 16, 44])
    for r in range(2, ROWS + 2):
        for c in range(1, len(names) + 1):
            cell = finds.cell(r, c, r - 1 if c == 1 else None)
            cell.font, cell.border = Font(name=FONT, size=11), LINE
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            if c > 1:
                cell.fill, cell.number_format = INPUT, "@"  # text, so that Excel changes nothing
    choice(finds, ACCESS, f"D2:D{ROWS + 1}")
    choice(finds, "Begehung,Anruf,Website", f"F2:F{ROWS + 1}")
    for sheet in book:
        paper(sheet)
    book.save(TARGET)
    return len(found)


if __name__ == "__main__":
    print(f"{TARGET.relative_to(ROOT)}: {build()} Orte")

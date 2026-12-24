"""Altersgewichte für die Ansicht „nach Herzrisiko gewichtet“ (config/risk_weights.yaml).

Quelle: Statistisches Bundesamt, Statistischer Bericht „Todesursachen in Deutschland 2025“,
Tabelle 23211-b11 (Sterbefälle nach Todesursache und Altersgruppe). Gewicht einer Altersklasse =
Sterbefälle je 100.000 Einwohner, Einwohner je Klasse aus dem Zensus 2022 (dieselben Klassen wie im
100-m-Gitter).

NÄHERUNG: Zahlen zum Herzstillstand außerhalb des Krankenhauses nach Alter liegen uns nicht vor.
Verwendet wird deshalb der akute Herzinfarkt (I21) als häufiger Auslöser. Zum Vergleich werden alle
ischämischen Herzkrankheiten (I20-I25) mitgeführt.

Aufruf:  python scripts/build_risk_weights.py [pfad/zur/bereits_geladenen.xlsx]
"""

import csv
import datetime as dt
import sys
import zipfile
from pathlib import Path

import openpyxl
import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
PAGE = (
    "https://www.destatis.de/DE/Themen/Gesellschaft-Umwelt/Gesundheit/Todesursachen/"
    "Publikationen/Downloads-Todesursachen/statistischer-bericht-todesursachen-2120400257005"
)
XLSX = ROOT / "data/raw/todesursachen/todesursachen_2025.xlsx"
EXTRACT = ROOT / "data/raw/sources/todesursachen_2025_auszug.csv"
OUT = ROOT / "config/risk_weights.yaml"
SHEET = "23211-b11"
ROWS = {
    "I21": "I21: Akuter Myokardinfarkt",
    "I20-I25": "I20-I25: Ischämische Herzkrankheiten",
    "I46": "I46: Herzstillstand",
}
DEFAULT = "I21"
AGE_ZIP = ROOT / "data/raw/zensus_alter/Alter_in_5_Altersklassen.zip"
AGE_10KM = "Alter_in_5_Altersklassen/Zensus2022_Alter_in_5_Altersklassen_10km-Gitter.csv"
CLASSES = ("Unter18", "a18bis29", "a30bis49", "a50bis64", "a65undaelter")
# Anteil jeder amtlichen 5-Jahres-Gruppe an den Zensus-Klassen; nur 15-19 wird geteilt (3/5, 2/5).
SPLIT = {
    "unter 1 Jahr": {"Unter18": 1},
    "von 1 bis unter 5 Jahren": {"Unter18": 1},
    "von 5 bis unter 10 Jahren": {"Unter18": 1},
    "von 10 bis unter 15 Jahren": {"Unter18": 1},
    "von 15 bis unter 20 Jahren": {"Unter18": 0.6, "a18bis29": 0.4},
    "von 20 bis unter 25 Jahren": {"a18bis29": 1},
    "von 25 bis unter 30 Jahren": {"a18bis29": 1},
    "von 30 bis unter 35 Jahren": {"a30bis49": 1},
    "von 35 bis unter 40 Jahren": {"a30bis49": 1},
    "von 40 bis unter 45 Jahren": {"a30bis49": 1},
    "von 45 bis unter 50 Jahren": {"a30bis49": 1},
    "von 50 bis unter 55 Jahren": {"a50bis64": 1},
    "von 55 bis unter 60 Jahren": {"a50bis64": 1},
    "von 60 bis unter 65 Jahren": {"a50bis64": 1},
    "von 65 bis unter 70 Jahren": {"a65undaelter": 1},
    "von 70 bis unter 75 Jahren": {"a65undaelter": 1},
    "von 75 bis unter 80 Jahren": {"a65undaelter": 1},
    "von 80 bis unter 85 Jahren": {"a65undaelter": 1},
    "von 85 bis unter 90 Jahren": {"a65undaelter": 1},
    "über 90 Jahre": {"a65undaelter": 1},
}


def load_deaths(path: Path) -> dict[str, dict[str, int]]:
    """{ICD-Schlüssel: {Altersgruppe: Sterbefälle}} aus der amtlichen Tabelle, Kopfzeile geprüft."""
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True)[SHEET]
    rows = [tuple(r) for r in ws.iter_rows(values_only=True)]
    head = next(r for r in rows if r[0] == "ICD-10 Gliederung und Titel")
    cols = {str(h).strip(): i for i, h in enumerate(head) if h is not None}
    missing = [g for g in SPLIT if g not in cols]
    if missing:
        raise SystemExit(f"Altersgruppen fehlen in der Tabelle: {missing}")
    out = {}
    for key, title in ROWS.items():
        row = next((r for r in rows if r[0] and str(r[0]).strip() == title), None)
        if row is None:
            raise SystemExit(f"Zeile fehlt in {SHEET}: {title}")
        out[key] = {g: 0 if row[cols[g]] == "-" else int(row[cols[g]]) for g in SPLIT}
        out[key]["Insgesamt"] = int(row[cols["Insgesamt"]])
    return out


def census_classes() -> dict[str, int]:
    """Einwohner je Altersklasse in Deutschland (Summe des 10-km-Gitters, Zensus 2022)."""
    total = dict.fromkeys(CLASSES, 0)
    with zipfile.ZipFile(AGE_ZIP) as zf, zf.open(AGE_10KM) as fh:
        lines = (ln.decode("utf-8-sig") for ln in fh)
        for rec in csv.DictReader(lines, delimiter=";"):
            for c in CLASSES:
                v = rec[c].strip()
                total[c] += 0 if v in ("–", "-", "") else int(v)
    return total


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else XLSX
    if not src.is_file():
        src.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(
            PAGE + ".xlsx?__blob=publicationFile",
            timeout=120,
            headers={"User-Agent": "open-data-client/1.0"},
        )
        r.raise_for_status()
        src.write_bytes(r.content)
    deaths = load_deaths(src)
    with EXTRACT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["ursache", "altersgruppe", "sterbefaelle_2025"])
        for key, groups in deaths.items():
            w.writerows([ROWS[key], g, n] for g, n in groups.items())

    pop = census_classes()
    variants = {}
    for key, groups in deaths.items():
        by_class = dict.fromkeys(CLASSES, 0.0)
        for g, parts in SPLIT.items():
            for c, share in parts.items():
                by_class[c] += groups[g] * share
        variants[key] = {
            "name": ROWS[key],
            "sterbefaelle": {c: round(v, 1) for c, v in by_class.items()},
            "je_100000": {c: round(v / pop[c] * 100_000, 3) for c, v in by_class.items()},
        }
    cfg = {
        "quelle": "Statistisches Bundesamt (Destatis), Statistischer Bericht "
        "„Todesursachen in Deutschland 2025“, erschienen am 09.10.2026",
        "url": PAGE + ".html",
        "fundstelle": f"Tabelle {SHEET}, Zeile „{ROWS[DEFAULT]}“",
        "lizenz": "Vervielfältigung und Verbreitung mit Quellenangabe gestattet",
        "ist_naeherung": True,
        "hinweise": "Näherung: Sterbefälle an akutem Herzinfarkt je 100.000 Einwohner der "
        "Altersklasse stehen stellvertretend für das Risiko eines Herzstillstands. Zahlen zum "
        "Herzstillstand nach Alter (Deutsches Reanimationsregister) liegen uns nicht vor. "
        "Sterbefälle 2025, Einwohner je Altersklasse aus dem Zensus 2022; die amtliche Gruppe "
        "15–19 Jahre ist zu 3/5 und 2/5 auf „unter 18“ und „18–29“ verteilt.",
        "zensus_datei": AGE_ZIP.name,
        "einwohner_zensus": pop,
        "variante": DEFAULT,
        "klassen": dict(variants[DEFAULT]["je_100000"]),
        "varianten": variants,
    }
    head = (
        "# Automatisch erzeugt von scripts/build_risk_weights.py am "
        f"{dt.date.today():%d.%m.%Y}.\n"
        "# „klassen“ sind die Gewichte je Zensus-Altersklasse. Liegen Inzidenzen zum\n"
        "# Herzstillstand nach Alter vor (z. B. Deutsches Reanimationsregister), hier eintragen\n"
        "# und Quelle, Fundstelle und Hinweise anpassen.\n"
    )
    OUT.write_text(
        head + yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8",
    )
    print(OUT, {k: v["je_100000"] for k, v in variants.items()})


if __name__ == "__main__":
    main()

"""Altersgewichte für die Ansicht „nach Herzrisiko gewichtet“ (config/risk_weights.yaml).

Gewicht einer Altersklasse = erwartete Reanimationen außerhalb des Krankenhauses je 100.000
Einwohner und Jahr. Zwei Quellen werden kombiniert:

1. Deutsches Reanimationsregister, Öffentlicher Jahresbericht 2025: Reanimationen je 100.000
   Einwohner sowie die Anteile der unter 18- und der unter 70-Jährigen.
2. Statistisches Bundesamt, Tabelle 23211-b11: Der Registerbericht nennt keine feineren Anteile.
   Die Fälle zwischen 18 und 69 Jahren werden deshalb wie alle Sterbefälle dieser Altersgruppen
   verteilt (nur gut die Hälfte der Herzstillstände hat laut Register eine Herzursache).

Einwohner je Klasse: Zensus 2022, dieselben fünf Klassen wie im 100-m-Gitter. Zum Vergleich stehen
reine Sterbefall-Gewichte (I21, I20-I25, I46) mit in der Datei.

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
# Fischer M. et al. (2026): Öffentlicher Jahresbericht 2025 des Deutschen Reanimationsregisters.
REGISTER = {
    "je_100000": 71.6,  # Reanimationen je 100.000 Einwohner und Jahr, S. 6 (Gesamtdaten)
    "unter_18": 0.014,  # S. 7
    "unter_70": 0.45,  # S. 7: „knapp über 45 %“
    "ueber_80": 0.321,  # S. 7, nur zum Vergleich
}
ALL_CAUSES = "alle"
ROWS = {
    ALL_CAUSES: "A00-U85: Insgesamt",
    "I21": "I21: Akuter Myokardinfarkt",
    "I20-I25": "I20-I25: Ischämische Herzkrankheiten",
    "I46": "I46: Herzstillstand",
}
DEFAULT = "register"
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


def calibrated(deaths: dict[str, int], pop: dict[str, int]) -> dict[str, float]:
    """Cases per 100,000 per census class so that the age shares of the register are met."""
    share = dict.fromkeys(CLASSES, 0.0)
    share["Unter18"] = REGISTER["unter_18"]
    share["a65undaelter"] = 1 - REGISTER["unter_70"]  # 70 and older
    groups = list(SPLIT)
    adults = groups[: groups.index("von 70 bis unter 75 Jahren")]  # up to 69
    parts = [(c, deaths[g] * f) for g in adults for c, f in SPLIT[g].items() if c != "Unter18"]
    total = sum(n for _, n in parts)
    for c, n in parts:
        share[c] += (REGISTER["unter_70"] - REGISTER["unter_18"]) * n / total
    cases = REGISTER["je_100000"] * sum(pop.values()) / 100_000
    return {c: round(share[c] * cases / pop[c] * 100_000, 3) for c in CLASSES}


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
    variants = {
        DEFAULT: {
            "name": "Reanimationen, an das Deutsche Reanimationsregister angepasst",
            "register": REGISTER,
            "je_100000": calibrated(deaths[ALL_CAUSES], pop),
        }
    }
    for key in ("I21", "I20-I25", "I46"):
        groups = deaths[key]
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
        "quelle": "Deutsches Reanimationsregister, Öffentlicher Jahresbericht 2025 (Fischer et al. "
        "2026); Statistisches Bundesamt (Destatis), „Todesursachen in Deutschland 2025“",
        "url": "https://www.reanimationsregister.de/berichte.html",
        "url_sterbefaelle": PAGE + ".html",
        "fundstelle": f"Jahresbericht S. 6 und 7; Destatis Tabelle {SHEET}, "
        f"Zeile „{ROWS[ALL_CAUSES]}“",
        "lizenz": "Destatis: Vervielfältigung und Verbreitung mit Quellenangabe gestattet",
        "einheit": "Reanimationen außerhalb des Krankenhauses pro Jahr",
        "ist_naeherung": True,
        "hinweise": "Näherung: 71,6 Reanimationen je 100.000 Einwohner und Jahr, davon 1,4 % "
        "unter 18 und 45 % unter 70 Jahre (Reanimationsregister 2025). Zwischen 18 und 69 Jahren "
        "verteilt nach allen Sterbefällen 2025, weil der Bericht keine feineren Anteile nennt. "
        "Nur das Alter zählt, nicht Geschlecht, Vorerkrankungen oder Aufenthaltsort. Einwohner je "
        "Altersklasse aus dem Zensus 2022; die amtliche Gruppe 15–19 Jahre ist zu 3/5 und 2/5 auf "
        "„unter 18“ und „18–29“ verteilt.",
        "zensus_datei": AGE_ZIP.name,
        "einwohner_zensus": pop,
        "variante": DEFAULT,
        "klassen": dict(variants[DEFAULT]["je_100000"]),
        "varianten": variants,
    }
    head = (
        "# Automatisch erzeugt von scripts/build_risk_weights.py am "
        f"{dt.date.today():%d.%m.%Y}.\n"
        "# „klassen“ sind die verwendeten Gewichte je Zensus-Altersklasse "
        "(Fälle je 100.000 und Jahr).\n"
    )
    OUT.write_text(
        head + yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=100),
        encoding="utf-8",
    )
    print(OUT, {k: v["je_100000"] for k, v in variants.items()})


if __name__ == "__main__":
    main()

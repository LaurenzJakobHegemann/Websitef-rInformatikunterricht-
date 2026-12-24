"""Defibrillatoren der Stadtverwaltung Leipzig: CSV ohne Koordinaten, hausgenau geokodiert.

Aufruf: .venv/bin/python scripts/convert_leipzig.py
"""

import csv
import io
import re

import geocode_adressen as geo
import requests

URL = (
    "https://opendata.leipzig.de/dataset/072848bf-7537-4efd-9009-2f535bdc9ebf/resource/"
    "b2811c57-c3e1-4a83-922f-89d738f0dc11/download/defibrill_vwu1.csv"
)
# Abkürzungen der Quelle ausschreiben
EXPAND = {"M.-Luther-Ring": "Martin-Luther-Ring", "Str. d. 18. Oktober": "Straße des 18. Oktober"}
# "Straße Nummer[-Nummer]" irgendwo im Freitext der Spalte "Objekt"
ADDRESS = re.compile(r"(?:^|, )([^,]*?(?:straße|Straße|Ring|Oktober) \d+(?:-\d+)?)(?=,|$)")


def main() -> None:
    r = requests.get(URL, headers={"User-Agent": geo.UA}, timeout=60)
    r.raise_for_status()
    entries = []
    for n, row in enumerate(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))), 1):
        text = row["Objekt"]
        for short, full in EXPAND.items():
            text = text.replace(short, full)
        m = ADDRESS.search(text)
        entries.append(
            {
                "street": m.group(1) if m else text,
                "city": "Leipzig",
                "properties": {"id": n, "location": row["Objekt"], "description": row["Objekt"]},
            }
        )
    geo.run("leipzig", "14713", entries)


if __name__ == "__main__":
    main()

"""Defibrillatoren Bretten: CSV ohne Koordinaten, Adressen hausgenau geokodiert.

Aufruf: .venv/bin/python scripts/convert_bretten.py
"""

import csv
import io
import re

import geocode_adressen as geo
import requests

URL = (
    "https://opendata.readi.de/dataset/f849301c-55ed-4270-977f-9a9fa32c5b70/resource/"
    "97f033b4-3bfa-4680-bc51-de80cb0dc312/download/defis.csv"
)


def main() -> None:
    r = requests.get(URL, headers={"User-Agent": geo.UA}, timeout=60)
    r.raise_for_status()
    try:
        text = r.content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = r.content.decode("cp1252")
    entries = []
    for n, row in enumerate(csv.DictReader(io.StringIO(text), delimiter=";"), 1):
        entries.append(
            {
                "street": re.sub(r"str\.", "straße", row["Straße"].strip()).replace(
                    "Unter Kirchgasse", "Untere Kirchgasse"
                ),  # Tippfehler der Quelle
                "city": "Bretten",
                "properties": {
                    "id": n,
                    "location": row["Standort"],
                    "description": row["Ortsteil"],
                },
            }
        )
    geo.run("bretten", "08215", entries)


if __name__ == "__main__":
    main()

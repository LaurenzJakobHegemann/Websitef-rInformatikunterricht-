"""Defibrillatoren Meerbusch: Datensatz ohne Koordinaten, Adressen hausgenau geokodiert.

Aufruf: .venv/bin/python scripts/convert_meerbusch.py
"""

import geocode_adressen as geo
import requests

URL = (
    "https://opendata.rhein-kreis-neuss.de/api/explore/v2.1/catalog/datasets/"
    "meerbusch-standorte-von-defibrillatoren/records?limit=100"
)


def main() -> None:
    r = requests.get(URL, headers={"User-Agent": geo.UA}, timeout=60)
    r.raise_for_status()
    entries = [
        {
            "street": rec["strasse"].strip(),
            "city": f"{rec['plz']} {rec['stadt']}",
            "properties": {
                "id": n,
                "location": rec.get("standort"),
                "description": rec.get("standplatz"),
            },
        }
        for n, rec in enumerate(r.json()["results"], 1)
    ]
    geo.run("meerbusch", "05162", entries)


if __name__ == "__main__":
    main()

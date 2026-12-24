"""AED-Standorte Oldenburg: CSV (UTM 32, Dezimalkomma, HTML in Bemerkung) -> GeoJSON.

Der Server bricht Verbindungen häufig ab, deshalb mehrere Versuche mit Pause.
"""

import csv
import datetime as dt
import html
import io
import json
import re
import time
from pathlib import Path

import requests
from pyproj import Transformer

URL = "https://opendata.oldenburg.de/sites/default/files/E0701_AEDs_2026_09_15_0.csv"


def fetch() -> bytes:
    for attempt in range(6):
        try:
            r = requests.get(
                URL, headers={"User-Agent": "defi-luecke/0.2 (Schulprojekt)"}, timeout=60
            )
            r.raise_for_status()
            return r.content
        except requests.ConnectionError:
            if attempt == 5:
                raise
            time.sleep(20)
    raise AssertionError


def clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return " ".join(text.split())


def main() -> None:
    to_wgs = Transformer.from_crs(25832, 4326, always_xy=True)
    rows = csv.DictReader(io.StringIO(fetch().decode("utf-8-sig")), delimiter=";")
    features = []
    for n, row in enumerate(rows, 1):
        try:
            x, y = (float(row[k].replace(",", ".")) for k in ("x", "y"))
        except (ValueError, AttributeError):
            continue
        address = " ".join(clean(row[k]) for k in ("Strasse", "Hausnummer"))
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": list(to_wgs.transform(x, y))},
                "properties": {
                    "lfd": n,
                    "name": clean(row["Name"]),
                    "adresse": address.strip(),
                    "bemerkung": clean(row["Bemerkung"]),
                },
            }
        )
    if not features:
        raise SystemExit("Keine Standorte in der CSV")
    out = Path(__file__).resolve().parents[1] / "data/raw/sources/oldenburg"
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"oldenburg_{dt.date.today().isoformat()}.geojson"
    fc = {"type": "FeatureCollection", "features": features}
    dest.write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")
    print(dest, len(features))


if __name__ == "__main__":
    main()

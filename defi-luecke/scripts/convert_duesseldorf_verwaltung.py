"""AED-Geräte der Stadtverwaltung Düsseldorf: CSV mit WKT-Spalte -> GeoJSON (EPSG:4326).

Aufruf: .venv/bin/python scripts/convert_duesseldorf_verwaltung.py [bereits_geladene.csv]
Ohne Argument wird die Datei vom Portal geladen (Verbindung bricht dort gelegentlich ab).
"""

import csv
import datetime as dt
import io
import json
import re
import sys
import time
from pathlib import Path

import requests

URL = (
    "https://opendata.duesseldorf.de/sites/default/files/"
    "AED-Ger%C3%A4te%20Stadtverwaltung%20D%C3%BCsseldorf.csv"
)
KEY = "duesseldorf_verwaltung"
ROOT = Path(__file__).resolve().parents[1]
WKT = re.compile(r"^POINT \((-?[\d.]+) (-?[\d.]+)\)$")


def download() -> str:
    for attempt in range(3):
        try:
            resp = requests.get(
                URL, headers={"User-Agent": "defi-luecke/0.2 (Schulprojekt)"}, timeout=60
            )
            resp.raise_for_status()
            return resp.content.decode("utf-8-sig")
        except requests.ConnectionError:
            if attempt == 2:
                raise
            time.sleep(20)
    raise RuntimeError("nicht erreichbar")


def main() -> None:
    if len(sys.argv) > 1:
        text = Path(sys.argv[1]).read_text(encoding="utf-8-sig")
    else:
        text = download()
    features = []
    skipped = 0
    for rec in csv.DictReader(io.StringIO(text), delimiter=";"):
        match = WKT.match((rec.pop("_geometry") or "").strip())
        if not match:
            skipped += 1
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(match[1]), float(match[2])],
                },
                "properties": rec,
            }
        )
    out = ROOT / "data" / "raw" / "sources" / KEY / f"{KEY}_{dt.date.today().isoformat()}.geojson"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"{len(features)} Standorte ({skipped} ohne Koordinaten) -> {out}")


if __name__ == "__main__":
    main()

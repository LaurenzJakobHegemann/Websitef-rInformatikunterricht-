"""Defibrillatoren Moers: GeoJSON mit MultiPoint-Geometrien -> Point-GeoJSON.

Aufruf: .venv/bin/python scripts/convert_moers.py
"""

import datetime as dt
import json
import time
from pathlib import Path

import requests

URL = (
    "https://geodatenkatalog-niederrhein.de/documents/geodatenkatalog_niederrhein/"
    "ca0124f8-480f-4835-ae62-800d14bf2faf/defi.json"
)
KEY = "moers"
ROOT = Path(__file__).resolve().parents[1]


def download() -> dict:
    for attempt in range(8):
        try:
            resp = requests.get(URL, headers={"User-Agent": "open-data-client/1.0"}, timeout=60)
            resp.raise_for_status()
            return json.loads(resp.content.decode("utf-8-sig"))
        except (requests.ConnectionError, requests.Timeout):
            if attempt == 7:
                raise
            time.sleep(10 + 5 * attempt)
    raise RuntimeError("nicht erreichbar")


def main() -> None:
    features = []
    skipped = 0
    for f in download()["features"]:
        g = f.get("geometry") or {}
        coords = g.get("coordinates") or []
        if g.get("type") == "MultiPoint":
            coords = coords[0] if len(coords) == 1 else []
        if not coords:
            skipped += 1
            continue
        p = f["properties"]
        address = f"{p.get('STRASSE_HA') or ''}, {p.get('POSTLEITZA') or ''} {p.get('ORT') or ''}"
        props = {
            "id": p.get("ID1"),
            "location": ", ".join(v for v in (p.get("BEMERKUNG"), address.strip(" ,")) if v),
            "description": p.get("NAME"),
        }
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": coords},
                "properties": props,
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

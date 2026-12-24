"""AED-Standorte Kreis Kleve: drei Collections einer OGC API Features -> ein GeoJSON.

Aufruf: .venv/bin/python scripts/convert_kreis_kleve.py
Die Zugänglichkeit (= Collection) steht in ``description`` und ``access``. ``opening_hours``
wird nur für die Collection "AED Zugang 24/7" gesetzt. Schlägt eine Collection fehl, wird
kein (unvollständiger) Snapshot geschrieben.
"""

import datetime as dt
import json
import time
from pathlib import Path

import requests

BASE = "https://gdi-api.krzn.de/kkle_rettung_aed/collections"
KEY = "kreis_kleve"
ROOT = Path(__file__).resolve().parents[1]
# Collection-ID -> (Zugänglichkeit, access, opening_hours)
COLLECTIONS = {
    "aed_24_7": ("Zugang 24/7", "yes", "24/7"),
    "aed_NWOEZ": ("Zugang während der Öffnungszeiten", None, None),
    "aed_EPK": ("Zugang nur für eingeschränkten Personenkreis", "private", None),
}
INDOOR = {"innerhalb": "yes", "außerhalb": "no"}


def get_json(url: str) -> dict:
    """Die Verbindung zum Server bricht öfter ab, daher mehrere Versuche mit Pause."""
    for attempt in range(8):
        try:
            resp = requests.get(url, headers={"User-Agent": "open-data-client/1.0"}, timeout=90)
            resp.raise_for_status()
            return resp.json()
        except (requests.ConnectionError, requests.Timeout):
            if attempt == 7:
                raise
            time.sleep(10 + 5 * attempt)
    raise RuntimeError("nicht erreichbar")


def items(collection: str):
    url = f"{BASE}/{collection}/items?f=json&profile=rfc7946&limit=1000"
    count = 0
    while url:
        page = get_json(url)
        yield from page["features"]
        count += len(page["features"])
        url = next((ln["href"] for ln in page.get("links", []) if ln.get("rel") == "next"), None)
    if page.get("numberMatched", count) != count:
        raise RuntimeError(f"{collection}: {count} von {page['numberMatched']} Objekten geladen")


def main() -> None:
    features = []
    for collection, (label, access, opening_hours) in COLLECTIONS.items():
        n = 0
        for f in items(collection):
            p = f["properties"]
            street = " ".join(str(p[k]) for k in ("strasse", "hausnummer") if p.get(k))
            town = " ".join(str(p[k]) for k in ("plz", "ort") if p.get(k))
            place = (p.get("objektname"), street, town, p.get("beschreibung_aufstellort"))
            level = p.get("stockwerk")
            props = {
                "id": p.get("interne_nummer"),
                "location": ", ".join(str(v).strip() for v in place if v) or None,
                "description": f"Kreis Kleve: {label}",
                "access": access,
                "opening_hours": opening_hours,
                "indoor": INDOOR.get(p.get("aed_innerhalb_ausserhalb")),
                "level": None if level is None else str(level),
                "collection": collection,
            }
            features.append({"type": "Feature", "geometry": f["geometry"], "properties": props})
            n += 1
        print(f"{collection}: {n}")
    out = ROOT / "data" / "raw" / "sources" / KEY / f"{KEY}_{dt.date.today().isoformat()}.geojson"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"{len(features)} Standorte -> {out}")


if __name__ == "__main__":
    main()

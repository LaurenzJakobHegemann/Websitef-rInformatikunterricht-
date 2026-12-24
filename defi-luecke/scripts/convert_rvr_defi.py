"""RVR-POI: nur die Kategorie "Defibrillatoren" als GeoJSON (EPSG:4326) speichern."""

import datetime as dt
import json
from pathlib import Path

import requests

URL = "https://geodaten.metropoleruhr.de/poi/poi"
FILTER = (
    '<fes:Filter xmlns:fes="http://www.opengis.net/fes/2.0"><fes:PropertyIsEqualTo>'
    "<fes:ValueReference>kategorie</fes:ValueReference>"
    "<fes:Literal>Defibrillatoren</fes:Literal>"
    "</fes:PropertyIsEqualTo></fes:Filter>"
)
PARAMS = {
    "service": "WFS",
    "version": "2.0.0",
    "request": "GetFeature",
    "typeNames": "ms:poi_einfach",
    "outputFormat": "geojson",
    "srsName": "EPSG:4326",
    "FILTER": FILTER,
}


def main() -> None:
    r = requests.get(
        URL, params=PARAMS, headers={"User-Agent": "defi-luecke/0.2 (Schulprojekt)"}, timeout=300
    )
    r.raise_for_status()
    fc = r.json()
    fc["features"] = [
        f for f in fc["features"] if f["properties"].get("kategorie") == "Defibrillatoren"
    ]
    if not fc["features"]:
        raise SystemExit("Keine Defibrillatoren in der Antwort")
    out = Path(__file__).resolve().parents[1] / "data/raw/sources/rvr_defi"
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"rvr_defi_{dt.date.today().isoformat()}.geojson"
    dest.write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")
    print(dest, len(fc["features"]))


if __name__ == "__main__":
    main()

"""AED-Layer Schwerin -> GeoJSON (EPSG:4326).

Der WFS des Dienstes erlaubt kein GetFeature; die Objekte werden deshalb mit der
offenen WMS-Abfrage GetFeatureInfo über den ganzen Kartenausschnitt gelesen.
"""

import datetime as dt
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import requests
from pyproj import Transformer

URL = (
    "https://geoportal.kreis-lup.de/ows/masterportal/feuerwehr-sn?service=WMS&version=1.3.0"
    "&request=GetFeatureInfo&layers=AED&query_layers=AED&styles=&crs=EPSG:25833"
    "&bbox=253000,5938000,270000,5956000&width=100&height=100&i=50&j=50"
    "&feature_count=1000&radius=1000&info_format=application/vnd.ogc.gml"
)
GML = "{http://www.opengis.net/gml}"


def main() -> None:
    r = requests.get(URL, headers={"User-Agent": "defi-luecke/0.2 (Schulprojekt)"}, timeout=120)
    r.raise_for_status()
    to_wgs = Transformer.from_crs(25833, 4326, always_xy=True)
    features = []
    for n, el in enumerate(ET.fromstring(r.content).iter("AED_feature"), 1):
        box = el.find(f".//{GML}coordinates")
        if box is None:
            continue
        x, y = map(float, box.text.split()[0].split(","))  # Punkt: Box-Ecken sind gleich
        props = {c.tag: " ".join(c.text.split()) for c in el if c.text and c.text.strip()}
        props.pop(f"{GML}boundedBy", None)
        props["lfd"] = n
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": list(to_wgs.transform(x, y))},
                "properties": props,
            }
        )
    if not features:
        raise SystemExit("Keine Objekte in der WMS-Antwort")
    out = Path(__file__).resolve().parents[1] / "data/raw/sources/schwerin"
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"schwerin_{dt.date.today().isoformat()}.geojson"
    fc = {"type": "FeatureCollection", "features": features}
    dest.write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")
    print(dest, len(features))


if __name__ == "__main__":
    main()

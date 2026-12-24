"""Defibrillatoren Dresden: WFS liefert nur GML -> GeoJSON (EPSG:4326)."""

import datetime as dt
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

URL = (
    "https://kommisdd.dresden.de/net3/public/ogc.ashx?NodeId=551&Service=WFS&Version=2.0.0"
    "&Request=GetFeature&typeNames=cls:L392&srsName=urn:ogc:def:crs:EPSG::4326"
)
GML = "{http://www.opengis.net/gml/3.2}"
CLS = "{http://www.cardogis.com/kommisdd}"


def main() -> None:
    r = requests.get(URL, headers={"User-Agent": "defi-luecke/0.2 (Schulprojekt)"}, timeout=120)
    r.raise_for_status()
    features = []
    for el in ET.fromstring(r.content).iter(f"{CLS}L392"):
        pos = el.find(f".//{GML}pos")
        if pos is None:
            continue
        lat, lon = map(float, pos.text.split())  # URN-CRS: Achsenfolge lat lon
        props = {
            c.tag.removeprefix(CLS): " ".join(c.text.split())
            for c in el
            if c.tag != f"{CLS}PrimaryGeometry" and c.text and c.text.strip()
        }
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": props,
            }
        )
    if not features:
        raise SystemExit("Keine Objekte in der WFS-Antwort")
    out = Path(__file__).resolve().parents[1] / "data/raw/sources/dresden"
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"dresden_{dt.date.today().isoformat()}.geojson"
    fc = {"type": "FeatureCollection", "features": features}
    dest.write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")
    print(dest, len(features))


if __name__ == "__main__":
    main()

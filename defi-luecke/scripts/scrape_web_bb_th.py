"""Webrecherche Defi-Standorte: Frankfurt (Oder), Spree-Neiße, Suhl, Altenburger Land, Sonneberg.

Stand 2026-12-24. ``verified`` = die Angabe (Gerät und Ort) wurde auf der Quellseite selbst
gelesen. Die Seite savinglivesfoundation.com war nicht freigegeben.
"""

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data/raw/sources/web_bb_th"
CACHE = OUT_DIR / "nominatim_cache.json"
OUT = OUT_DIR / "web_bb_th_2026-12-24.geojson"

FINDINGS = [
    {
        "name": "Ostthüringenhalle, Außenbereich",
        "address": "Finkenweg 7, 04626 Schmölln",
        "municipality": "Schmölln",
        "ags": "16077",
        "access": "Außenbereich der Sporthalle, auch außerhalb der regulären Öffnungszeiten öffentlich zugänglich (Installation laut Meldung vom 11.08.2026 angekündigt)",
        "verified": True,
        "url": "https://www.schmoelln.de/stadt-und-rathaus/weitere-seiten/presseberichte/2026/08/zwei-neue-defibrillatoren-fuer-schmoellner-sportstaetten",
        "date": "2026-08-11",
    },
    {
        "name": "Friedrich-Jahn-Turnhalle, Außenbereich",
        "address": "Friedrich-Jahn-Turnhalle, Schmölln",
        "municipality": "Schmölln",
        "ags": "16077",
        "access": "Außenbereich der Sporthalle, auch außerhalb der regulären Öffnungszeiten öffentlich zugänglich (Installation laut Meldung vom 11.08.2026 angekündigt)",
        "verified": True,
        "url": "https://www.schmoelln.de/stadt-und-rathaus/weitere-seiten/presseberichte/2026/08/zwei-neue-defibrillatoren-fuer-schmoellner-sportstaetten",
        "date": "2026-08-11",
    },
    {
        # Text nennt das Kulturhaus, Bildunterschrift den SB-Bereich der Sparkassenfiliale am
        # Hüttenplatz; als ein Gerät geführt. Hausnummer 6 stammt aus Adressverzeichnissen.
        "name": "Lauscha, Hüttenplatz (Sparkassen-SB-Bereich / Kulturhaus)",
        "address": "Hüttenplatz 6, 98724 Lauscha",
        "municipality": "Lauscha",
        "ags": "16072",
        "access": "Zeiten auf der geprüften Seite nicht genannt; 24 Stunden nur laut savinglivesfoundation.com (ungeprüft)",
        "verified": True,
        "url": "https://www.insuedthueringen.de/inhalt.herzstillstand-in-lauscha-gibt-es-jetzt-schnelle-hilfe.dd910023-bcb9-4cda-879c-0738733f096d.html",
        "date": "2026-07-16",
    },
    {
        "name": "SBBS Sonneberg, Dreifelderturnhalle",
        "address": "Max-Planck-Straße 49, 96515 Sonneberg",
        "municipality": "Sonneberg",
        "ags": "16072",
        "access": "In der Dreifelderturnhalle; Halle wird auch von Vereinen genutzt; Zugangszeiten nicht angegeben",
        "verified": True,
        "url": "https://sbbs-son.de/defibrillator-spende-staerkt-sicherheit-an-der-sbbs-sonneberg/",
        "date": None,
    },
]

BUILDING_TYPES = {"house", "building", "amenity", "leisure", "school", "townhall", "office"}


def geocode(query: str, cache: dict) -> list:
    if query not in cache:
        url = "https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(
            {"format": "jsonv2", "addressdetails": 1, "limit": 1, "countrycodes": "de", "q": query}
        )
        req = urllib.request.Request(url, headers={"User-Agent": "open-data-client/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            cache[query] = json.load(resp)
        CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
        time.sleep(1.1)
    return cache[query]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    kreise = json.loads((ROOT / "web/public/data/de/kreise.geojson").read_text(encoding="utf-8"))
    areas = {f["properties"]["ags"]: shape(f["geometry"]) for f in kreise["features"]}
    features = []
    for f in FINDINGS:
        hits = geocode(f["address"], cache)
        hit = hits[0] if hits else None
        if not hit or hit["addresstype"] not in BUILDING_TYPES:
            print("verworfen (nicht hausgenau):", f["name"])
            continue
        lon, lat = float(hit["lon"]), float(hit["lat"])
        if not areas[f["ags"]].contains(Point(lon, lat)):
            print("verworfen (falscher Kreis):", f["name"])
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "defibrillator_location": f["name"],
                    "address": f["address"],
                    "municipality": f["municipality"],
                    "access_note": f["access"],
                    "source_url": f["url"],
                    "source_date": f["date"],
                    "verified": f["verified"],
                    "geocoder": "Nominatim",
                    "geocode_type": hit["addresstype"],
                },
            }
        )
    OUT.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=1
        ),
        encoding="utf-8",
    )
    print(len(features), "von", len(FINDINGS), "Funden geschrieben")


if __name__ == "__main__":
    main()

"""Hausgenaues Geokodieren über Nominatim (1 Anfrage/s, Cache je Quelle) für convert_*.py.

Übernommen wird nur ein Treffer mit der gesuchten Hausnummer im richtigen Kreis.
"""

import datetime as dt
import json
import re
import time
from pathlib import Path

import requests
from shapely.geometry import Point, shape

ROOT = Path(__file__).resolve().parents[1]
UA = "open-data-client/1.0"


def _numbers(text: str) -> set[int]:
    """'4;6', '17-18', '57B' -> enthaltene Hausnummern (Bereiche aufgefüllt)."""
    out: set[int] = set()
    for part in re.split(r"[;,/]", text or ""):
        nums = [int(n) for n in re.findall(r"\d+", part)]
        if len(nums) == 2 and "-" in part and 0 < nums[1] - nums[0] < 30:
            out.update(range(nums[0], nums[1] + 1))
        else:
            out.update(nums)
    return out


def house_number(street: str) -> str | None:
    m = re.search(r"\s(\d+\s?[a-zA-Z]?(?:\s?-\s?\d+[a-zA-Z]?)?)$", street.strip())
    return m.group(1) if m else None


def run(key: str, ags: str, entries: list[dict]) -> None:
    """``entries``: dicts mit ``street``, ``city`` (inkl. PLZ, falls bekannt), ``properties``."""
    out_dir = ROOT / "data/raw/sources" / key
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_file = out_dir / "nominatim_cache.json"
    cache = json.loads(cache_file.read_text("utf-8")) if cache_file.exists() else {}
    kreise = json.loads((ROOT / "web/public/data/de/kreise.geojson").read_text("utf-8"))
    area = next(shape(f["geometry"]) for f in kreise["features"] if f["properties"]["ags"] == ags)
    features, rejected = [], []
    for e in entries:
        number = house_number(e["street"])
        hit = None
        if number:
            # Bei "4-6" wird die erste Nummer gesucht
            q = f"{e['street'][: -len(number)]}{number.split('-')[0].strip()}, {e['city']}"
            if q not in cache:
                time.sleep(1.1)
                r = requests.get(
                    "https://nominatim.openstreetmap.org/search",
                    params={
                        "format": "jsonv2",
                        "addressdetails": 1,
                        "limit": 1,
                        "countrycodes": "de",
                        "q": q,
                    },
                    headers={"User-Agent": UA},
                    timeout=30,
                )
                r.raise_for_status()
                cache[q] = r.json()
                cache_file.write_text(json.dumps(cache, ensure_ascii=False, indent=1), "utf-8")
            if cache[q]:
                h = cache[q][0]
                found = _numbers(h.get("address", {}).get("house_number", ""))
                if (
                    min(_numbers(number)) in found
                    and h.get("category") != "highway"
                    and area.contains(Point(float(h["lon"]), float(h["lat"])))
                ):
                    hit = h
        if not hit:
            rejected.append(e)
            continue
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "Point",
                    "coordinates": [float(hit["lon"]), float(hit["lat"])],
                },
                "properties": {
                    **e["properties"],
                    "address": f"{e['street']}, {e['city']}",
                    "geocoder": "Nominatim",
                    "geocode_type": hit.get("addresstype"),
                },
            }
        )
    out = out_dir / f"{key}_{dt.date.today().isoformat()}.geojson"
    out.write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=1
        ),
        "utf-8",
    )
    print(f"{len(features)} von {len(entries)} hausgenau -> {out}")
    for e in rejected:
        print("nicht verortet:", e["street"], "|", e["city"], "|", e["properties"])

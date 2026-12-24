"""OSM-Snapshot einer Pilotregion aus dem bundesweiten OpenAEDMap-Snapshot schneiden.

So rechnen Kreisanalyse (pipeline.cli) und Deutschlandkarte (pipeline.national) mit demselben
Datenstand. Das Ergebnis hat das Format eines overpass-turbo-Exports und wird von
pipeline/fetch_osm.py gelesen.

Aufruf:  python scripts/osm_kreis_schnitt.py --region bernkastel-wittlich
Danach `osm.snapshot_date` in config/params.yaml auf das ausgegebene Datum setzen.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import aed_sources  # noqa: E402
from pipeline.config import RAW_DIR, load_config  # noqa: E402
from pipeline.fetch_osm import compute_query_bbox  # noqa: E402
from pipeline.national import load_admin  # noqa: E402


def cut(features: list[dict], bbox: tuple[float, float, float, float]) -> list[dict]:
    """Features im Rechteck (Süd, West, Nord, Ost), mit OSM-ID im overpass-turbo-Format."""
    south, west, north, east = bbox
    out = []
    for f in features:
        lon, lat = f["geometry"]["coordinates"][:2]
        if not (south <= lat <= north and west <= lon <= east):
            continue
        p = f["properties"]
        fid = f"{p.get('@osm_type', 'node')}/{p['@osm_id']}"
        tags = {k: v for k, v in p.items() if not k.startswith("@") and k != "image"}
        props = {"@id": fid} | tags | {"emergency": "defibrillator"}
        out.append({"type": "Feature", "id": fid, "properties": props, "geometry": f["geometry"]})
    return sorted(out, key=lambda f: f["id"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", required=True)
    region, params = load_config(ap.parse_args().region)
    cfg = aed_sources.load_sources_config()["sources"]["osm_de"]
    date, path = aed_sources.snapshot_for("osm_de", cfg, aed_sources.SOURCES_DIR)
    krs = load_admin("krs")
    bbox = compute_query_bbox(
        krs[krs["ags"] == region.district_key], float(params.osm["query_buffer_m"])
    )
    feats = cut(json.loads(aed_sources.read_bytes(path))["features"], bbox)
    fc = {
        "type": "FeatureCollection",
        "generator": "scripts/osm_kreis_schnitt.py (Ausschnitt aus dem OpenAEDMap-Export)",
        "copyright": "© OpenStreetMap-Mitwirkende, ODbL 1.0",
        "timestamp": f"{date}T00:00:00Z",
        "features": feats,
    }
    out = RAW_DIR / f"osm_aed_{region.key}_{date}.geojson"
    out.write_text(json.dumps(fc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{out.name}: {len(feats)} AEDs im Rechteck {bbox}, Stand {date}")


if __name__ == "__main__":
    main()

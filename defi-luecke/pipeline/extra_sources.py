"""Additional AED sources besides OpenStreetMap (team feedback, 2026-12-20).

The team collects AED sites that are missing in OSM (own research, municipal registers,
operators). They are stored as CSV files ``data/raw/extra_aeds_<region>_<name>.csv`` with at
least the columns ``lat``, ``lon`` (WGS84, decimal degrees) and ``source``. Optional columns:
``defibrillator_location``, ``opening_hours``, ``access``, ``operator``, ``description``,
``check_date``, ``source_url``. Separator ``,`` or ``;`` is detected automatically.

Researched lists of other providers (e.g. a municipal AED list) are stored as GeoJSON
``data/raw/external_aeds_<region>_<YYYY-MM-DD>.geojson`` (point features; properties as above,
``source_name`` as the source label; optional ``metadata`` with ``source``, ``source_url``,
``license``, ``license_status``, ``retrieved_date``).

Whether these sites count in the coverage model is set by ``osm.extra_sources.count_in_coverage``
(team decision 2026-12-23: not yet, because the sources are unchecked and their licence is
unclear). They are always shown in the web app, marked with their source.

No coordinates are guessed: rows without valid ``lat``/``lon`` are rejected with an error.
Sites within ``dedupe_distance_m`` of an OSM AED are treated as the same device and dropped
(OSM stays the master record); they are listed in the fetch report.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from shapely.geometry import Point

from pipeline.fetch_osm import access_class, is_public, tag_column

log = logging.getLogger(__name__)

REQUIRED = ("lat", "lon", "source")
OPTIONAL = (
    "defibrillator_location",
    "opening_hours",
    "access",
    "operator",
    "description",
    "check_date",
    "source_url",
)


class ExtraSourceError(ValueError):
    """A team CSV file is malformed (missing columns or coordinates)."""


def list_files(raw_dir: Path, region: str) -> list[Path]:
    csv = sorted(raw_dir.glob(f"extra_aeds_{region}_*.csv"))
    return csv + sorted(raw_dir.glob(f"external_aeds_{region}_*.geojson"))


def _read_geojson(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    fc = json.loads(path.read_text(encoding="utf-8"))
    meta = fc.get("metadata") or {}
    rows = []
    for n, f in enumerate(fc.get("features") or [], start=1):
        geom = f.get("geometry") or {}
        coords = geom.get("coordinates") if geom.get("type") == "Point" else None
        if not coords or len(coords) < 2:
            raise ExtraSourceError(f"{path.name}: Objekt {n} hat keine Punktkoordinaten")
        p = f.get("properties") or {}
        row = {k: p.get(k) for k in OPTIONAL}
        row["lon"], row["lat"] = coords[0], coords[1]
        row["source"] = p.get("source_name") or meta.get("source") or p.get("source")
        row["source_url"] = p.get("source_url") or meta.get("source_url")
        rows.append(row)
    df = pd.DataFrame(rows, columns=["lat", "lon", "source", *OPTIONAL])
    for col in ("lat", "lon"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    if df["lat"].isna().any() or df["lon"].isna().any():
        raise ExtraSourceError(f"{path.name}: ungültige Koordinaten")
    return df.astype({c: "object" for c in ("source", *OPTIONAL)}), meta


def source_summaries(files: list[Path]) -> list[dict[str, Any]]:
    """Metadata of GeoJSON source files (for the fetch report and the web app)."""
    out = []
    for path in files:
        if path.suffix != ".geojson":
            continue
        _, meta = _read_geojson(path)
        out.append({"file": path.name, **meta})
    return out


def _read_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=None, engine="python", dtype=str, encoding="utf-8-sig")
    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ExtraSourceError(
            f"{path.name}: Pflichtspalten fehlen: {', '.join(missing)} "
            f"(vorhanden: {', '.join(df.columns)})"
        )
    for col in ("lat", "lon"):
        df[col] = pd.to_numeric(df[col].str.replace(",", ".", regex=False), errors="coerce")
    bad = df[df["lat"].isna() | df["lon"].isna()]
    if len(bad):
        rows = ", ".join(str(i + 2) for i in bad.index[:10])
        raise ExtraSourceError(f"{path.name}: ungültige Koordinaten in Zeile(n) {rows}")
    out_of_range = df[(df["lat"].abs() > 90) | (df["lon"].abs() > 180)]
    if len(out_of_range):
        raise ExtraSourceError(f"{path.name}: Koordinaten außerhalb des gültigen Bereichs")
    return df


def load_extra_aeds(
    files: list[Path], tags_to_keep: list[str], excluded_access: list[str]
) -> gpd.GeoDataFrame:
    """CSV files -> GeoDataFrame in EPSG:4326 with the same columns as the OSM ``aeds`` layer."""
    rows: list[dict[str, Any]] = []
    geoms: list[Point] = []
    for path in files:
        df = _read_geojson(path)[0] if path.suffix == ".geojson" else _read_csv(path)
        for i, rec in df.iterrows():
            tags = {
                k: (str(rec[k]).strip() if k in rec and pd.notna(rec[k]) else "") for k in OPTIONAL
            }
            row: dict[str, Any] = {
                "osm_type": "extra",
                "osm_id": len(rows) + 1,
                "osm_url": None,
            }
            for tag in tags_to_keep:
                val = tags.get(tag_column(tag)) or tags.get(tag)
                row[tag_column(tag)] = val or None
            row["access_class"] = access_class(tags)
            row["is_public"] = is_public(tags, excluded_access)
            row["in_region"] = False
            src = rec["source"]
            row["source"] = str(src).strip() if pd.notna(src) and str(src).strip() else path.stem
            url = tags.get("source_url") or ""
            row["source_url"] = url if url.startswith("https://") else None
            row["source_file"] = path.name
            row["source_row"] = int(i) + 2
            rows.append(row)
            geoms.append(Point(float(rec["lon"]), float(rec["lat"])))
    columns = ["osm_type", "osm_id", "osm_url", *[tag_column(t) for t in tags_to_keep]]
    columns += ["access_class", "is_public", "in_region", "source", "source_url"]
    columns += ["source_file", "source_row"]
    return gpd.GeoDataFrame(rows, columns=columns, geometry=geoms, crs=4326)


def merge_with_osm(
    osm: gpd.GeoDataFrame,
    extra: gpd.GeoDataFrame,
    dedupe_distance_m: float,
    count_in_coverage: bool = True,
) -> tuple[gpd.GeoDataFrame, list[dict[str, Any]]]:
    """Append extra AEDs to OSM AEDs (both in a metric CRS), dropping those already in OSM.

    Returns the merged frame and a list of dropped extra sites with their nearest OSM AED.
    """
    osm = osm.copy()
    if "source" not in osm.columns:
        osm["source"] = "OpenStreetMap"
    osm["in_coverage"] = True
    if extra.empty:
        return osm, []
    extra = extra.to_crs(osm.crs)
    dropped: list[dict[str, Any]] = []
    keep = np.ones(len(extra), dtype=bool)
    if len(osm):
        tree = cKDTree(np.column_stack([osm.geometry.x, osm.geometry.y]))
        dist, idx = tree.query(np.column_stack([extra.geometry.x, extra.geometry.y]))
        for j, (d, i) in enumerate(zip(dist, idx, strict=True)):
            if d <= dedupe_distance_m:
                keep[j] = False
                o = osm.iloc[int(i)]
                dropped.append(
                    {
                        "file": extra.iloc[j]["source_file"],
                        "row": int(extra.iloc[j]["source_row"]),
                        "source": extra.iloc[j]["source"],
                        "osm": f"{o['osm_type']}/{o['osm_id']}",
                        "distance_m": round(float(d), 1),
                    }
                )
    if dropped:
        log.info(
            "%d Zusatz-Standorte schon in OSM enthalten (≤ %s m)", len(dropped), dedupe_distance_m
        )
    added = extra[keep].copy()
    added["in_coverage"] = bool(count_in_coverage)
    log.info("%d Zusatz-Standorte aus Team-Quellen übernommen", len(added))
    merged = pd.concat([osm, added], ignore_index=True)
    return gpd.GeoDataFrame(merged, geometry="geometry", crs=osm.crs), dropped

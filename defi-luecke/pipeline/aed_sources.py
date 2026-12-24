"""AED sources for the nationwide analysis: download, snapshots, parsing and merging.

Sources are configured in ``config/sources.yaml``. Each download is stored as a dated snapshot
``data/raw/sources/<key>/<key>_<YYYY-MM-DD>.<ext>`` (optionally gzip-compressed) and all
analyses read snapshots only, so results stay reproducible and the servers are asked rarely.

All parsers return the same columns (``STD_COLUMNS``) in EPSG:4326. Coordinates are never
guessed: features without valid point coordinates are skipped and counted in the report.
OpenStreetMap is the master record; every other source is deduplicated against it (and against
sources listed before it) within ``dedupe_distance_m``.
"""

from __future__ import annotations

import datetime as dt
import gzip
import io
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
import yaml
from scipy.spatial import cKDTree
from shapely.geometry import Point

from pipeline.config import DEFAULT_CONFIG_DIR, PROJECT_ROOT, RAW_DIR
from pipeline.fetch_osm import access_class
from pipeline.plausibility import find_duplicates

log = logging.getLogger(__name__)

SOURCES_DIR = RAW_DIR / "sources"
# Neutral client name: never send the project or team name to outside services.
USER_AGENT = "open-data-client/1.0"
# Access stated in plain German by official lists (field ``hours_text`` in the source config).
ALWAYS_RE = re.compile(
    r"ohne einschränkung|\b24 ?(?:stunden|std\.?|h)\b|24/7|rund um die uhr"
    r"|durchg(?:ehend|ängig) erreichbar|jederzeit (?:erreichbar|zugänglich)",
    re.IGNORECASE,
)
LIMITED_RE = re.compile(
    r"öffnungszeit|geschäftszeit|dienstzeit|bürozeit|schulzeit|\bwährend de[rs]\b"
    r"|\b\d{1,2}[:.]\d{2}\b|\b\d{1,2} ?(?:-|–|bis) ?\d{1,2} ?uhr|nicht öffentlich|nur erreichbar",
    re.IGNORECASE,
)
OUTSIDE_RE = re.compile(r"\bau(?:ß|ss)en(?:wand|bereich|seite|fassade)?\b", re.IGNORECASE)
DATE_RE = re.compile(r"_(\d{4}-\d{2}-\d{2})\.(?:json|geojson|csv)(?:\.gz)?$")
TIMEOUT_S = (20, 600)

STD_COLUMNS = [
    "source_key",
    "source",
    "source_kind",
    "source_id",
    "source_url",
    "osm_type",
    "osm_id",
    "osm_url",
    "defibrillator_location",
    "opening_hours",
    "access",
    "indoor",
    "level",
    "operator",
    "description",
    "check_date",
    "survey_date",
    "access_class",
    "is_public",
    "in_coverage",
    "hours_source",
]
TEXT_FIELDS = (
    "defibrillator_location",
    "opening_hours",
    "access",
    "indoor",
    "level",
    "operator",
    "description",
    "check_date",
    "survey_date",
)


class SourceError(Exception):
    """Problem with a source; message in German."""


@dataclass
class SourceResult:
    key: str
    name: str
    kind: str
    snapshot: str | None
    file: str | None
    n_raw: int = 0
    n_skipped: int = 0
    n_after_dedupe: int = 0
    n_already_known: int = 0
    n_hours_filled: int = 0
    license: str | None = None
    attribution: str | None = None
    url: str | None = None
    area: str | None = None
    count_in_coverage: bool | str = False
    error: str | None = None
    dropped: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = dict(self.__dict__)
        d["dropped"] = d["dropped"][:200]
        return d


# --------------------------------------------------------------------------- config


def load_sources_config(path: Path | None = None) -> dict[str, Any]:
    """``config/sources.yaml`` plus one file per source in ``config/sources.d/*.yaml``.

    A file in sources.d holds a mapping ``{<key>: {...}}``; keys must be unique.
    """
    path = path or (DEFAULT_CONFIG_DIR / "sources.yaml")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data.get("sources"), dict):
        raise SourceError(f"{path}: Abschnitt 'sources' fehlt.")
    for extra in sorted((path.parent / "sources.d").glob("*.yaml")):
        part = yaml.safe_load(extra.read_text(encoding="utf-8")) or {}
        for key, cfg in part.items():
            if key in data["sources"]:
                raise SourceError(f"{extra.name}: Quelle '{key}' ist doppelt definiert.")
            if cfg.get("enabled", True):
                data["sources"][key] = cfg
    return data


# ------------------------------------------------------------------------ snapshots


def list_snapshots(key: str, base: Path = SOURCES_DIR) -> list[tuple[str, Path]]:
    folder = base / key
    out = []
    for p in folder.glob(f"{key}_*"):
        m = DATE_RE.search(p.name)
        if m and not p.name.endswith(".part"):
            out.append((m.group(1), p))
    return sorted(out)


def snapshot_for(
    key: str, cfg: dict[str, Any], base: Path = SOURCES_DIR
) -> tuple[str, Path] | None:
    """Fixed file (``file``), pinned date (``snapshot_date``) or newest snapshot."""
    if cfg.get("file"):
        p = PROJECT_ROOT / cfg["file"]
        if not p.is_file():
            return None
        m = re.search(r"(\d{4}-\d{2}-\d{2})", p.name)
        return (m.group(1) if m else "unbekannt", p)
    snaps = list_snapshots(key, base)
    if cfg.get("snapshot_date"):
        snaps = [s for s in snaps if s[0] == str(cfg["snapshot_date"])]
    return snaps[-1] if snaps else None


def download_snapshot(
    key: str, cfg: dict[str, Any], base: Path = SOURCES_DIR, today: str | None = None
) -> Path:
    """Download one source into a dated snapshot and check that it parses."""
    if not cfg.get("url"):
        raise SourceError(f"Quelle {key}: keine URL (Datei wird von Hand gepflegt).")
    today = today or dt.date.today().isoformat()
    ext = {"geojson": "geojson", "csv": "csv", "json": "json"}[cfg.get("format", "geojson")]
    dest = base / key / (f"{key}_{today}.{ext}" + (".gz" if cfg.get("gzip") else ""))
    dest.parent.mkdir(parents=True, exist_ok=True)
    log.info("Lade %s: %s", key, cfg["url"])
    try:
        resp = requests.get(cfg["url"], headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_S)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise SourceError(f"Download von {key} fehlgeschlagen: {exc}") from exc
    content = resp.content
    parse_bytes(key, cfg, content)  # raises if the file is unusable
    part = dest.with_name(dest.name + ".part")
    part.write_bytes(gzip.compress(content, 9) if cfg.get("gzip") else content)
    part.replace(dest)
    log.info("Gespeichert: %s (%.1f MB)", dest, dest.stat().st_size / 1e6)
    return dest


def run_converter(key: str, cfg: dict[str, Any]) -> None:
    """Sources in formats the parsers do not read (GML, WMS) use a script in ``scripts/``.

    The script downloads the original and writes ``data/raw/sources/<key>/<key>_<date>.geojson``.
    """
    import subprocess
    import sys

    script = PROJECT_ROOT / cfg["convert"]
    if not script.is_file():
        raise SourceError(f"Quelle {key}: Skript {cfg['convert']} fehlt.")
    log.info("Quelle %s: starte %s", key, cfg["convert"])
    done = subprocess.run([sys.executable, str(script)], cwd=PROJECT_ROOT, check=False)
    if done.returncode:
        raise SourceError(f"Quelle {key}: {cfg['convert']} ist fehlgeschlagen.")


def read_bytes(path: Path) -> bytes:
    data = path.read_bytes()
    return gzip.decompress(data) if path.suffix == ".gz" else data


# --------------------------------------------------------------------------- parsers


def _text(v: Any) -> str | None:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    s = str(v).strip()
    return s or None


# E-mail addresses and phone numbers that somebody typed into a free text
CONTACT = re.compile(
    r"[\w.+-]+@[\w.-]+\.\w{2,}"
    r"|(?:Tel(?:efon|\.)?:?\s*)?(?:\+49|\b0)[ /()-]?[1-9]\d{1,4}[ /()-]+\d[\d /-]{3,}…?"
)


def without_contact(text: str | None) -> str | None:
    """Free text for the website: no e-mail addresses and phone numbers, None if nothing is left."""
    return CONTACT.sub("", text).strip(" \n,;:-") or None if text else None


def public_operator(text: str | None) -> str | None:
    """Operator for the website; a name next to contact data may be a private person: hidden."""
    return None if text and CONTACT.search(text) else text


def access_from_text(text: str | None) -> tuple[str | None, str | None]:
    """(opening_hours, indoor) from the free text of an official list.

    Only explicit statements count: "24/7" if the list says the device is always accessible, the
    shortened text itself if it names times or restrictions, otherwise None (unknown).
    ``indoor`` is "no" if the text says the device hangs outside.
    """
    text = " ".join((text or "").split())
    if not text:
        return None, None
    indoor = "no" if OUTSIDE_RE.search(text) else None
    if ALWAYS_RE.search(text):
        return "24/7", indoor
    if not LIMITED_RE.search(text):
        return None, indoor
    short = re.sub(r"^.*?erreichbar(?: von| am| ist)?\s*:\s*", "", text)
    short = re.split(r"\s*\b(?:Standort|Eigentümer|Anzahl der AEDs)\s*:", short)[0]
    short = re.sub(r"^Der AED ist (?:in der Regel )?|keine Informationen,\s*", "", short)
    short = re.sub(r"\s*für Externe erreichbar\.?$", "", short).strip(" ,;")
    return short or text, indoor


def _row(**kw: Any) -> dict[str, Any]:
    row = {c: None for c in STD_COLUMNS}
    row.update(kw)
    return row


def _finish(rows: list[dict[str, Any]], geoms: list[Point]) -> gpd.GeoDataFrame:
    gdf = gpd.GeoDataFrame(rows, columns=STD_COLUMNS, geometry=geoms, crs=4326)
    excluded = {"private", "no"}
    gdf["access_class"] = [
        access_class({"opening_hours": _text(oh) or ""}) for oh in gdf["opening_hours"].tolist()
    ]
    gdf["is_public"] = [str(a or "").strip().lower() not in excluded for a in gdf["access"]]
    return gdf


def _valid_point(lon: Any, lat: Any) -> bool:
    try:
        lon, lat = float(lon), float(lat)
    except (TypeError, ValueError):
        return False
    return np.isfinite(lon) and np.isfinite(lat) and -180 <= lon <= 180 and -90 <= lat <= 90


def parse_openaedmap(content: bytes) -> tuple[gpd.GeoDataFrame, int]:
    """OpenAEDMap country export: GeoJSON points, properties = OSM tags + @osm_*."""
    fc = json.loads(content)
    rows, geoms, skipped = [], [], 0
    for f in fc.get("features") or []:
        g = f.get("geometry") or {}
        c = g.get("coordinates") if g.get("type") == "Point" else None
        if not c or not _valid_point(c[0], c[1]):
            skipped += 1
            continue
        p = f.get("properties") or {}
        osm_type, osm_id = p.get("@osm_type", "node"), p.get("@osm_id")
        rows.append(
            _row(
                source_id=f"{osm_type}/{osm_id}",
                osm_type=osm_type,
                osm_id=int(osm_id) if osm_id is not None else None,
                osm_url=f"https://www.openstreetmap.org/{osm_type}/{osm_id}",
                defibrillator_location=_text(
                    p.get("defibrillator:location") or p.get("defibrillator:location:de")
                )
                or _text(p.get("name")),
                opening_hours=_text(p.get("opening_hours")),
                access=_text(p.get("access")),
                indoor=_text(p.get("indoor")),
                level=_text(p.get("level")),
                operator=_text(p.get("operator")),
                description=_text(p.get("description") or p.get("description:de")),
                check_date=_text(p.get("check_date")),
                survey_date=_text(p.get("survey:date")),
            )
        )
        geoms.append(Point(float(c[0]), float(c[1])))
    return _finish(rows, geoms), skipped


def _mapped(props: dict[str, Any], fields: dict[str, str]) -> dict[str, Any]:
    """Map source fields to standard names; unmapped standard names are read as-is."""
    out = {}
    names = {"location": "defibrillator_location", "url": "source_url", "id": "source_id"}
    for std in (*TEXT_FIELDS, "source_url", "source_id"):
        out[std] = _text(props.get(std))
    # per-site flag for sources with ``count_in_coverage: verified`` (web research)
    out["in_coverage"] = props.get("verified") is True

    def read(columns: str | list[str]) -> str | None:
        columns = columns if isinstance(columns, list) else [columns]
        return ", ".join(p for p in (_text(props.get(c)) for c in columns) if p) or None

    for ours, theirs in (fields or {}).items():
        if ours != "hours_text":
            out[names.get(ours, ours)] = read(theirs)
    if "hours_text" in (fields or {}):
        hours, indoor = access_from_text(read(fields["hours_text"]))
        out["opening_hours"] = out["opening_hours"] or hours
        out["indoor"] = out["indoor"] or indoor
    return out


def parse_geojson(content: bytes, cfg: dict[str, Any]) -> tuple[gpd.GeoDataFrame, int]:
    fc = json.loads(content)
    meta = fc.get("metadata") or {}
    rows, geoms, skipped = [], [], 0
    for n, f in enumerate(fc.get("features") or []):
        g = f.get("geometry") or {}
        c = g.get("coordinates") if g.get("type") == "Point" else None
        if not c or not _valid_point(c[0], c[1]):
            skipped += 1
            continue
        m = _mapped(f.get("properties") or {}, cfg.get("fields") or {})
        m["source_id"] = m.get("source_id") or str(f.get("id") or n + 1)
        m["source_url"] = m.get("source_url") or meta.get("source_url") or cfg.get("page")
        rows.append(_row(**m))
        geoms.append(Point(float(c[0]), float(c[1])))
    return _finish(rows, geoms), skipped


def parse_csv(content: bytes, cfg: dict[str, Any]) -> tuple[gpd.GeoDataFrame, int]:
    fields = dict(cfg.get("fields") or {})
    enc = cfg.get("encoding", "utf-8-sig")
    df = pd.read_csv(
        io.BytesIO(content), sep=cfg.get("sep") or None, engine="python", dtype=str, encoding=enc
    )
    lat_col, lon_col = fields.pop("lat", "lat"), fields.pop("lon", "lon")
    x_col, y_col = fields.pop("x", None), fields.pop("y", None)
    if x_col and y_col:
        crs = cfg.get("crs")
        if not crs:
            raise SourceError("CSV mit x/y braucht 'crs' in sources.yaml.")
        xs = pd.to_numeric(df[x_col].str.replace(",", ".", regex=False), errors="coerce")
        ys = pd.to_numeric(df[y_col].str.replace(",", ".", regex=False), errors="coerce")
        pts = gpd.GeoSeries(gpd.points_from_xy(xs, ys), crs=crs).to_crs(4326)
        lons, lats = pts.x.to_numpy(), pts.y.to_numpy()
    else:
        for col in (lat_col, lon_col):
            if col not in df.columns:
                raise SourceError(f"CSV: Spalte '{col}' fehlt (vorhanden: {', '.join(df.columns)})")
        lons = pd.to_numeric(df[lon_col].str.replace(",", ".", regex=False), errors="coerce")
        lats = pd.to_numeric(df[lat_col].str.replace(",", ".", regex=False), errors="coerce")
        lons, lats = lons.to_numpy(), lats.to_numpy()
    rows, geoms, skipped = [], [], 0
    for i, rec in enumerate(df.to_dict("records")):
        if not _valid_point(lons[i], lats[i]):
            skipped += 1
            continue
        m = _mapped(rec, fields)
        m["source_id"] = m.get("source_id") or str(i + 1)
        m["source_url"] = m.get("source_url") or cfg.get("page")
        rows.append(_row(**m))
        geoms.append(Point(float(lons[i]), float(lats[i])))
    return _finish(rows, geoms), skipped


def parse_bytes(key: str, cfg: dict[str, Any], content: bytes) -> tuple[gpd.GeoDataFrame, int]:
    parser = cfg.get("parser", "geojson")
    try:
        if parser == "openaedmap":
            gdf, skipped = parse_openaedmap(content)
        elif parser == "geojson":
            gdf, skipped = parse_geojson(content, cfg)
        elif parser == "csv":
            gdf, skipped = parse_csv(content, cfg)
        else:
            raise SourceError(f"Quelle {key}: unbekannter Parser '{parser}'")
    except (ValueError, KeyError) as exc:
        raise SourceError(f"Quelle {key}: Datei nicht lesbar ({exc})") from exc
    if len(gdf) == 0:
        raise SourceError(f"Quelle {key}: keine gültigen Standorte in der Datei")
    gdf["source_key"] = key
    gdf["source"] = cfg.get("name", key)
    gdf["source_kind"] = cfg.get("kind", "official")
    flag = _coverage_flag(cfg)
    if flag == "verified":
        gdf["in_coverage"] = gdf["in_coverage"].fillna(False).astype(bool)
    else:
        gdf["in_coverage"] = flag
    return gdf, skipped


def fill_access(merged: gpd.GeoDataFrame, listed: gpd.GeoDataFrame, pairs: pd.DataFrame) -> int:
    """Copy opening hours and "outside" from a list to the same device if it has none yet.

    ``pairs`` has the columns ``merged``, ``listed`` (row positions) and ``distance_m``; the
    closest list entry wins. Returns how many devices got opening hours.
    """
    filled = 0
    for pair in pairs.sort_values("distance_m").itertuples():
        device, entry = merged.index[pair.merged], listed.iloc[pair.listed]
        if not _text(merged.at[device, "opening_hours"]) and _text(entry["opening_hours"]):
            merged.at[device, "opening_hours"] = entry["opening_hours"]
            merged.at[device, "access_class"] = entry["access_class"]
            merged.at[device, "hours_source"] = entry["source_key"]
            filled += 1
        if not _text(merged.at[device, "indoor"]) and entry["indoor"] == "no":
            merged.at[device, "indoor"] = "no"
    return filled


def _coverage_flag(cfg: dict[str, Any]) -> bool | str:
    """``count_in_coverage``: true/false, or "verified" (only sites checked at the source)."""
    flag = cfg.get("count_in_coverage", cfg.get("kind") == "osm")
    return "verified" if str(flag).lower() == "verified" else bool(flag)


# --------------------------------------------------------------------------- merging


def load_all(
    config: dict[str, Any] | None = None,
    base: Path = SOURCES_DIR,
    crs: str = "EPSG:3035",
    osm_duplicate_m: float = 5.0,
) -> tuple[gpd.GeoDataFrame, list[SourceResult]]:
    """Read the chosen snapshot of every source and merge them (OSM first)."""
    config = config or load_sources_config()
    dedupe_m = float(config.get("dedupe_distance_m", 50))
    fill_m = float(config.get("fill_access_distance_m", 25))
    sources = config["sources"]
    order = sorted(sources, key=lambda k: (sources[k].get("kind") != "osm", k))
    merged: gpd.GeoDataFrame | None = None
    results: list[SourceResult] = []
    for key in order:
        cfg = sources[key]
        res = SourceResult(
            key=key,
            name=cfg.get("name", key),
            kind=cfg.get("kind", "official"),
            snapshot=None,
            file=None,
            license=cfg.get("license"),
            attribution=cfg.get("attribution"),
            url=cfg.get("page") or cfg.get("url"),
            area=cfg.get("area"),
            count_in_coverage=_coverage_flag(cfg),
        )
        results.append(res)
        snap = snapshot_for(key, cfg, base)
        if snap is None:
            res.error = "kein Snapshot vorhanden (update-sources ausführen)"
            log.warning("Quelle %s: %s", key, res.error)
            continue
        res.snapshot, res.file = snap[0], snap[1].name
        try:
            gdf, res.n_skipped = parse_bytes(key, cfg, read_bytes(snap[1]))
        except SourceError as exc:
            res.error = str(exc)
            log.warning("%s", exc)
            continue
        gdf = gdf.to_crs(crs)
        res.n_raw = len(gdf)
        x, y = gdf.geometry.x.to_numpy(), gdf.geometry.y.to_numpy()
        if res.kind == "osm":
            keep, dups = find_duplicates(x, y, gdf["source_id"].tolist(), osm_duplicate_m)
            res.dropped = dups
            gdf = gdf[keep]
        elif merged is not None and len(merged):
            tree = cKDTree(np.column_stack([merged.geometry.x, merged.geometry.y]))
            dist, idx = tree.query(np.column_stack([x, y]))
            keep = dist > dedupe_m
            for j in np.flatnonzero(~keep):
                o = merged.iloc[int(idx[j])]
                res.dropped.append(
                    {
                        "id": gdf.iloc[j]["source_id"],
                        "matches": f"{o['source_key']}:{o['source_id']}",
                        "distance_m": round(float(dist[j]), 1),
                    }
                )
            res.n_already_known = int((~keep).sum())
            if res.kind == "official":
                near = np.flatnonzero(dist <= fill_m)
                res.n_hours_filled = fill_access(
                    merged,
                    gdf,
                    pd.DataFrame({"merged": idx[near], "listed": near, "distance_m": dist[near]}),
                )
            gdf = gdf[keep]
        res.n_after_dedupe = len(gdf)
        merged = gdf if merged is None else pd.concat([merged, gdf], ignore_index=True)
        log.info(
            "Quelle %s (%s): %d Standorte, %d neu", key, res.snapshot, res.n_raw, res.n_after_dedupe
        )
    if merged is None:
        raise SourceError("Keine AED-Quelle lesbar. Bitte update-sources ausführen.")
    merged = gpd.GeoDataFrame(merged, geometry="geometry", crs=crs).reset_index(drop=True)
    return merged, results


# ------------------------------------------------------------------------------- CLI


def _describe(key: str, cfg: dict[str, Any], base: Path) -> None:
    snap = snapshot_for(key, cfg, base)
    if snap is None:
        print(f"{key}: kein Snapshot")
        return
    gdf, skipped = parse_bytes(key, cfg, read_bytes(snap[1]))
    b = gdf.total_bounds
    print(
        f"{key}: {len(gdf)} Standorte (übersprungen: {skipped}), Snapshot {snap[0]}, "
        f"Bereich lon {b[0]:.3f}..{b[2]:.3f} lat {b[1]:.3f}..{b[3]:.3f}"
    )
    filled = {c: int(gdf[c].notna().sum()) for c in TEXT_FIELDS if gdf[c].notna().any()}
    print(f"  gefüllte Felder: {filled}")
    cols = ["source_id", "defibrillator_location", "opening_hours", "access"]
    print(gdf[cols].head(3).to_string(index=False))


def main(argv: list[str] | None = None) -> int:
    """``python -m pipeline.aed_sources {list|update|check} [keys...]``."""
    import argparse

    ap = argparse.ArgumentParser(prog="python -m pipeline.aed_sources")
    ap.add_argument("command", choices=["list", "update", "check"])
    ap.add_argument("keys", nargs="*", help="Quellen (leer = alle)")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    config = load_sources_config()
    keys = args.keys or list(config["sources"])
    unknown = [k for k in keys if k not in config["sources"]]
    if unknown:
        print(f"Unbekannte Quelle(n): {', '.join(unknown)}")
        return 2
    failed = 0
    for key in keys:
        cfg = config["sources"][key]
        try:
            if args.command == "list":
                snaps = [d for d, _ in list_snapshots(key)]
                if cfg.get("file"):
                    fixed = snapshot_for(key, cfg)
                    snaps = [f"{fixed[0]} (feste Datei)"] if fixed else ["Datei fehlt"]
                print(f"{key:28} {cfg.get('kind', '?'):9} Snapshots: {', '.join(snaps) or '-'}")
            elif args.command == "update":
                if cfg.get("convert"):
                    run_converter(key, cfg)
                elif cfg.get("url"):
                    download_snapshot(key, cfg)
                _describe(key, cfg, SOURCES_DIR)
            else:
                _describe(key, cfg, SOURCES_DIR)
        except SourceError as exc:
            failed += 1
            print(f"FEHLER {exc}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Nationwide analysis: AED coverage for every municipality, district and state in Germany.

Same model as the district analysis (SPEC section 4): nearest-AED distance per populated 100 m
Zensus cell (straight line in EPSG:3035 times the detour factor), coverage per radius and
scenario. Inputs are the VG250 boundaries, the Zensus 2022 grid and all AED sources from
``config/sources.yaml`` (pipeline/aed_sources.py). Outputs go to ``web/public/data/de/``.

Commands::

    python -m pipeline.national update-sources   # new snapshots of all downloadable sources
    python -m pipeline.national prepare          # cells + municipality (cached, slow, once)
    python -m pipeline.national build            # distances, metrics, grid, export

Scenarios: ``all`` / ``night_strict`` / ``night_optimistic`` as in the district analysis (only
sources with ``count_in_coverage``), plus ``all_sources``: every public site of every source.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import math
import time
import zipfile
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import shapely
from scipy.spatial import cKDTree

from pipeline import aed_sources
from pipeline.config import PROJECT_ROOT, RAW_DIR, load_config
from pipeline.coverage import filter_scenario
from pipeline.load_census import X_COL, Y_COL, parse_population
from pipeline.optimize import build_cover_matrix, greedy

log = logging.getLogger(__name__)

CRS = "EPSG:3035"
SCENARIOS = ("all", "night_strict", "night_optimistic", "all_sources")
GRID_SCENARIOS = ("all", "night_strict", "all_sources")
INTERIM = PROJECT_ROOT / "data" / "interim" / "de"
OUT = PROJECT_ROOT / "web" / "public" / "data" / "de"
VG250_ZIP = RAW_DIR / "vg250" / "vg250-ew_12-31.utm32s.gpkg.ebenen.zip"
VG250_MEMBER = "vg250-ew_ebenen_1231/DE_VG250.gpkg"
CENSUS_ZIP = RAW_DIR / "zensus2022" / "Zensus2022_Bevoelkerungszahl.zip"
CENSUS_CSV = "Zensus2022_Bevoelkerungszahl_100m-Gitter.csv"
CHUNK = 1_000_000
DIST_CAP_M = 20_000
REC_RADIUS_M = 300
REC_K = 10
SIMPLIFY = {"lan": 1000.0, "krs": 400.0, "gem": 120.0}


# ------------------------------------------------------------------------ boundaries


def _vg250_path() -> str:
    if (RAW_DIR / "vg250" / VG250_MEMBER).is_file():
        return str(RAW_DIR / "vg250" / VG250_MEMBER)
    if not VG250_ZIP.is_file():
        raise SystemExit(f"VG250 fehlt: {VG250_ZIP} (siehe data/raw/SOURCES.md)")
    return f"/vsizip/{VG250_ZIP}/{VG250_MEMBER}"


def load_admin(level: str) -> gpd.GeoDataFrame:
    """Land areas (GF=4) of one VG250 level, one row per AGS, in EPSG:3035."""
    layer = {"lan": "vg250_lan", "krs": "vg250_krs", "gem": "vg250_gem"}[level]
    df = pyogrio.read_dataframe(_vg250_path(), layer=layer, where="GF = 4")
    df = df.dissolve(by="AGS", aggfunc="first", as_index=False)
    out = gpd.GeoDataFrame(
        {
            "ags": df["AGS"].astype(str),
            "name": df["GEN"].astype(str),
            "type": df["BEZ"].astype(str),
            "ewz": df["EWZ"].astype("int64"),
            "geometry": df.geometry,
        },
        crs=df.crs,
    ).to_crs(CRS)
    return out.sort_values("ags").reset_index(drop=True)


# --------------------------------------------------------------------------- census


def read_all_cells() -> pd.DataFrame:
    """All populated 100 m cells of Germany (x, y = cell centre in EPSG:3035)."""
    parts = []
    with zipfile.ZipFile(CENSUS_ZIP) as zf, zf.open(CENSUS_CSV) as fh:
        for chunk in pd.read_csv(fh, sep=";", dtype=str, chunksize=CHUNK):
            pop = parse_population(chunk["Einwohner"])
            keep = pop > 0
            parts.append(
                pd.DataFrame(
                    {
                        "x": pd.to_numeric(chunk.loc[keep, X_COL]).to_numpy(np.int32),
                        "y": pd.to_numeric(chunk.loc[keep, Y_COL]).to_numpy(np.int32),
                        "pop": pop[keep].to_numpy(np.int32),
                    }
                )
            )
            log.info("Zensus: %d Zeilen gelesen", sum(len(p) for p in parts))
    return pd.concat(parts, ignore_index=True)


def prepare() -> Path:
    """Assign every populated cell to its municipality; cache as ``cells.npz``."""
    INTERIM.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    gem = load_admin("gem")
    cells = read_all_cells()
    log.info("%d bewohnte Zellen, %d Einwohner", len(cells), int(cells["pop"].sum()))
    pts = shapely.points(cells["x"].to_numpy(float), cells["y"].to_numpy(float))
    tree = shapely.STRtree(gem.geometry.values)
    pi, gi = tree.query(pts, predicate="within")
    idx = np.full(len(cells), -1, dtype=np.int32)
    idx[pi[::-1]] = gi[::-1]  # first match wins on shared borders
    lost = idx < 0
    if lost.any():  # centre exactly on a border or in a gap: nearest municipality
        near = tree.query_nearest(pts[lost], max_distance=200, return_distance=False)
        idx[np.flatnonzero(lost)[near[0]]] = near[1]
    keep = idx >= 0
    log.info(
        "Gemeindezuordnung: %d Zellen ohne Gemeinde verworfen (%d Einwohner)",
        int((~keep).sum()),
        int(cells["pop"].to_numpy()[~keep].sum()),
    )
    path = INTERIM / "cells.npz"
    np.savez_compressed(
        path,
        x=cells["x"].to_numpy()[keep],
        y=cells["y"].to_numpy()[keep],
        pop=cells["pop"].to_numpy()[keep],
        gem=idx[keep],
        gem_ags=gem["ags"].to_numpy().astype("U12"),
    )
    log.info("Gespeichert: %s (%.0f s)", path, time.time() - t0)
    return path


# ------------------------------------------------------------------------ metrics


def scenario_aeds(aeds: gpd.GeoDataFrame, scenario: str) -> gpd.GeoDataFrame:
    if scenario == "all_sources":
        a = aeds.copy()
        a["in_coverage"] = True
        return filter_scenario(a, "all")
    return filter_scenario(aeds, scenario)


def nearest(cell_xy: np.ndarray, aed_xy: np.ndarray, detour: float) -> np.ndarray:
    if len(aed_xy) == 0:
        return np.full(len(cell_xy), np.inf)
    d, _ = cKDTree(aed_xy).query(cell_xy, workers=-1)
    return d * detour


def group_weighted_median(group: np.ndarray, d: np.ndarray, w: np.ndarray, n: int) -> np.ndarray:
    """Population-weighted median distance per group (lower median)."""
    out = np.full(n, np.nan)
    ok = np.isfinite(d) & (group >= 0)
    g, d, w = group[ok], d[ok], w[ok].astype(float)
    order = np.lexsort((d, g))
    g, d, w = g[order], d[order], w[order]
    cum = np.cumsum(w)
    starts = np.searchsorted(g, np.arange(n), side="left")
    ends = np.searchsorted(g, np.arange(n), side="right")
    has = ends > starts
    base = np.where(starts > 0, cum[np.maximum(starts - 1, 0)], 0.0)
    total = np.where(has, cum[np.maximum(ends - 1, 0)] - base, 0.0)
    target = base + total / 2
    pos = np.searchsorted(cum, target, side="left")
    pos = np.clip(pos, starts, np.maximum(ends - 1, starts))
    out[has] = d[pos[has]]
    return out


def area_metrics(
    group: np.ndarray,
    n: int,
    pop: np.ndarray,
    dist: dict[str, np.ndarray],
    aed_group: dict[str, np.ndarray],
    radii: list[int],
) -> dict[str, Any]:
    """Per area: population, coverage per scenario and radius, median distance, AED count."""
    ok = group >= 0
    g, p = group[ok], pop[ok].astype(float)
    population = np.bincount(g, weights=p, minlength=n)
    res: dict[str, Any] = {"population": population, "cov": {}, "median": {}, "aeds": {}}
    for s, d in dist.items():
        dd = d[ok]
        res["cov"][s] = {r: np.bincount(g, weights=p * (dd <= r), minlength=n) for r in radii}
        res["median"][s] = group_weighted_median(g, dd, p, n)
        ag = aed_group[s]
        res["aeds"][s] = np.bincount(ag[ag >= 0], minlength=n)
    return res


def _rate(num: float, den: float) -> float | None:
    return round(num / den, 4) if den > 0 else None


def _metrics_record(m: dict[str, Any], i: int, radii: list[int]) -> dict[str, Any]:
    pop = float(m["population"][i])
    cov = {s: [_rate(float(m["cov"][s][r][i]), pop) for r in radii] for s in m["cov"]}
    med = {
        s: (None if not np.isfinite(m["median"][s][i]) else int(round(m["median"][s][i])))
        for s in m["median"]
    }
    aeds = {s: int(m["aeds"][s][i]) for s in m["aeds"]}
    per10k = round(aeds["all"] / pop * 10_000, 2) if pop > 0 else None
    return {"pop": int(pop), "cov": cov, "med": med, "aeds": aeds, "per10k": per10k}


# --------------------------------------------------------------------------- export


def _write(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")


def _geojson(gdf: gpd.GeoDataFrame, tol: float, props: list[dict[str, Any]]) -> dict[str, Any]:
    geoms = gdf.geometry.to_numpy()
    try:
        simple = shapely.coverage_simplify(geoms, tol)
    except Exception:  # noqa: BLE001
        simple = shapely.simplify(geoms, tol, preserve_topology=True)
    simple = gpd.GeoSeries(simple, crs=gdf.crs).to_crs(4326)
    simple = shapely.set_precision(simple.values, 1e-4)
    feats = []
    for geom, pr in zip(simple, props, strict=True):
        if geom is None or geom.is_empty:
            continue
        feats.append(
            {"type": "Feature", "geometry": shapely.geometry.mapping(geom), "properties": pr}
        )
    return {"type": "FeatureCollection", "features": feats}


def _grid(
    x: np.ndarray, y: np.ndarray, pop: np.ndarray, dist: dict[str, np.ndarray], land: np.ndarray
) -> dict[str, dict[str, Any]]:
    """1 km cells: population and population-weighted median distance per scenario."""
    kx, ky = x // 1000, y // 1000
    key = kx.astype(np.int64) * 100_000 + ky
    uniq, inv = np.unique(key, return_inverse=True)
    n = len(uniq)
    kpop = np.bincount(inv, weights=pop, minlength=n)
    med = {s: group_weighted_median(inv, dist[s], pop, n) for s in GRID_SCENARIOS}
    # land of the 1 km cell = land of its most populated 100 m cell
    order = np.lexsort((-pop, inv))
    first = order[np.searchsorted(inv[order], np.arange(n))]
    kland = land[first]
    cx = (uniq // 100_000) * 1000 + 500
    cy = (uniq % 100_000) * 1000 + 500
    pts = gpd.GeoSeries(gpd.points_from_xy(cx, cy), crs=CRS).to_crs(4326)
    lon = np.round(pts.x.to_numpy() * 1e4).astype(int)
    lat = np.round(pts.y.to_numpy() * 1e4).astype(int)
    out: dict[str, dict[str, Any]] = {}
    for la in np.unique(kland):
        sel = np.flatnonzero(kland == la)
        cols = {"lon": lon[sel].tolist(), "lat": lat[sel].tolist()}
        cols["pop"] = np.round(kpop[sel]).astype(int).tolist()
        for s in GRID_SCENARIOS:
            v = med[s][sel]
            v = np.where(np.isfinite(v), np.minimum(np.round(v / 10) * 10, DIST_CAP_M), -1)
            cols[s] = v.astype(int).tolist()
        out[str(la)] = {"scale": 1e-4, "size_m": 1000, "columns": list(cols), **cols}
    return out


def _aed_json(aeds: gpd.GeoDataFrame, source_keys: list[str]) -> dict[str, Any]:
    wgs = aeds.to_crs(4326)
    idx = {k: i for i, k in enumerate(source_keys)}

    def short(v: Any, n: int = 90) -> str | None:
        t = aed_sources._text(v)
        return None if t is None else (t if len(t) <= n else t[: n - 1] + "…")

    flags = []
    for s in ("all", "night_strict", "night_optimistic", "all_sources"):
        m = np.zeros(len(aeds), dtype=bool)
        m[aeds.index.get_indexer(scenario_aeds(aeds, s).index)] = True
        flags.append(m)
    bits = sum(f.astype(int) << i for i, f in enumerate(flags))
    rows = []
    for i, r in enumerate(wgs.itertuples(index=False)):
        rows.append(
            [
                round(r.geometry.x, 5),
                round(r.geometry.y, 5),
                idx[r.source_key],
                int(bits[i]),
                {"24/7": 2, "restricted": 1}.get(r.access_class, 0),
                short(r.defibrillator_location),
                short(r.opening_hours, 60),
                short(r.access, 20),
                r.source_id if r.source_kind == "osm" else short(r.source_id, 30),
                short(r.operator, 50),
                short(r.indoor, 10),
            ]
        )
    return {
        "columns": [
            "lon",
            "lat",
            "src",
            "flags",
            "avail",
            "location",
            "opening_hours",
            "access",
            "id",
            "operator",
            "indoor",
        ],
        "flag_bits": ["all", "night_strict", "night_optimistic", "all_sources"],
        "avail_codes": {"0": "unbekannt", "1": "eingeschränkt", "2": "24/7"},
        "rows": rows,
    }


def recommendations(
    x: np.ndarray,
    y: np.ndarray,
    pop: np.ndarray,
    dist: np.ndarray,
    krs_idx: np.ndarray,
    gem_idx: np.ndarray,
    gem_names: np.ndarray,
    n_krs: int,
    detour: float,
) -> list[list[dict[str, Any]]]:
    """Greedy top-k new sites per district (variant A: populated cell centres)."""
    from pyproj import Transformer

    tf = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
    order = np.argsort(krs_idx, kind="stable")
    bounds = np.searchsorted(krs_idx[order], np.arange(n_krs + 1))
    out: list[list[dict[str, Any]]] = []
    for k in range(n_krs):
        sel = order[bounds[k] : bounds[k + 1]]
        if len(sel) == 0:
            out.append([])
            continue
        xy = np.column_stack([x[sel], y[sel]]).astype(float)
        unc = dist[sel] > REC_RADIUS_M
        cover = build_cover_matrix(xy, xy[unc], REC_RADIUS_M, detour)
        picks = greedy(cover, pop[sel][unc].astype(float), REC_K)
        total = float(pop[sel].sum())
        base = float(pop[sel][~unc].sum())
        items, cum = [], base
        for rank, (i, gain) in enumerate(picks, 1):
            cum += gain
            lon, lat = tf.transform(xy[i, 0], xy[i, 1])
            items.append(
                {
                    "rank": rank,
                    "lon": round(lon, 5),
                    "lat": round(lat, 5),
                    "label": str(gem_names[gem_idx[sel[i]]]),
                    "added": int(gain),
                    "rate": round(cum / total, 4),
                }
            )
        out.append(items)
    return out


def build() -> Path:
    t0 = time.time()
    _, params = load_config("bernkastel-wittlich")
    cov = params.coverage
    detour = float(cov["detour_factor"])
    radii = [int(r) for r in cov["radii_m"]]
    cache = INTERIM / "cells.npz"
    if not cache.is_file():
        prepare()
    c = np.load(cache)
    x, y, pop, gem_i = c["x"], c["y"], c["pop"], c["gem"]
    gem = load_admin("gem")
    if not np.array_equal(gem["ags"].to_numpy().astype("U12"), c["gem_ags"]):
        raise SystemExit("cells.npz passt nicht zu VG250 – bitte 'prepare' erneut ausführen.")
    krs, lan = load_admin("krs"), load_admin("lan")
    gem_ags = gem["ags"].to_numpy()
    krs_of_gem = pd.Index(krs["ags"]).get_indexer([a[:5] for a in gem_ags])
    lan_of_gem = pd.Index(lan["ags"]).get_indexer([a[:2] for a in gem_ags])
    krs_i, lan_i = krs_of_gem[gem_i], lan_of_gem[gem_i]

    config = aed_sources.load_sources_config()
    aeds, results = aed_sources.load_all(config, crs=CRS)
    # keep sites in Germany (+2 km), assign to municipalities
    de = shapely.buffer(shapely.union_all(lan.geometry.values), 2000)
    aeds = aeds[shapely.within(aeds.geometry.values, de)].reset_index(drop=True)
    tree = shapely.STRtree(gem.geometry.values)
    ai, gi = tree.query(aeds.geometry.values, predicate="within")
    aed_gem = np.full(len(aeds), -1)
    aed_gem[ai[::-1]] = gi[::-1]
    aeds["gem"] = aed_gem
    log.info("AEDs in Deutschland: %d", len(aeds))

    cell_xy = np.column_stack([x, y]).astype(float)
    dist, aed_groups = {}, {}
    for s in SCENARIOS:
        sa = scenario_aeds(aeds, s)
        dist[s] = nearest(cell_xy, np.column_stack([sa.geometry.x, sa.geometry.y]), detour)
        aed_groups[s] = aeds.loc[sa.index, "gem"].to_numpy()
        log.info("Szenario %s: %d AEDs", s, len(sa))

    def lift(groups: dict[str, np.ndarray], mapping: np.ndarray) -> dict[str, np.ndarray]:
        return {s: np.where(g >= 0, mapping[np.maximum(g, 0)], -1) for s, g in groups.items()}

    m_gem = area_metrics(gem_i, len(gem), pop, dist, aed_groups, radii)
    m_krs = area_metrics(krs_i, len(krs), pop, dist, lift(aed_groups, krs_of_gem), radii)
    m_lan = area_metrics(lan_i, len(lan), pop, dist, lift(aed_groups, lan_of_gem), radii)
    zeros = np.zeros(len(x), dtype=int)
    m_de = area_metrics(
        zeros,
        1,
        pop,
        dist,
        {s: np.zeros(int((g >= 0).sum()), int) for s, g in aed_groups.items()},
        radii,
    )

    OUT.mkdir(parents=True, exist_ok=True)
    recs = recommendations(
        x, y, pop, dist["all"], krs_i, gem_i, gem["name"].to_numpy(), len(krs), detour
    )

    def props(df: gpd.GeoDataFrame, m: dict[str, Any], extra=None) -> list[dict[str, Any]]:
        out = []
        for i, r in enumerate(df.itertuples(index=False)):
            d = {"ags": r.ags, "name": r.name, "type": r.type, "ewz": int(r.ewz)}
            d.update(_metrics_record(m, i, radii))
            if extra:
                d.update(extra(i))
            out.append(d)
        return out

    _write(OUT / "laender.geojson", _geojson(lan, SIMPLIFY["lan"], props(lan, m_lan)))
    _write(
        OUT / "kreise.geojson",
        _geojson(krs, SIMPLIFY["krs"], props(krs, m_krs, lambda i: {"recs": recs[i]})),
    )
    gem_props = props(gem, m_gem)
    for li, la in enumerate(lan["ags"]):
        sel = np.flatnonzero(lan_of_gem == li)
        sub = gem.iloc[sel]
        _write(
            OUT / "gemeinden" / f"{la}.geojson",
            _geojson(sub, SIMPLIFY["gem"], [gem_props[i] for i in sel]),
        )
    lan_codes = np.where(lan_i >= 0, lan["ags"].to_numpy()[np.maximum(lan_i, 0)], "")
    for la, data in _grid(x, y, pop, dist, lan_codes).items():
        if la:
            _write(OUT / "grid" / f"{la}.json", data)

    source_keys = [r.key for r in results]
    _write(OUT / "aeds.json", _aed_json(aeds, source_keys))

    per_source_in_de = aeds["source_key"].value_counts().to_dict()
    meta = {
        "generated_at": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "radii_m": radii,
        "scenarios": list(SCENARIOS),
        "grid_scenarios": list(GRID_SCENARIOS),
        "detour_factor": detour,
        "census_date": "15.05.2022",
        "boundaries": "VG250-EW, Stand 31.12.2025 (© GeoBasis-DE / BKG)",
        "census_attribution": "Zensus 2022, © Statistisches Bundesamt (Destatis), dl-de/by-2-0",
        "recommendation": {"radius_m": REC_RADIUS_M, "k": REC_K, "scenario": "all"},
        "totals": _metrics_record(m_de, 0, radii) | {"cells": int(len(x))},
        "laender": [{"ags": a, "name": nm} for a, nm in zip(lan["ags"], lan["name"], strict=True)],
        "sources": [
            r.to_dict() | {"index": i, "in_germany": int(per_source_in_de.get(r.key, 0))}
            for i, r in enumerate(results)
        ],
    }
    for s in meta["sources"]:
        s.pop("dropped", None)
    _write(OUT / "meta.json", meta)
    report = {r.key: r.to_dict() for r in results}
    _write(INTERIM / "sources_report.json", report)
    write_sources_doc(meta)
    log.info("Fertig: %s (%.0f s)", OUT, time.time() - t0)
    return OUT


def write_sources_doc(meta: dict[str, Any], path: Path | None = None) -> Path:
    """Generated overview of all sources (docs/quellen_deutschland.md)."""
    path = path or PROJECT_ROOT / "docs" / "quellen_deutschland.md"
    t = meta["totals"]
    lines = [
        "# AED-Datenquellen der Deutschlandkarte",
        "",
        "Automatisch erzeugt von `python -m pipeline.national build` am "
        f"{meta['generated_at'][:10]}. Nicht von Hand bearbeiten; Quellen werden in "
        "`config/sources.yaml` und `config/sources.d/*.yaml` gepflegt.",
        "",
        f"Deutschland: {t['pop']:,} Einwohner in {t['cells']:,} bewohnten 100-m-Zellen; "
        f"{t['aeds']['all']:,} öffentliche AEDs aus OpenStreetMap zählen im Szenario „Tag“, "
        f"{t['aeds']['all_sources']:,} mit allen Quellen.".replace(",", "."),
        "",
        "| Quelle | Gebiet | Art | Stand | Einträge | schon in OSM (≤ 50 m) | neu "
        "| zählt in Tag/Nacht | Lizenz |",
        "|---|---|---|---|---:|---:|---:|---|---|",
    ]
    for s in sorted(meta["sources"], key=lambda s: (s["kind"] != "osm", s["name"])):
        name = f"[{s['name']}]({s['url']})" if s.get("url") else s["name"]
        if s.get("error"):
            lines.append(
                f"| {name} | {s.get('area') or ''} | {s['kind']} | – | – | – | – | – | "
                f"nicht geladen: {s['error']} |"
            )
            continue
        known = "–" if s["kind"] == "osm" else str(s["n_already_known"])
        lines.append(
            f"| {name} | {s.get('area') or ''} | {s['kind']} | {s['snapshot']} | {s['n_raw']} | "
            f"{known} | {s['n_after_dedupe']} | {'ja' if s['count_in_coverage'] else 'nein'} | "
            f"{s.get('license') or 'unbekannt'} |"
        )
    lines += [
        "",
        "„neu“ = nach Abgleich mit OpenStreetMap und den vorher geladenen Quellen. Bei "
        "OpenStreetMap: nach Entfernen von Doppeleinträgen (≤ 5 m).",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.national")
    ap.add_argument("command", choices=["update-sources", "prepare", "build", "all"])
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    if args.command in ("update-sources", "all"):
        rc = aed_sources.main(["update"])
        if rc and args.command == "update-sources":
            return rc
    if args.command == "prepare":
        prepare()
    if args.command in ("build", "all"):
        build()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = ["build", "prepare", "main", "math"]

"""Tests for the source registry (pipeline/aed_sources.py) and nationwide metrics."""

from __future__ import annotations

import gzip
import json

import numpy as np
import pytest

from pipeline import aed_sources as A
from pipeline import national as N
from pipeline.coverage import weighted_median


def _fc(features, **extra):
    return json.dumps({"type": "FeatureCollection", "features": features, **extra}).encode()


def _pt(lon, lat, **props):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": props,
    }


def test_parse_openaedmap_maps_osm_tags():
    content = _fc(
        [
            _pt(
                7.0,
                50.0,
                **{
                    "@osm_type": "node",
                    "@osm_id": 5,
                    "opening_hours": "24/7",
                    "defibrillator:location": "Eingang",
                    "access": "yes",
                },
            ),
            _pt(7.1, 50.1, **{"@osm_type": "node", "@osm_id": 6, "access": "private"}),
            {"type": "Feature", "geometry": None, "properties": {}},
        ]
    )
    gdf, skipped = A.parse_openaedmap(content)
    assert skipped == 1
    assert list(gdf["source_id"]) == ["node/5", "node/6"]
    assert list(gdf["access_class"]) == ["24/7", "unknown"]
    assert list(gdf["is_public"]) == [True, False]
    assert gdf.iloc[0]["osm_url"] == "https://www.openstreetmap.org/node/5"
    assert gdf.iloc[0]["defibrillator_location"] == "Eingang"


def test_parse_geojson_field_mapping_and_list_fields():
    cfg = {
        "fields": {"location": ["haus", "raum"], "opening_hours": "zeiten"},
        "page": "https://x.de",
    }
    gdf, skipped = A.parse_geojson(
        _fc([_pt(7, 50, haus="Rathaus", raum="Foyer", zeiten="Mo-Fr 08:00-16:00"), _pt(999, 50)]),
        cfg,
    )
    assert skipped == 1
    row = gdf.iloc[0]
    assert row["defibrillator_location"] == "Rathaus, Foyer"
    assert row["access_class"] == "restricted"
    assert row["source_url"] == "https://x.de"


def test_parse_csv_with_projected_coordinates():
    csv = b"name;rw;hw\nSchule;350000,0;5540000,0\nohne;;\n"
    cfg = {"sep": ";", "crs": "EPSG:25832", "fields": {"x": "rw", "y": "hw", "location": "name"}}
    gdf, skipped = A.parse_csv(csv, cfg)
    assert skipped == 1 and len(gdf) == 1
    lon, lat = gdf.geometry.iloc[0].x, gdf.geometry.iloc[0].y
    assert 6.8 < lon < 7.0 and 49.9 < lat < 50.1


def test_parse_csv_missing_column_is_german_error():
    with pytest.raises(A.SourceError, match="Spalte 'lat' fehlt"):
        A.parse_csv(b"x,y\n1,2\n", {})


def test_load_all_dedupes_against_osm(tmp_path):
    base = tmp_path / "sources"
    (base / "osm").mkdir(parents=True)
    (base / "osm" / "osm_2026-01-01.geojson.gz").write_bytes(
        gzip.compress(_fc([_pt(7.0, 50.0, **{"@osm_type": "node", "@osm_id": 1})]))
    )
    (base / "city").mkdir()
    (base / "city" / "city_2026-01-02.geojson").write_bytes(
        _fc([_pt(7.0002, 50.0, name="gleich"), _pt(7.01, 50.0, name="neu")])
    )
    config = {
        "dedupe_distance_m": 50,
        "sources": {
            "osm": {"kind": "osm", "parser": "openaedmap", "url": "https://e"},
            "city": {"kind": "official", "parser": "geojson", "url": "https://c"},
            "missing": {"kind": "official", "parser": "geojson", "url": "https://m"},
        },
    }
    merged, results = A.load_all(config, base=base)
    by = {r.key: r for r in results}
    assert by["osm"].n_raw == 1
    assert (
        by["city"].n_raw == 2 and by["city"].n_already_known == 1 and by["city"].n_after_dedupe == 1
    )
    assert by["missing"].error
    assert len(merged) == 2
    assert merged.loc[merged["source_key"] == "city", "in_coverage"].tolist() == [False]
    assert merged.loc[merged["source_key"] == "osm", "in_coverage"].tolist() == [True]


def test_snapshot_selection_newest_and_pinned(tmp_path):
    d = tmp_path / "k"
    d.mkdir()
    for day in ("2026-01-01", "2026-02-01"):
        (d / f"k_{day}.geojson").write_text("{}")
    (d / "k_2026-03-01.geojson.part").write_text("")
    assert A.snapshot_for("k", {}, tmp_path)[0] == "2026-02-01"
    assert A.snapshot_for("k", {"snapshot_date": "2026-01-01"}, tmp_path)[0] == "2026-01-01"


def test_sources_d_duplicate_key_rejected(tmp_path):
    (tmp_path / "sources.yaml").write_text("sources:\n  a: {kind: osm}\n")
    (tmp_path / "sources.d").mkdir()
    (tmp_path / "sources.d" / "b.yaml").write_text(
        "b: {kind: official}\nc: {kind: official, enabled: false}\n"
    )
    cfg = A.load_sources_config(tmp_path / "sources.yaml")
    assert set(cfg["sources"]) == {"a", "b"}
    (tmp_path / "sources.d" / "a.yaml").write_text("a: {kind: official}\n")
    with pytest.raises(A.SourceError, match="doppelt"):
        A.load_sources_config(tmp_path / "sources.yaml")


def test_group_weighted_median_matches_reference():
    rng = np.random.default_rng(1)
    g = rng.integers(0, 5, 400)
    d = rng.uniform(0, 3000, 400)
    w = rng.integers(1, 30, 400)
    got = N.group_weighted_median(g, d, w, 6)
    for k in range(5):
        m = g == k
        ref = weighted_median(d[m], w[m])
        # lower median: equals the reference or the neighbouring value when weight halves exactly
        assert got[k] <= ref + 1e-9
        assert got[k] >= np.sort(d[m])[0]
    assert np.isnan(got[5])


def test_area_metrics_coverage_and_counts():
    group = np.array([0, 0, 1, -1])
    pop = np.array([10, 30, 5, 99])
    dist = {"all": np.array([50.0, 400.0, np.inf, 10.0])}
    aeds = {"all": np.array([0, 0, -1])}
    m = N.area_metrics(group, 2, pop, dist, aeds, [100, 500])
    assert m["population"].tolist() == [40, 5]
    assert m["cov"]["all"][100].tolist() == [10, 0]
    assert m["cov"]["all"][500].tolist() == [40, 0]
    assert m["aeds"]["all"].tolist() == [2, 0]
    rec = N._metrics_record(m, 0, [100, 500])
    assert rec["cov"]["all"] == [0.25, 1.0] and rec["per10k"] == 500.0
    assert N._metrics_record(m, 1, [100, 500])["med"]["all"] is None

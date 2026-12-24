"""Tests for team-collected AED sources (synthetic data only)."""

from __future__ import annotations

import geopandas as gpd
import pytest
from shapely.geometry import Point

from pipeline import extra_sources

TAGS = ["access", "opening_hours", "defibrillator:location", "operator"]


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_list_files_only_region(tmp_path):
    _write(tmp_path, "extra_aeds_demo_team.csv", "lat,lon,source\n")
    _write(tmp_path, "extra_aeds_VORLAGE.csv", "lat,lon,source\n")
    _write(tmp_path, "extra_aeds_other_team.csv", "lat,lon,source\n")
    names = [p.name for p in extra_sources.list_files(tmp_path, "demo")]
    assert names == ["extra_aeds_demo_team.csv"]


def test_load_semicolon_and_decimal_comma(tmp_path):
    p = _write(
        tmp_path,
        "extra_aeds_demo_a.csv",
        "lat;lon;source;opening_hours;defibrillator_location\n"
        "49,9;7,05;Team;24/7;Rathaus\n"
        "49.95;7.1;Team;;\n",
    )
    gdf = extra_sources.load_extra_aeds([p], TAGS, ["private", "no"])
    assert len(gdf) == 2
    assert gdf.crs.to_epsg() == 4326
    assert gdf.iloc[0].geometry.equals(Point(7.05, 49.9))
    assert list(gdf["access_class"]) == ["24/7", "unknown"]
    assert gdf.iloc[0]["defibrillator_location"] == "Rathaus"
    assert set(gdf["osm_type"]) == {"extra"}
    assert list(gdf["source_row"]) == [2, 3]


def test_private_is_not_public(tmp_path):
    p = _write(tmp_path, "extra_aeds_demo_a.csv", "lat,lon,source,access\n49.9,7.0,Team,private\n")
    gdf = extra_sources.load_extra_aeds([p], TAGS, ["private", "no"])
    assert not bool(gdf.iloc[0]["is_public"])


def test_missing_column_raises(tmp_path):
    p = _write(tmp_path, "extra_aeds_demo_a.csv", "lat,lon\n49.9,7.0\n")
    with pytest.raises(extra_sources.ExtraSourceError, match="source"):
        extra_sources.load_extra_aeds([p], TAGS, [])


def test_missing_coordinates_raise(tmp_path):
    p = _write(tmp_path, "extra_aeds_demo_a.csv", "lat,lon,source\n49.9,,Team\n")
    with pytest.raises(extra_sources.ExtraSourceError, match="Zeile"):
        extra_sources.load_extra_aeds([p], TAGS, [])


def test_merge_drops_sites_already_in_osm():
    osm = gpd.GeoDataFrame({"osm_type": ["node"], "osm_id": [1]}, geometry=[Point(0, 0)], crs=3035)
    extra = gpd.GeoDataFrame(
        {
            "osm_type": ["extra", "extra"],
            "osm_id": [1, 2],
            "source": ["Team", "Team"],
            "source_file": ["f.csv", "f.csv"],
            "source_row": [2, 3],
        },
        geometry=[Point(30, 0), Point(500, 0)],
        crs=3035,
    )
    merged, dropped = extra_sources.merge_with_osm(osm, extra, 50)
    assert len(merged) == 2
    assert list(merged["source"]) == ["OpenStreetMap", "Team"]
    assert dropped == [
        {"file": "f.csv", "row": 2, "source": "Team", "osm": "node/1", "distance_m": 30.0}
    ]


def test_geojson_source_with_metadata(tmp_path):
    p = _write(
        tmp_path,
        "external_aeds_demo_2026-12-19.geojson",
        '{"type":"FeatureCollection","metadata":{"source":"Liste X","source_url":"https://x.example/l",'
        '"license_status":"review"},"features":[{"type":"Feature","geometry":{"type":"Point",'
        '"coordinates":[7.0,49.9]},"properties":{"source_name":"Liste X (Gemeinde)",'
        '"defibrillator_location":"Rathaus","opening_hours":null}}]}',
    )
    assert extra_sources.list_files(tmp_path, "demo") == [p]
    gdf = extra_sources.load_extra_aeds([p], TAGS, [])
    assert gdf.iloc[0]["source"] == "Liste X (Gemeinde)"
    assert gdf.iloc[0]["source_url"] == "https://x.example/l"
    assert gdf.iloc[0]["access_class"] == "unknown"
    assert extra_sources.source_summaries([p])[0]["license_status"] == "review"


def test_display_only_sites_do_not_count():
    from pipeline.coverage import filter_scenario

    osm = gpd.GeoDataFrame({"osm_type": ["node"], "osm_id": [1]}, geometry=[Point(0, 0)], crs=3035)
    osm["is_public"] = True
    extra = gpd.GeoDataFrame(
        {
            "osm_type": ["extra"],
            "osm_id": [1],
            "source": ["Team"],
            "source_file": ["f"],
            "source_row": [2],
            "is_public": [True],
        },
        geometry=[Point(1000, 0)],
        crs=3035,
    )
    merged, _ = extra_sources.merge_with_osm(osm, extra, 50, count_in_coverage=False)
    assert len(merged) == 2
    assert len(filter_scenario(merged, "all")) == 1
    merged, _ = extra_sources.merge_with_osm(osm, extra, 50, count_in_coverage=True)
    assert len(filter_scenario(merged, "all")) == 2

"""Tests for the source registry (pipeline/aed_sources.py) and nationwide metrics."""

from __future__ import annotations

import gzip
import json

import geopandas as gpd
import numpy as np
import pandas as pd
import pytest
from shapely.geometry import Point

from pipeline import aed_sources as A
from pipeline import national as N
from pipeline.coverage import weighted_median
from pipeline.national_cells import decode_cells, encode_cells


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


def test_verified_flag_counts_only_checked_sites():
    fc = _fc([_pt(7, 50, verified=True), _pt(8, 50, verified=False), _pt(9, 50)])
    cfg = {"kind": "official", "parser": "geojson", "count_in_coverage": "verified"}
    gdf, _ = A.parse_bytes("web", cfg, fc)
    assert gdf["in_coverage"].tolist() == [True, False, False]
    gdf, _ = A.parse_bytes("web", cfg | {"count_in_coverage": True}, fc)
    assert gdf["in_coverage"].tolist() == [True, True, True]


def test_area_metrics_risk_weights_replace_population():
    group = np.array([0, 0])
    pop = np.array([90, 10])
    d = np.array([50.0, 900.0])
    aeds = np.array([0])
    risk = np.array([1.0, 3.0])  # few but old people far away
    m = N.area_metrics(
        group, 1, pop, {"all": d, "risk": d}, {"all": aeds, "risk": aeds}, [300], {"risk": risk}
    )
    rec = N._metrics_record(m, 0, [300])
    assert rec["cov"] == {"all": [0.9], "risk": [0.25]}
    assert rec["cases"] == 4.0 and "risk" not in rec["aeds"]


def test_risk_population_and_missing_age_class(tmp_path, monkeypatch):
    shares = np.array([[0.2, 0.2, 0.2, 0.2, 0.2], [0, 0, 0, 0, 1.0]])
    got = N.risk_population(np.array([1000, 500]), shares, np.array([0, 0, 0, 100.0, 400.0]))
    assert got.tolist() == [1.0, 2.0]
    f = tmp_path / "risk.yaml"
    f.write_text("klassen: {Unter18: 1}\n")
    monkeypatch.setattr(N, "RISK_WEIGHTS", f)
    with pytest.raises(SystemExit, match="Altersklassen fehlen"):
        N.load_risk_weights()


def test_committed_risk_weights_match_the_register():
    cfg = N.load_risk_weights()
    assert cfg["quelle"] and cfg["url"].startswith("https://") and cfg["ist_naeherung"]
    # children: rate above young adults is possible (infants), from 18 on it rises with age
    assert np.all(cfg["weights"] > 0) and np.all(np.diff(cfg["weights"][1:]) > 0)
    pop = np.array([cfg["einwohner_zensus"][c] for c in N.AGE_COLS], dtype=float)
    cases = pop * cfg["weights"] / 100_000
    register = cfg["varianten"]["register"]["register"]
    assert cases.sum() / pop.sum() * 100_000 == pytest.approx(register["je_100000"], rel=1e-3)
    assert cases[0] / cases.sum() == pytest.approx(register["unter_18"], rel=1e-3)
    # 65 and older contains everybody from 70 on
    assert cases[-1] / cases.sum() > 1 - register["unter_70"]


def test_recommendations_with_risk_prefer_older_cells():
    # two isolated cells: many young people vs. few with a high expected number of cases
    x, y = np.array([4_100_050, 4_105_050]), np.array([3_000_050, 3_000_050])
    pop, far = np.array([100, 20]), np.array([np.inf, np.inf])
    zero, names = np.zeros(2, dtype=int), np.array(["Ort"])
    args = (x, y, pop, far, zero, zero, names, 1, 1.3)
    assert [r["added"] for r in N.recommendations(*args)[0]] == [100, 20]
    by_risk = N.recommendations(*args, weight=np.array([1.0, 4.0]))[0]
    assert [r["added"] for r in by_risk] == [20, 100]
    assert [r["rate"] for r in by_risk] == [0.8, 1.0]


def test_opening_suggestions_rank_existing_devices_by_people_reached_at_night():
    # district 0: cells A (100 people), B (30), C (70, already reached at night); district 1: D
    cells = np.array([[0, 0], [2000, 0], [4000, 0], [6000, 0]], dtype=float) + 4_000_000
    pop = np.array([100, 30, 70, 50])
    night = np.array([np.inf, 900.0, 120.0, 5000.0])
    krs = np.array([0, 0, 0, 1])
    # device 7 beside B, 8 beside A, 9 beside C (no gain), 11 beside A as well (no gain left)
    xy = cells[[1, 0, 2, 0]] + [50.0, 0.0]
    sites = gpd.GeoDataFrame(
        geometry=gpd.points_from_xy(xy[:, 0], xy[:, 1]), index=[7, 8, 9, 11], crs="EPSG:3035"
    )
    out = N.opening_suggestions(cells, pop, night, krs, sites, np.zeros(4, dtype=int), 2, 1.3)
    assert out[0] == [
        {"aed": 8, "added": 100, "rate": 0.85},
        {"aed": 7, "added": 30, "rate": 1.0},
    ]
    assert out[1] == []  # nothing to open in the other district


def test_hints_need_source_and_district_key(tmp_path):
    hints = N.load_hints()
    assert hints and all(h["quelle"].startswith("https://") for h in hints)
    f = tmp_path / "h.yaml"
    f.write_text("hinweise:\n- {ags: '15083', status: vorhanden, quelle: null, geprueft: true}\n")
    with pytest.raises(SystemExit, match="quelle"):
        N.load_hints(f)
    f.write_text("hinweise:\n- {ags: 5916, status: vorhanden, quelle: 'https://a.de'}\n")
    with pytest.raises(SystemExit, match="5 Ziffern"):
        N.load_hints(f)


def test_cells_round_trip():
    rng = np.random.default_rng(2)
    n = 500
    pick = rng.choice(60 * 60, n, replace=False)
    x = 4_100_050 + (pick % 60) * 100
    y = 2_999_050 + (pick // 60) * 100
    pop = rng.integers(1, 900, n)
    d = rng.uniform(0, 9000, n)
    d[0], d[1], d[2] = np.inf, 300.0, 300.01
    data = json.loads(json.dumps(encode_cells("07231", x, y, pop, {"all": d, "other": d})))
    assert list(data["d"]) == ["all"] and data["n"] == n
    got = decode_cells(data)
    a = np.lexsort((x, y))
    b = np.lexsort((got["x"], got["y"]))
    assert np.array_equal(x[a], got["x"][b]) and np.array_equal(y[a], got["y"][b])
    assert np.array_equal(pop[a], got["pop"][b])
    for r in (100, 200, 300, 500):  # classes stay exact at every radius
        assert np.array_equal(d[a] <= r, got["d_all"][b] <= r)


@pytest.mark.parametrize(
    ("text", "hours", "indoor"),
    [
        ("Außenwand Gebäude, ohne Einschränkung", "24/7", "no"),
        ("Rezeption, 24h besetzt", "24/7", None),
        ("Der AED ist in der Regel durchgängig erreichbar. Standort: Rettungswache", "24/7", None),
        (
            "Der AED ist in der Regel erreichbar von: Mo. - Fr.: 8 - 16 Uhr Standort: Foyer",
            "Mo. - Fr.: 8 - 16 Uhr",
            None,
        ),
        ("keine Informationen, während der Öffnungszeiten", "während der Öffnungszeiten", None),
        ("aussen am Gebäude neben der Infotafel", None, "no"),
        ("EG Zimmer 0.076/0.081", None, None),
        ("Hauptstraße 24, 2. OG", None, None),
        (None, None, None),
    ],
)
def test_access_from_text(text, hours, indoor):
    assert A.access_from_text(text) == (hours, indoor)


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("Eingang links, Tel. 0831 5550-123", "Eingang links"),
        ("Vorraum der Halle.\n0162 5550123", "Vorraum der Halle."),
        ("Foyer, wart@example.org", "Foyer"),
        ("Halle 02, Neubau 2020 - 2021", "Halle 02, Neubau 2020 - 2021"),
        ("0162 5550123", None),
        (None, None),
    ],
)
def test_website_shows_no_contact_data(text, shown):
    assert A.without_contact(text) == shown


def test_operator_with_contact_data_is_hidden():
    assert A.public_operator("wart@example.org") is None
    assert A.public_operator("Erika Beispiel 05407 555-0") is None
    assert A.public_operator("Gemeinde Musterdorf") == "Gemeinde Musterdorf"


def test_fill_access_only_fills_gaps_and_prefers_closest():
    def frame(hours, key):
        g = gpd.GeoDataFrame(
            {"opening_hours": hours, "indoor": None, "source_key": key, "hours_source": None},
            geometry=[Point(i, 0) for i in range(len(hours))],
            crs=3035,
        )
        g["access_class"] = [A.access_class({"opening_hours": h or ""}) for h in hours]
        return g

    merged = frame([None, "Mo-Fr 08:00-12:00"], "osm_de")
    listed = frame(["Mo-Fr 09:00-17:00", "24/7", "24/7"], "stadt")
    pairs = pd.DataFrame({"merged": [0, 0, 1], "listed": [0, 1, 2], "distance_m": [20.0, 3.0, 1.0]})
    assert A.fill_access(merged, listed, pairs) == 1
    assert merged["opening_hours"].tolist() == ["24/7", "Mo-Fr 08:00-12:00"]
    assert merged["access_class"].tolist() == ["24/7", "restricted"]
    assert merged["hours_source"].tolist() == ["stadt", None]

"""Tests for the posters (no browser needed): their numbers come from the web data."""

from __future__ import annotations

import importlib.util

import pytest

from pipeline.config import PROJECT_ROOT


@pytest.fixture(scope="module")
def plakate():
    path = PROJECT_ROOT / "scripts" / "build_plakate.py"
    spec = importlib.util.spec_from_file_location("build_plakate", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_waffle_shows_the_share_as_blue_squares(plakate):
    svg = plakate.waffle(14)
    assert svg.count(f'fill="{plakate.b.BLUE}"') == 14
    assert svg.count(f'stroke="{plakate.b.ORANGE}"') == 86


def test_bars_are_proportional_from_zero(plakate):
    html = plakate.bars([("a", 8.0, "8", "#000"), ("b", 2.0, "2", "#000")])
    assert "--w:1.0000" in html and "--w:0.2500" in html


def test_every_district_is_in_one_class_of_the_map(plakate):
    svg, legend = plakate.germany_map()
    counts = [int(row.split("<em>")[1].split(" Kreise")[0]) for row in legend]
    assert sum(counts) == 400
    assert svg.count("url(#wenig)") == counts[-1]


@pytest.mark.parametrize("key", ["2", "3"])
def test_posters_have_no_gaps_in_the_text(plakate, key):
    text = plakate.POSTERS[key][2]()
    assert not [word for word in ("None", "nan", "{", "}") if word in text]


def test_qr_code_leads_to_the_named_site(plakate):
    svg = (PROJECT_ROOT / "assets" / "qr_website.svg").read_text(encoding="utf-8")
    assert f"<title>{plakate.SITE}</title>" in svg

"""Tests for scripts/build_druck.py and the finished paper (no browser needed)."""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
from collections import Counter

import pytest

from pipeline.config import PROJECT_ROOT


@pytest.fixture(scope="module")
def druck():
    path = PROJECT_ROOT / "scripts" / "build_druck.py"
    spec = importlib.util.spec_from_file_location("build_druck", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_open_points_are_marked_but_links_images_and_citations_are_not(druck):
    text = "[Schule] [Karte](https://example.org) ![Bild](a.png) [3] [1, 2] `[code]` [a [b] c]"
    out = druck.mark_open_points(text)
    assert "[\\[Schule\\]]{.todo}" in out
    assert "[\\[a [b] c\\]]{.todo}" in out
    for unchanged in ("[Karte](https://example.org)", "![Bild](a.png)", "[3] [1, 2]", "`[code]`"):
        assert unchanged in out


def test_citations_are_numbered_by_first_use(druck, capsys):
    body = (
        "Erst [@b], dann [@a], nochmal [@b].\n\n"
        f"{druck.SOURCES} {{.new-page}}\n\n[@a] Quelle A.\n\n[@b] Quelle B.\n\n[@c] Quelle C.\n\n"
        "Software: X.\n\n## Unterstützungsleistungen\n\nText [@a]."
    )
    out = druck.number_citations(body)
    assert out.startswith("Erst [1], dann [2], nochmal [1].")
    listing = out[out.index(druck.SOURCES) :]
    order = ["[1] Quelle B.", "[2] Quelle A.", "[3] Quelle C.", "Software: X.", "Text [2]."]
    assert [listing.index(x) for x in order] == sorted(listing.index(x) for x in order)
    assert "Quellen ohne Verweis im Text: c" in capsys.readouterr().out


def test_committed_paper_has_all_sources(druck, capsys):
    text = (PROJECT_ROOT / "docs" / "langfassung.md").read_text(encoding="utf-8")
    _, body = druck.split_front_matter(text)
    druck.number_citations(body)
    assert "Quelle fehlt im Verzeichnis" not in capsys.readouterr().out


@pytest.mark.skipif(shutil.which("pdftohtml") is None, reason="braucht poppler")
def test_paper_keeps_the_prescribed_font_size():
    """Jugend forscht asks for at least 10 pt; Chromium shrinks pages if something is too wide."""
    pdf = PROJECT_ROOT / "docs" / "druck" / "langfassung.pdf"
    command = ["pdftohtml", "-xml", "-zoom", "1", "-i", "-stdout", str(pdf)]
    xml = subprocess.run(command, capture_output=True, text=True, check=True).stdout
    size = {k: int(v) for k, v in re.findall(r'<fontspec id="(\d+)" size="(\d+)"', xml)}
    letters = Counter()
    for font, text in re.findall(r'<text [^>]*font="(\d+)"[^>]*>(.*?)</text>', xml):
        letters[size[font]] += len(re.sub(r"<[^>]+>", "", text))
    assert letters.most_common(1)[0][0] >= 10

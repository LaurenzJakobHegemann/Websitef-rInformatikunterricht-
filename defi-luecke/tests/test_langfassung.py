"""The numbers in docs/langfassung.md must match the committed data (meta, kreise, auswertung)."""

from __future__ import annotations

import json
import re

import pytest

from pipeline.config import PROJECT_ROOT

DE = PROJECT_ROOT / "web" / "public" / "data" / "de"
R300 = 2  # index of the 300 m radius
PILOT = "07231"


def _load(name: str):
    return json.loads((DE / name).read_text(encoding="utf-8"))


def pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}".replace(".", ",") + " %"


def num(value: float) -> str:
    return f"{value:,.0f}".replace(",", ".")


@pytest.fixture(scope="module")
def text() -> str:
    paper = (PROJECT_ROOT / "docs" / "langfassung.md").read_text(encoding="utf-8")
    return re.sub(r"\s+", " ", paper.replace("**", ""))


def statements() -> dict[str, str]:
    """Short passages of the paper, rebuilt from the data."""
    meta, ev = _load("meta.json"), _load("auswertung.json")
    t, new, open_ = meta["totals"], ev["neue_geraete"], ev["oeffnen_oder_kaufen"]
    kreise = [f["properties"] for f in _load("kreise.geojson")["features"]]
    pilot = next(k for k in kreise if k["ags"] == PILOT)
    rank = 1 + sum(k["cov"]["all"][R300] > pilot["cov"]["all"][R300] for k in kreise)
    lists = ev["osm_vollstaendigkeit"]["gepoolt"]
    no_one = ev["ueberblick"]["gemeinden"]["ohne_erreichte"]["300"]
    all_ = new["vergleich_alle_kreise"]
    rural = new["vergleich_landkreise"]["strategien"]
    factor = {
        str(f): ev["empfindlichkeit"]["umwegfaktor"]["300"][i]
        for i, f in enumerate(ev["empfindlichkeit"]["faktoren"])
    }
    night = ev["empfindlichkeit"]["nacht_wenn_unbekannte_offen"]

    def row(label: str, scenario: str, aeds: int) -> str:
        c = [pct(v) for v in t["cov"][scenario]]
        return f"| {label} | {num(aeds)} | {' | '.join(c)} | {num(t['med'][scenario])} m |"

    return {
        "Geräte": f"{num(t['aeds']['all'])} öffentliche AED-Standorte",
        "Zellen": f"{num(t['cells'])} bewohnten 100-m-Zellen",
        "Einwohner": f"{num(t['pop'])} Einwohner",
        "Tag": f"Am Tag erreichen {pct(t['cov']['all'][R300])} der Einwohner",
        "Tabelle Tag": row("Tag", "all", t["aeds"]["all"]),
        "Tabelle Risiko": row("Tag, nach Herzrisiko", "risk", t["aeds"]["all"]),
        "Tabelle Nacht möglich": row(
            "Nacht, möglich", "night_optimistic", t["aeds"]["night_optimistic"]
        ),
        "Tabelle Nacht sicher": row("Nacht, sicher", "night_strict", t["aeds"]["night_strict"]),
        "Gemeinden ohne": f"In {num(no_one['gemeinden'])} von 10.837 Gemeinden",
        "Listen": f"Von {num(lists['standorte'])} Geräten auf {lists['orte']} amtlichen Listen",
        "Listen in OSM": f"{lists['treffer']} in OSM, also {pct(lists['recall'], 0)}",
        "Kreis": f"{pct(pilot['cov']['all'][R300])} der {num(pilot['pop'])} Einwohner",
        "Kreis Rang": f"unter den {len(kreise)} Kreisen liegt er auf Rang {rank}",
        "Kreis mit 10": f"auf {pct(pilot['recs'][-1]['rate'])}",
        "Kreis erster": f"schon der erste bringt {num(pilot['recs'][0]['added'])} Menschen",
        "4.000 neue": pct(new["vorschlaege"]["abdeckung_nachher"]) + " verdoppeln",
        "je Gerät": f"{num(all_['optimiert']['menschen_je_geraet'])} Menschen je Gerät",
        "Zufall": f"nur {num(all_['zufall_einwohner']['menschen_je_geraet'])} Menschen",
        "große Orte": f"({num(rural['optimiert']['menschen_je_geraet'])} gegen "
        f"{num(rural['groesste_orte']['menschen_je_geraet'])} Menschen je Gerät",
        "Optimum": f"{pct(new['exakt']['greedy_anteil'])} des Optimums",
        "schlechtester Kreis": f"schlechtesten Kreis {pct(new['exakt']['schlechtester_kreis'])}",
        "öffnen": f"| Deutschland | {pct(open_['deutschland']['heute'])} | "
        f"{pct(open_['deutschland']['oeffnen']['abdeckung'])} | "
        f"{pct(open_['deutschland']['kaufen_mit_versatz']['abdeckung'])} |",
        "öffnen Kreis": f"| Landkreis Bernkastel-Wittlich | {pct(open_['pilotkreis']['heute'])} | "
        f"{pct(open_['pilotkreis']['oeffnen']['abdeckung'])} | "
        f"{pct(open_['pilotkreis']['kaufen_mit_versatz']['abdeckung'])} |",
        "Umwegfaktor": f"Mit 1,0 (Luftlinie) wären es {pct(factor['1.0'])}, mit 1,6 nur "
        f"{pct(factor['1.6'])}",
        "Nacht offen": f"rund um die Uhr offen, käme man auf {pct(night['alle'])}",
    }


@pytest.mark.parametrize("name", list(statements()))
def test_paper_matches_the_data(text, name):
    assert statements()[name] in text

"""Evaluation for the paper: small worked examples and the numbers in docs/auswertung.md."""

import json
import re

import numpy as np
import pytest
from scipy import sparse
from scipy.spatial import cKDTree

from pipeline import auswertung as A
from pipeline.config import PROJECT_ROOT

RESULT = PROJECT_ROOT / "web/public/data/de/auswertung.json"
TEXT = PROJECT_ROOT / "docs/auswertung.md"


# ------------------------------------------------------------------ worked examples


def test_each_osm_device_is_matched_only_once():
    listed = np.array([[0.0, 0.0], [10.0, 0.0], [500.0, 0.0]])
    osm = np.array([[4.0, 0.0], [540.0, 0.0]])
    assert sorted(map(tuple, A.match_list(listed, osm, 50))) == [(0, 0), (2, 1)]
    assert len(A.match_list(listed, osm, 30)) == 1  # 40 m apart is too far now


def test_pooled_recall_counts_devices_and_draws_whole_places():
    rng = np.random.default_rng(1)
    out = A.pooled_recall(
        np.array([1, 3, 0]), np.array([4, 4, 2]), np.array(["a", "b", "b"]), 500, rng
    )
    assert out["orte"] == 2 and out["treffer"] == 4 and out["standorte"] == 10
    assert out["recall"] == pytest.approx(0.4)
    assert out["von"] == pytest.approx(0.25) and out["bis"] == pytest.approx(0.5)  # a or b alone


def test_thinning_formula_agrees_with_random_draws_and_can_be_undone():
    # three cells with 100 people each: reached by 0, 1 and 2 devices
    n_near, w = np.array([0, 1, 2]), np.array([100.0, 100.0, 100.0])
    cover = sparse.csr_matrix(np.array([[0, 1, 1], [0, 0, 1]]))
    expected = (0 + 0.5 + 0.75) / 3
    assert A.thinned_coverage(n_near, w, 0.5) == pytest.approx(expected)
    draws = A.thinning_experiment(cover, w, 0.5, 4000, np.random.default_rng(2))
    assert draws.mean() == pytest.approx(expected, abs=0.01)
    # average of the estimate over all equally likely losses = coverage without any loss
    states = [np.array([0, a, b + c]) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    assert np.mean([A.undo_thinning(s, w, 0.5) for s in states]) == pytest.approx(2 / 3)
    with pytest.raises(ValueError):
        A.undo_thinning(n_near, w, 0.4)


def test_exact_solution_beats_greedy_where_greedy_is_wrong():
    # greedy takes the middle site first (6 people) and then reaches 9, the outer two reach 10
    cover = sparse.csr_matrix(np.array([[1, 1, 0, 0], [0, 1, 1, 0], [0, 0, 1, 1]]))
    w = np.array([2.0, 3.0, 3.0, 2.0])
    greedy_value = sum(gain for _, gain in A.greedy(cover, w, 2))
    best, proven = A.best_sites(cover, w, 2)
    assert greedy_value == pytest.approx(8) and best == pytest.approx(10) and proven


def test_people_are_counted_once_even_if_two_devices_reach_them():
    cells, w = cKDTree(np.array([[0.0, 0.0], [100.0, 0.0], [900.0, 0.0]])), np.array([5.0, 7, 9])
    assert A.reached_people(np.array([[0.0, 0.0], [50.0, 0.0]]), cells, w, 100) == 12


def test_bridge_adds_up():
    parts = A.bridge(old=9.9, old_list=12.3, new=11.4, new_list=13.0)
    assert parts["gesamt"] == pytest.approx(3.1)
    assert parts["nur_osm"] + parts["nur_liste"] + parts["beides"] == pytest.approx(3.1)


# --------------------------------------------------------------------- text and data


def pct(value: float, digits: int = 1) -> str:
    return f"{100 * value:.{digits}f}".replace(".", ",") + " %"


def number(value: float, digits: int = 0) -> str:
    return f"{value:,.{digits}f}".translate(str.maketrans(",.", ".,"))


def statements() -> list[str]:
    a = json.loads(RESULT.read_text(encoding="utf-8"))
    over, osm, land = a["ueberblick"], a["osm_vollstaendigkeit"], a["stadt_land"]
    new, sens, night = a["neue_geraete"], a["empfindlichkeit"], a["oeffnen_oder_kaufen"]
    day, strict = over["szenarien"]["all"], over["szenarien"]["night_strict"]
    pool, few = osm["gepoolt"], over["kreise"]["kaum_daten"]["1.0"]
    lists = [x for x in osm["listen"] if x["quelle"] != "kreis_kleve"]
    stock = {s["geraete"]: s for s in a["ausduennung"]["nach_bestand"]}
    kinds = new["vergleich_alle_kreise"]
    ratio = (
        kinds["optimiert"]["menschen_je_geraet"] / kinds["zufall_einwohner"]["menschen_je_geraet"]
    )
    small, big = land["gemeindeklassen"][0], land["gemeindeklassen"][-1]
    effect = {k["name"].split()[0]: k for k in a["listen_wirkung"]["kreise"]}
    germany, pilot = night["deutschland"], night["pilotkreis"]
    check, closed = new["rueckprobe"], a["listen_zugang"]["mit_schwer_erreichbaren"]
    age, risk = a["alter_risiko"]["klassen"], a["alter_risiko"]
    variants = [v["abdeckung"][2] for v in risk["varianten"].values()]
    public = sens["zugang"]["nur_ausdruecklich_oeffentlich"]
    wrong, ctrl = a["falscher_datensatz"], a["kontrolle"]
    out = [
        f"Am Tag erreichen {pct(day['anteil'][2])} der Menschen",
        f"sicher nur {pct(strict['anteil'][2])}",
        f"Von {pool['standorte']} Defis auf {len(lists)} amtlichen Listen aus {pool['orte']} Orten",
        f"nur {pool['treffer']} in OpenStreetMap ({pct(pool['recall'], 0)})",
        f"95-%-Bereich {100 * pool['von']:.0f} bis {pct(pool['bis'], 0)}",
        f"mehr als {number(day['median_m'])} m entfernt",
        f"mehr als {number(strict['median_m'])} m",
        f"{pct(over['weiter_als_m']['1000']['anteil'], 0)} haben es weiter als 1 km",
        f"In {few['kreise']} Kreisen mit {number(few['einwohner'] / 1e6, 1)} Millionen Menschen",
        f"{number(small['je_10000'], 1)} Defis auf 10.000 Menschen, in Großstädten "
        f"{number(big['je_10000'], 1)}",
        f"im Mittel nur {small['menschen_im_umkreis_je_geraet']:.0f} Menschen, in der Großstadt "
        f"{big['menschen_im_umkreis_je_geraet']:.0f}",
        f"In Oldenburg steigt die Abdeckung von {100 * effect['Oldenburg']['osm_allein']:.0f} "
        f"auf {pct(effect['Oldenburg']['mit_listen'], 0)}, in Bochum von "
        f"{100 * effect['Bochum']['osm_allein']:.0f} auf {pct(effect['Bochum']['mit_listen'], 0)}",
        f"{number(ratio, 1)}-mal so viele Menschen wie zufällig",
        f"auf {pct(new['vorschlaege']['abdeckung_nachher'])}, wenn jedes Gerät genau",
        f"auf {pct(new['vorschlaege']['abdeckung_mit_versatz'])} an einer zufälligen Stelle",
        f"{pct(new['exakt']['greedy_anteil'])} der exakt berechneten besten Lösung, im "
        f"schlechtesten Kreis {pct(new['exakt']['schlechtester_kreis'])}",
        f"bringt noch {pct(new['ertrag_je_rang'][9] / new['ertrag_je_rang'][0], 0)} des ersten",
        f"| Deutschland | {pct(germany['heute'])} | {pct(germany['oeffnen']['abdeckung'])} | "
        f"{pct(germany['kaufen_mit_versatz']['abdeckung'])} |",
        f"| Landkreis Bernkastel-Wittlich | {pct(pilot['heute'])} | "
        f"{pct(pilot['oeffnen']['abdeckung'])} | {pct(pilot['kaufen_mit_versatz']['abdeckung'])} |",
        f"Bei {number(germany['oeffnen']['davon_zugang_unbekannt'])} der "
        f"{number(germany['oeffnen']['geraete'])} ausgewählten Geräte",
        f"seltener nahe an einem Defi ({pct(age[4]['abdeckung'][2])}) als Menschen zwischen 18 und "
        f"29 Jahren ({pct(age[1]['abdeckung'][2])})",
        f"({100 * min(variants):.1f} bis {pct(max(variants))})".replace(".", ","),
        f"bleiben {number(public['geraete'])} Geräte und {pct(public['abdeckung'])}",
        f"{pct(sens['umwegfaktor']['300'][0])} (Luftlinie) und "
        f"{pct(sens['umwegfaktor']['300'][-1])} (Faktor 1,6)",
        f"nachts 1,5 bis {pct(sens['nacht_wenn_unbekannte_offen']['alle'])}",
        f"Bei {check['liste_kennt_dort_geraet']} von {check['vorschlaege']} geprüften Vorschlägen",
        f"neue Geräte in {a['listen_wirkung']['kreise_mit_neuen_geraeten']} von 400 Kreisen",
        f"{closed['geraete']} Geräte in schwer zugänglichen Räumen",
        f"{pct(over['zensus_alter']['abweichung'])} weniger Einwohner",
        f"liefert aber {wrong['eintraege']} kühle Orte für Hitzetage. "
        f"{wrong['als_geraet_gezaehlt']} davon",
        f"({number(ctrl['erreicht_von_zelle_aus'])}, Unterschied "
        f"{ctrl['erreicht_von_zelle_aus'] - ctrl['erreicht_von_geraet_aus']})",
    ]
    for devices in (34_000, 50_000, 100_000):
        row = stock[devices]
        out.append(
            f"| {number(devices)} | {pct(row['abdeckung'], 0)} | {pct(row['obergrenze'], 0)} |"
        )
    return out


def test_text_matches_the_data():
    text = re.sub(r"\s+", " ", TEXT.read_text(encoding="utf-8"))
    assert [s for s in statements() if s not in text] == []


def test_all_figures_in_the_text_exist():
    names = re.findall(r"\]\((abbildungen/[^)]+)\)", TEXT.read_text(encoding="utf-8"))
    assert len(names) == 9 and all((TEXT.parent / name).is_file() for name in names)

"""Evaluation of the nationwide analysis for the written report (docs/auswertung.md).

Commands::

    python -m pipeline.auswertung            # all analyses, auswertung.json and figures
    python -m pipeline.auswertung figures    # only the figures, from the existing auswertung.json

Reads the results cached by ``python -m pipeline.national build`` (data/interim/de) and the
snapshots in data/raw; nothing is downloaded. The functions follow the sections A to I of
docs/auswertung.md. All random experiments use a fixed seed, so a second run gives the same
numbers. All shares in auswertung.json are fractions of 1, distances include the detour factor.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import time
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
from scipy import sparse
from scipy.ndimage import convolve
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.spatial import cKDTree
from scipy.stats import spearmanr

from pipeline import aed_sources, brand, extra_sources, fetch_osm
from pipeline import national as N
from pipeline.config import PROJECT_ROOT, RAW_DIR, load_config
from pipeline.coverage import filter_scenario, weighted_median
from pipeline.national_cells import decode_cells
from pipeline.optimize import build_cover_matrix, greedy
from pipeline.plausibility import find_duplicates
from pipeline.validate import chapman_estimate, match_points, wilson_interval

log = logging.getLogger(__name__)

OUT_JSON = N.OUT / "auswertung.json"
FIG_DIR = PROJECT_ROOT / "docs" / "abbildungen"
SEED = 20261224
R = N.REC_RADIUS_M  # main radius (300 m), as for the suggestions on the map
K = N.REC_K  # new devices per district
PILOT = "07231"
FEW = 1.0  # listed devices per 10,000 inhabitants; below: hardly any entries
GOOD = 8.0  # from here on a district counts as well recorded (reference for section E)
FACTORS = (1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6)
SIZES = (0, 2_000, 5_000, 20_000, 100_000)  # inhabitants per municipality, lower limits
SIZE_LABELS = (
    "unter 2.000",
    "2.000 bis 5.000",
    "5.000 bis 20.000",
    "20.000 bis 100.000",
    "über 100.000",
)
STOCK_2020 = 34_000  # least number of devices in Germany in 2020, see LITERATURE below
HECTARE = (1, 10, 25, 50, 100)  # inhabitants per cell (100 m x 100 m = 1 ha), lower limits
HECTARE_LABELS = ("1 bis 9", "10 bis 24", "25 bis 49", "50 bis 99", "ab 100")
EAST = ("11", "12", "13", "14", "15", "16")  # states incl. Berlin

# Official lists: place, area (AGS prefix) and what they contain. "eigene" = only buildings of
# the administration itself, "gemischt" = several operators, "saeulen" = columns in public space,
# "import" = evidently copied into OpenStreetMap. No prefix = municipalities named in the list.
LISTS: dict[str, tuple[str, tuple[str, ...], str]] = {
    "amberg": ("Amberg und Umland", ("09361", "09371"), "gemischt"),
    "bochum": ("Bochum", ("05911",), "gemischt"),
    "bretten": ("Bretten", ("08215007",), "gemischt"),
    "duesseldorf_herzsicher": ("Düsseldorf", ("05111",), "saeulen"),
    "duesseldorf_verwaltung": ("Düsseldorf", ("05111",), "eigene"),
    "erlangen": ("Erlangen", ("09562",), "eigene"),
    "gelsenkirchen": ("Gelsenkirchen", ("05513",), "eigene"),
    "grevenbroich": ("Grevenbroich", ("05162008",), "gemischt"),
    "kreis_kleve": ("Kreis Kleve", ("05154",), "import"),
    "leipzig": ("Leipzig", ("14713",), "eigene"),
    "lk_cham": ("Landkreis Cham", ("09372",), "gemischt"),
    "meerbusch": ("Meerbusch", ("05162022",), "eigene"),
    "moers": ("Moers", ("05170024",), "eigene"),
    "oldenburg": ("Oldenburg", ("03403",), "gemischt"),
    "rothenburg": ("Rothenburg o. d. T.", ("09571193",), "gemischt"),
    # The RVR list repeats Gelsenkirchen and Moers; only its entries in Gevelsberg are new.
    "rvr_defi": ("Gevelsberg (Liste RVR)", ("05954012",), "gemischt"),
    "schwerin": ("Schwerin", ("13004",), "gemischt"),
    "vg_traben_trarbach": ("VG Traben-Trarbach", (), "gemischt"),
}

# Rooms that visitors normally cannot enter (words in location or description of a list entry).
# "Flur neben dem Lehrerzimmer" does not count: see in_closed_room().
CLOSED_RE = re.compile(
    r"lehrer(?:zimmer|umkleide|k(?:ü|ue)che)|kaffeeraum|teek(?:ü|ue)che|kopierraum|sozialraum"
    r"|(?:hallenwart|hausmeister|schwimmmeister)raum|schiedsrichter|regieraum|leitwarte"
    r"|schaltwarte|leitstand|abstellkammer|schreibtisch|werkstatt|gie(?:ß|ss)erei|produktion"
    r"|interner alarmplan|verteilt auf dem gelände|reserve(?:ger| keller)|auf fahrzeug|keinen in"
)
# Harder to reach: numbered office rooms, medical practices, second floor or higher, helpers' cars
HARD_RE = re.compile(
    r"\b(?:zimmer|zi\.|raum) ?(?:nr\.? ?)?[a-z]?\d|praxis|\b(?:[2-9]|1\d)\. ?(?:og|etage|oberg)"
    r"|\bhvo\b|helfer vor ort"
)
PRIVATE_RE = re.compile(  # texts of OSM devices that contradict "public"
    r"nicht (?:frei |jederzeit )?(?:öffentlich|zugänglich)|\bintern\b|betriebsintern"
    r"|nur (?:für )?(?:mitarbeit|personal|intern|bewohner|mitglieder)|kein öffentlicher",
    re.IGNORECASE,
)
BESIDE_RE = re.compile(r"\b(?:vor|neben|gegen(?:ü|ue)ber|zwischen|bei|beim|zum|zu)\b")


# ------------------------------------------------------------------------------- data


@dataclass
class Data:
    """Everything ``pipeline.national build`` cached, plus derived tables (built on demand)."""

    xy: np.ndarray  # cell centres, EPSG:3035
    pop: np.ndarray
    gem: np.ndarray  # index of the municipality, district and state per cell
    krs: np.ndarray
    lan: np.ndarray
    gem_ags: np.ndarray
    krs_ags: np.ndarray
    lan_ags: np.ndarray
    dist: dict[str, np.ndarray]  # distance to the next device per scenario, incl. detour
    risk: np.ndarray  # expected cases per year and cell
    aeds: pd.DataFrame
    meta: dict[str, Any]
    detour: float
    radii: list[int]

    @cached_property
    def total(self) -> float:
        return float(self.pop.sum())

    @cached_property
    def public(self) -> pd.DataFrame:
        """Devices of the scenario "Tag" (incl. the 2 km strip outside Germany)."""
        return filter_scenario(self.aeds, "all")

    @cached_property
    def cover(self) -> sparse.csr_matrix:
        """Devices (rows of ``public``) x cells within 300 m."""
        return build_cover_matrix(self.public[["x", "y"]], self.xy, R, self.detour)

    @cached_property
    def n_near(self) -> np.ndarray:
        """Number of devices within 300 m per cell."""
        return np.asarray(self.cover.sum(axis=0)).ravel()

    @cached_property
    def kreise(self) -> pd.DataFrame:
        """One row per district: name, inhabitants, devices, devices per 10,000, coverage."""
        props = [f["properties"] for f in _read_json(N.OUT / "kreise.geojson")["features"]]
        t = pd.DataFrame(props).set_index("ags").loc[self.krs_ags, ["name", "type"]]
        n = len(t)
        t["pop"] = np.bincount(self.krs, weights=self.pop, minlength=n)
        t["n"] = self.count_devices(self.public, 5).reindex(t.index, fill_value=0)
        t["per10k"] = t["n"] / t["pop"] * 10_000
        near = self.dist["all"] <= R
        t["cov"] = np.bincount(self.krs, weights=self.pop * near, minlength=n) / t["pop"]
        return t

    @cached_property
    def around(self) -> np.ndarray:
        """Inhabitants within 300 m (incl. detour) of every cell centre, the cell included."""
        step = np.arange(-3, 4)
        kernel = (np.hypot(*np.meshgrid(step, step)) * 100 <= R / self.detour).astype(float)
        ij = ((self.xy - self.xy.min(axis=0)) // 100).astype(int) + 3
        grid = np.zeros(ij.max(axis=0) + 4)
        grid[ij[:, 0], ij[:, 1]] = self.pop
        return convolve(grid, kernel, mode="constant")[ij[:, 0], ij[:, 1]]

    def count_devices(self, devices: pd.DataFrame, digits: int) -> pd.Series:
        """Devices per area; ``digits`` of the AGS: 8 municipality, 5 district, 2 state."""
        return devices["gem_ags"].dropna().str[:digits].value_counts()

    def share(self, near: np.ndarray, sel: Any = slice(None)) -> float:
        """Share of the people (in the cells ``sel``) for whom ``near`` is true."""
        return float(self.pop[sel][near[sel]].sum() / self.pop[sel].sum())

    def nearest(self, devices: pd.DataFrame) -> np.ndarray:
        return N.nearest(self.xy, devices[["x", "y"]].to_numpy(), self.detour)


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def load() -> Data:
    for name in ("cells.npz", "result.npz", "age.npz", "aeds.csv"):
        if not (N.INTERIM / name).is_file():
            raise SystemExit(f"{name} fehlt – bitte zuerst 'python -m pipeline.national build'.")
    c, r = np.load(N.INTERIM / "cells.npz"), np.load(N.INTERIM / "result.npz")
    meta = _read_json(N.OUT / "meta.json")
    aeds = pd.read_csv(
        N.INTERIM / "aeds.csv", dtype={"gem_ags": str, "source_id": str}, low_memory=False
    )
    return Data(
        xy=np.column_stack([c["x"], c["y"]]).astype(float),
        pop=c["pop"].astype(float),
        gem=c["gem"].astype(int),
        krs=r["krs"].astype(int),
        lan=r["lan"].astype(int),
        gem_ags=c["gem_ags"],
        krs_ags=r["krs_ags"],
        lan_ags=r["lan_ags"],
        dist={s: r[f"d_{s}"] for s in (*N.SCENARIOS, "osm_only")},
        risk=r["risk"].astype(float),
        aeds=aeds,
        meta=meta,
        detour=float(meta["detour_factor"]),
        radii=[int(v) for v in meta["radii_m"]],
    )


# --------------------------------------------------------------- A  Germany at a glance


def ueberblick(d: Data) -> dict[str, Any]:
    """Coverage per scenario and radius, distances, comparison of states and districts."""
    in_de = d.aeds[d.aeds["gem_ags"].notna()]
    devices = {s: N.scenario_aeds(in_de, s) for s in N.SCENARIOS}
    devices["osm_only"] = filter_scenario(in_de[in_de["source_kind"] == "osm"], "all")
    szenarien = {}
    for s, dist in d.dist.items():
        people = [d.pop[dist <= r].sum() for r in d.radii]
        szenarien[s] = {
            "geraete": len(devices[s]),
            "anteil": [p / d.total for p in people],
            "erreicht": [int(p) for p in people],
            "nicht_erreicht": [int(d.total - p) for p in people],
            "median_m": round(weighted_median(dist, d.pop)),
        }
    day = d.dist["all"]
    far = {
        str(m): {
            "anteil": d.share(day > m),
            "menschen": int(d.pop[day > m].sum()),
            "anteil_luftlinie": d.share(day / d.detour > m),
        }
        for m in (1000, 2000, 5000)
    }

    names = {f["ags"]: f["name"] for f in d.meta["laender"]}
    per_state = d.count_devices(d.public, 2)
    laender = []
    for i, ags in enumerate(d.lan_ags):
        sel = d.lan == i
        pop = d.pop[sel].sum()
        k = d.kreise[d.kreise.index.str[:2] == ags]
        laender.append(
            {
                "ags": ags,
                "name": names[ags],
                "einwohner": int(pop),
                "geraete": int(per_state[ags]),
                "je_10000": per_state[ags] / pop * 1e4,
                "abdeckung": d.share(day <= R, sel),
                "nacht_streng": d.share(d.dist["night_strict"] <= R, sel),
                "kreise": len(k),
                "kreise_kaum_daten": int((k["per10k"] < FEW).sum()),
            }
        )
    laender.sort(key=lambda x: -x["abdeckung"])
    east = np.isin(d.lan_ags, EAST)[d.lan]
    region = {}
    for name, sel in (("ost_mit_berlin", east), ("west", ~east)):
        n = sum(x["geraete"] for x in laender if (x["ags"] in EAST) == (name != "west"))
        region[name] = {
            "je_10000": n / d.pop[sel].sum() * 1e4,
            "abdeckung": d.share(day <= R, sel),
        }

    k = d.kreise
    few = k["per10k"] < FEW
    kreise = {
        "anzahl": len(k),
        "quantile_abdeckung": {q: k["cov"].quantile(q / 100) for q in (10, 25, 50, 75, 90)},
        "unter_1_prozent": int((k["cov"] < 0.01).sum()),
        "unter_2_prozent": int((k["cov"] < 0.02).sum()),
        "hoechste": _district_rows(k.nlargest(5, "cov")),
        "niedrigste": _district_rows(k.nsmallest(5, "cov")),
        "kaum_daten": {
            str(t): {
                "kreise": int((k["per10k"] < t).sum()),
                "einwohner": int(k["pop"][k["per10k"] < t].sum()),
                "anteil_einwohner": k["pop"][k["per10k"] < t].sum() / d.total,
                "abdeckung_dort": _rate(k[k["per10k"] < t]),
                "abdeckung_uebrige": _rate(k[k["per10k"] >= t]),
            }
            for t in (0.5, FEW, 1.5, 2.0)
        },
        "kaum_daten_kreise": [f"{ags} {name}" for ags, name in k["name"][few].items()],
    }

    pop_gem = np.bincount(d.gem, weights=d.pop, minlength=len(d.gem_ags))
    ohne = {}
    for r in d.radii:
        hit = np.bincount(d.gem, weights=d.pop * (day <= r), minlength=len(d.gem_ags))
        none = (pop_gem > 0) & (hit == 0)
        ohne[str(r)] = {
            "gemeinden": int(none.sum()),
            "einwohner": int(pop_gem[none].sum()),
            "anteil_einwohner": pop_gem[none].sum() / d.total,
        }
    return {
        "einwohner": int(d.total),
        "zellen": len(d.pop),
        "geraete_je_10000": len(devices["all"]) / d.total * 1e4,
        "geraete_quelle": devices["all"]["source_kind"].value_counts().to_dict(),
        "szenarien": szenarien,
        "weiter_als_m": far,
        "groesste_entfernung_km": day.max() / 1000,
        "laender": laender,
        "ost_west": region,
        "kreise": kreise,
        "gemeinden": {"mit_einwohnern": int((pop_gem > 0).sum()), "ohne_erreichte": ohne},
    }


def _rate(k: pd.DataFrame) -> float:
    """Coverage of several districts together."""
    return float((k["cov"] * k["pop"]).sum() / k["pop"].sum())


def _district_rows(k: pd.DataFrame) -> list[dict[str, Any]]:
    return [
        {
            "ags": ags,
            "name": r["name"],
            "einwohner": int(r["pop"]),
            "geraete": int(r["n"]),
            "je_10000": r["per10k"],
            "abdeckung": r["cov"],
            "erreichte_je_geraet": r["cov"] * r["pop"] / r["n"] if r["n"] else None,
        }
        for ags, r in k.iterrows()
    ]


# ------------------------------------------------------------------- B  town and country


def zensus_alter(d: Data, gem: pd.DataFrame) -> dict[str, float]:
    """Census 2022 against the current number of inhabitants of the municipalities (VG250)."""
    census = np.bincount(d.gem, weights=d.pop, minlength=len(gem))
    now = gem["ewz"].to_numpy(dtype=float)
    off = np.abs(now - census) > 0.05 * census
    return {
        "einwohner_vg250": int(now.sum()),
        "abweichung": now.sum() / census.sum() - 1,
        "anteil_gemeinden_ueber_5_prozent": off[census > 0].mean(),
        "anteil_einwohner_dort": census[off].sum() / census.sum(),
    }


def stadt_land(d: Data) -> dict[str, Any]:
    """Coverage by size of the municipality and by population density of the cell."""
    n_gem = len(d.gem_ags)
    pop_gem = np.bincount(d.gem, weights=d.pop, minlength=n_gem)
    size = np.searchsorted(SIZES, pop_gem, side="right") - 1
    n_dev = d.count_devices(d.public, 8).reindex(d.gem_ags, fill_value=0).to_numpy()
    inside = d.public["gem_ags"].notna().to_numpy()
    dev_size = size[pd.Index(d.gem_ags).get_indexer(d.public["gem_ags"][inside])]
    around_dev = (d.cover @ d.pop)[inside]  # people within 300 m per device
    day = d.dist["all"]
    klassen = []
    for i, label in enumerate(SIZE_LABELS):
        g = (size == i) & (pop_gem > 0)
        cells = g[d.gem]
        people, devices = pop_gem[g].sum(), n_dev[g].sum()
        klassen.append(
            {
                "klasse": label,
                "gemeinden": int(g.sum()),
                "einwohner": int(people),
                "anteil_einwohner": people / d.total,
                "geraete": int(devices),
                "je_10000": devices / people * 1e4,
                "abdeckung": [d.share(day <= r, cells) for r in d.radii],
                "median_m": round(weighted_median(day[cells], d.pop[cells])),
                "menschen_im_umkreis_je_geraet": around_dev[dev_size == i].mean(),
                "erreichte_je_geraet": d.pop[cells][day[cells] <= R].sum() / devices,
                "anteil_gemeinden_ohne_geraet": (n_dev[g] == 0).mean(),
                "anteil_einwohner_ohne_geraet": pop_gem[g & (n_dev == 0)].sum() / people,
            }
        )
    dens = np.searchsorted(HECTARE, d.pop, side="right") - 1
    zellen = [
        {
            "klasse": label,
            "anteil_zellen": (dens == i).mean(),
            "anteil_einwohner": d.pop[dens == i].sum() / d.total,
            "abdeckung": d.share(day <= R, dens == i),
        }
        for i, label in enumerate(HECTARE_LABELS)
    ]
    k = d.kreise
    alone = d.cover @ np.where(d.n_near == 1, d.pop, 0.0)  # reached by this device only
    around_all = d.cover @ d.pop
    return {
        "gemeindeklassen": klassen,
        "zellklassen": zellen,
        "geraet": {
            "umkreis_mittel": around_all.mean(),
            "umkreis_median": float(np.median(around_all)),
            "erreichte_je_geraet": d.pop[d.n_near > 0].sum() / len(d.public),
            "nur_dieses_mittel": alone.mean(),
            "nur_dieses_median": float(np.median(alone)),
            "anteil_ohne_eigenen_beitrag": (alone == 0).mean(),
            "anteil_ohne_einwohner_im_umkreis": (around_all == 0).mean(),
        },
        "rangkorrelation_dichte_abdeckung": float(spearmanr(k["per10k"], k["cov"])[0]),
        "beispiele": _district_rows(k.loc[["09577", "08221", "05154", "03462"]]),
    }


# --------------------------------------------------- C  how complete is OpenStreetMap?


def match_list(list_xy: np.ndarray, osm_xy: np.ndarray, tolerance: float) -> np.ndarray:
    """One-to-one matches within ``tolerance`` m: rows (index in list, index in OSM)."""
    near = cKDTree(osm_xy).query_ball_point(list_xy, tolerance * (1 + 1e-9))
    cand = np.unique(np.concatenate([np.asarray(h, dtype=int) for h in near]))
    pairs = match_points(list_xy, osm_xy[cand], tolerance)
    return np.array([(i, cand[j]) for i, j, _ in pairs], dtype=int).reshape(-1, 2)


def pooled_recall(
    hits: np.ndarray, sites: np.ndarray, place: np.ndarray, reps: int, rng: np.random.Generator
) -> dict[str, float]:
    """Hits / sites over all lists; interval from a bootstrap that draws whole places."""
    _, group = np.unique(place, return_inverse=True)
    h, n = np.bincount(group, weights=hits), np.bincount(group, weights=sites)
    draw = rng.integers(0, len(h), (reps, len(h)))
    lo, hi = np.quantile(h[draw].sum(axis=1) / n[draw].sum(axis=1), (0.025, 0.975))
    return {
        "orte": len(h),
        "standorte": int(n.sum()),
        "treffer": int(h.sum()),
        "recall": h.sum() / n.sum(),
        "von": float(lo),
        "bis": float(hi),
    }


def _wilson(k: int, n: int) -> dict[str, float]:
    p, lo, hi = wilson_interval(int(k), int(n))
    return {"recall": p, "von": lo, "bis": hi}


def load_lists(gem: gpd.GeoDataFrame) -> dict[str, gpd.GeoDataFrame]:
    """Sites of every official list with x, y and municipality (entries <= 5 m apart merged)."""
    cfg = aed_sources.load_sources_config()["sources"]
    tree = shapely.STRtree(gem.geometry.values)
    lists = {}
    for key, (_, prefix, _) in LISTS.items():
        path = aed_sources.snapshot_for(key, cfg[key])[1]
        t, _ = aed_sources.parse_bytes(key, cfg[key], aed_sources.read_bytes(path))
        t = t.to_crs(N.CRS)
        t["x"], t["y"], t["gem_ags"] = t.geometry.x, t.geometry.y, ""
        i, g = tree.query(t.geometry.values, predicate="within")
        t.loc[t.index[i], "gem_ags"] = gem["ags"].to_numpy()[g]
        if key == "rvr_defi":
            t = t[t["gem_ags"].str.startswith(prefix)]
        keep, _ = find_duplicates(t["x"], t["y"], t["source_id"].tolist(), 5.0)
        lists[key] = t[keep].reset_index(drop=True)
    return lists


def list_area(key: str, entries: pd.DataFrame) -> tuple[str, ...]:
    """AGS prefixes of the area a list is about."""
    return LISTS[key][1] or tuple(a for a in entries["gem_ags"].unique() if a)


def osm_vollstaendigkeit(d: Data, lists: dict[str, gpd.GeoDataFrame]) -> dict[str, Any]:
    """Compare every official list with OpenStreetMap alone (one-to-one, 25/50/100 m)."""
    osm = d.aeds[d.aeds["source_kind"] == "osm"]
    osm_xy, osm_gem = osm[["x", "y"]].to_numpy(), osm["gem_ags"].fillna("").to_numpy()
    listen, outdoor = [], []
    for key, entries in lists.items():
        ort, _, art = LISTS[key]
        xy = entries[["x", "y"]].to_numpy()
        pairs = {t: match_list(xy, osm_xy, t) for t in (25, 50, 100)}
        prefix = list_area(key, entries)
        in_area = np.array([a.startswith(prefix) for a in osm_gem])
        found = np.isin(np.arange(len(xy)), pairs[50][:, 0])
        always = (entries["indoor"] == "no") | (entries["access_class"] == "24/7")
        free = always.to_numpy() | (art == "saeulen")
        distance = cKDTree(osm_xy).query(xy)[0]
        listen.append(
            {
                "quelle": key,
                "ort": ort,
                "art": art,
                "standorte": len(xy),
                "treffer": {str(t): len(p) for t, p in pairs.items()},
                **_wilson(len(pairs[50]), len(xy)),
                "osm_im_gebiet": int(in_area.sum()),
                "osm_in_liste": int(in_area[pairs[50][:, 1]].sum()),
                "anteil_unter_1_m": float((distance < 1).mean()),
            }
        )
        outdoor.append((free.sum(), (found & free).sum()))
    t = pd.DataFrame(listen)
    t[["frei_n", "frei_treffer"]] = outdoor
    hits50 = np.array([v["50"] for v in t["treffer"]])
    pool = t["art"].ne("import").to_numpy()

    def pooled(sel: np.ndarray, hits: np.ndarray = hits50, n: Any = None) -> dict[str, float]:
        sites = t["standorte"].to_numpy() if n is None else n
        rng = np.random.default_rng(SEED)
        return pooled_recall(hits[sel], sites[sel], t["ort"].to_numpy()[sel], 10_000, rng)

    free_n, free_hit = t["frei_n"].to_numpy(), t["frei_treffer"].to_numpy()
    # several lists of one place share the OSM devices of that place: count them once
    area = t[pool].groupby("ort").agg(osm=("osm_im_gebiet", "max"), hit=("osm_in_liste", "sum"))
    chapman = {}
    for row in t[(t["art"] == "gemischt") & (hits50 >= 5)].to_dict("records"):
        if row["quelle"] in ("vg_traben_trarbach", "rvr_defi"):
            continue  # not independent (entries added after the list) / only five entries
        e = chapman_estimate(row["standorte"], row["osm_im_gebiet"], row["osm_in_liste"])
        chapman[row["ort"]] = {
            "liste": e["n1"],
            "osm": e["n2"],
            "gemeinsam": e["m"],
            "schaetzung": round(e["estimate"]),
            "von": round(e["ci_low"]),
            "bis": round(e["ci_high"]),
            "bekannt": e["known_distinct"],
            "anteil_osm": e["n2"] / e["estimate"],
        }
    return {
        "toleranz_m": 50,
        "listen": listen,
        "gepoolt": pooled(pool)
        | {
            "bei_25_m": pooled(pool, np.array([v["25"] for v in t["treffer"]]))["recall"],
            "bei_100_m": pooled(pool, np.array([v["100"] for v in t["treffer"]]))["recall"],
            "mittel_der_listen": float(t["recall"][pool].mean()),
        },
        "gemischte_listen": pooled(t["art"].eq("gemischt").to_numpy()),
        "eigene_gebaeude": pooled(t["art"].eq("eigene").to_numpy()),
        "frei_zugaenglich": pooled(pool & (free_n > 0), free_hit, free_n),
        "uebrige": pooled(
            pool & (t["standorte"] > free_n), hits50 - free_hit, t["standorte"] - free_n
        ),
        "umgekehrt": {
            "osm_in_den_orten": int(area["osm"].sum()),
            "davon_in_liste": int(area["hit"].sum()),
            "anteil": area["hit"].sum() / area["osm"].sum(),
        },
        "chapman": chapman,
    }


# ------------------------------------------------------- D  effect of the additional lists


def listen_wirkung(d: Data) -> dict[str, Any]:
    """Coverage with OpenStreetMap alone against all counted sources."""
    osm, day = d.dist["osm_only"], d.dist["all"]
    lists = d.nearest(d.public[d.public["source_kind"] != "web"])
    n = len(d.krs_ags)
    before = np.bincount(d.krs, weights=d.pop * (osm <= R), minlength=n)
    after = np.bincount(d.krs, weights=d.pop * (day <= R), minlength=n)
    extra = d.public[d.public["source_kind"] != "osm"]
    added = d.count_devices(extra, 5).reindex(d.krs_ags, fill_value=0).to_numpy()
    t = d.kreise.assign(vorher=before / d.kreise["pop"], neu=added, mehr=after - before)
    t = t[t["neu"] > 0].assign(punkte=lambda t: t["cov"] - t["vorher"])
    rows = [
        {
            "ags": ags,
            "name": r["name"],
            "typ": r["type"],
            "neue_geraete": int(r["neu"]),
            "osm_allein": r["vorher"],
            "mit_listen": r["cov"],
            "punkte": r["punkte"] * 100,
            "mehr_menschen": int(r["mehr"]),
        }
        for ags, r in t.sort_values("punkte", ascending=False).iterrows()
    ]
    return {
        "neue_geraete": extra["source_kind"].value_counts().to_dict(),
        "je_radius": [
            {
                "radius_m": r,
                "osm_allein": d.share(osm <= r),
                "nur_amtliche_listen": d.share(lists <= r),
                "alle": d.share(day <= r),
                "punkte": (d.share(day <= r) - d.share(osm <= r)) * 100,
                "mehr_menschen": int(d.pop[(day <= r) & (osm > r)].sum()),
            }
            for r in d.radii
        ],
        "kreise_mit_neuen_geraeten": len(rows),
        "kreise": rows,
        "abdeckung_dieser_kreise": {
            "osm_allein": before[added > 0].sum() / t["pop"].sum(),
            "mit_listen": after[added > 0].sum() / t["pop"].sum(),
        },
    }


# ------------------------------------------------------- E  what if the data were complete?


def thinned_coverage(n_near: np.ndarray, w: np.ndarray, p: float) -> float:
    """Expected coverage if every device is kept with probability ``p`` (exact formula)."""
    return float(1 - (w * (1 - p) ** n_near).sum() / w.sum())


def undo_thinning(n_near: np.ndarray, w: np.ndarray, p: float) -> float:
    """Coverage before a random loss of devices, estimated from what is left (share ``p``).

    Unbiased: a cell with N devices keeps n ~ Binomial(N, p), and E[(1 - 1/p) ** n] = 0 for
    every N > 0. Only stable for p >= 0.5, otherwise single cells dominate the sum.
    """
    if not 0.5 <= p <= 1:
        raise ValueError("Rückrechnung nur für p zwischen 0,5 und 1 stabil")
    return float(1 - (w * (1 - 1 / p) ** n_near.astype(float)).sum() / w.sum())


def thinning_experiment(
    cover: sparse.csr_matrix, w: np.ndarray, p: float, reps: int, rng: np.random.Generator
) -> np.ndarray:
    """Coverage in ``reps`` random draws that keep every device with probability ``p``."""
    keep = (rng.random((reps, cover.shape[0])) < p).astype(np.float32)
    left = sparse.csr_matrix(keep) @ cover.astype(np.float32)
    reached = np.array([w[left[i].indices].sum() for i in range(reps)])
    return reached / w.sum()


def _stock(d: Data, recall: float) -> int:
    """Public devices in Germany if OpenStreetMap knew the share ``recall`` of all devices."""
    osm = (d.public["source_kind"] == "osm") & d.public["gem_ags"].notna()
    return int(round(osm.sum() / recall, -3))


def ausduennung(d: Data, recall: float) -> dict[str, Any]:
    """Thinning experiment in well recorded districts and cautious ranges for Germany."""
    k, day = d.kreise, d.dist["all"]
    base = d.share(day <= R)
    good = (k["per10k"] >= GOOD).to_numpy()
    areas = {"gut_erfasst": good, "kleve": k.index == "05154"}
    grid = [round(0.05 * i, 2) for i in range(1, 21)]
    kurven = {}
    for name, sel in areas.items():
        cells = np.flatnonzero(sel[d.krs])
        cover = d.cover[:, cells].tocsr()
        cover = cover[np.diff(cover.indptr) > 0]
        w, n_near = d.pop[cells], d.n_near[cells]
        rng = np.random.default_rng(SEED)
        rows = []
        for p in grid:
            sim = thinning_experiment(cover, w, p, 200, rng)
            lo, hi = np.quantile(sim, (0.025, 0.975))
            exact = thinned_coverage(n_near, w, p)
            rows.append({"p": p, "erwartet": exact, "mittel": sim.mean(), "von": lo, "bis": hi})
        kurven[name] = {
            "kreise": int(sel.sum()),
            "einwohner": int(w.sum()),
            "geraete": int(k["n"][sel].sum()),
            "je_10000": k["n"][sel].sum() / w.sum() * 1e4,
            "abdeckung": float(w[n_near > 0].sum() / w.sum()),
            "kurve": rows,
        }
    cells = good[d.krs]
    w, n_near = d.pop[cells], d.n_near[cells]
    full = thinned_coverage(n_near, w, 1.0)
    fine = np.linspace(0.05, 1, 951)
    same = fine[np.argmin([abs(thinned_coverage(n_near, w, p) - base) for p in fine])]

    def if_share(p: float) -> dict[str, float]:
        ratio = thinned_coverage(n_near, w, p) / full
        out = {"p": p, "abdeckung": base / ratio, "obergrenze": base / p}
        return out | ({"rueckrechnung": undo_thinning(d.n_near, d.pop, p)} if p >= 0.5 else {})

    # direct standardisation: same share of covered people per decile of the local density
    order = np.argsort(d.around)
    decile = np.empty(len(order), dtype=int)
    decile[order] = np.minimum(np.cumsum(d.pop[order]) / d.total * 10, 9).astype(int)
    few = (k["per10k"] < FEW).to_numpy()[d.krs]

    def by_decile(sel: np.ndarray) -> np.ndarray:
        people = np.bincount(decile[sel], weights=d.pop[sel], minlength=10)
        near = np.bincount(decile[sel], weights=(d.pop * (day <= R))[sel], minlength=10)
        return near / people

    weights = np.bincount(decile, weights=d.pop) / d.total
    few_weights = np.bincount(decile[few], weights=d.pop[few], minlength=10) / d.total
    lower = d.pop[~few & (day <= R)].sum() / d.total + float(few_weights @ by_decile(~few))
    return {
        "radius_m": R,
        "heute": base,
        "grenze_je_10000": GOOD,
        "gebiete": kurven,
        "kreise_gut_erfasst": _district_rows(k[good].sort_values("per10k", ascending=False)),
        "wie_deutschland_heute_bei_p": float(same),
        "wenn_nur_anteil_p_eingetragen": [if_share(p) for p in (0.9, 0.75, 0.5, 0.25)],
        "nach_bestand": [
            {"geraete": n} | if_share(len(d.public) / n)
            for n in (25_000, STOCK_2020, 40_000, 50_000, 75_000, 100_000, _stock(d, recall))
        ],
        "angleichung": {
            "luecken_kreise_wie_uebrige": lower,
            "alle_wie_gut_erfasste": float(weights @ by_decile(cells)),
        },
    }


# ------------------------------------------------------------------------ F  sensitivity


def empfindlichkeit(d: Data) -> dict[str, Any]:
    """Change one assumption at a time and look at coverage and ranking of the districts."""
    day, line = d.dist["all"], d.dist["all"] / d.detour
    faktor = {str(r): [d.share(line * f <= r) for f in FACTORS] for r in d.radii}

    config = aed_sources.load_sources_config()
    known = set(d.aeds["source_id"][d.aeds["source_kind"] == "osm"])  # in Germany or 2 km around
    abgleich = {}
    for tol in (25, 50, 100):
        merged, _ = aed_sources.load_all(config | {"dedupe_distance_m": tol}, crs=N.CRS)
        merged = merged[(merged["source_kind"] != "osm") | merged["source_id"].isin(known)]
        a = filter_scenario(merged.assign(x=merged.geometry.x, y=merged.geometry.y), "all")
        abgleich[str(tol)] = {"geraete": len(a), "abdeckung": d.share(d.nearest(a) <= R)}
    base_n = abgleich["50"]["geraete"]
    for v in abgleich.values():
        v["mehr_geraete"] = v.pop("geraete") - base_n

    acc = d.public["access"].fillna("").str.lower()
    permit = acc.str.contains("permit|employees|genehmigung|feuerwehr", regex=True)
    customers = acc.eq("customers")
    subsets = {
        "ohne_nur_mit_erlaubnis": ~permit,
        "ohne_erlaubnis_und_kunden": ~permit & ~customers,
        "nur_ausdruecklich_oeffentlich": acc.isin(["yes", "permissive"]),
    }
    zugang = {
        name: {"geraete": int(m.sum()), "abdeckung": d.share(d.nearest(d.public[m]) <= R)}
        for name, m in subsets.items()
    }
    rng = np.random.default_rng(SEED)
    lage = {}
    for shift in (25, 50, 100):
        angle = rng.uniform(0, 2 * np.pi, len(d.public))
        moved = d.public.assign(
            x=d.public["x"] + shift * np.cos(angle), y=d.public["y"] + shift * np.sin(angle)
        )
        lage[str(shift)] = d.share(d.nearest(moved) <= R)

    n = len(d.krs_ags)
    people = np.bincount(d.krs, weights=d.pop, minlength=n)

    def by_district(near: np.ndarray) -> np.ndarray:
        return np.bincount(d.krs, weights=d.pop * near, minlength=n) / people

    ref = by_district(day <= R)
    rang = {
        "radius_100": day <= 100,
        "radius_200": day <= 200,
        "radius_500": day <= 500,
        "faktor_1_0": line <= R,
        "faktor_1_6": line * 1.6 <= R,
        "nacht_streng": d.dist["night_strict"] <= R,
        "nur_osm": d.dist["osm_only"] <= R,
    }
    return {
        "faktoren": list(FACTORS),
        "umwegfaktor": faktor,
        "abgleichabstand": abgleich,
        "zugang": zugang,
        "lagefehler_m": lage,
        "nacht_wenn_unbekannte_offen": _night_if_unknown(d),
        "rangkorrelation_kreise": {
            s: float(spearmanr(ref, by_district(near))[0]) for s, near in rang.items()
        },
    }


def _night_if_unknown(d: Data) -> dict[str, Any]:
    """Night coverage if a share q of the devices without opening hours were open 24/7."""
    access = d.public["access_class"].to_numpy()
    sure = np.asarray(d.cover[access == "24/7"].sum(axis=0)).ravel() > 0
    maybe = np.asarray(d.cover[access == "unknown"].sum(axis=0)).ravel()

    def share(q: float) -> float:
        closed = np.where(sure, 0.0, (1 - q) ** maybe)
        return float(1 - (d.pop * closed).sum() / d.total)

    always, limited = (access == "24/7").sum(), (access == "restricted").sum()
    kleve = _read_json(sorted((RAW_DIR / "sources" / "kreis_kleve").glob("*.geojson"))[-1])
    kind = pd.Series([f["properties"]["collection"] for f in kleve["features"]]).value_counts()
    q_known = always / (always + limited)
    q_kleve = kind["aed_24_7"] / (kind["aed_24_7"] + kind["aed_NWOEZ"])
    return {
        "keines": share(0.0),
        "anteil_24_7_bekannte": q_known,
        "wie_bekannte": share(q_known),
        "anteil_24_7_kleve": q_kleve,
        "wie_kleve": share(q_kleve),
        "alle": share(1.0),
    }


# ---------------------------------------------------------------- G  use of new devices

MAX_PICKS = 3000  # greedy steps per district for the national curve
REPS = 50  # random draws per district and strategy


def best_sites(cover: sparse.csr_matrix, w: np.ndarray, k: int) -> tuple[float, bool]:
    """Exact optimum of the covering problem: (people reached by the best k sites, proven).

    The solver only gets candidates with a fair chance. The bound of the linear relaxation then
    proves that no removed candidate can be part of a better solution (reduced costs).
    """
    gain = cover @ w
    steps = np.array([g for _, g in greedy(cover, w, k)])
    value = float(steps.sum())
    if len(steps) < k:  # greedy already reaches everybody
        return value, True
    for floor in (0.5 * steps[-1], 0.25 * steps[-1], 0.0):
        keep = np.flatnonzero((gain >= floor) & (gain > 0))
        c = cover[keep].tocsc().astype(float)
        used = np.flatnonzero(np.diff(c.indptr) > 0)
        c, weight = c[:, used], w[used]
        n, m = c.shape
        # variables: site used (n), cell reached (m); reached <= sites that cover it, sum <= k
        a = sparse.vstack(
            [
                sparse.hstack([-c.T, sparse.eye(m)]),
                sparse.csr_matrix(np.concatenate([np.ones(n), np.zeros(m)])),
            ]
        ).tocsr()
        cost = np.concatenate([np.zeros(n), -weight])
        upper = np.concatenate([np.zeros(m), [k]])
        res = milp(
            cost,
            constraints=LinearConstraint(a, -np.inf, upper),
            integrality=np.concatenate([np.ones(n), np.zeros(m)]),
            bounds=Bounds(0, 1),
            options={"time_limit": 60, "mip_rel_gap": 0},
        )
        if res.status != 0:
            continue
        value = -float(res.fun)
        removed = gain[gain < floor].max(initial=0.0)
        if removed == 0:
            return value, True
        lp = linprog(cost, A_ub=a, b_ub=upper, bounds=(0, 1), method="highs")
        price = -lp.ineqlin.marginals[-1]  # value of one more site
        if price - removed >= -lp.fun - value - 1e-6:
            return value, True
    return value, False


def reached_people(points: np.ndarray, cells: cKDTree, w: np.ndarray, reach: float) -> float:
    """People in all cells within ``reach`` m (straight line) of at least one point."""
    near = cells.query_ball_point(points, reach * (1 + 1e-9))
    hit = np.unique(np.concatenate([np.asarray(h, dtype=int) for h in near]))
    return float(w[hit].sum())


def compare_strategies(
    xy: np.ndarray,
    pop: np.ndarray,
    is_open: np.ndarray,
    k: int,
    reach: float,
    rng: np.random.Generator,
    first: np.ndarray | None = None,
    centres: np.ndarray | None = None,
    reps: int = REPS,
) -> dict[str, np.ndarray]:
    """Newly reached people for k new devices per strategy, ``reps`` random draws each.

    Every device stands at a random point of its 100 m cell (not exactly at the centre), so the
    strategies are compared under the same conditions. ``first`` = cells chosen by the greedy
    method, ``centres`` = busiest cell of the largest municipalities.
    """
    cells, w = cKDTree(xy[is_open]), pop[is_open]
    draws: dict[str, Any] = {
        "zufall_einwohner": lambda: rng.choice(len(xy), k, replace=False, p=pop / pop.sum()),
        "zufall_zelle": lambda: rng.choice(len(xy), k, replace=False),
    }
    if first is not None:
        draws["optimiert"] = lambda: first
    if centres is not None:
        draws["groesste_orte"] = lambda: centres
    out = {}
    for name, draw in draws.items():
        spots = [xy[draw()] for _ in range(reps)]
        out[name] = np.array(
            [reached_people(p + rng.uniform(-50, 50, p.shape), cells, w, reach) for p in spots]
        )
    return out


def _cells_of_districts(d: Data) -> list[np.ndarray]:
    order = np.argsort(d.krs, kind="stable")
    return np.split(order, np.searchsorted(d.krs[order], np.arange(1, len(d.krs_ags))))


def neue_geraete(d: Data, lists: dict[str, gpd.GeoDataFrame]) -> dict[str, Any]:
    """Ten new devices per district: suggestions against exact optimum, random and big towns."""
    day, around, reach = d.dist["all"], d.around, R / d.detour
    cells = _cells_of_districts(d)

    def district(k: int) -> dict[str, Any]:
        sel = cells[k]
        xy, pop, is_open = d.xy[sel], d.pop[sel], day[sel] > R
        cover = build_cover_matrix(xy, xy[is_open], R, d.detour)
        picks = greedy(cover, pop[is_open], MAX_PICKS)
        towns = pd.Series(pop).groupby(d.gem[sel]).sum().nlargest(K).index
        centres = None
        if len(towns) == K:
            members = [np.flatnonzero(d.gem[sel] == t) for t in towns]
            centres = np.array([m[np.argmax(around[sel][m])] for m in members])
        rng = np.random.default_rng([SEED, k])
        first = np.array([i for i, _ in picks[:K]])
        best, proven = best_sites(cover, pop[is_open], K)
        return {
            "gains": np.array([g for _, g in picks]),
            "best": best,
            "proven": proven,
            "sim": compare_strategies(xy, pop, is_open, K, reach, rng, first, centres),
        }

    res = N._parallel(district, list(range(len(d.krs_ags))))
    base = d.pop[day <= R].sum()
    first10 = np.array([r["gains"][:K].sum() for r in res])
    best = np.array([r["best"] for r in res])
    n_new = K * len(res)

    def summary(name: str, rows: list[dict[str, Any]]) -> dict[str, float]:
        total = np.sum([r["sim"][name] for r in rows], axis=0) / (K * len(rows))
        lo, hi = np.quantile(total, (0.025, 0.975))
        return {"menschen_je_geraet": total.mean(), "von": lo, "bis": hi}

    is_rural = np.array(["groesste_orte" in r["sim"] for r in res])
    rural = [r for r, yes in zip(res, is_rural, strict=True) if yes]
    names = ("optimiert", "zufall_einwohner", "zufall_zelle")
    alle = {name: summary(name, res) for name in names}
    land = {name: summary(name, rural) for name in ("optimiert", "groesste_orte", *names[1:])}

    # national curve: the best sites of all districts, sorted by the people they add
    cut = max((r["gains"][-1] for r in res if len(r["gains"]) == MAX_PICKS), default=0.0)
    merged = np.sort(np.concatenate([r["gains"] for r in res]))[::-1]
    curve = base + np.cumsum(merged[merged > cut])
    doubled = int(np.searchsorted(curve, 2 * base) + 1)
    ranks = np.array([r["gains"][:50] for r in res]).mean(axis=0)
    centre = first10.sum() / n_new
    return {
        "radius_m": R,
        "je_kreis": K,
        "neue_geraete": n_new,
        "vorschlaege": {
            "neu_erreicht": int(first10.sum()),
            "menschen_je_geraet": centre,
            "abdeckung_vorher": base / d.total,
            "abdeckung_nachher": (base + first10.sum()) / d.total,
            "mit_versatz_je_geraet": alle["optimiert"]["menschen_je_geraet"],
            "abdeckung_mit_versatz": (base + n_new * alle["optimiert"]["menschen_je_geraet"])
            / d.total,
            "versatz_anteil": alle["optimiert"]["menschen_je_geraet"] / centre,
        },
        "exakt": {
            "neu_erreicht": int(round(best.sum())),
            "greedy_anteil": first10.sum() / best.sum(),
            "schlechtester_kreis": (first10 / best).min(),
            "kreise_greedy_optimal": int((first10 >= best - 0.5).sum()),
            "kreise_bewiesen": sum(r["proven"] for r in res),
        },
        "vergleich_alle_kreise": alle,
        "vergleich_landkreise": {
            "kreise": len(rural),
            "strategien": land,
            "vorhandene_je_geraet": float(
                (d.kreise["cov"] * d.kreise["pop"])[is_rural].sum() / d.kreise["n"][is_rural].sum()
            ),
        },
        "vorhandene_geraete": {
            "erreichte_je_geraet": d.pop[d.n_near > 0].sum() / len(d.public),
            "nur_dieses_mittel": (d.cover @ np.where(d.n_near == 1, d.pop, 0.0)).mean(),
        },
        "ertrag_je_rang": [round(v) for v in ranks],
        "bundesweit": {
            "gleich_viele_beste_orte": int(curve[n_new - 1] - base),
            "abdeckung_gleich_viele": curve[n_new - 1] / d.total,
            "geraete_fuer_verdopplung": doubled if doubled <= len(curve) else None,
            "kurve": [
                {"geraete": n, "abdeckung": curve[n - 1] / d.total}
                for n in (1000, 2000, 4000, 6000, 8000, 10_000, 15_000, 20_000)
                if n <= len(curve)
            ],
        },
        "rueckprobe": rueckprobe(d, lists),
    }


def rueckprobe(d: Data, lists: dict[str, gpd.GeoDataFrame]) -> dict[str, Any]:
    """Ten suggestions per place from OpenStreetMap alone: does a list know a device there?"""
    places: dict[str, list[str]] = {}
    for key, (ort, _, art) in LISTS.items():
        if art != "import":
            places.setdefault(ort, []).append(key)
    rows = []
    for ort, keys in places.items():
        prefix = tuple(p for key in keys for p in list_area(key, lists[key]))
        sel = np.flatnonzero(np.array([a.startswith(prefix) for a in d.gem_ags])[d.gem])
        known = cKDTree(np.concatenate([lists[key][["x", "y"]].to_numpy() for key in keys]))
        xy, is_open = d.xy[sel], d.dist["osm_only"][sel] > R
        w = d.pop[sel][is_open]
        picks = [i for i, _ in greedy(build_cover_matrix(xy, xy[is_open], R, d.detour), w, K)]
        hit = known.query(xy[picks])[0] * d.detour <= R
        near_list = known.query(xy[is_open])[0] * d.detour <= R
        rows.append((ort, len(picks), int(hit.sum()), w[near_list].sum(), w.sum()))
    t = pd.DataFrame(rows, columns=["ort", "vorschlaege", "bekannt", "nah", "offen"])
    return {
        "orte": len(t),
        "vorschlaege": int(t["vorschlaege"].sum()),
        "liste_kennt_dort_geraet": int(t["bekannt"].sum()),
        "anteil": t["bekannt"].sum() / t["vorschlaege"].sum(),
        "anteil_zufaelliger_einwohner": t["nah"].sum() / t["offen"].sum(),
        "je_ort": t[["ort", "vorschlaege", "bekannt"]].to_dict("records"),
    }


def oeffnen_oder_kaufen(d: Data) -> dict[str, Any]:
    """Night: open up to 10 existing devices per district around the clock, or add 10 new ones.

    Same question as ``open24`` in kreise.geojson, computed here with the own cover matrix.
    """
    night, reach = d.dist["night_strict"], R / d.detour
    access = d.public["access_class"].to_numpy()
    site_krs = pd.Index(d.krs_ags).get_indexer(d.public["gem_ags"].str[:5])
    cells = _cells_of_districts(d)
    d.cover  # noqa: B018  (build once before the workers start)

    def district(k: int) -> dict[str, Any]:
        sel = cells[k]
        xy, pop, dark = d.xy[sel], d.pop[sel], night[sel] > R
        cand = np.flatnonzero((site_krs == k) & (access != "24/7"))
        old = greedy(d.cover[cand][:, sel[dark]], pop[dark], K)
        new = greedy(build_cover_matrix(xy, xy[dark], R, d.detour), pop[dark], K)
        first = np.array([i for i, _ in new])
        rng = np.random.default_rng([SEED, 1, k])
        sim = compare_strategies(xy, pop, dark, K, reach, rng, first)["optimiert"]
        return {
            "alt": sum(g for _, g in old),
            "unbekannt": sum(access[cand[i]] == "unknown" for i, _ in old),
            "n_alt": len(old),
            "neu": sum(g for _, g in new),
            "n_neu": len(new),
            "neu_versatz": sim.mean(),
        }

    t = pd.DataFrame(N._parallel(district, list(range(len(d.krs_ags)))), index=d.krs_ags)
    base = np.bincount(d.krs, weights=d.pop * (night <= R), minlength=len(t))
    people = d.kreise["pop"]

    def option(sel: Any, people_added: str, count: str) -> dict[str, float]:
        added, n = t.loc[sel, people_added].sum(), t.loc[sel, count].sum()
        return {
            "geraete": int(n),
            "zusaetzlich_erreicht": int(added),
            "menschen_je_geraet": added / n,
            "abdeckung": (pd.Series(base, t.index)[sel].sum() + added) / people[sel].sum(),
        }

    out = {}
    for name, sel in (("deutschland", list(t.index)), ("pilotkreis", [PILOT])):
        out[name] = {
            "heute": pd.Series(base, t.index)[sel].sum() / people[sel].sum(),
            "oeffnen": option(sel, "alt", "n_alt")
            | {"davon_zugang_unbekannt": int(t.loc[sel, "unbekannt"].sum())},
            "kaufen": option(sel, "neu", "n_neu"),
            "kaufen_mit_versatz": option(sel, "neu_versatz", "n_neu"),
        }
    out["alle_geraete_offen"] = d.share(d.dist["all"] <= R)
    out["geraete_ohne_beleg_24_7"] = int(((site_krs >= 0) & (access != "24/7")).sum())
    return out


# ------------------------------------------------------------------- H  age and risk

AGE_LABELS = ("unter 18", "18 bis 29", "30 bis 49", "50 bis 64", "ab 65")


def alter_risiko(d: Data) -> dict[str, Any]:
    """Coverage per age class and for different risk weights."""
    shares = np.load(N.INTERIM / "age.npz")["shares"].astype(float)
    day, n = d.dist["all"], len(d.gem_ags)
    near = day <= R
    base = d.share(near)
    pop_gem = np.bincount(d.gem, weights=d.pop, minlength=n)
    cov_gem = np.bincount(d.gem, weights=d.pop * near, minlength=n) / np.maximum(pop_gem, 1)
    klassen = []
    for j, label in enumerate(AGE_LABELS):
        people = d.pop * shares[:, j]
        cov = people[near].sum() / people.sum()
        # part of the difference that comes from living in other municipalities
        mix = np.bincount(d.gem, weights=people, minlength=n) / people.sum() - pop_gem / d.total
        klassen.append(
            {
                "klasse": label,
                "anteil_einwohner": people.sum() / d.total,
                "abdeckung": [people[day <= r].sum() / people.sum() for r in d.radii],
                "unterschied_punkte": (cov - base) * 100,
                "davon_zwischen_gemeinden": float(mix @ cov_gem) * 100,
                "median_m": round(weighted_median(day, people)),
            }
        )
    cfg = N.load_risk_weights()
    varianten = {}
    for key, v in cfg["varianten"].items():
        weights = np.array([v["je_100000"][c] for c in N.AGE_COLS])
        risk = N.risk_population(d.pop, shares, weights)
        varianten[key] = {
            "name": v["name"],
            "je_100000": weights,
            "faelle_im_jahr": round(risk.sum()),
            "abdeckung": [risk[day <= r].sum() / risk.sum() for r in d.radii],
        }
    deaths = pd.read_csv(RAW_DIR / "sources" / "todesursachen_2025_auszug.csv", sep=";")
    i21 = deaths[deaths["ursache"].str.startswith("I21")].set_index("altersgruppe")
    counts = i21["sterbefaelle_2025"].drop("Insgesamt")
    from_70, from_80 = (counts.index.get_loc(f"von {a} bis unter {a + 5} Jahren") for a in (70, 80))
    register = cfg["varianten"]["register"]["register"]
    return {
        "klassen": klassen,
        "verwendet": cfg["variante"],
        "varianten": varianten,
        "abdeckung_risiko": [d.risk[day <= r].sum() / d.risk.sum() for r in d.radii],
        "faelle_im_jahr": round(d.risk.sum()),
        "faelle_in_reichweite": round(d.risk[near].sum()),
        "altersanteile": {
            "I21": {
                "unter_70": counts.iloc[:from_70].sum() / counts.sum(),
                "ab_80": counts.iloc[from_80:].sum() / counts.sum(),
            },
            "register": {"unter_70": register["unter_70"], "ab_80": register["ueber_80"]},
        },
    }


# ------------------------------------------------------------------- I  pilot district


def bridge(old: float, old_list: float, new: float, new_list: float) -> dict[str, float]:
    """Split the change old -> new + list: only new OSM entries, only the list, or both.

    ``old_list`` = old state plus list, ``new`` = new state without the list. "beides" is what
    either change alone would have brought as well.
    """
    only_osm, only_list = new_list - old_list, new_list - new
    return {
        "gesamt": new_list - old,
        "nur_osm": only_osm,
        "nur_liste": only_list,
        "beides": new_list - old - only_osm - only_list,
    }


def pilotkreis(d: Data) -> dict[str, Any]:
    """District Bernkastel-Wittlich: OSM of 15.11. and 24.12.2026, with and without the list."""
    region, params = load_config("bernkastel-wittlich")
    tags = list(params.osm["aed_tags_to_keep"])
    excluded = list(params.coverage["excluded_access_values"])
    krs = N.load_admin("krs")
    area = krs.geometry[krs["ags"] == PILOT].iloc[0]
    sel = d.krs == int(np.flatnonzero(d.krs_ags == PILOT)[0])
    xy, pop, gem = d.xy[sel], d.pop[sel], d.gem[sel]

    snapshots, elements = {}, {}
    for name, date in (("alt", "2026-11-15"), ("neu", "2026-12-24")):
        path = RAW_DIR / f"osm_aed_{region.key}_{date}.geojson"
        els = fetch_osm.geojson_to_elements(_read_json(path))
        t = fetch_osm.parse_aed_elements(els, tags, excluded).to_crs(N.CRS)
        ids = [f"{a}/{b}" for a, b in zip(t["osm_type"], t["osm_id"], strict=True)]
        keep, _ = find_duplicates(t.geometry.x, t.geometry.y, ids, 5.0)
        snapshots[name] = t[keep].assign(in_coverage=True).reset_index(drop=True)
        elements[name] = {f"{e['type']}/{e['id']}": e for e in els}
    files = extra_sources.list_files(RAW_DIR, region.key)
    entries = extra_sources.load_extra_aeds(files, tags, excluded)
    for name in ("alt", "neu"):
        with_list, _ = extra_sources.merge_with_osm(snapshots[name], entries, 50.0, True)
        snapshots[f"{name}_mit_liste"] = with_list

    staende = {}
    people_gem = np.bincount(gem, weights=pop)
    for name, t in snapshots.items():
        pub = filter_scenario(t, "all")
        dist = N.nearest(xy, np.column_stack([pub.geometry.x, pub.geometry.y]), d.detour)
        none = np.bincount(gem, weights=pop * (dist <= R)) == 0
        staende[name] = {
            "geraete": int(shapely.within(pub.geometry.values, area).sum()),
            "abdeckung": [pop[dist <= r].sum() / pop.sum() for r in d.radii],
            "erreicht_300": int(pop[dist <= R].sum()),
            "median_m": round(weighted_median(dist, pop)),
            "gemeinden_ohne_erreichte": int((none & (people_gem > 0)).sum()),
        }
    order = ("alt", "alt_mit_liste", "neu", "neu_mit_liste")
    people = bridge(*(staende[s]["erreicht_300"] for s in order))

    old, new = elements["alt"], elements["neu"]
    points = fetch_osm.parse_aed_elements(list(new.values()), tags, excluded).to_crs(N.CRS)
    points.index = [f"{a}/{b}" for a, b in zip(points["osm_type"], points["osm_id"], strict=True)]
    added = points.loc[[i for i in points.index if i not in old]]
    here = added[shapely.within(added.geometry.values, area)]
    site = entries.to_crs(N.CRS)
    gap = cKDTree(np.column_stack([site.geometry.x, site.geometry.y])).query(
        np.column_stack([here.geometry.x, here.geometry.y])
    )[0]
    changed = [
        i
        for i in old.keys() & new.keys()
        if any(old[i]["tags"].get(t) != new[i]["tags"].get(t) for t in tags)
    ]
    return {
        "einwohner": int(pop.sum()),
        "gemeinden": len(np.unique(gem)),
        "staende": staende,
        "bruecke_menschen": people,
        "bruecke_punkte": {k: v / pop.sum() * 100 for k, v in people.items()},
        "osm_wachstum": {
            "tage": (pd.Timestamp("2026-12-24") - pd.Timestamp("2026-11-15")).days,
            "neu_im_kreis": len(here),
            "davon_oeffentlich": int(here["is_public"].sum()),
            "davon_auch_in_liste": int((gap <= 50).sum()),
            "entfernt_im_rechteck": len(old.keys() - new.keys()),
            "neu_im_rechteck": len(added),
            "vorher_im_rechteck": len(old),
            "geaendert_im_rechteck": len(changed),
        },
        "liste_standorte": len(entries),
    }


# ----------------------------------------------------- access in lists, wrong data set


def in_closed_room(text: str, words: re.Pattern[str] = CLOSED_RE) -> bool:
    """True if the text puts the device inside such a room, not in front of or next to it."""
    text = text.lower()
    for hit in words.finditer(text):
        phrase = re.split(r"[,;|(]", text[: hit.start()])[-1]
        if not BESIDE_RE.search(phrase):
            return True
    return False


def listen_zugang(d: Data) -> dict[str, Any]:
    """Opening hours in the official lists and devices in rooms visitors cannot enter."""
    pub = d.public
    listed = pub[pub["source_kind"] == "official"]
    access = listed["access_class"].value_counts()
    text = listed["defibrillator_location"].fillna("") + " | " + listed["description"].fillna("")
    closed = text.map(in_closed_room)
    hard = closed | text.map(lambda t: in_closed_room(t, HARD_RE))
    osm = pub[pub["source_kind"] == "osm"]
    osm_text = osm["defibrillator_location"].fillna("") + " | " + osm["description"].fillna("")
    osm_access = osm["access_class"].value_counts(normalize=True)
    dates = pd.to_datetime(osm["check_date"].fillna(osm["survey_date"]), errors="coerce")
    two_years = pd.Timestamp(d.meta["generated_at"][:10]) - pd.DateOffset(years=2)

    def without(mask: pd.Series) -> dict[str, float]:
        rest = pub.drop(index=mask.index[mask])
        return {"geraete": int(mask.sum()), "abdeckung_ohne": d.share(d.nearest(rest) <= R)}

    return {
        "geraete": len(listed),
        "ohne_zeitangabe": int(access["unknown"]),
        "eingeschraenkt": int(access["restricted"]),
        "rund_um_die_uhr": int(access["24/7"]),
        "zeit_aus_liste_in_osm": int(pub["hours_source"].notna().sum()),
        "nicht_oeffentlicher_raum": without(closed),
        "mit_schwer_erreichbaren": without(hard),
        "osm_text_nicht_oeffentlich": int(osm_text.str.contains(PRIVATE_RE).sum()),
        "osm_ohne_zeitangabe": osm_access["unknown"],
        "osm_rund_um_die_uhr": osm_access["24/7"],
        "osm_eingeschraenkt": osm_access["restricted"],
        "osm_mit_pruefdatum": dates.notna().mean(),
        "osm_in_zwei_jahren_geprueft": (dates >= two_years).mean(),
    }


# Found while checking the lists: the open data service "Defibrillatoren" of the city of Dresden
# returned cool places for hot days. Removed on 2026-12-24; values before and after the removal.
WRONG_SOURCE = {
    "quelle": "Landeshauptstadt Dresden, Dienst „Defibrillatoren“",
    "eintraege": 44,
    "als_geraet_gezaehlt": 38,
    "abdeckung_vorher": 0.0821,
}


# -------------------------------------------------------------- comparison with others

# Figures of other works, taken from search results; the originals still have to be checked.
LITERATURE = [
    {
        "thema": "Empfohlene Dichte",
        "quelle": "ERC-Leitlinie 2021, Kapitel „Systems saving lives“",
        "geraete_je_km2": 2,
        "ersthelfende_je_km2": 10,
    },
    {
        "thema": "Schweiz, Register Defikarte.ch",
        "quelle": "Jerjen und Gemperli 2025, Resuscitation Plus, doi 10.1016/j.resplu.2025.101135",
        "geraete_ueber": 14_000,
        "radius_m": 300,
        "rund_um_die_uhr": 0.289,
        "wenn_alle_rund_um_die_uhr": 0.516,
    },
    {
        "thema": "Bestand in Deutschland (Stand 2020, mindestens)",
        "quelle": "Bundesgesundheitsministerium, Referentenentwurf MPBetreibV, 27.11.2024",
        "geraete": STOCK_2020,
    },
    {
        "thema": "Register Definetz (nicht nur Deutschland, 26.11.2026)",
        "quelle": "definetz.online",
        "geraete": 89_619,
        "oeffentlich_sichtbar": 53_153,
    },
    {
        "thema": "Frankreich, gesetzliches Register Géo’DAE",
        "quelle": "Public access defibrillators: The stark reality, Resuscitation 2025, "
        "PII S0300-9572(25)00014-0",
        "geraete": 138_608,
        "anteil_am_geschaetzten_bestand": 0.28,
    },
    {
        "thema": "Projekt AED-Netz für Düsseldorf",
        "quelle": "GitHub, 2708Tom",
        "geraete": 238,
        "nachts_zugaenglich": 45,
        "anteil_nachts_vor_rettungsdienst": 0.028,
    },
]


def vergleich(d: Data, recall: dict[str, float]) -> dict[str, Any]:
    """Own values in the definitions of other works (density per km², straight line)."""
    always = d.public[d.public["access_class"] == "24/7"]
    circle = np.sqrt(1e6 / np.pi)  # radius of a circle of 1 km²
    key = d.xy // 1000 @ (100_000, 1)  # 1 km grid cell
    dichte, line = {}, {}
    for name, dev in (("alle", d.public), ("rund_um_die_uhr", always)):
        xy = dev[["x", "y"]].to_numpy()
        blocks, count = np.unique(xy // 1000 @ (100_000, 1), return_counts=True)
        pos = np.minimum(np.searchsorted(blocks, key), len(blocks) - 1)
        in_block = np.where(blocks[pos] == key, count[pos], 0)
        near = cKDTree(xy).query(d.xy, k=2, workers=-1)[0] <= circle
        dichte[name] = {
            "gitterzelle_mind_1": d.share(in_block >= 1),
            "gitterzelle_mind_2": d.share(in_block >= 2),
            "kreis_mind_1": d.share(near[:, 0]),
            "kreis_mind_2": d.share(near[:, 1]),
        }
        scenario = "all" if name == "alle" else "night_strict"
        line[name] = {
            "luftlinie": d.share(d.dist[scenario] / d.detour <= R),
            "mit_umwegfaktor": d.share(d.dist[scenario] <= R),
        }
    city = d.public["gem_ags"].fillna("").str.startswith("05111")
    return {
        "geraete_je_km2": dichte,
        "kreisradius_m": circle,
        "umkreis_300_m": line,
        "hochrechnung_aus_recall": {
            "geraete": _stock(d, recall["recall"]),
            "von": _stock(d, recall["bis"]),
            "bis": _stock(d, recall["von"]),
        },
        "duesseldorf": {
            "geraete": int(city.sum()),
            "rund_um_die_uhr": int(always["gem_ags"].fillna("").str.startswith("05111").sum()),
        },
        "literatur": LITERATURE,
        "literatur_status": "aus Suchergebnissen, im Original prüfen",
    }


# --------------------------------------------------------------------------- checks


def kontrolle(d: Data, res: dict[str, Any]) -> dict[str, Any]:
    """Independent ways to the same numbers; every difference should be (nearly) zero."""
    day = d.dist["all"]
    totals = d.meta["totals"]["cov"]
    own = {s: v["anteil"] for s, v in res["ueberblick"]["szenarien"].items()}
    own["risk"] = res["alter_risiko"]["abdeckung_risiko"]
    diff_meta = max(abs(a - b) for s, v in totals.items() for a, b in zip(v, own[s], strict=True))
    # brute force: all distances for a random sample of cells
    sample = np.random.default_rng(SEED).choice(len(d.pop), 3000, replace=False)
    dev = d.public[["x", "y"]].to_numpy()
    brute = np.array([np.hypot(*(dev - d.xy[i]).T).min() for i in sample]) * d.detour
    # published cells of the web map
    same = 0
    for k, ags in enumerate(d.krs_ags):
        cells = decode_cells(_read_json(N.OUT / "zellen" / f"{ags}.json"))
        near = cells["pop"][cells["d_all"] <= R].sum()
        same += int(near == d.pop[(d.krs == k) & (day <= R)].sum())
    web = [f["properties"] for f in _read_json(N.OUT / "kreise.geojson")["features"]]
    pilot = pd.read_csv(PROJECT_ROOT / "data/processed/bernkastel-wittlich/metrics_district.csv")
    pilot = pilot[(pilot["scenario"] == "all") & (pilot["radius_m"] == R)].iloc[0]
    opened = res["oeffnen_oder_kaufen"]["deutschland"]["oeffnen"]["zusaetzlich_erreicht"]
    return {
        "groesste_abweichung_zu_meta": diff_meta,
        "erreicht_von_zelle_aus": int(d.pop[day <= R].sum()),
        "erreicht_von_geraet_aus": int(d.pop[d.n_near > 0].sum()),
        "alle_abstaende_stichprobe": len(sample),
        "alle_abstaende_groesste_abweichung_m": float(np.abs(brute - day[sample]).max()),
        "kreise_gleich_in_webdaten": same,
        "vorschlaege_webdaten": sum(r["added"] for p in web for r in p["recs"]),
        "vorschlaege_hier": res["neue_geraete"]["vorschlaege"]["neu_erreicht"],
        "oeffnen_webdaten": sum(r["added"] for p in web for r in p["open24"]),
        "oeffnen_hier": opened,
        "pilotkreis_kreisanalyse": int(pilot["covered_population"]),
        "pilotkreis_hier": res["pilotkreis"]["staende"]["neu_mit_liste"]["erreicht_300"],
    }


# --------------------------------------------------------------------------- figures
# All figures are 16 cm wide and read auswertung.json (the map also kreise.geojson).

MAP_CLASSES = (0.03, 0.06, 0.10, 0.20)  # upper limits; the national average is in the middle
KIND = {"gemischt": "verschiedene Betreiber", "eigene": "nur Gebäude der Verwaltung"}


def _source(res: dict[str, Any], extra: str = "") -> str:
    day = pd.Timestamp(res["stand"]["daten"]).strftime("%d.%m.%Y")
    return (
        f"{extra}Stand {day}. Daten: OpenStreetMap-Mitwirkende (ODbL), amtliche Listen, "
        "Zensus 2022 (Destatis), VG250 (BKG). Luftlinie × 1,3."
    )


def abb_karte(res: dict[str, Any]) -> Any:
    fig, (ax, key) = brand.page_figure(5.7, 1, 2, width_ratios=(4.35, 1.95))
    g = gpd.GeoDataFrame.from_features(_read_json(N.OUT / "kreise.geojson")["features"], crs=4326)
    g = g.to_crs(N.CRS)
    states = _read_json(N.OUT / "laender.geojson")["features"]
    states = gpd.GeoDataFrame.from_features(states, crs=4326).to_crs(N.CRS)
    rate = np.array([c["all"][2] or 0 for c in g["cov"]])
    few = (g["per10k"].fillna(0) < FEW).to_numpy()
    cls = np.digitize(rate, MAP_CLASSES)
    dots = {"hatch": "....", "edgecolor": brand.WHITE}  # lowest class, for black and white print
    stripes = {"facecolor": brand.NO_DATA, "edgecolor": brand.WHITE, "hatch": "/////"}
    for i, color in enumerate(brand.COVERAGE):
        look = {"edgecolor": brand.WHITE} if i else dots
        g[~few & (cls == i)].plot(ax=ax, color=color, linewidth=0.3, **look)
    g[few].plot(ax=ax, linewidth=0.3, **stripes)
    states.boundary.plot(ax=ax, color=brand.NAVY, linewidth=0.6)
    ax.set_axis_off()
    top = g.loc[np.argmax(np.where(few, 0, rate))]
    pilot = g[g["ags"] == PILOT].iloc[0]
    for row, dx, dy in ((top, 220e3, 80e3), (pilot, -40e3, -185e3)):  # labels beside the map
        p = row.geometry.representative_point()
        name = row["name"].replace("-", "-\n")
        ax.annotate(
            f"{name}\n{brand.percent(row['cov']['all'][2])}",
            (p.x, p.y),
            (p.x + dx, p.y + dy),
            arrowprops={"arrowstyle": "-", "color": brand.NAVY, "linewidth": 0.8, "shrinkB": 0},
            fontsize=9,
            ha="center",
            linespacing=0.95,
        )

    key.set(xlim=(0, 1), ylim=(0, 10))
    key.set_axis_off()
    names = ("unter 3 %", "3 bis 6 %", "6 bis 10 %", "10 bis 20 %", "über 20 %")
    for row, i in enumerate(range(4, -1, -1)):
        y = 8.4 - 0.62 * row
        n = int((~few & (cls == i)).sum())
        key.add_patch(_box(0, y, brand.COVERAGE[i], linewidth=0, **({} if i else dots)))
        key.text(0.24, y + 0.2, f"{names[i]}  ({n} Kreise)", va="center", fontsize=9)
    key.add_patch(_box(0, 4.75, **stripes, linewidth=0))
    note = (
        f"kaum Einträge: keine\nbelastbare Aussage\n({few.sum()} Kreise mit weniger\n"
        "als 1 Defi je 10.000\nMenschen)"
    )
    key.text(0.24, 5.2, note, va="top", fontsize=9, linespacing=0.95)
    mean = res["ueberblick"]["szenarien"]["all"]["anteil"][2]
    key.text(0, 2.5, f"Deutschland: {brand.percent(mean)}", weight="bold", fontsize=9.5)
    brand.headline(
        fig,
        "Die Kreise unterscheiden sich stark, und in jedem fünften fehlen die Daten",
        "Anteil der Menschen mit eingetragenem Defi im Umkreis von 300 m (Tag)",
        _source(res),
    )
    return fig


def _box(x: float, y: float, facecolor: str, **kwargs: Any) -> Any:
    from matplotlib.patches import Rectangle

    return Rectangle((x, y), 0.17, 0.42, facecolor=facecolor, **kwargs)


def abb_tag_nacht(res: dict[str, Any]) -> Any:
    fig, ax = brand.page_figure(3.1)
    sz, radii = res["ueberblick"]["szenarien"], res["parameter"]["radien_m"]
    series = (
        ("all", "Tag: alle öffentlichen Defis", brand.NEAR[0]),
        (
            "night_optimistic",
            "Nacht, optimistisch: auch Außengeräte ohne Zeitangabe",
            brand.NEAR[1],
        ),
        ("night_strict", "Nacht, sicher: nur mit Angabe „rund um die Uhr“", brand.NEAR[2]),
    )
    for i, (name, label, color) in enumerate(series):
        x = np.arange(len(radii)) + (i - 1) * 0.29
        bars = ax.bar(x, sz[name]["anteil"], 0.27, color=color, label=label)
        ax.bar_label(bars, [brand.percent(v) for v in sz[name]["anteil"]], padding=2, fontsize=8.5)
    ax.set_xticks(range(len(radii)), [f"bis {r} m" for r in radii])
    ax.tick_params(axis="x", length=0)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(False)
    ax.legend(loc="upper left", borderaxespad=0, handlelength=1.1)
    brand.headline(
        fig,
        f"Nachts haben nur {brand.percent(sz['night_strict']['anteil'][2])} der Menschen sicher "
        "einen Defi im Umkreis von 300 m",
        "Anteil der Menschen in Deutschland, in deren Umkreis ein Defi eingetragen ist",
        _source(res),
    )
    return fig


def abb_stadt_land(res: dict[str, Any]) -> Any:
    fig, axes = brand.page_figure(2.5, 1, 3, sharey=True)
    k = res["stadt_land"]["gemeindeklassen"]
    y = np.arange(len(k))[::-1]
    panels = (
        ("Eingetragene Defis\nje 10.000 Menschen", [v["je_10000"] for v in k], brand.NAVY, 1),
        ("Erreichte Menschen\nje Defi", [v["erreichte_je_geraet"] for v in k], brand.NEAR[2], 0),
        ("Menschen mit Defi\nin 300 m", [v["abdeckung"][2] for v in k], brand.BLUE, None),
    )
    for ax, (label, values, color, digits) in zip(axes, panels, strict=True):
        bars = ax.barh(y, values, 0.62, color=color)
        text = [brand.percent(v) if digits is None else brand.number(v, digits) for v in values]
        ax.bar_label(bars, text, padding=3)
        ax.set_title(label, fontsize=9.5, linespacing=0.95)
        ax.tick_params(axis="y", length=0)
        ax.set_xlim(0, max(values) * 1.32)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.grid(False)
    axes[0].set_yticks(y, [v["klasse"] for v in k])
    axes[0].set_ylabel("Einwohner der Gemeinde")
    brand.headline(
        fig,
        "Auf dem Land hängen mehr Defis je Einwohner, doch jeder erreicht weniger Menschen",
        "Deshalb ist die Abdeckung in Dorf und Großstadt fast gleich niedrig (Tag, 300 m).",
        _source(res),
    )
    return fig


def abb_osm(res: dict[str, Any]) -> Any:
    c = res["osm_vollstaendigkeit"]
    rows: list[tuple[str, dict[str, Any] | None]] = []
    for kind, label in KIND.items():
        kinds = {kind, "saeulen"} if kind == "gemischt" else {kind}
        rows.append((label, None))
        for v in sorted(c["listen"], key=lambda v: -v["recall"]):
            if v["art"] not in kinds:
                continue
            name = v["ort"].replace(" (Liste RVR)", "")
            if name == "Düsseldorf":
                name += " (Säulen)" if v["art"] == "saeulen" else " (Verwaltung)"
            rows.append((name, v))
    rows += [("Alle zusammen", None), ("17 Listen, 16 Orte", c["gepoolt"] | {"alle": True})]
    fig, ax = brand.page_figure(5.0)
    left = {"transform": ax.get_yaxis_transform(), "ha": "right", "va": "center"}
    for y, (name, v) in zip(range(len(rows) - 1, -1, -1), rows, strict=True):
        ax.text(-0.02, y, name, weight="bold" if v is None else "normal", **left)
        if v is None:
            continue
        total = "alle" in v
        hits = v["treffer"] if total else v["treffer"]["50"]
        ax.plot([v["von"], v["bis"]], [y, y], color=brand.NEAR[2], lw=2.2, solid_capstyle="round")
        sign = {"marker": "D", "ms": 8} if total else {"marker": "o", "ms": 6.5}
        ax.plot(v["recall"], y, color=brand.BLUE, clip_on=False, zorder=3, **sign)
        ax.text(1.03, y, f"{hits} von {v['standorte']}", va="center", color=brand.MUTED)
    ax.set(xlim=(0, 1), ylim=(-0.6, len(rows) - 0.4), yticks=[])
    ax.spines["left"].set_visible(False)
    ax.grid(False, axis="y")
    brand.percent_axis(ax, "x")
    pool, kleve = c["gepoolt"], next(v for v in c["listen"] if v["art"] == "import")
    brand.headline(
        fig,
        "Nur etwa jeder siebte Defi aus amtlichen Listen steht auch in OpenStreetMap",
        "Anteil der Listenstandorte mit OSM-Eintrag in höchstens 50 m; Linie = 95-%-Intervall. "
        f"Zusammen {brand.percent(pool['recall'], 0)} ({brand.percent(pool['von'], 0)} bis "
        f"{brand.percent(pool['bis'], 0)}).",
        _source(
            res,
            f"Ohne Kreis Kleve ({brand.percent(kleve['recall'])}): Seine Liste wurde offenbar in "
            "OSM übernommen. ",
        ),
    )
    return fig


def abb_ausduennung(res: dict[str, Any]) -> Any:
    fig, ax = brand.page_figure(3.5)
    e = res["ausduennung"]
    area = e["gebiete"]["gut_erfasst"]
    t = pd.DataFrame(area["kurve"])
    today, p = e["heute"], e["wie_deutschland_heute_bei_p"]
    ax.fill_between(t["p"], t["von"], t["bis"], color=brand.NEAR[3], lw=0)
    ax.plot(t["p"], t["erwartet"], color=brand.BLUE, lw=2)
    ax.plot([1, p], [area["abdeckung"], today], "o", color=brand.BLUE, ms=7)
    ax.axhline(today, color=brand.NAVY, lw=1, ls=(0, (4, 3)))
    ax.text(0.99, today - 0.006, f"Deutschland heute: {brand.percent(today)}", ha="right", va="top")
    ax.annotate(
        f"Kennt man nur {brand.percent(p, 0)} der Defis,\nsieht es dort aus wie heute im Bund",
        (p, today),
        (0.05, 0.185),
        arrowprops={"arrowstyle": "-", "color": brand.MUTED, "linewidth": 0.8, "shrinkB": 5},
        linespacing=0.95,
    )
    ax.annotate(
        f"alle eingetragenen Defis:\n{brand.percent(area['abdeckung'])}",
        (1, area["abdeckung"]),
        (0.97, area["abdeckung"] + 0.008),
        ha="right",
        va="bottom",
        linespacing=0.95,
    )
    ax.set(xlim=(0, 1.02), ylim=(0, 0.295), xticks=np.arange(0, 1.01, 0.25))
    ax.set_xlabel("Anteil der Defis, die in den Daten stehen")
    ax.set_ylabel("Menschen mit Defi in 300 m")
    brand.percent_axis(ax, "x")
    brand.percent_axis(ax, "y")
    brand.headline(
        fig,
        "Fehlen drei von vier Defis in den Daten, sinkt die Abdeckung von "
        f"{brand.number(100 * area['abdeckung'])} auf {brand.percent(today, 0)}",
        f"Experiment in den {area['kreise']} Kreisen mit den meisten Einträgen: Defis zufällig "
        "weglassen, 200 Wiederholungen je Punkt (Fläche = 95 % der Wiederholungen)",
        _source(res),
    )
    return fig


def abb_empfindlichkeit(res: dict[str, Any]) -> Any:
    f, day = res["empfindlichkeit"], res["ueberblick"]["szenarien"]
    base, open_only = day["all"]["anteil"][2], f["zugang"]["nur_ausdruecklich_oeffentlich"]
    equal, rooms = (
        res["ausduennung"]["angleichung"],
        res["listen_zugang"]["mit_schwer_erreichbaren"],
    )
    factor = f["umwegfaktor"]["300"]
    match = [v["abdeckung"] for v in f["abgleichabstand"].values()]
    rows = (
        (
            "Datenlücken",
            "alle Kreise wie die 27 am besten erfassten",
            equal["alle_wie_gut_erfasste"],
        ),
        ("Radius", "100 bis 500 m", day["all"]["anteil"][0], day["all"]["anteil"][3]),
        ("Umwegfaktor", "1,6 bis 1,0", factor[-1], factor[0]),
        ("Tageszeit", "nachts, nur sicher offene Defis", day["night_strict"]["anteil"][2]),
        ("Zugang", "nur ausdrücklich öffentliche Defis", open_only["abdeckung"]),
        ("Räume", "ohne schwer erreichbare Listengeräte", rooms["abdeckung_ohne"]),
        ("Lage der Defis", "zufällig um 50 m verschoben", f["lagefehler_m"]["50"]),
        ("Abgleich der Listen", "25 bis 100 m", *match),
    )
    fig, ax = brand.page_figure(3.9)
    for i, (name, what, *values) in enumerate(rows):
        y, lo, hi = -i, min(base, *values), max(base, *values)
        ax.barh(y, hi - lo, 0.42, lo, color=brand.ORANGE if i == 0 else brand.NEAR[2])
        ax.text(-0.032, y - 0.04, name, ha="right", va="bottom", weight="bold")
        ax.text(-0.032, y + 0.04, what, ha="right", va="top", fontsize=8.5, color=brand.MUTED)
        small = hi - lo < 0.004
        if small or hi > base:
            ax.text(hi + 0.004, y, "praktisch gleich" if small else brand.percent(hi), va="center")
        if lo < base and not small:
            ax.text(lo - 0.003, y, brand.percent(lo), va="center", ha="right")
    ax.plot([base, base], [0.42, -len(rows) + 0.6], color=brand.NAVY, lw=1.2)
    ax.text(base, 0.45, f"Grundfall {brand.percent(base)}", ha="center", va="bottom", weight="bold")
    ax.set(xlim=(-0.03, 0.31), ylim=(-len(rows) + 0.5, 0.95), yticks=[], xticks=[])
    ax.spines[["left", "bottom"]].set_visible(False)
    ax.grid(False)
    brand.headline(
        fig,
        "Datenlücken und Radius ändern das Ergebnis stark, der Abgleich der Listen fast gar nicht",
        "Anteil der Menschen mit eingetragenem Defi in 300 m, wenn nur eine Annahme geändert wird",
        _source(res),
    )
    return fig


def abb_neue_geraete(res: dict[str, Any]) -> Any:
    fig, ax = brand.page_figure(2.6)
    g = res["neue_geraete"]["vergleich_landkreise"]
    s = {name: v["menschen_je_geraet"] for name, v in g["strategien"].items()}
    rows = (
        ("Vorschläge des Optimierers", s["optimiert"], brand.ORANGE),
        ("Mitte der 10 größten Orte", s["groesste_orte"], brand.NEAR[2]),
        ("zufällig, wo Menschen wohnen", s["zufall_einwohner"], brand.NEAR[2]),
        ("zufällige bewohnte Zelle", s["zufall_zelle"], brand.NEAR[2]),
        ("zum Vergleich: vorhandene Defis", g["vorhandene_je_geraet"], brand.NAVY),
    )
    y = np.array([4.3, 3.3, 2.3, 1.3, 0])
    bars = ax.barh(y, [r[1] for r in rows], 0.66, color=[r[2] for r in rows])
    ax.bar_label(bars, [brand.number(r[1]) for r in rows], padding=4, weight="bold")
    ax.set_yticks(y, [r[0] for r in rows], color=brand.NAVY)
    ax.tick_params(axis="y", length=0)
    ax.set_xticks([])
    ax.set_xlim(0, rows[0][1] * 1.12)
    ax.spines["bottom"].set_visible(False)
    ax.grid(False)
    ratio = s["optimiert"] / s["zufall_einwohner"]
    brand.headline(
        fig,
        f"Geplante Standorte erreichen {brand.number(ratio)}-mal so viele Menschen wie zufällige",
        "Zusätzlich erreichte Menschen je neuem Defi (300 m, Tag): 10 neue Defis in jedem der "
        f"{g['kreise']} Kreise mit mindestens 10 Gemeinden",
        _source(res),
    )
    return fig


def abb_ertrag(res: dict[str, Any]) -> Any:
    fig, ax = brand.page_figure(3.0)
    g = res["neue_geraete"]
    y = np.array(g["ertrag_je_rang"])
    old = g["vorhandene_geraete"]["erreichte_je_geraet"]
    ax.plot(np.arange(1, len(y) + 1), y, color=brand.ORANGE, lw=2.2)
    for i in (1, 10, 50):
        last = i == 50
        ax.plot(i, y[i - 1], "o", color=brand.ORANGE, ms=7)
        ax.annotate(
            f"{i}. Defi: {brand.number(y[i - 1])}",
            (i, y[i - 1]),
            (0, 9) if last else (6, 7),
            textcoords="offset points",
            ha="right" if last else "left",
        )
    ax.axhline(old, color=brand.NAVY, lw=1, ls=(0, (4, 3)))
    ax.text(50, old + 40, f"vorhandene Defis im Mittel: {brand.number(old)}", ha="right")
    ax.set(xlim=(0, 51), ylim=(0, y[0] * 1.12), xticks=(1, 10, 20, 30, 40, 50))
    ax.set_xlabel("Rang des neuen Defis in seinem Kreis")
    ax.set_ylabel("zusätzlich erreichte Menschen")
    ax.yaxis.set_major_formatter(lambda v, _: brand.number(v))
    ax.grid(False, axis="x")
    brand.headline(
        fig,
        f"Der zehnte neue Defi im Kreis bringt noch {brand.percent(y[9] / y[0], 0)} des ersten",
        "Mittel über alle 400 Kreise (300 m, Tag). Gerechnet für Zellmitten; an echten Orten sind "
        f"es etwa {brand.percent(1 - g['vorschlaege']['versatz_anteil'], 0)} weniger.",
        _source(res),
    )
    return fig


def abb_pilotkreis(res: dict[str, Any]) -> Any:
    fig, ax = brand.page_figure(2.9)
    p = res["pilotkreis"]
    steps, start = p["bruecke_punkte"], p["staende"]["alt"]["abdeckung"][2] * 100
    end = p["staende"]["neu_mit_liste"]["abdeckung"][2] * 100
    a = start + steps["nur_osm"]
    b = a + steps["beides"]
    bars = (  # label, bottom, height, whole bar or step
        ("OSM am\n15.11.2026", 0, start, True),
        ("nur durch neue\nOSM-Einträge", start, steps["nur_osm"], False),
        ("in OSM und\nin der Liste", a, steps["beides"], False),
        ("nur durch\ndie Liste", b, steps["nur_liste"], False),
        ("OSM + Liste am\n24.12.2026", 0, end, True),
    )
    for i, (_, bottom, height, whole) in enumerate(bars):
        level = bottom + height
        ax.bar(i, height, 0.62, bottom, color=brand.BLUE if whole else brand.NEAR[2])
        label = brand.percent(height / 100) if whole else f"+{brand.number(height, 1)}"
        ax.text(i, level + 0.25, label, ha="center", weight="bold")
        if i < len(bars) - 1:
            ax.plot([i + 0.31, i + 0.69], [level, level], color=brand.MUTED, lw=0.8)
    names = [v[0] for v in bars]
    ax.set_xticks(range(len(bars)), names, color=brand.NAVY, fontsize=9, linespacing=0.95)
    ax.tick_params(axis="x", length=0)
    ax.set(ylim=(0, end * 1.14), yticks=[])
    ax.spines["left"].set_visible(False)
    ax.grid(False)
    brand.headline(
        fig,
        f"Bernkastel-Wittlich: Neue Einträge heben die Abdeckung von {brand.number(start, 1)} auf "
        f"{brand.percent(end / 100)}",
        "Anteil der Menschen mit eingetragenem Defi in 300 m (Tag), Zuwachs in Prozentpunkten. Ob "
        "Defis neu hängen oder nur neu eingetragen sind, wissen wir nicht.",
        _source(res),
    )
    return fig


FIGURES = {
    "karte_kreise": abb_karte,
    "tag_nacht": abb_tag_nacht,
    "stadt_land": abb_stadt_land,
    "osm_vollstaendigkeit": abb_osm,
    "ausduennung": abb_ausduennung,
    "empfindlichkeit": abb_empfindlichkeit,
    "neue_geraete": abb_neue_geraete,
    "ertrag_je_geraet": abb_ertrag,
    "pilotkreis": abb_pilotkreis,
}


COMPACT = ("karte_kreise", "ausduennung", "neue_geraete")  # for the report, see draw()


def draw(res: dict[str, Any], folder: Path = FIG_DIR, compact: bool = False) -> list[Path]:
    """Write the figures as ``de_<name>.png``.

    ``compact``: only the figures of the report as ``druck_<name>.png``, lower and without
    headline, subtitle and source (they are in the caption there).
    """
    brand.use_print_style(compact)
    folder.mkdir(parents=True, exist_ok=True)
    prefix, dpi, names = ("druck", 220, COMPACT) if compact else ("de", 200, FIGURES)
    paths = []
    for name in names:
        paths.append(folder / f"{prefix}_{name}.png")
        FIGURES[name](res).savefig(paths[-1], dpi=dpi)
        log.info("Grafik: %s", paths[-1].name)
    return paths


# ------------------------------------------------------------------------------- run


def _plain(v: Any) -> Any:
    """JSON-ready copy: numpy types to Python, shares to 5 and other numbers to 4 decimals."""
    if isinstance(v, dict):
        return {str(k): _plain(x) for k, x in v.items()}
    if isinstance(v, list | tuple | np.ndarray):
        return [_plain(x) for x in v]
    if isinstance(v, bool | np.bool_):
        return bool(v)
    if isinstance(v, float | np.floating):
        return round(float(v), 5 if abs(v) < 2 else 4)  # fewer would be rounded twice in texts
    return int(v) if isinstance(v, np.integer) else v


def run() -> dict[str, Any]:
    t0 = time.time()
    d = load()
    gem = N.load_admin("gem")
    lists = load_lists(gem)
    osm = next(s for s in d.meta["sources"] if s["key"] == "osm_de")
    res: dict[str, Any] = {
        "stand": {
            "daten": osm["snapshot"],
            "berechnet_mit": d.meta["generated_at"],
            "hinweise_ohne_standort": d.meta["hints"],
        },
        "parameter": {
            "radien_m": d.radii,
            "hauptradius_m": R,
            "umwegfaktor": d.detour,
            "neue_geraete_je_kreis": K,
            "kaum_daten_unter_je_10000": FEW,
            "zufallsstart": SEED,
        },
    }
    steps = {
        "ueberblick": lambda: ueberblick(d) | {"zensus_alter": zensus_alter(d, gem)},
        "stadt_land": lambda: stadt_land(d),
        "osm_vollstaendigkeit": lambda: osm_vollstaendigkeit(d, lists),
        "listen_wirkung": lambda: listen_wirkung(d),
        "ausduennung": lambda: ausduennung(d, res["osm_vollstaendigkeit"]["gepoolt"]["recall"]),
        "empfindlichkeit": lambda: empfindlichkeit(d),
        "neue_geraete": lambda: neue_geraete(d, lists),
        "oeffnen_oder_kaufen": lambda: oeffnen_oder_kaufen(d),
        "alter_risiko": lambda: alter_risiko(d),
        "pilotkreis": lambda: pilotkreis(d),
        "listen_zugang": lambda: listen_zugang(d),
        "vergleich": lambda: vergleich(d, res["osm_vollstaendigkeit"]["gepoolt"]),
        "falscher_datensatz": lambda: (
            WRONG_SOURCE | {"abdeckung_nachher": res["ueberblick"]["szenarien"]["all"]["anteil"][2]}
        ),
        "kontrolle": lambda: kontrolle(d, res),
    }
    for name, step in steps.items():
        t = time.time()
        res[name] = _plain(step())
        log.info("%s: %.1f s", name, time.time() - t)
    N._write(OUT_JSON, res)
    log.info("Fertig: %s (%.0f s)", OUT_JSON, time.time() - t0)
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.auswertung")
    ap.add_argument("command", nargs="?", choices=["all", "figures"], default="all")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    res = run() if args.command == "all" else _read_json(OUT_JSON)
    draw(res)
    draw(res, compact=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

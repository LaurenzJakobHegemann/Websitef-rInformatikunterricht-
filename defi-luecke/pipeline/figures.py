"""Evaluation figures of one region for the written report (SPEC section 8).

Reads the processed outputs in ``data/processed/<region>/`` and writes PNG (200 dpi) and SVG
with German labels to ``figures/``, 16 cm wide and in the design of the project (brand.py).
Every figure is skipped with a German message when its input is missing.

Assumed format of ``cell_coverage`` (the contract only says "distance per cell and scenario"):
long format with ``cell_id``, ``population``, ``scenario`` and an effective-distance column
(``effective_distance_m``, ``distance_m``, ``dist_m`` or ``nearest_distance_m``), or wide format
with one column ``<prefix>_<scenario>`` per scenario (prefix as above, or ``dist``).
Distance = straight line x current detour factor; missing/NaN = no AED reachable.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from pipeline import brand
from pipeline.config import PROJECT_ROOT, Params, RegionConfig

SCENARIO_LABELS = {
    "all": "Tag: alle öffentlichen Defis",
    "night_optimistic": "Nacht, optimistisch: auch Außengeräte ohne Zeitangabe",
    "night_strict": "Nacht, sicher: nur mit Angabe „rund um die Uhr“",
}
SCENARIO_COLORS = dict(zip(SCENARIO_LABELS, brand.NEAR, strict=False))
DISTANCE_COLUMNS = ("effective_distance_m", "distance_m", "dist_m", "nearest_distance_m")
DETOUR_FACTORS = [1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6]
DEFAULT_RADIUS = 300
CLASSES = (0.2, 0.4, 0.6, 0.8)  # upper limits of the colour classes, as on the district web page

CSV_HEADERS_DE = {
    "level": "Ebene",
    "id": "Gemeindeschlüssel",
    "name": "Name",
    "radius_m": "Radius (m)",
    "scenario": "Szenario",
    "population": "Einwohner (Zensus 2022)",
    "covered_population": "Versorgte Einwohner",
    "coverage_rate": "Abdeckungsquote",
    "mean_distance_m": "Mittlere Distanz (m)",
    "median_distance_m": "Mediane Distanz (m)",
    "aeds_in_area": "AEDs im Gebiet",
    "aeds_per_10k": "AEDs je 10.000 Einwohner",
    "share_aeds_missing_info": "Anteil AEDs ohne Zugangsangabe",
    "share_access_unknown": "Anteil AEDs mit unbekanntem Zugang",
}


def _skip(name: str, reason: str) -> list[Path]:
    print(f"Info: Grafik '{name}' übersprungen: {reason}")
    return []


def _save(fig, fig_dir: Path, name: str) -> list[Path]:
    fig_dir.mkdir(parents=True, exist_ok=True)
    paths = [fig_dir / f"{name}.{ext}" for ext in ("png", "svg")]
    for path in paths:
        fig.savefig(path, dpi=200, bbox_inches="tight")
    return paths


def _read_csv(path: Path) -> pd.DataFrame | None:
    return pd.read_csv(path, dtype={"id": str}) if path.is_file() else None


def _main_radius(radii: Iterable[float], wanted: int | None = None) -> float:
    """Radius named in the headline: ``wanted``, else 300 m, else the middle one."""
    radii = sorted(radii)
    for r in (wanted, DEFAULT_RADIUS):
        if r in radii:
            return r
    return radii[len(radii) // 2]


def _bare(ax, side: str) -> None:
    """Bars with a number on each of them need no value axis and no grid."""
    ax.grid(False)
    ax.spines["left" if side == "y" else "bottom"].set_visible(False)
    ax.set_yticks([]) if side == "y" else ax.set_xticks([])
    ax.tick_params(length=0)


def scenario_bars(ax, radii: list[float], shares: dict[str, list[float]]) -> None:
    """Share of people reached per radius, one bar per scenario."""
    width = 0.87 / len(shares)
    for i, (name, values) in enumerate(shares.items()):
        x = np.arange(len(radii)) + (i - (len(shares) - 1) / 2) * width
        label, color = SCENARIO_LABELS[name], SCENARIO_COLORS[name]
        bars = ax.bar(x, values, width - 0.02, label=label, color=color)
        ax.bar_label(bars, [brand.percent(v) for v in values], padding=2, fontsize=8.5)
    _bare(ax, "y")
    ax.set_xticks(range(len(radii)), [f"bis {int(r)} m" for r in radii])
    ax.legend(loc="upper left", borderaxespad=0, handlelength=1.1)


# ------------------------------------------------------------------ figures


def fig_histogram(processed: Path, fig_dir: Path, source: str = "") -> list[Path]:
    name = "a_verteilung_abdeckung_gemeinden"
    df = _read_csv(processed / "metrics_municipality.csv")
    if df is None:
        return _skip(name, "metrics_municipality.csv fehlt")
    df = df[(df["scenario"] == "all") & df["coverage_rate"].notna()]
    radii = sorted(df["radius_m"].unique())
    if not radii:
        return _skip(name, "keine Daten für Szenario 'all'")
    rows = -(-len(radii) // 2)
    fig, axes = brand.page_figure(0.6 + 1.6 * rows, rows, 2, squeeze=False, sharey=True)
    labels = ["0 %", "bis 20", "bis 40", "bis 60", "bis 80", "bis 100 %"]
    for ax, r in zip(axes.flat, radii, strict=False):
        rate = df.loc[df["radius_m"] == r, "coverage_rate"]
        group = np.where(rate <= 0, 0, np.digitize(rate, CLASSES, right=True) + 1)
        count = np.bincount(group, minlength=len(labels))
        bars = ax.bar(
            labels, count, 0.8, color=[brand.ORANGE] + [brand.NEAR[2]] * len(CLASSES + (1,))
        )
        ax.bar_label(bars, padding=2)
        ax.set_title(f"Umkreis {int(r)} m", fontsize=9.5)
        _bare(ax, "y")
        ax.tick_params(axis="x", labelsize=8.5)
    axes[0, 0].set_ylim(0, 1.2 * max(p.get_height() for ax in axes.flat for p in ax.patches))
    for ax in list(axes.flat)[len(radii) :]:
        ax.axis("off")
    for ax in axes[-1]:
        ax.set_xlabel("Anteil der Menschen mit Defi im Umkreis")
    fig.supylabel("Zahl der Gemeinden", size=9.5, color=brand.MUTED)
    rate = df.loc[df["radius_m"] == radii[-1], "coverage_rate"]
    brand.headline(
        fig,
        f"Selbst bei {int(radii[-1])} m Umkreis hat in {(rate <= 0).sum()} von {len(rate)} "
        "Gemeinden niemand einen eingetragenen Defi in Reichweite",
        "Gemeinden nach dem Anteil ihrer Menschen, die tagsüber einen Defi im Umkreis haben",
        source,
    )
    return _save(fig, fig_dir, name)


def fig_density(
    processed: Path, fig_dir: Path, gpkg: Path, radius_m: int | None = None, source: str = ""
) -> list[Path]:
    name = "b_abdeckung_vs_bevoelkerungsdichte"
    df = _read_csv(processed / "metrics_municipality.csv")
    if df is None:
        return _skip(name, "metrics_municipality.csv fehlt")
    if not Path(gpkg).is_file():
        return _skip(name, f"{Path(gpkg).name} fehlt (Fläche der Gemeinden)")
    import geopandas as gpd

    munis = gpd.read_file(gpkg, layer="municipalities")[["ags", "area_km2"]]
    munis["ags"] = munis["ags"].astype(str)
    df = df[df["scenario"] == "all"]
    if df.empty:
        return _skip(name, "keine Daten für Szenario 'all'")
    radius = _main_radius(df["radius_m"].unique(), radius_m)
    sub = df[df["radius_m"] == radius].merge(munis, left_on="id", right_on="ags", how="inner")
    sub = sub[(sub["area_km2"] > 0) & (sub["population"] > 0)]
    if sub.empty:
        return _skip(name, "keine Gemeinden mit Fläche und Einwohnern")
    sub = sub.assign(density=sub["population"] / sub["area_km2"], none=sub["coverage_rate"] <= 0)
    fig, ax = brand.page_figure(3.4)
    for none, color, label in (
        (False, brand.BLUE, "mit eingetragenem Defi in der Nähe"),
        (True, brand.ORANGE, "niemand im Umkreis eines Defis"),
    ):
        t = sub[sub["none"] == none]
        size = 14 + 110 * t["population"] / sub["population"].max()
        ax.scatter(
            t["density"],
            t["coverage_rate"],
            s=size,
            color=color,
            edgecolor=brand.WHITE,
            lw=0.6,
            label=f"{label} ({len(t)})",
            clip_on=False,
            zorder=3,
        )
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(lambda v, _: brand.number(v))
    ax.set_xlabel("Einwohner je km² (logarithmisch); Punktgröße = Einwohnerzahl der Gemeinde")
    ax.set_ylabel(f"Menschen mit Defi in {int(radius)} m")
    brand.percent_axis(ax)
    ax.set_ylim(0, 1)
    big = sub.loc[sub["population"].idxmax()]
    ax.annotate(
        f"{big['name']}: {brand.number(big['population'])} Menschen,\n"
        f"davon {brand.percent(big['coverage_rate'])} mit Defi in der Nähe",
        (big["density"], big["coverage_rate"]),
        (0.99, 0.9),
        textcoords="axes fraction",
        arrowprops={"arrowstyle": "-", "color": brand.MUTED, "linewidth": 0.8, "relpos": (0.9, 0)},
        ha="right",
        va="top",
        linespacing=0.95,
    )
    middle = sub.groupby("none")["density"].median()
    message = "Abdeckung und Bevölkerungsdichte der Gemeinden"
    if len(middle) == 2:
        word = "dünner" if middle[True] < middle[False] else "dichter"
        message = (
            f"Gemeinden ohne erreichbaren Defi sind meist {word} besiedelt: im Mittel "
            f"{brand.number(middle[True])} statt {brand.number(middle[False])} Menschen je km²"
        )
    subtitle = "Jeder Punkt ist eine Gemeinde (Tag, Mittel = Median)."
    brand.headline(fig, message, subtitle, source, legend_of=ax)
    return _save(fig, fig_dir, name)


def fig_scenarios(processed: Path, fig_dir: Path, source: str = "") -> list[Path]:
    name = "c_szenarien_tag_nacht"
    df = _read_csv(processed / "metrics_district.csv")
    if df is None:
        return _skip(name, "metrics_district.csv fehlt")
    t = df.pivot_table(index="scenario", columns="radius_m", values="coverage_rate")
    t = t.loc[[s for s in SCENARIO_LABELS if s in t.index]]
    if t.empty:
        return _skip(name, "keine Szenariodaten")
    fig, ax = brand.page_figure(3.1)
    scenario_bars(ax, list(t.columns), {s: list(row) for s, row in t.iterrows()})
    main = _main_radius(t.columns)
    message = "Abdeckung am Tag und in der Nacht"
    if "night_strict" in t.index:
        message = (
            f"Nachts haben nur {brand.percent(t.loc['night_strict', main])} der Menschen im Kreis "
            f"sicher einen Defi im Umkreis von {int(main)} m"
        )
    subtitle = "Anteil der Menschen, in deren Umkreis ein Defi eingetragen ist"
    brand.headline(fig, message, subtitle, source)
    return _save(fig, fig_dir, name)


def read_cell_coverage(processed: Path) -> pd.DataFrame | None:
    """Read cell_coverage (parquet or csv) and normalise it to long format."""
    path = None
    for ext in ("parquet", "csv"):
        if (processed / f"cell_coverage.{ext}").is_file():
            path = processed / f"cell_coverage.{ext}"
            break
    if path is None:
        return None
    df = pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
    return normalize_cell_coverage(df)


def normalize_cell_coverage(df: pd.DataFrame) -> pd.DataFrame:
    """Return columns cell_id, population, scenario, distance_m."""
    if "scenario" in df.columns:
        col = next((c for c in DISTANCE_COLUMNS if c in df.columns), None)
        if col is None:
            raise ValueError("cell_coverage: keine Distanzspalte gefunden")
        out = df.rename(columns={col: "distance_m"})
    else:
        parts = []
        for c in df.columns:
            for prefix in (*DISTANCE_COLUMNS, "dist"):
                if c.startswith(prefix + "_") and c[len(prefix) + 1 :] in SCENARIO_LABELS:
                    parts.append((c, c[len(prefix) + 1 :]))
                    break
        if not parts:
            raise ValueError(
                "cell_coverage: weder Spalte 'scenario' noch Distanzspalten je Szenario"
            )
        frames = [
            df[["cell_id", "population", c]].rename(columns={c: "distance_m"}).assign(scenario=s)
            for c, s in parts
        ]
        out = pd.concat(frames, ignore_index=True)
    return out[["cell_id", "population", "scenario", "distance_m"]]


def coverage_rate_from_distances(
    cells: pd.DataFrame, radius_m: float, factor_ratio: float = 1.0
) -> float:
    """Population share with (distance x factor_ratio) <= radius. NaN distance = uncovered."""
    total = cells["population"].sum()
    if total <= 0:
        return float("nan")
    eff = cells["distance_m"].to_numpy(dtype=float) * factor_ratio
    covered = cells["population"].to_numpy()[np.nan_to_num(eff, nan=np.inf) <= radius_m]
    return float(covered.sum() / total)


def fig_sensitivity(
    processed: Path, fig_dir: Path, current_factor: float, source: str = ""
) -> list[Path]:
    name = "d_sensitivitaet_radius_umwegfaktor"
    metrics = _read_csv(processed / "metrics_district.csv")
    if metrics is None:
        return _skip(name, "metrics_district.csv fehlt")
    cells = None
    try:
        cells = read_cell_coverage(processed)
    except ValueError as exc:
        print(f"Info: {exc}")
    m = metrics[metrics["scenario"] == "all"].sort_values("radius_m")
    if m.empty:
        return _skip(name, "keine Daten für Szenario 'all'")
    fig, (ax1, ax2) = brand.page_figure(3.2, 1, 2, sharey=True)
    ax1.plot(m["radius_m"], m["coverage_rate"], color=brand.BLUE, lw=2, marker="o", ms=6)
    for r, rate in zip(m["radius_m"], m["coverage_rate"], strict=True):
        ax1.annotate(
            brand.percent(rate), (r, rate), (-3, 6), textcoords="offset points", ha="right"
        )
    ax1.set_title(f"Radius (Umwegfaktor {brand.number(current_factor, 1)})", fontsize=9.5)
    ax1.set_xlabel("Radius in m")
    ax1.set_ylabel("Menschen mit Defi im Umkreis")
    ax1.set_xlim(0, m["radius_m"].max() * 1.06)
    brand.percent_axis(ax1)
    top = m["coverage_rate"].max()
    message = "So stark hängt die Abdeckung vom Radius ab"
    if cells is None or cells[cells["scenario"] == "all"].empty:
        ax2.text(0.5, 0.5, "cell_coverage fehlt", ha="center", transform=ax2.transAxes)
        ax2.axis("off")
        print("Info: Umwegfaktor-Panel in Grafik d ohne cell_coverage leer.")
    else:
        sub = cells[cells["scenario"] == "all"]
        rates = {
            r: [coverage_rate_from_distances(sub, r, f / current_factor) for f in DETOUR_FACTORS]
            for r in m["radius_m"]
        }
        shades = brand.NEAR if len(rates) <= len(brand.NEAR) else (brand.BLUE,) * len(rates)
        for color, (r, values) in zip(shades, rates.items(), strict=False):
            ax2.plot(DETOUR_FACTORS, values, color=color, lw=2)
            ax2.text(1.62, values[-1], f"{int(r)} m", va="center")
        ax2.axvline(current_factor, color=brand.NAVY, lw=1, ls=(0, (4, 3)))
        ax2.annotate(
            "unsere\nAnnahme",
            (current_factor, 1),
            (4, -2),
            xycoords=("data", "axes fraction"),
            textcoords="offset points",
            va="top",
            linespacing=0.95,
        )
        ax2.set_title("Umwegfaktor (eine Linie je Radius)", fontsize=9.5)
        ax2.set_xlabel("Umwegfaktor")
        ax2.set_xlim(1, 1.75)
        ax2.xaxis.set_major_formatter(lambda v, _: brand.number(v, 1))
        ax2.set_xticks([1, 1.2, 1.4, 1.6])
        top = max(map(max, rates.values()))
        by_radius = m["coverage_rate"].max() - m["coverage_rate"].min()
        by_factor = np.ptp(rates[_main_radius(rates)])
        first, second = "Radius", "Umwegfaktor"
        if by_factor > by_radius:
            first, second = second, first
        message = f"Der {first} verändert das Ergebnis stärker als der {second}"
    ax1.set_ylim(0, 1.1 * top)
    brand.headline(
        fig, message, "Anteil der Menschen im Kreis mit eingetragenem Defi im Umkreis (Tag)", source
    )
    return _save(fig, fig_dir, name)


def fig_optimizer(processed: Path, fig_dir: Path, source: str = "") -> list[Path]:
    name = "e_optimierer_abdeckungskurve"
    frames = {}
    for variant in ("A", "B"):
        df = _read_csv(processed / f"optimize_{variant}_district.csv")
        if df is not None:
            if "scenario" in df.columns:
                df = df[df["scenario"] == "all"]
            frames[variant] = df
    if not frames:
        return _skip(name, "optimize_A_district.csv / optimize_B_district.csv fehlen")
    today = _read_csv(processed / "metrics_district.csv")
    if today is not None:
        today = today[today["scenario"] == "all"].set_index("radius_m")["coverage_rate"]
    radii = sorted(set().union(*[set(d["radius_m"]) for d in frames.values()]))
    cols = min(2, len(radii))
    rows = -(-len(radii) // cols)
    fig, axes = brand.page_figure(0.7 + 1.7 * rows, rows, cols, squeeze=False)
    style = {
        "A": (brand.BLUE, "Mitte bewohnter Zellen"),
        "B": (brand.NEAR[2], "echte Orte aus OpenStreetMap"),
    }
    curves: dict[tuple[str, float], tuple[list[float], list[float]]] = {}
    for ax, r in zip(axes.flat, radii, strict=False):
        for variant, df in frames.items():
            sub = df[df["radius_m"] == r].sort_values("rank")
            if sub.empty:
                continue
            start = [] if today is None or r not in today.index else [(0, today[r])]
            points = start + list(zip(sub["rank"], sub["cumulative_rate"], strict=True))
            x, y = (list(v) for v in zip(*points, strict=True))
            curves[variant, r] = x, y
            color, label = style[variant]
            ax.plot(x, y, color=color, lw=2, label=label)
        ends = sorted(((x[-1], y[-1]) for (_, q), (x, y) in curves.items() if q == r), reverse=True)
        for (x, y), va in zip(ends, ("bottom", "top"), strict=False):  # upper line, lower line
            ax.annotate(
                brand.percent(y, 0),
                (x, y),
                (4, 0),
                textcoords="offset points",
                va=va if len(ends) > 1 else "center",
                fontsize=8.5,
            )
        ax.set_title(f"Umkreis {int(r)} m", fontsize=9.5)
        ax.set_xlim(0, 1.12 * ends[0][0])
        ax.set_ylim(0, 1.12 * ends[0][1])
        ax.locator_params(axis="x", integer=True)
        brand.percent_axis(ax)
    for ax in list(axes.flat)[len(radii) :]:
        ax.axis("off")
    for ax in axes[-1]:
        ax.set_xlabel("Zahl der neuen Defis")
    fig.supylabel("Menschen mit Defi im Umkreis", size=9.5, color=brand.MUTED)
    main = _main_radius(radii)
    x, y = curves[next(v for v, r in curves if r == main), main]
    k = min(10, len(x) - 1)
    brand.headline(
        fig,
        f"{x[k]} gut gewählte neue Defis würden die Abdeckung im Kreis von "
        f"{brand.number(100 * y[0], 1)} auf {brand.percent(y[k])} heben ({int(main)} m)",
        "Anteil der Menschen mit Defi im Umkreis (Tag). Mögliche Standorte:",
        source,
        legend_of=axes[0, 0],
    )
    return _save(fig, fig_dir, name)


def fig_validation(processed: Path, fig_dir: Path, source: str = "") -> list[Path]:
    name = "f_validierung_recall_precision"
    results = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(processed.glob("validation_*.json"))
    ]
    if not results:
        return _skip(name, "keine validation_<gebiet>.json vorhanden (keine Erhebung)")
    fig, ax = brand.page_figure(0.9 + 0.8 * len(results))
    ypos = np.arange(len(results))
    for key, label, color, off in (
        ("recall", "vor Ort gefunden und in OSM eingetragen (Recall)", brand.BLUE, -0.15),
        ("precision", "in OSM eingetragen und vor Ort bestätigt (Precision)", brand.NEAR[2], 0.15),
    ):
        for y, res in zip(ypos + off, results, strict=True):
            d = res.get(key) or {}
            if d.get("value") is None:
                continue
            ax.plot([d["ci_low"], d["ci_high"]], [y, y], color=color, lw=2, label=label)
            ax.plot(d["value"], y, "o", color=color, ms=7, clip_on=False, zorder=3)
            ax.annotate(
                brand.percent(d["value"], 0),
                (d["value"], y),
                (0, 6),
                textcoords="offset points",
                ha="center",
            )
            label = None
    ax.set_yticks(ypos, [r.get("area", "?") for r in results], color=brand.NAVY)
    ax.set(xlim=(0, 1), ylim=(len(results) - 0.4, -0.6))
    ax.tick_params(axis="y", length=0)
    ax.grid(False, axis="y")
    brand.percent_axis(ax, "x")
    level = brand.percent(results[0].get("confidence_level", 0.95), 0)
    brand.headline(
        fig,
        "So vollständig und verlässlich ist OpenStreetMap laut eigener Erhebung",
        f"Anteile mit Wilson-Intervall ({level})",
        source,
        legend_of=ax,
    )
    return _save(fig, fig_dir, name)


def _free_point(area, things) -> tuple[float, float]:
    """Point in ``area`` with the most room to its edge and to ``things`` (for a label)."""
    import shapely

    flat = np.array([0.3, 1])  # a label is wide, so distances in x count less
    area, things = (shapely.transform(v, lambda xy: xy * flat) for v in (area, things))
    x0, y0, x1, y1 = area.bounds
    grid = np.meshgrid(np.linspace(x0, x1, 40), np.linspace(y0, y1, 40))
    points = shapely.points(*(v.ravel() for v in grid))
    room = np.fmin(shapely.distance(points, area.boundary), shapely.distance(points, things))
    best = points[np.where(shapely.contains(area, points), room, -1).argmax()]
    return best.x / flat[0], best.y


def fig_map(processed: Path, fig_dir: Path, gpkg: Path, source: str = "") -> list[Path]:
    """Map of the municipalities without background tiles, with the existing devices."""
    df = _read_csv(processed / "metrics_municipality.csv")
    if df is None:
        return _skip("karte_abdeckung", "metrics_municipality.csv fehlt")
    if not Path(gpkg).is_file():
        return _skip("karte_abdeckung", f"{Path(gpkg).name} fehlt (Gemeindegrenzen)")
    import geopandas as gpd
    from matplotlib.patches import Rectangle
    from matplotlib.patheffects import withStroke

    df = df[df["scenario"] == "all"]
    if df.empty:
        return _skip("karte_abdeckung", "keine Daten für Szenario 'all'")
    radius = _main_radius(df["radius_m"].unique())
    munis = gpd.read_file(gpkg, layer="municipalities")[["ags", "geometry"]]
    munis["ags"] = munis["ags"].astype(str)
    df = df.loc[df["radius_m"] == radius, ["id", "name", "population", "coverage_rate"]]
    g = munis.merge(df, left_on="ags", right_on="id", how="left")
    aeds = gpd.read_file(gpkg, layer="aeds")
    for flag in ("is_public", "in_coverage"):
        if flag in aeds:
            aeds = aeds[aeds[flag].astype(bool)]

    fig, (ax, key) = brand.page_figure(5.2, 1, 2, width_ratios=(4.5, 1.8))
    rate = g["coverage_rate"].to_numpy(dtype=float)
    none = rate <= 0
    cls = np.digitize(rate, CLASSES, right=True)
    edge = {"edgecolor": brand.WHITE, "linewidth": 0.6}
    dots = {"edgecolor": brand.WHITE, "hatch": "....", "linewidth": 0.6}  # for grey print
    g.plot(ax=ax, color=brand.NO_DATA, **edge)
    legend = [(brand.COVERAGE[0], dots, "niemand", none)]
    low = 0
    for i, color in enumerate(brand.COVERAGE):
        high = 100 if i == len(CLASSES) else round(100 * CLASSES[i])
        label = f"bis {high} %" if i == 0 else f"{low} bis {high} %"
        legend.append((color, edge, label, ~none & (cls == i)))
        low = high
    for color, look, _, part in legend:
        if part.any():
            g[part].plot(ax=ax, color=color, **look)
    ax.scatter(
        aeds.geometry.x,
        aeds.geometry.y,
        s=20,
        color=brand.NAVY,
        edgecolor=brand.WHITE,
        lw=0.8,
        zorder=4,
    )
    ax.set_axis_off()
    halo = [withStroke(linewidth=2.5, foreground=brand.WHITE)]
    for town in g.nlargest(2, "population").itertuples():
        place = _free_point(town.geometry, aeds.geometry.union_all())
        look = {"ha": "center", "va": "center", "fontsize": 8.5, "zorder": 5}
        ax.text(*place, town.name, weight="bold", path_effects=halo, **look)
    x0, y0, x1, y1 = g.total_bounds
    ax.set(xlim=(x0 - 1500, x1 + 1500), ylim=(y0 - 1500, y1 + 1500))
    ax.plot([x1 - 10_000, x1], [y0, y0], color=brand.NAVY, lw=1.5, solid_capstyle="butt")
    ax.text(x1 - 5_000, y0 + 500, "10 km", ha="center", va="bottom", fontsize=8.5)

    key.set(xlim=(0, 1), ylim=(0, 10))
    key.set_axis_off()
    head = f"Menschen mit Defi\nin {int(radius)} m"
    key.text(0, 8.9, head, va="bottom", weight="bold", linespacing=0.95)
    for row, (color, look, label, part) in enumerate(reversed(legend)):
        y = 8.2 - 0.62 * row
        key.add_patch(Rectangle((0, y), 0.17, 0.42, facecolor=color, **look))
        key.text(0.24, y + 0.2, f"{label} ({part.sum()} Gemeinden)", va="center", fontsize=9)
    key.plot(0.085, 3.9, "o", color=brand.NAVY, ms=5)
    inside = int(aeds["in_region"].sum()) if "in_region" in aeds else len(aeds)
    key.text(0.24, 3.9, f"eingetragener Defi\n({inside} im Gebiet)", va="center", fontsize=9)
    brand.headline(
        fig,
        f"In {none.sum()} von {len(g)} Gemeinden wohnt niemand im Umkreis ({int(radius)} m) eines "
        "eingetragenen Defis",
        "Anteil der Menschen je Gemeinde (Tag)",
        source,
    )
    return _save(fig, fig_dir, f"karte_abdeckung_{int(radius)}m")


def write_municipality_csv(processed: Path, fig_dir: Path) -> list[Path]:
    src = processed / "metrics_municipality.csv"
    if not src.is_file():
        return _skip("kennzahlen_gemeinden.csv", "metrics_municipality.csv fehlt")
    df = pd.read_csv(src, dtype={"id": str})
    df = df.rename(columns=CSV_HEADERS_DE)
    fig_dir.mkdir(parents=True, exist_ok=True)
    out = fig_dir / "kennzahlen_gemeinden.csv"
    df.to_csv(out, index=False, sep=";", decimal=",", encoding="utf-8-sig")
    return [out]


# --------------------------------------------------------------------- run


def make_all(
    processed: Path | str,
    gpkg: Path | str,
    detour_factor: float,
    fig_dir: Path | str | None = None,
    stand: str | None = None,
) -> list[Path]:
    """Create all figures. ``stand``: date of the data (YYYY-MM-DD) for the source line."""
    processed, gpkg = Path(processed), Path(gpkg)
    fig_dir = Path(fig_dir) if fig_dir else processed / "figures"
    source = brand.source_line(detour_factor, stand)
    brand.use_print_style()
    written: list[Path] = []
    for func in (
        lambda: fig_histogram(processed, fig_dir, source),
        lambda: fig_density(processed, fig_dir, gpkg, source=source),
        lambda: fig_scenarios(processed, fig_dir, source),
        lambda: fig_sensitivity(processed, fig_dir, detour_factor, source),
        lambda: fig_optimizer(processed, fig_dir, source),
        lambda: fig_validation(processed, fig_dir, source),
        lambda: fig_map(processed, fig_dir, gpkg, source),
        lambda: write_municipality_csv(processed, fig_dir),
    ):
        written += func()
    print(f"{len(written)} Dateien in {fig_dir} geschrieben.")
    return written


def run(region_cfg: RegionConfig, params: Params) -> Any:
    return make_all(
        PROJECT_ROOT / "data" / "processed" / region_cfg.key,
        PROJECT_ROOT / "data" / "interim" / f"{region_cfg.key}.gpkg",
        float(params.coverage.get("detour_factor", 1.3)),
        stand=params.osm.get("snapshot_date"),
    )

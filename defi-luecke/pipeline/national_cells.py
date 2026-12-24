"""Compact export of the populated 100 m cells for the web map (one JSON file per district).

Germany has 3.1 million populated cells, too many for one GeoJSON. Each district file stores the
cells grouped into 1 km blocks (EPSG:3035); every per-cell value is one byte, packed as base64::

    {
      "ags": "07231", "n": 6474, "step_m": 25,
      "blocks": [bx, by, count, bx, by, count, …],  # 1 km index = floor(coordinate / 1000)
      "cell": "…",     # position in the block: row * 10 + column (row from south, column from west)
      "pop": "…",      # inhabitants, 255 = see pop_big
      "pop_big": {"17": 312},                       # cell number (file order) -> inhabitants
      "d": {"all": "…", "night_strict": "…"}        # code c: distance ≤ c * step_m; 255 = farther
    }

Cells are listed block by block in the order of ``blocks``. Distance codes are rounded up, so
"distance ≤ radius" stays exact for every radius that is a multiple of ``step_m``.
"""

from __future__ import annotations

import base64
from typing import Any

import numpy as np

STEP_M = 25
FAR = 255  # farther than 254 * STEP_M or no AED at all
CELL_SCENARIOS = ("all", "night_strict")


def _b64(a: np.ndarray) -> str:
    return base64.b64encode(a.astype(np.uint8).tobytes()).decode("ascii")


def _unb64(s: str) -> np.ndarray:
    return np.frombuffer(base64.b64decode(s), dtype=np.uint8)


def distance_codes(d: np.ndarray) -> np.ndarray:
    """Distance in m -> code (rounded up to STEP_M); 255 for "farther" and infinity."""
    with np.errstate(invalid="ignore"):
        code = np.ceil(np.where(np.isfinite(d), d, np.inf) / STEP_M - 1e-9)
    return np.where(code > FAR - 1, FAR, np.maximum(code, 0)).astype(np.uint8)


def encode_cells(
    ags: str, x: np.ndarray, y: np.ndarray, pop: np.ndarray, dist: dict[str, np.ndarray]
) -> dict[str, Any]:
    """Cells of one district (x, y = cell centres in EPSG:3035) -> JSON-ready dict."""
    bx, by = x // 1000, y // 1000
    pos = (y % 1000) // 100 * 10 + (x % 1000) // 100
    order = np.lexsort((pos, bx, by))
    bx, by, pos, p = bx[order], by[order], pos[order], pop[order]
    key = by.astype(np.int64) * 100_000 + bx
    _, first, count = np.unique(key, return_index=True, return_counts=True)
    blocks = np.column_stack([bx[first], by[first], count]).ravel()
    big = np.flatnonzero(p >= 255)
    return {
        "ags": ags,
        "n": int(len(p)),
        "step_m": STEP_M,
        "blocks": blocks.astype(int).tolist(),
        "cell": _b64(pos),
        "pop": _b64(np.minimum(p, 255)),
        "pop_big": {str(int(i)): int(p[i]) for i in big},
        "d": {s: _b64(distance_codes(dist[s][order])) for s in CELL_SCENARIOS if s in dist},
    }


def decode_cells(data: dict[str, Any]) -> dict[str, np.ndarray]:
    """Inverse of :func:`encode_cells` (tests, evaluation). Distances are upper bounds."""
    blocks = np.array(data["blocks"], dtype=np.int64).reshape(-1, 3)
    bx = np.repeat(blocks[:, 0], blocks[:, 2])
    by = np.repeat(blocks[:, 1], blocks[:, 2])
    pos = _unb64(data["cell"]).astype(np.int64)
    pop = _unb64(data["pop"]).astype(np.int64).copy()
    for i, v in data["pop_big"].items():
        pop[int(i)] = v
    out = {
        "x": bx * 1000 + pos % 10 * 100 + 50,
        "y": by * 1000 + pos // 10 * 100 + 50,
        "pop": pop,
    }
    for s, code in data["d"].items():
        c = _unb64(code).astype(float)
        out[f"d_{s}"] = np.where(c == FAR, np.inf, c * data["step_m"])
    return out

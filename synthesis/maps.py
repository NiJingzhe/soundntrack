import json

import numpy as np
from scipy.integrate import cumulative_trapezoid

from .locate import locate, trackdata
from .render import draw, sample
from .sync import timedata


def split_distances(row, raw):
    lap, car, _ = timedata(row, raw)
    _, stats = locate(row, raw)
    t, _, v = car[:3]
    dist = cumulative_trapezoid(v / 3.6, t, initial=0) * stats["scale"]
    dist -= np.interp(0, t, dist)
    return stats["origin_m"] + np.interp(
        np.cumsum([lap["duration_sector_1"], lap["duration_sector_2"]]), t, dist
    )


def geometry(rows, raw):
    row = rows[-1]
    data, xy, axis, _markers = trackdata(row, raw)
    angle = np.deg2rad(data["rotation"])
    rot = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]])
    edges = np.median([split_distances(r, raw) for r in rows], axis=0)
    u = np.array([c["length"] / 10 for c in data["corners"] if not c.get("letter")])
    assert np.all(np.diff(u) > 0) and 0 < u[0] < u[-1] < axis[-1]
    # Fixed spatial sampling avoids encoding the speed of the reference car.
    bins = np.linspace(0, axis[-1], round(axis[-1] / 4) + 1)
    curve = sample(axis, xy, bins) @ rot
    curve[-1] = curve[0]
    return {
        "xy_m": curve.round(2).tolist(),
        "length_m": round(float(axis[-1]), 2),
        "splits_m": edges.round(2).tolist(),
        "markers_m": u.round(2).tolist(),
        "sector": [int(np.searchsorted(edges, r) + 1) for r in u],
    }


def build_maps(sources, raw, out):
    (out / "maps").mkdir(exist_ok=True, parents=True)
    (out / "geometry").mkdir(exist_ok=True, parents=True)
    result = {}
    for track in sorted({r["track"] for r in sources}):
        rows = [r for r in sources if r["track"] == track]
        key = rows[0]["id"].split("-")[0]
        g = geometry(rows, raw)
        result[track] = g
        draw(g, out / "maps" / f"{key}.png")
        (out / "geometry" / f"{key}.json").write_text(json.dumps(g))
    return result

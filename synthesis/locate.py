"""Rigid map registration and lap-relative time of passing a numbered marker."""

import json

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.spatial import cKDTree

from .sync import timedata


def sample(axis, values, s):
    return np.stack([np.interp(s, axis, v) for v in values.T], axis=-1)


def trackdata(row, raw):
    data = json.loads((raw / "maps" / (row["id"] + ".json")).read_text())
    xy = np.c_[data["x"], data["y"]] / 10
    turns = [c for c in data["corners"] if not c.get("letter")]
    markers = np.array([[c["trackPosition"]["x"], c["trackPosition"]["y"]] for c in turns]) / 10
    assert [c["number"] for c in turns] == list(range(1, len(turns) + 1))
    axis = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    return data, xy, axis, markers


def register(pos, xy, axis):
    grid = sample(axis, xy, np.arange(0, axis[-1], 0.5))
    tree = cKDTree(grid)
    # Iterative closest point with a rigid transform only
    p = pos.copy()
    for _ in range(32):
        dist, idx = tree.query(p)
        mask = dist < max(8, np.percentile(dist, 95))
        a, b = p[mask], grid[idx[mask]]
        u, _, vh = np.linalg.svd((a - a.mean(0)).T @ (b - b.mean(0)))
        rot = u @ vh
        assert np.linalg.det(rot) > 0
        p = (p - a.mean(0)) @ rot + b.mean(0)
    d, i = tree.query(p)
    return p, i * 0.5, d


def locate(row, raw):
    lap, car, pos = timedata(row, raw)
    data, xy, axis, markers = trackdata(row, raw)
    t, _, v = car[:3]
    dur = lap["lap_duration"]
    tc = pos[0]
    p, s, err = register(pos[1:].T / 10, xy, axis)
    # Match speed-integrated progress with observed position. Handle start/finish wrap and crossings.
    acc = cumulative_trapezoid(v / 3.6, t, initial=0)
    acc -= np.interp(0, t, acc)
    D = np.interp(dur, t, acc)
    L = axis[-1]
    acc *= L / D
    pred = np.interp(tc, t, acc)
    s += np.round((pred - s) / L) * L
    ok = (abs(s - pred) < 80) & (err < 16)
    # Estimate relative position vs car clock, allowing an unknown spatial origin
    offsets = np.arange(-0.65, 0.651, 0.01)
    sel = ok & (tc > 0.5) & (tc < dur - 0.5)
    residual = s[sel] - np.interp(tc[sel] + offsets[:, None], t, acc)
    mad = np.median(abs(residual - np.median(residual, axis=1)[:, None]), axis=1)
    lag = offsets[mad.argmin()]
    ref = np.median(s[sel] - np.interp(tc[sel] + lag, t, acc))
    # Project each marker onto the actual lap, with progress gate at bridges and lap boundary
    progress = np.array([c["length"] / 10 for c in data["corners"] if not c.get("letter")])
    out = []
    for m, u in zip(markers, progress):
        a, b = p[:-1], p[1:]
        frac = np.clip(
            np.sum((m - a) * (b - a), axis=1) / np.maximum(np.sum((b - a) ** 2, axis=1), 1e-6), 0, 1
        )
        delta = np.linalg.norm(a + (b - a) * frac[:, None] - m, axis=1)
        center = tc[:-1] + np.diff(tc) * frac + lag
        delta[abs(np.interp(center, t, acc) + ref - u) > 110] = np.inf
        j = delta.argmin()
        stamp = center[j]
        out.append([stamp, delta[j], np.interp(stamp, t, acc) + ref - u, tc[j + 1] - tc[j]])
    return np.array(out), dict(
        lag_s=round(float(lag), 3),
        origin_m=round(float(ref), 2),
        mad_m=round(float(min(mad)), 2),
        reg_p90_m=round(float(np.percentile(err, 90)), 2),
        scale=round(float(L / D), 5),
    )

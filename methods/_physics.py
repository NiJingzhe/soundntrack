"""Estimate corner speed profiles from untimed track geometry and regress them from sound."""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from sklearn.ensemble import ExtraTreesRegressor

from soundntrack.dataset import Prediction

from ._features import features


def speed_profiles(g):
    # A rough forward/backward racing model in SI. No lap times or timed samples.
    xy = np.array(g["xy_m"])[:-1]
    ds = g["length_m"] / len(xy)
    xy = gaussian_filter1d(xy, 10 / ds, axis=0, mode="wrap")
    a = np.roll(xy, -1, axis=0) - np.roll(xy, 1, axis=0)
    heading = np.arctan2(a[:, 1], a[:, 0])
    curvature = abs(np.angle(np.exp(1j * (np.roll(heading, -1) - np.roll(heading, 1))))) / (2 * ds)
    # v^2 / R <= mechanical grip + aerodynamic grip
    cap = np.minimum(92.0, np.sqrt(16 / np.maximum(curvature - 0.004, 1e-5)))
    v = cap.copy()
    for _ in range(3):
        for i in reversed(range(len(v))):
            nxt = v[(i + 1) % len(v)]
            v[i] = min(v[i], np.sqrt(nxt**2 + 2 * ds * (21 + 0.004 * nxt**2)))
        for i in range(len(v)):
            prev = v[i - 1]
            v[i] = min(v[i], np.sqrt(prev**2 + 2 * ds * 13 * (1 - (prev / 94) ** 2)))
    t = np.r_[0, np.cumsum(ds / v)]
    centers = np.interp(g["markers_m"], np.arange(len(t)) * ds, t)
    return np.interp((centers[:, None] + np.linspace(-3, 3, 31)) % t[-1], t, np.r_[v, v[0]])


def describe(v):
    return np.c_[v, v - v.mean(axis=1, keepdims=True), 5 * np.diff(v, axis=1)]


def descriptor(query):
    return query.cached.descriptors if query.cached else features(query.audio)[0]


class ProfileModel:
    protocol = "unseen"

    def __init__(self, trees=220, seed=12, jobs=3):
        self.model = ExtraTreesRegressor(
            n_estimators=trees, max_features=0.25, random_state=seed, n_jobs=jobs
        )
        self.maps = {}

    def read_map(self, query):
        raise NotImplementedError

    def profile(self, query):
        if query.cached:
            return query.cached.sectors, query.cached.profiles
        if query.image not in self.maps:
            geom = self.read_map(query)
            self.maps[query.image] = (geom["sector"], speed_profiles(geom))
        return self.maps[query.image]

    def fit(self, train):
        x = np.stack([descriptor(e.query) for e in train])
        y = np.stack([self.profile(e.query)[1][e.turn - 1] for e in train])
        self.model.fit(x, y)

    def predict(self, query):
        sectors, profiles = self.profile(query)
        v = self.model.predict(descriptor(query)[None])
        d = ((describe(v) - describe(profiles)) ** 2).mean(1)
        turns = (np.argsort(d)[:3] + 1).tolist()
        return Prediction(sectors[turns[0] - 1], turns)

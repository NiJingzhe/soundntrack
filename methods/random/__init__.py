"""Uniform sampling without replacement over visible turn numbers."""

import random

from soundntrack.dataset import Prediction

from ..png.pixels import trace


class Method:
    protocol = "unseen"

    def __init__(self, seed=12):
        self.rng = random.Random(seed)

    def fit(self, train):
        pass

    def predict(self, query):
        sectors = query.cached.sectors if query.cached else trace(query.image)["sector"]
        turns = self.rng.sample(range(1, len(sectors) + 1), min(3, len(sectors)))
        return Prediction(sectors[turns[0] - 1], turns)

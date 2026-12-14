"""Uniform sampling without replacement over visible turn numbers."""

import hashlib
import random

from soundntrack.dataset import Prediction

from ..png.pixels import trace


class Method:
    protocol = "unseen"

    def __init__(self, seed=12):
        self.seed = seed

    def fit(self, train):
        pass

    def predict(self, query):
        sectors = query.cached.sectors if query.cached else trace(query.image)["sector"]
        from .._features import features

        x = query.cached.descriptors if query.cached else features(query.audio)[0]
        rng = random.Random(f"{self.seed}-{hashlib.sha256(x.tobytes()).hexdigest()}")
        return Prediction.from_scores([rng.random() * 1e-5 for _ in sectors])

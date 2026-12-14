"""Rank same-circuit labeled templates from an earlier season."""

import numpy as np

from soundntrack.dataset import Prediction

from .._features import features
from ..png.pixels import trace


def template(query):
    return query.cached.retrieval if query.cached else features(query.audio)[1]


class Method:
    protocol = "reference"

    def fit(self, train):
        self.templates = np.stack([template(e.query) for e in train])
        self.turns = [e.turn for e in train]

    def predict(self, query):
        sim = self.templates @ template(query)
        # Several reference laps may contain the same turn.
        sectors = query.cached.sectors if query.cached else trace(query.image)["sector"]
        scores = np.full(len(sectors), sim.min() - 0.05)
        np.maximum.at(scores, np.array(self.turns) - 1, sim)
        return Prediction.from_scores(10 * scores)

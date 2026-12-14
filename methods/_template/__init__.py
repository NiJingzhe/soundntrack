"""Copy to methods/my_method/__init__.py. Replace the fixed guess with your model."""

from soundntrack.dataset import Example, Prediction, Query

from ..png.pixels import trace


class Method:
    protocol = "unseen"
    uses_geometry = False

    def __init__(self, turn=1):
        self.turn = turn

    def fit(self, train: list[Example]) -> None:
        # Optional training. Each Example has query, turn and sector.
        pass

    def predict(self, query: Query) -> Prediction:
        # Read query.image and query.audio here. A multimodal model can use query.prompt.
        n = len(query.cached.sectors if query.cached else trace(query.image)["sector"])
        return Prediction.from_scores([int(t == self.turn) for t in range(1, n + 1)])

"""Copy to methods/my_method/__init__.py. Replace the fixed guess with your model."""

from soundntrack.dataset import Example, Prediction, Query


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
        return Prediction(sector=1, turns=[self.turn])

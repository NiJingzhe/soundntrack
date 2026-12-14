"""Infer geometry directly from the benchmark PNG."""

from .._physics import ProfileModel
from .pixels import trace


class Method(ProfileModel):
    def read_map(self, query):
        return trace(query.image)

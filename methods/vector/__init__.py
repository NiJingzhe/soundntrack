"""Ablation using the untimed map geometry."""

import json

from .._physics import ProfileModel


class Method(ProfileModel):
    uses_geometry = True

    def read_map(self, query):
        return json.loads(query.geometry.read_text(encoding="utf-8"))

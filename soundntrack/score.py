"""Strict set matching prevents score inflation through skipped questions."""

import numpy as np


def score(data, predictions, ids):
    q, key = data.questions, data.answers
    if (
        not ids
        or len(set(ids)) != len(ids)
        or any(
            not isinstance(p, dict)
            or set(p) != {"id", "sector", "turns"}
            or not isinstance(p["id"], str)
            for p in predictions
        )
    ):
        raise ValueError("Expected nonempty split and predictions of {id, sector, turns}")
    if len(predictions) != len(ids) or {p["id"] for p in predictions} != set(ids):
        raise ValueError("Expected exactly one prediction for each selected question")
    rows = {}
    for p in predictions:
        ident = p["id"]
        image = q[ident]["image"]
        turns = p["turns"]
        sector = p["sector"]
        n = len(data.sectors[image])
        if (
            type(sector) is not int
            or sector not in (1, 2, 3)
            or type(turns) is not list
            or not 1 <= len(turns) <= 3
            or any(type(t) is not int or not 1 <= t <= n for t in turns)
            or len(set(turns)) != len(turns)
        ):
            raise ValueError(f"Invalid sector or turn list for {ident}")
        a = key[ident]
        exact = turns[0] == a["turn"]
        right = sector == a["sector"]
        rows.setdefault(image, []).append(
            [exact, a["turn"] in turns, right, exact and right, abs(turns[0] - a["turn"]) <= 1]
        )

    def means(vals):
        return dict(
            zip(
                ["top1", "top3", "sector", "joint", "within_one"],
                np.mean(vals, axis=0).round(6).tolist(),
            )
        )

    return dict(
        n=len(ids),
        **means(np.concatenate(list(rows.values()))),
        macro_top1=round(float(np.mean([np.mean(np.array(r)[:, 0]) for r in rows.values()])), 6),
        per_circuit={k: dict(n=len(v), **means(v)) for k, v in sorted(rows.items())},
    )

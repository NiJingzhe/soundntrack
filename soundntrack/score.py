"""Scoring is the only stage that sees both predictions and answers."""

import math

import numpy as np


def validate(probs, n):
    if (
        type(probs) is not list
        or len(probs) != n
        or any(type(x) not in (int, float) or not 0 <= x <= 1 for x in probs)
        or abs(math.fsum(probs) - 1) > 1e-6
    ):
        raise ValueError(f"Expected {n} probabilities in [0,1] summing to 1, ordered T1 to T{n}")
    return np.asarray(probs, dtype=float) / math.fsum(probs)


def rank(probs):
    return (np.argsort(-np.asarray(probs), kind="stable")[:3] + 1).tolist()


def score(data, predictions, ids):
    if not ids or len(set(ids)) != len(ids) or not predictions:
        raise ValueError("Expected nonempty predictions and unique selected IDs")
    if any(not isinstance(p, dict) or type(p.get("id")) is not str for p in predictions):
        raise ValueError("Each prediction must include a string id")
    if len(predictions) != len(ids) or {p["id"] for p in predictions} != set(ids):
        raise ValueError("Expected exactly one prediction for each selected question")
    legacy = "turns" in predictions[0]
    if legacy and data.probabilities_required:
        raise ValueError("This dataset requires a full probability vector")
    fields = {"id", "turns", "sector"} if legacy else {"id", "probabilities"}
    names = ["top1", "top3", "sector", "joint", "within_one"]
    if not legacy:
        names.extend(["nll", "brier", "sector_marginal"])
    rows, years = {}, {}
    for p in predictions:
        ident = p["id"]
        if set(p) != fields:
            raise ValueError(f"Unexpected or mixed prediction schema for {ident}")
        image = data.questions[ident]["image"]
        sectors = data.sectors[image]
        a = data.answers[ident]
        extra = []
        if legacy:
            turns, sector = p["turns"], p["sector"]
            if (
                type(sector) is not int
                or sector not in (1, 2, 3)
                or type(turns) is not list
                or not 1 <= len(turns) <= 3
                or any(type(t) is not int or not 1 <= t <= len(sectors) for t in turns)
                or len(set(turns)) != len(turns)
            ):
                raise ValueError(f"Invalid sector or turn list for {ident}")
        else:
            probs = validate(p["probabilities"], len(sectors))
            turns = rank(probs)
            sector = sectors[turns[0] - 1]
            mass = np.bincount(sectors, weights=probs, minlength=4)
            target = a["turn"] - 1
            nll = -math.log(max(probs[target], 1e-15))
            probs[target] -= 1
            extra = [nll, probs @ probs, int(mass.argmax()) == a["sector"]]
        exact = turns[0] == a["turn"]
        right = sector == a["sector"]
        row = [
            exact,
            a["turn"] in turns,
            right,
            exact and right,
            abs(turns[0] - a["turn"]) <= 1,
            *extra,
        ]
        rows.setdefault(image, []).append(row)
        years.setdefault(str(data.years[ident]), []).append(row)

    def means(vals):
        return dict(n=len(vals), **dict(zip(names, np.mean(vals, axis=0).round(6).tolist())))

    return dict(
        **means(np.concatenate(list(rows.values()))),
        macro_top1=round(float(np.mean([np.mean(np.array(r)[:, 0]) for r in rows.values()])), 6),
        per_circuit={k: means(v) for k, v in sorted(rows.items())},
        per_year={k: means(v) for k, v in sorted(years.items())},
    )

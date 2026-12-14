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


def evaluate_turn(probabilities, sectors, answer):
    """Shared by the local scorer and each standalone Harbor verifier."""
    probs = validate(probabilities, len(sectors))
    turns = rank(probs)
    sector = sectors[turns[0] - 1]
    mass = np.bincount(sectors, weights=probs, minlength=4)
    target = answer["turn"] - 1
    nll = -math.log(max(probs[target], 1e-15))
    probs[target] -= 1
    exact = turns[0] == answer["turn"]
    right = sector == answer["sector"]
    return dict(
        top1=exact,
        top3=answer["turn"] in turns,
        sector=right,
        joint=exact and right,
        within_one=abs(turns[0] - answer["turn"]) <= 1,
        nll=nll,
        brier=float(probs @ probs),
        sector_marginal=int(mass.argmax()) == answer["sector"],
    )


def score(data, predictions, ids):
    if not ids or len(set(ids)) != len(ids) or not predictions:
        raise ValueError("Expected nonempty predictions and unique selected IDs")
    if any(not isinstance(p, dict) or type(p.get("id")) is not str for p in predictions):
        raise ValueError("Each prediction must include a string id")
    if len(predictions) != len(ids) or {p["id"] for p in predictions} != set(ids):
        raise ValueError("Expected exactly one prediction for each selected question")
    rows, years = {}, {}
    for p in predictions:
        ident = p["id"]
        if set(p) != {"id", "probabilities"}:
            raise ValueError(f"Expected id and probabilities for {ident}")
        image = data.questions[ident]["image"]
        metrics = evaluate_turn(p["probabilities"], data.sectors[image], data.answers[ident])
        row = list(metrics.values())
        rows.setdefault(image, []).append(row)
        years.setdefault(str(data.years[ident]), []).append(row)

    def means(vals):
        return dict(n=len(vals), **dict(zip(metrics, np.mean(vals, axis=0).round(6).tolist())))

    return dict(
        **means(np.concatenate(list(rows.values()))),
        macro_top1=round(float(np.mean([np.mean(np.array(r)[:, 0]) for r in rows.values()])), 6),
        per_circuit={k: means(v) for k, v in sorted(rows.items())},
        per_year={k: means(v) for k, v in sorted(years.items())},
    )

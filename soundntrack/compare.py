"""Paired differences with a circuit-level bootstrap for repeated observations."""

from collections import defaultdict

import numpy as np

from .score import evaluate_turn, score

METRICS = ("top1", "top3", "sector")


def compare(data, first, second, ids):
    """Compare two complete sets of predictions, in any order, on the same IDs."""
    outcomes = []
    for rows in (first, second):
        score(data, rows, ids)  # Enforce the same strict ID and probability contract.
        values = {}
        for row in rows:
            ident = row["id"]
            sectors = data.sectors[data.questions[ident]["image"]]
            result = evaluate_turn(row["probabilities"], sectors, data.answers[ident])
            values[ident] = [int(result[k]) for k in METRICS]
        outcomes.append(np.array([values[i] for i in ids]))

    diff = outcomes[1] - outcomes[0]
    groups = defaultdict(list)
    for j, ident in enumerate(ids):
        groups[data.questions[ident]["image"]].append(j)
    clusters = [groups[key] for key in sorted(groups)]
    counts = np.array([len(ix) for ix in clusters])
    totals = np.array([diff[ix].sum(axis=0) for ix in clusters])
    # Keep all questions on a sampled circuit together. Give each clip equal weight.
    rng = np.random.default_rng(653279)
    samples = rng.integers(len(clusters), size=(20_000, len(clusters)))
    estimates = totals[samples].sum(axis=1) / counts[samples].sum(axis=1, keepdims=True)
    bounds = np.quantile(estimates * 100, [0.025, 0.975], axis=0)
    result = dict(n=len(ids), circuits=len(clusters), resamples=len(samples), seed=653279)
    for j, metric in enumerate(METRICS):
        result[metric] = dict(
            first=int(outcomes[0][:, j].sum()),
            second=int(outcomes[1][:, j].sum()),
            gained=int((diff[:, j] == 1).sum()),
            lost=int((diff[:, j] == -1).sum()),
            delta_pp=round(float(diff[:, j].mean() * 100), 4),
            ci95_pp=bounds[:, j].round(4).tolist() if len(clusters) > 1 else None,
        )
    return result

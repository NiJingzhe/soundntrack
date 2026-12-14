"""Select a reproducible, non-uniform subset of verified candidate windows."""

from collections import defaultdict

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def select(rows, count, seed=412, max_driver=35, min_track=6):
    """Keep every candidate driver and team. Never partition a clip across splits."""
    rng = np.random.default_rng(seed)
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        p = row["provenance"]
        for name in ("key", "code", "team", "video", "year"):
            groups[name, p[name]].append(i)
        groups["turn", p["key"], row["answer"]["turn"]].append(i)
    costs = list(rng.normal(size=len(rows)))
    constraints = []

    def bound(ids, lo, hi, extra=None):
        constraints.append(({**dict.fromkeys(ids, 1), **(extra or {})}, lo, hi))

    bound(range(len(rows)), count, count)
    for group, ids in groups.items():
        kind, key = group[:2]
        if kind == "code":
            bound(ids, min(2, len({rows[i]["provenance"]["video"] for i in ids})), max_driver)
        if kind == "team":
            bound(ids, 1, count)
        if kind == "year":
            bound(ids, int(count * 0.12), int(count * 0.43))
        if kind == "video":
            ordered = sorted(ids, key=lambda i: rows[i]["provenance"]["clip_start_s"])
            for j, i in enumerate(ordered):
                end = rows[i]["provenance"]["clip_end_s"]
                overlapping = [
                    u for u in ordered[j:] if rows[u]["provenance"]["clip_start_s"] < end
                ]
                if len(overlapping) > 1:
                    bound(overlapping, 0, 1)
        if kind == "key":
            bound(ids, min_track, count)
            absent, frequent = [], []
            for g, turns in groups.items():
                if g[:2] != ("turn", key):
                    continue
                absent.append(len(costs))
                costs.append(0)
                bound(turns, 0, len(turns), {absent[-1]: len(turns)})
                if len(turns) >= 3:
                    frequent.append(len(costs))
                    costs.append(0)
                    bound(turns, 0, len(turns), {frequent[-1]: -3})
            bound(absent, 1, len(absent))
            bound(frequent, 1, len(frequent))
    rr, cc, weights = zip(
        *[(j, i, w) for j, (terms, _, _) in enumerate(constraints) for i, w in terms.items()]
    )
    A = coo_matrix((weights, (rr, cc)), shape=(len(constraints), len(costs)))
    _, lo, hi = zip(*constraints)
    res = milp(costs, integrality=1, bounds=Bounds(0, 1), constraints=LinearConstraint(A, lo, hi))
    if not res.success:
        raise ValueError(f"Insufficient diverse, non-overlapping windows. {res.message}")
    return [row for row, x in zip(rows, res.x) if x > 0.5]

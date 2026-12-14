"""Split centrally, give a method only its training labels, then score centrally."""

import json
from importlib import import_module
from pathlib import Path

import numpy as np

from .dataset import Prediction, write
from .score import rank, score


def available():
    root = Path(__file__).resolve().parents[1] / "methods"
    return sorted(
        p.name
        for p in root.iterdir()
        if not p.name.startswith("_") and p.name.isidentifier() and (p / "__init__.py").is_file()
    )


def folds(data, protocol, reference_year, test_year):
    if protocol == "unseen":
        if len(data.maps) < 2:
            raise ValueError("Unseen circuit evaluation requires two or more tracks")
        for im in data.maps:
            yield (
                [i for i, q in data.questions.items() if q["image"] != im],
                [i for i, q in data.questions.items() if q["image"] == im],
            )
    elif protocol == "reference":
        if reference_year >= test_year:
            raise ValueError("Reference year must precede test year")
        for im in data.maps:
            src = [i for i in data.ids(reference_year) if data.questions[i]["image"] == im]
            dst = [i for i in data.ids(test_year) if data.questions[i]["image"] == im]
            if dst:
                yield src, dst
    else:
        raise ValueError(f"Unsupported protocol {protocol!r}")


def controls(data, rows, stats):
    ids = [r["id"] for r in rows]
    counts = np.array([len(data.sectors[data.questions[i]["image"]]) for i in ids])
    stats["uniform_top1"] = round(float((1 / counts).mean()), 6)
    stats["uniform_top3"] = round(float(np.minimum(3 / counts, 1).mean()), 6)
    # Permute assignments only within the same circuit and year.
    groups = {}
    for j, i in enumerate(ids):
        groups.setdefault((data.questions[i]["image"], data.years[i]), []).append(j)
    rng = np.random.default_rng(131)
    guess = np.array([rank(r["probabilities"])[0] for r in rows])
    truth = np.array([data.answers[i]["turn"] for i in ids])
    indices = np.arange(len(rows))
    null = []
    for _ in range(2000):
        for group in groups.values():
            indices[group] = rng.permutation(group)
        null.append(np.mean(guess[indices] == truth))
    stats["shuffled_top1"] = round(float(np.mean(null)), 6)
    by_track = [v["top1"] for v in stats["per_circuit"].values()]
    resampled = rng.choice(by_track, size=(10000, len(by_track)), replace=True).mean(axis=1)
    stats["macro_bootstrap_95"] = np.quantile(resampled, [0.025, 0.975]).round(5).tolist()


def evaluate(data, name, out, params, reference_year=2023, test_year=2024):
    if name not in available():
        raise ValueError(f"No such method {name}. Available: {available()}")
    cls = import_module(f"methods.{name}").Method
    protocol = cls.protocol
    vector = getattr(cls, "uses_geometry", False)
    ids = data.ids(test_year if protocol == "reference" else None)
    rows = []
    missing = []
    for train, test in folds(data, protocol, reference_year, test_year):
        if protocol == "reference" and not train:
            missing.append(data.questions[test[0]]["image"])
            for i in test:
                n = len(data.sectors[data.questions[i]["image"]])
                rows.append(dict(id=i, probabilities=[1 / n] * n))
            continue
        method = cls(**params)
        method.fit([data.example(i, vector) for i in train])
        for i in test:
            pred = method.predict(data.query(i, vector))
            if not isinstance(pred, Prediction):
                raise TypeError("predict must return soundntrack.dataset.Prediction")
            rows.append(dict(id=i, probabilities=list(pred.probabilities)))
    stats = score(data, rows, ids)
    controls(data, rows, stats)
    base = out / name
    base.mkdir(parents=True, exist_ok=True)
    write(base / "predictions.jsonl", rows)
    config = dict(
        method=name,
        params=params,
        protocol=protocol,
        uses_geometry=vector,
        input_mode="features" if data.cached else "media",
        data=data.root.as_posix(),
    )
    if protocol == "reference":
        config.update(reference_year=reference_year, test_year=test_year, uniform_fallback=missing)
    for filename, value in [("config", config), ("metrics", stats)]:
        (base / f"{filename}.json").write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    print(
        f"{name:12} {protocol:10} n={len(ids):4}  top1={stats['top1']:.2%}  top3={stats['top3']:.2%}  sector={stats['sector']:.2%}  NLL={stats['nll']:.3f}  Brier={stats['brier']:.3f}  -> {base}"
    )
    return stats

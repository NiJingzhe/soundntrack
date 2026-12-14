"""Static local quiz. This page contains solutions and is not a model input."""

import json
from pathlib import Path

import numpy as np
import soundfile as sf

from .dataset import read


def preview(dataset):
    ROOT = dataset.root
    local = ROOT / "private/pairs.jsonl"
    data = read(local if local.is_file() else dataset.pairs_path)
    # Give listeners a clear example of a braking zone to begin with.
    data.sort(
        key=lambda q: not (q["provenance"]["source_id"] == "39-2024" and q["answer"]["turn"] == 1)
    )
    for r in data:
        r.pop("prompt")
        r["sectors"] = dataset.sectors[r["image"]]
        x, _ = sf.read(ROOT / r["audio"])
        peak = np.sqrt(np.mean(x.reshape(120, -1) ** 2, axis=1))
        r["peaks"] = np.rint(peak / max(peak) * 100).astype(int).tolist()
    template = Path(__file__).with_name("preview.template.html").read_text(encoding="utf-8")
    (ROOT / "demo.html").write_text(
        template.replace("/*QUIZ*/", json.dumps(data).replace("</", "<\\/")), encoding="utf-8"
    )

    print((ROOT / "demo.html").resolve())

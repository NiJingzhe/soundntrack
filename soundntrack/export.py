"""Export only per-recording descriptors, map-based candidate profiles and labels."""

import json
import shutil

import numpy as np

from methods._features import features
from methods._physics import speed_profiles
from methods.png.pixels import trace

from .dataset import write


def export(data, out):
    if data.cached:
        raise ValueError("export needs a full WAV/PNG dataset")
    out.mkdir(parents=True, exist_ok=True)
    if (data.root / "protocol.json").is_file():
        shutil.copyfile(data.root / "protocol.json", out / "protocol.json")
    ids = data.ids()
    audio = [features(data.query(i).audio) for i in ids]
    np.savez_compressed(
        out / "features.npz",
        ids=ids,
        descriptors=np.stack([a[0] for a in audio]),
        retrieval=np.stack([a[1] for a in audio]),
    )
    maps = {}
    for image in data.maps:
        png = trace(data.root / image)
        vector = json.loads(data.geometry(image).read_text(encoding="utf-8"))
        maps[image] = dict(
            sector=vector["sector"],
            png_sector=png["sector"],
            png=speed_profiles(png).tolist(),
            vector=speed_profiles(vector).tolist(),
        )
    (out / "profiles.json").write_text(json.dumps(maps, indent=2) + "\n", encoding="utf-8")
    write(
        out / "labels.jsonl",
        [
            dict(**data.answers[i], year=data.years[i], circuit=data.questions[i]["image"])
            for i in ids
        ],
    )
    print(f"Exported features for {len(ids)} real samples in {out}")

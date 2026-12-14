"""Offline checks for a finished dataset. Deep mode also needs the raw lap cache."""

import hashlib
import json
from collections import Counter

import numpy as np
import soundfile as sf

from .dataset import index, read


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify(data):
    if data.cached:
        require(
            np.isfinite(data.descriptors).all() and np.isfinite(data.retrieval).all(),
            "Nonfinite features",
        )
        for i in data.ids():
            for vector in (False, True):
                x = data.query(i, vector).cached
                a = data.answers[i]
                require(
                    x.profiles.shape == (len(x.sectors), 31)
                    and np.isfinite(x.profiles).all()
                    and x.sectors[a["turn"] - 1] == a["sector"],
                    f"Bad map profile {i}",
                )
        print(
            f"PASS: {len(data.ids())} real recording features, {len(data.maps)} maps, {dict(Counter(data.years.values()))}"
        )
        return
    from methods.png.pixels import trace

    root = data.root
    grouped = json.loads((root / "splits/by_circuit.json").read_text(encoding="utf-8"))
    expected = {im: [i for i, q in data.questions.items() if q["image"] == im] for im in data.maps}
    require(grouped == expected, "Invalid by_circuit split")
    pairs = index(data.pairs_path)
    require(pairs.keys() == data.questions.keys(), "Wrong pair IDs")
    for image in data.maps:
        png = trace(root / image)
        geom = json.loads(data.geometry(image).read_text(encoding="utf-8"))
        require(len(png["sector"]) == len(geom["sector"]), f"Marker count differs for {image}")
        require(
            abs(png["length_m"] / geom["length_m"] - 1) < 0.015,
            f"Check map scale or route for {image}",
        )
        for i in grouped[image]:
            a = data.answers[i]
            require(png["sector"][a["turn"] - 1] == a["sector"], f"Wrong map sector for {i}")
    clips = set()
    for ident, q in data.questions.items():
        a = data.answers[ident]
        p = pairs[ident]
        require(
            p["answer"] == dict(sector=a["sector"], turn=a["turn"])
            and all(p[k] == q[k] for k in q)
            and data.years[ident] == p["provenance"]["year"],
            f"Inconsistent pair {ident}",
        )
        f = root / q["audio"]
        wav, sr = sf.read(f)
        require(
            sf.info(f).subtype == "PCM_16"
            and sr == 16000
            and wav.shape == (96000,)
            and 0.001 < np.std(wav)
            and np.max(abs(wav)) < 0.999,
            f"Check WAV {f}",
        )
        clips.add(hashlib.sha256(wav.tobytes()).hexdigest())
    require(len(clips) == len(pairs), "Duplicate waveform")
    print(
        f"PASS: {len(clips)} distinct 6s WAVs, {len(grouped)} maps, {dict(Counter(data.years.values()))}"
    )


def deep(data, sources, raw):
    from synthesis.locate import locate
    from synthesis.sync import SR, decode, run, timedata

    path = data.root / "private/pairs.jsonl"
    require(path.is_file(), "Deep verification needs a local build with raw timing and lap data.")
    pairs = read(path)
    require(
        {p["provenance"]["source_id"] for p in pairs} == {r["id"] for r in sources},
        "Select the original catalog and source IDs for this dataset",
    )
    for row in sources:
        lap, _, _ = timedata(row, raw)
        sync = run(row, raw)
        original = decode(sync["source"])
        turns, _ = locate(row, raw)
        bounds = np.cumsum([lap[f"duration_sector_{j}"] for j in range(1, 4)])
        for p in pairs:
            m = p["provenance"]
            if m["source_id"] != row["id"]:
                continue
            a = p["answer"]
            require(
                row["session"] == lap["session_key"] == m["session_key"]
                and m["lap_number"] == lap["lap_number"]
                and m["year"] == row["year"]
                and abs(m["center_lap_s"] - turns[a["turn"] - 1, 0]) < 0.0001
                and int(np.searchsorted(bounds, m["center_lap_s"]) + 1) == a["sector"]
                and abs(m["clip_start_s"] + 3 - m["center_lap_s"] - sync["offset"]) < 0.0001,
                f"Timing mismatch {p['id']}",
            )
            wav, _ = sf.read(data.root / p["audio"])
            off = round(SR * m["clip_start_s"])
            require(
                np.corrcoef(wav[160:-160], original[off + 160 : off + len(wav) - 160])[0, 1]
                > 0.99999,
                f"Source audio mismatch {p['id']}",
            )
    print(f"PASS: source waveforms and telemetry for {len(sources)} recordings")

"""Estimate source offset against the actual car's engine orders. No access to test audio during model training."""

import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import stft

SR = 16000
STEP = 0.02
ORDERS = (1, 1.5, 2, 3, 4, 4.5, 6, 9, 12)


def decode(path):
    pcm = subprocess.check_output(
        [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-vn",
            "-ar",
            str(SR),
            "-ac",
            "1",
            "-f",
            "f32le",
            "-",
        ]
    )
    return np.frombuffer(pcm, dtype="<f4")


def timedata(row, raw):
    path = raw / "timing" / row["id"]
    lap = json.loads((path / "lap.json").read_text())
    if (lap["lap_number"], lap["driver_number"], lap["session_key"]) != (
        row["lap"],
        row["number"],
        row["session"],
    ):
        raise ValueError(f"Cached lap mismatch for {row['id']}. Use a fresh --raw directory.")
    start = datetime.fromisoformat(lap["date_start"])

    def get(name, fields):
        data = json.loads((path / (name + ".json")).read_text())
        return np.array(
            sorted(
                [
                    [
                        (datetime.fromisoformat(d["date"]) - start).total_seconds(),
                        *[d[f] for f in fields],
                    ]
                    for d in data
                ]
            ),
            float,
        ).T

    car = get("car_data", ["rpm", "speed", "n_gear", "throttle", "brake"])
    pos = get("location", ["x", "y"])
    return lap, car, pos


def align(x, car, lap):
    if not 2.1 < len(x) / SR - lap["lap_duration"] < 180:
        raise ValueError("Supply one complete lap with 2.1 to 180 seconds of total padding")
    freq, _t, s = stft(x, SR, nperseg=1600, noverlap=1280, nfft=4096)
    spec = np.log(np.abs(s[:700]) + 1e-6)
    spec -= gaussian_filter1d(spec, 9, axis=0)
    spec = gaussian_filter1d(spec, 1.45, axis=0)
    spec -= np.median(spec, axis=1, keepdims=True)
    duration = lap["lap_duration"]
    tc, rpm = car[:2]
    ok = (tc > 0) & (tc < duration) & (rpm > 6000)
    tc, rpm = tc[ok], rpm[ok]
    delays = np.arange(0, int((len(x) / SR - duration) / STEP))
    ix = np.rint(tc / STEP).astype(int)[None, :] + delays[:, None]
    bands = []
    for order in ORDERS:
        bins = np.rint(order * rpm / 60 / freq[1]).astype(int)
        bands.append(spec[bins[None, :], ix])
    bands = np.stack(bands)
    scores = bands.mean(axis=2)
    # Strongest orders at the joint peak, accounting for different onboard mixes
    best = np.argmax(scores.mean(axis=0))
    weights = np.maximum(scores[:, best], 0) ** 2
    weights /= max(weights.sum(), 1e-10)
    curve = np.einsum("b,bdt->dt", weights, bands)

    def peak(s):
        i = s.argmax()
        other = s[abs(delays - i) * STEP > 1.0]
        return [
            round(i * STEP, 3),
            round(float(s[i]), 3),
            round(float((s[i] - other.mean()) / (other.std() + 1e-6)), 2),
            round(float(s[i] - other.max()), 3),
        ]

    result = peak(curve.mean(axis=1))
    sectors = np.cumsum([0] + [lap[f"duration_sector_{i}"] for i in (1, 2, 3)])
    parts = [
        peak(curve[:, (tc >= a) & (tc < b)].mean(axis=1)) for a, b in zip(sectors, sectors[1:])
    ]
    return dict(
        offset=result[0],
        peak=result[1],
        z=result[2],
        margin=result[3],
        sector_peaks=parts,
        order_strength=np.round(scores[:, best].astype(float), 3).tolist(),
    )


def run(row, raw):
    matches = [
        p
        for p in (raw / "audio").glob(row["id"] + ".*")
        if p.suffix.lower() in (".wav", ".webm", ".flac", ".m4a", ".opus", ".mp4")
    ]
    if len(matches) != 1:
        raise ValueError(
            f"Need one audio file for {row['id']} in {raw / 'audio'}, got {len(matches)}"
        )
    src = matches[0]
    out = raw / "sync"
    out.mkdir(exist_ok=True)
    dest = out / (row["id"] + ".json")
    inputs = [src, *sorted((raw / "timing" / row["id"]).glob("*.json")), Path(__file__)]
    key = hashlib.sha256(b"".join(p.read_bytes() for p in inputs)).hexdigest()
    if dest.exists():
        old = json.loads(dest.read_text())
        if old["hash"] == key:
            old["source"] = src.as_posix()
            return old
    lap, car, _pos = timedata(row, raw)
    x = decode(src)
    sync = align(x, car, lap)
    sync.update(hash=key, source=src.as_posix(), duration=len(x) / SR, lap=lap["lap_duration"])
    dest.write_text(json.dumps(sync, indent=2))
    return sync

"""Create paired inputs, private key and provenance."""

import hashlib
from collections import Counter

import numpy as np
import soundfile as sf

from soundntrack.dataset import PROBABILITY_PROMPT, manifests, write

from .locate import locate
from .maps import build_maps
from .speech import screen
from .sync import SR, decode, run, timedata

HALF = 3


def build(sources, raw, out):
    screen(sources, raw)
    maps = build_maps(sources, raw, out)
    for key in ["audio", "private", "splits"]:
        (out / key).mkdir(exist_ok=True)
    pairs = []
    rejected = []
    checks = []
    for row in sources:
        sid = row["id"]
        circuit = sid.split("-")[0]
        g = maps[row["track"]]
        sync = run(row, raw)
        x = decode(sync["source"])
        vad = np.load(raw / "vad" / (sync["hash"] + ".npy"))
        lap, car, _pos = timedata(row, raw)
        a, stats = locate(row, raw)
        drift = max(abs(b[0] - sync["offset"]) for b in sync["sector_peaks"])
        if not (drift <= 0.2 and sync["z"] >= 8 and sync["margin"] >= 0.2):
            raise ValueError(
                f"{sid}: weak sync peak or excessive sector drift. Check source lap and cuts."
            )
        if not (stats["reg_p90_m"] <= 8 and abs(stats["lag_s"]) <= 0.25):
            raise ValueError(f"{sid}: map registration failed. Check session, layout and timing.")
        assert len(a) == len(g["sector"]) and np.all(np.diff(a[:, 0]) > 0)
        bounds = np.cumsum([0] + [lap[f"duration_sector_{i}"] for i in range(1, 4)])
        assert abs(bounds[-1] - lap["lap_duration"]) < 0.01
        checks.append(
            dict(
                source_id=sid,
                lap=lap,
                offset_s=sync["offset"],
                peak_z=sync["z"],
                drift_s=round(float(drift), 3),
                sectors=sync["sector_peaks"],
                **stats,
            )
        )
        for i, (t, error, prog, gap) in enumerate(a):
            sec = int(np.searchsorted(bounds, t))
            crowd = min(abs(t - other) for j, other in enumerate(a[:, 0]) if j != i)
            start = round((sync["offset"] + t - HALF) * SR)
            stop = start + 2 * HALF * SR
            speech = float(max(vad[max(0, int(start / 512)) : int(stop / 512) + 1]))
            flags = {
                "lap_edge": t < HALF or t > bounds[-1] - HALF,
                "sector_boundary": min(abs(t - bounds)) < 0.65,
                "map_disagreement": g["sector"][i] != sec,
                "markers_too_close": crowd < 1.0,
                "speech": speech >= 0.5,
                "position_gap": gap > 0.75,
                "projection": error > 10 or abs(prog) > 18,
            }
            if any(flags.values()):
                rejected.append(
                    dict(source_id=sid, turn=i + 1, reasons=[k for k, v in flags.items() if v])
                )
                continue
            clip = x[start:stop].copy()
            assert len(clip) == 2 * HALF * SR and np.std(clip) > 0.001
            # Same gain rule and fades for every clip
            clip *= min(0.9 / np.max(abs(clip)), 0.12 / np.sqrt(np.mean(clip**2)))
            fade = np.linspace(0, 1, 160)
            clip[:160] *= fade
            clip[-160:] *= fade[::-1]
            ident = hashlib.sha256(clip.tobytes()).hexdigest()[:16]
            audio = f"audio/{ident}.wav"
            sf.write(out / audio, clip, SR, subtype="PCM_16")
            q = dict(id=ident, image=f"maps/{circuit}.png", audio=audio, prompt=PROBABILITY_PROMPT)
            label = dict(sector=sec, turn=i + 1)
            idx = abs(car[0] - t).argmin()
            provenance = dict(
                source_id=sid,
                track=row["track"],
                year=row["year"],
                driver=row["driver"],
                video=row.get("video", ""),
                clip_start_s=start / SR,
                clip_end_s=stop / SR,
                session_key=row["session"],
                lap_number=lap["lap_number"],
                lap_time_s=lap["lap_duration"],
                center_lap_s=round(t, 4),
                lap_start_utc=lap["date_start"],
                speed_kph=int(car[2, idx]),
                gear=int(car[3, idx]),
                rpm=int(car[1, idx]),
                vad_max=round(speech, 4),
                position_gap_s=round(gap, 3),
                map_residual_m=round(error, 2),
                integrated_residual_m=round(prog, 2),
                nearest_turn_s=round(crowd, 3),
            )
            pairs.append(dict(**q, answer=label, provenance=provenance))

    (out / "protocol.json").write_text(
        '{"version":2,"independent":true,"probabilities_required":true,"language":"en"}\n',
        encoding="utf-8",
    )
    manifests(out, pairs)
    write(out / "private/excluded.jsonl", rejected)
    write(out / "private/alignment.jsonl", checks)
    print(len(pairs), "accepted", Counter(q["provenance"]["year"] for q in pairs))
    print(len(rejected), "excluded")

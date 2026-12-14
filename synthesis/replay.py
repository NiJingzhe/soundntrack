"""Re-extract the published windows from the local original recordings."""

import argparse
import hashlib
import shutil
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import soundfile as sf

from soundntrack.dataset import Dataset, read

from .sync import SR, decode
from .windows import excerpt


def replay(data, roots, out=None):
    sources = defaultdict(list)
    for pair in read(data.pairs_path):
        sources[pair["provenance"]["video"]].append(pair)
    if out is not None:
        out.mkdir(parents=True, exist_ok=False)
        (out / "audio").mkdir()
    for video, rows in sources.items():
        code = parse_qs(urlparse(video).query)["v"][0]
        names = (code, rows[0]["provenance"]["source_id"])
        matches = [
            p
            for root in roots
            for name in names
            for p in root.glob(name + ".*")
            if p.suffix in (".webm", ".mp4", ".m4a", ".wav", ".flac", ".opus")
        ]
        if len(matches) != 1:
            raise ValueError(f"Expected one source file for {code}, found {matches}")
        pcm = decode(matches[0])
        for row in rows:
            p = row["provenance"]
            start = round(p["clip_start_s"] * SR)
            clip = excerpt(pcm, start)
            path = data.root / row["audio"]
            wav, sr = sf.read(path)
            corr = np.corrcoef(clip, wav)[0, 1]
            if (
                hashlib.sha256(clip.tobytes()).hexdigest()[:16] != row["id"]
                or sr != SR
                or not corr > 0.99999
            ):
                raise ValueError(f"Different source or decode at {video} + {p['clip_start_s']}s")
            if out is not None:
                sf.write(out / row["audio"], clip, SR, subtype="PCM_16")
                if path.read_bytes() != (out / row["audio"]).read_bytes():
                    raise ValueError(f"Different PCM encoding for {path}")
    if out is not None:
        for folder in ("maps", "geometry", "splits"):
            shutil.copytree(data.root / folder, out / folder)
        for file in ("questions.jsonl", "pairs.jsonl", "protocol.json"):
            shutil.copyfile(data.root / file, out / file)
    print(f"Verified {len(data.questions)} WAVs against {len(sources)} original recordings")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data/v2"))
    parser.add_argument("--audio", type=Path, nargs="+", required=True)
    parser.add_argument(
        "--out", type=Path, help="optional new directory for a byte-checked rebuild"
    )
    args = parser.parse_args()
    replay(Dataset(args.data), args.audio, args.out)

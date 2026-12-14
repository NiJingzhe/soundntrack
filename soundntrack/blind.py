"""Single-item process runner. Use a sandbox for an untrusted adapter."""

import json
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

from .dataset import PROBABILITY_PROMPT
from .score import score, validate


def blind(data, out, command, year=None, timeout=180):
    if data.cached or not command:
        raise ValueError("Supply a media dataset and an adapter command")
    ids = data.ids(year)
    secrets.SystemRandom().shuffle(ids)
    out = Path(out)
    out.mkdir(exist_ok=False, parents=True)
    rows = []
    with (out / "predictions.jsonl").open("x", encoding="utf-8") as log:
        for ident in ids:
            q = data.questions[ident]
            with tempfile.TemporaryDirectory() as tmp:
                for key, dest in (("image", "map.png"), ("audio", "clip.wav")):
                    shutil.copyfile(data.root / q[key], Path(tmp) / dest)
                result = subprocess.run(
                    command,
                    cwd=tmp,
                    input=PROBABILITY_PROMPT,
                    encoding="utf-8",
                    check=True,
                    capture_output=True,
                    timeout=timeout,
                )
            reply = json.loads(result.stdout)
            if not isinstance(reply, dict) or set(reply) != {"probabilities"}:
                raise ValueError(
                    "Adapter must return one JSON object containing only probabilities"
                )
            validate(reply["probabilities"], len(data.sectors[q["image"]]))
            row = dict(id=ident, **reply)
            log.write(json.dumps(row, allow_nan=False) + "\n")
            log.flush()
            rows.append(row)
    stats = score(data, rows, ids)
    (out / "metrics.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    return stats

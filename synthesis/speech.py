"""Cache Silero VAD probabilities for speech screening, 32 ms per frame."""

import hashlib

import numpy as np
import onnxruntime as ort
import requests

from .sync import SR, decode, run


def screen(sources, raw):
    model = raw / "silero.onnx"
    if not model.exists():
        r = requests.get(
            "https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx",
            timeout=60,
        )
        r.raise_for_status()
        model.write_bytes(r.content)
    assert (
        hashlib.sha256(model.read_bytes()).hexdigest()
        == "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31"
    )
    options = ort.SessionOptions()
    options.inter_op_num_threads = options.intra_op_num_threads = 1
    vad = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
    (raw / "vad").mkdir(exist_ok=True)
    for row in sources:
        r = run(row, raw)
        dest = raw / "vad" / (r["hash"] + ".npy")
        if not dest.exists():
            x = np.pad(decode(r["source"]), (64, 0))
            state = np.zeros((2, 1, 128), np.float32)
            scores = []
            for i in range(0, len(x) - 575, 512):
                val, state = vad.run(
                    None,
                    {"input": x[None, i : i + 576], "state": state, "sr": np.array(SR, np.int64)},
                )
                scores.append(val.item())
            np.save(dest, scores)
        vals = np.load(dest)
        a = int(r["offset"] / 0.032)
        b = int((r["offset"] + r["lap"]) / 0.032)
        print(
            row["id"],
            round(max(vals[a:b]), 3),
            round(sum(vals[a:b] > 0.5) * 0.032, 2),
            round(sum(vals[b:] > 0.5) * 0.032, 2),
        )

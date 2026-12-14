from functools import lru_cache

import numpy as np
import soundfile as sf
from scipy.ndimage import gaussian_filter1d
from scipy.signal import stft


@lru_cache(maxsize=4096)
def features(path):
    x, sr = sf.read(path)
    assert sr == 16000 and len(x) == 96000
    f, _, z = stft(x, sr, nperseg=1600, noverlap=1280, nfft=2048)
    y = np.log(abs(z[:960, :300]) + 1e-6)
    contrast = y - gaussian_filter1d(y, 6, axis=0)
    # Estimate relative pitch via a harmonic comb, allowing half orders
    rpm = np.arange(6000, 13601, 100)
    ix = np.rint(np.array([1, 1.5, 2, 3, 4, 4.5, 6, 9])[:, None] * rpm / 60 / f[1]).astype(int)
    sal = gaussian_filter1d(contrast[ix].mean(0), 1, axis=0)
    pitch = rpm[gaussian_filter1d(sal, 1, axis=1).argmax(0)]
    bands = np.array(
        [
            np.log(np.mean(np.exp(2 * y[(f[:960] >= a) & (f[:960] < b)]), axis=0) + 1e-14)
            for a, b in [
                (20, 95),
                (95, 150),
                (150, 210),
                (210, 300),
                (300, 410),
                (410, 540),
                (540, 660),
                (660, 800),
                (800, 1000),
                (1000, 1600),
                (1600, 3000),
                (3000, 7450),
            ]
        ]
    )
    pitch_features = np.stack(
        [pitch / 1000, sal.max(0), abs(np.diff(pitch, prepend=pitch[0])) / 1000]
    )
    details = np.vstack([bands, pitch_features])
    segments = details.reshape(len(details), 12, 25)
    feat = np.concatenate(
        [segments.mean(2), segments.std(2), segments.mean(2) - segments.mean((1, 2))[:, None]],
        axis=1,
    )
    # Retrieval with temporally centered spectra. Compress to 0.2s x ~31Hz cells.
    spec = y[:256].reshape(64, 4, 30, 10).mean((1, 3))
    spec -= spec.mean(axis=1, keepdims=True)
    return feat.ravel(), spec.ravel() / np.linalg.norm(spec)

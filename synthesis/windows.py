"""Check a candidate excerpt of onboard footage against the selected car's clock."""

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import stft

from .sync import ORDERS, SR, STEP


def refine(audio, times, rpm, offset, start, end):
    """Return the recording offset and per-sample engine evidence on a continuous shot.

    times and start/end use the same clock. The initial offset converts that clock
    into recording seconds. Never run this across a cut in a compilation.
    """
    left = max(0, int((start + offset - 0.6) * SR))
    right = min(len(audio), int((end + offset + 0.6) * SR))
    f, _, s = stft(audio[left:right], SR, nperseg=1600, noverlap=1280, nfft=4096)
    spec = np.log(np.abs(s[:700]) + 1e-6)
    spec -= gaussian_filter1d(spec, 9, axis=0)
    spec = gaussian_filter1d(spec, 1.45, axis=0)
    spec -= np.median(spec, axis=1, keepdims=True)
    sel = (times >= start) & (times <= end) & (rpm > 5000) & (rpm < 13600)
    t = times[sel]
    offsets = offset + np.arange(-20, 21) * STEP
    idx = np.rint((t + offsets[:, None] - left / SR) / STEP).astype(int)
    idx = idx.clip(0, spec.shape[1] - 1)
    bins = np.rint(np.outer(ORDERS, rpm[sel]) / 60 / f[1]).astype(int)
    order_scores = spec[bins[:, None, :], idx[None]].mean(0)
    if len(t) < 12:
        raise ValueError("Insufficient samples in shot")
    best = order_scores.mean(1).argmax()
    return float(offsets[best]), t, order_scores[best]


def excerpt(audio, start):
    """Cut six seconds of recorded PCM with a common gain rule and 10 ms fades."""
    clip = audio[start : start + 6 * SR].copy()
    if start < 0 or len(clip) != 6 * SR or np.std(clip) < 0.001:
        raise ValueError("Incomplete or silent excerpt")
    clip *= min(0.9 / np.max(abs(clip)), 0.12 / np.sqrt(np.mean(clip**2)))
    fade = np.linspace(0, 1, 160)
    clip[:160] *= fade
    clip[-160:] *= fade[::-1]
    return clip

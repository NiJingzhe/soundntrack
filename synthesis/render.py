"""Map and equivalent untimed shape file derived from the same circuit coordinates."""

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.spatial import cKDTree

COLORS = ["#0677bd", "#c54c12", "#0a886d"]
INK = "#152c44"
W, H = 1500, 960


def sample(axis, values, s):
    return np.stack([np.interp(s, axis, v) for v in values.T], axis=-1)


def label_positions(line, dots, tangents):
    tree = cKDTree(line)
    result = []
    phi = np.arange(36) * np.pi / 18
    directions = np.c_[np.cos(phi), np.sin(phi)]
    for point, tangent in zip(dots, tangents):
        best = (-1e8, None)
        for radius in [48, 58, 71, 86, 100]:
            pts = point + radius * directions
            distance = tree.query(pts)[0]
            others = cKDTree(result).query(pts)[0] if result else np.full(len(pts), 1e3)
            mid = tree.query((pts + point) / 2)[0]
            score = (
                np.minimum(distance, 51) * 0.5
                - abs(directions @ tangent) * 13
                - radius * 0.4
                + np.minimum(mid, 26) * 0.4
                + np.minimum(others, 86) * 0.1
                - np.maximum(36 - distance, 0) * 15
                - np.maximum(58 - others, 0) * 20
            )
            score[
                (pts[:, 0] < 30) | (pts[:, 0] > W - 30) | (pts[:, 1] < 115) | (pts[:, 1] > H - 32)
            ] = -1e6
            if max(score) > best[0]:
                best = (max(score), pts[score.argmax()])
        result.append(best[1])
    return np.array(result)


def draw(geom, path):
    curve = np.array(geom["xy_m"])
    L = geom["length_m"]
    s = np.linspace(0, L, len(curve))
    u = np.array(geom["markers_m"])
    zoom = min((W - 196) / np.ptp(curve[:, 0]), (H - 282) / np.ptp(curve[:, 1]))
    line = (curve - (curve.max(0) + curve.min(0)) / 2) * zoom + [W / 2, (H + 88) / 2]
    dots = sample(s, line, u)
    tang = sample(s, line, u + 8) - sample(s, line, u - 8)
    labels = label_positions(line, dots, tang / np.linalg.norm(tang, axis=1)[:, None])
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor="#f8fafc")
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, W), ylim=(0, H))
    ax.axis("off")
    edges = [0, *geom["splits_m"], L]
    ax.plot(*line.T, lw=16, color="white", zorder=0)
    for i, col in enumerate(COLORS):
        section = sample(s, line, np.linspace(edges[i], edges[i + 1], 1400))
        ax.plot(*section.T, lw=9, color=col, solid_capstyle="round", zorder=1)
        x = 68 + i * 154
        ax.plot([x, x + 38], [47, 47], lw=8, color=col, solid_capstyle="round")
        ax.text(x + 56, 47, "S" + str(i + 1), va="center", weight="bold", color=col, fontsize=18)
    for i, (pos, lbl) in enumerate(zip(dots, labels)):
        ax.plot(*np.stack([pos, lbl]).T, color=INK, lw=1.3, zorder=2)
        ax.scatter(*pos, color="white", s=44, zorder=3, edgecolor=INK, linewidth=1.6)
        ax.scatter(*lbl, color=INK, s=950, zorder=4, edgecolor="white", linewidth=1.8)
        ax.text(
            *lbl,
            str(i + 1),
            color="white",
            va="center",
            ha="center",
            fontsize=16,
            weight="bold",
            zorder=5,
        )
    # Direction and line
    start = sample(s, line, 0)
    direction = sample(s, line, 15) - start
    direction /= np.linalg.norm(direction)
    normal = direction[::-1] * [1, -1]
    ax.plot(*np.array([start - 16 * normal, start + 16 * normal]).T, color=INK, lw=5, zorder=3)
    ax.annotate(
        "",
        xy=start + 39 * direction,
        xytext=start + 2 * direction,
        arrowprops=dict(arrowstyle="-|>", color=INK, lw=4, mutation_scale=25),
    )
    ax.text(
        520,
        47,
        "START   →   1   →   2   →   3   …",
        va="center",
        color=INK,
        fontsize=16,
        weight="bold",
    )
    x = W - 66 - 200 * zoom
    ax.plot([x, x, x + 200 * zoom, x + 200 * zoom], [51, 41, 41, 51], color=INK, lw=2)
    ax.text(x - 20, 46, "200 m", ha="right", va="center", fontsize=16, color=INK)
    ax.plot([56, W - 56], [89, 89], color="#dce5ed", lw=1.3)
    fig.savefig(path, dpi=100)
    plt.close(fig)

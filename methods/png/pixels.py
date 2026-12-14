"""Parse the benchmark PNGs without reading vector data. Assumes the supplied drawing style."""

from functools import lru_cache

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial.distance import cdist


@lru_cache(maxsize=1)
def glyphs():
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    fig = Figure(figsize=(18, 0.6), dpi=100, facecolor="#152c44")
    canvas = FigureCanvasAgg(fig)
    for i in range(30):
        fig.text(
            (i + 0.5) / 30,
            0.5,
            str(i + 1),
            ha="center",
            va="center",
            fontsize=16,
            weight="bold",
            color="white",
        )
    canvas.draw()
    return np.stack(np.split(np.asarray(canvas.buffer_rgba())[:, :, 0], 30, axis=1))


def markers(rgb):
    ink = ((rgb[:, :, 0] < 45) & (rgb[:, :, 1] < 70) & (rgb[:, :, 2] < 90)).astype("uint8")
    _count, _mask, stats, ct = cv2.connectedComponentsWithStats(ink)
    centers = ct[(stats[:, 4] > 840) & (stats[:, 4] < 1500)]

    def identify(c):
        x, y = np.rint(c).astype(int)
        crop = rgb[y - 10 : y + 10, x - 16 : x + 16, 0]
        match = [
            cv2.minMaxLoc(cv2.matchTemplate(g[17:43, 11:49], crop, cv2.TM_CCOEFF_NORMED))[1]
            for g in glyphs()
        ]
        return np.argmax(match) + 1

    labels = np.array([identify(c) for c in centers])
    assert sorted(labels) == list(range(1, len(labels) + 1)), labels
    centers = centers[labels.argsort()]
    # The only fully white small discs surrounded by ink are the turn markers.
    white = (rgb.min(axis=-1) > 251).astype("uint8")
    _, _, st, ct = cv2.connectedComponentsWithStats(white)
    dots = ct[(st[:, 4] > 24) & (st[:, 4] < 65) & (st[:, 2] <= 10) & (st[:, 3] <= 10)]
    cost = cdist(centers, dots)
    for i, c in enumerate(centers):
        for j, d in enumerate(dots):
            if cost[i, j] > 115:
                continue
            x, y = np.linspace(c, d, 50)[27:42].round().astype(int).T
            cost[i, j] -= 100 * ink[y, x].mean()
    _, ix = linear_sum_assignment(cost)
    assert len(ix) == len(centers), (len(centers), len(dots))
    return dots[ix].round().astype(int)


@lru_cache(maxsize=128)
def trace(path):
    rgb = cv2.imread(str(path))[:, :, ::-1].copy()
    dots = markers(rgb)
    bar = np.where(rgb[918, 1000:, 0] < 80)[0]
    px = (len(np.split(bar, np.where(np.diff(bar) > 1)[0] + 1)[-1]) - 3) / 200
    palette = np.array([[6, 119, 189], [197, 76, 18], [10, 136, 109]])
    colors = np.stack(
        [cv2.inRange(rgb, tuple(map(int, c - 18)), tuple(map(int, c + 18))) > 0 for c in palette]
    )
    sectors = [
        int(colors[:, y - 12 : y + 13, x - 12 : x + 13].sum((1, 2)).argmax() + 1) for x, y in dots
    ]
    mask = colors.any(0).astype(np.uint8)
    mask[871:] = 0
    # Include ink crossing the route (start line and direction arrow).
    ink = ((rgb[:, :, 0] < 45) & (rgb[:, :, 1] < 70) & (rgb[:, :, 2] < 90)).astype("uint8")
    mask[cv2.dilate(mask, np.ones((17, 17), np.uint8)).astype(bool) & (ink > 0)] = 1
    for dot in dots:
        cv2.circle(mask, dot, 6, 1, -1)
    shape = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, shape)
    dist = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    mask = cv2.dilate(mask, shape)
    # A weighted graph on road pixels. Travel near the center of the stroke.
    cost = 1 + np.maximum(6 - dist, 0) ** 2 * 0.18
    y, x = np.where(mask)
    nodes = np.zeros(mask.shape, dtype=int)
    nodes[y, x] = np.arange(len(x))
    edges = []
    for dx, dy in [(1, 0), (0, 1), (1, 1), (1, -1)]:
        good = mask[y + dy, x + dx] > 0
        i = nodes[y[good], x[good]]
        j = nodes[y[good] + dy, x[good] + dx]
        w = (cost[y[i], x[i]] + cost[y[j], x[j]]) * 0.5 * np.hypot(dx, dy)
        edges.append((i, j, w))
    i, j, w = [np.concatenate(z) for z in zip(*edges)]
    graph = csr_matrix((w, (i, j)), shape=(len(x), len(x)))
    stops = nodes[dots[:, 1], dots[:, 0]]
    _, prev = dijkstra(graph, directed=False, indices=stops, return_predecessors=True)
    path = []
    index = []
    for n, start in enumerate(stops):
        index.append(len(path))
        seq = []
        k = stops[(n + 1) % len(stops)]
        while k != start:
            k = prev[n, k]
            if k < 0:
                raise ValueError("disconnected route")
            seq.append(k)
        path.extend(reversed(seq))
    route = np.c_[x[path], y[path]] / px
    route = gaussian_filter1d(route, 2.5 * px, axis=0, mode="wrap")
    route = np.vstack([route, route[0]])
    axis = np.r_[0, np.cumsum(np.linalg.norm(np.diff(route, axis=0), axis=1))]
    bins = np.linspace(0, axis[-1], round(axis[-1] / 4) + 1)
    sampled = np.stack([np.interp(bins, axis, v) for v in route.T], axis=-1)
    return dict(xy_m=sampled, sector=sectors, length_m=axis[-1], markers_m=axis[index])

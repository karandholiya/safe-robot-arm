"""Exact distance between two boxes.

MuJoCo 3.3.7's mj_geomDistance sometimes returns exactly 0 for two boxes that are
centimetres apart. Safety decisions rest on that number, so box pairs that MuJoCo
reports as touching are measured again here.
"""

from __future__ import annotations

import itertools

import numpy as np

_CORNERS = np.array(list(itertools.product((-1, 1), repeat=3)), float)
_EDGES = np.array(
    [
        (i, j)
        for i in range(8)
        for j in range(i + 1, 8)
        if np.abs(_CORNERS[i] - _CORNERS[j]).sum() == 2
    ]
)


def _points_to_box(p, centre, R, half) -> float:
    q = np.abs((p - centre) @ R) - half
    return float(np.linalg.norm(np.maximum(q, 0), axis=1).min())


def _segments(p1, d1, p2, d2) -> float:
    """Smallest distance between any segment p1 + s*d1 and any p2 + t*d2, with s, t in [0, 1]."""
    p1, d1 = p1[:, None], d1[:, None]
    r = p1 - p2[None]
    d2 = d2[None]
    a, e = (d1 * d1).sum(-1), (d2 * d2).sum(-1)
    b, c, f = (d1 * d2).sum(-1), (d1 * r).sum(-1), (d2 * r).sum(-1)
    den = a * e - b * b
    s = np.where(den > 1e-12, np.clip((b * f - c * e) / np.where(den > 1e-12, den, 1), 0, 1), 0.0)
    t = np.clip((b * s + f) / e, 0, 1)
    s = np.clip((b * t - c) / a, 0, 1)
    return float(np.linalg.norm(r + s[..., None] * d1 - t[..., None] * d2, axis=-1).min())


def box_distance(ca, Ra, ha, cb, Rb, hb) -> float:
    """Gap between two boxes; when they overlap, minus the depth of overlap."""
    axes = [*Ra.T, *Rb.T]
    for u in Ra.T:
        for v in Rb.T:
            w = np.cross(u, v)
            n = np.linalg.norm(w)
            if n > 1e-8:
                axes.append(w / n)
    L = np.array(axes)
    gap = np.abs(L @ (cb - ca)) - np.abs(L @ Ra) @ ha - np.abs(L @ Rb) @ hb
    if gap.max() <= 0:
        return float(gap.max())
    va, vb = ca + (_CORNERS * ha) @ Ra.T, cb + (_CORNERS * hb) @ Rb.T
    ea, eb = va[_EDGES], vb[_EDGES]
    return min(
        _points_to_box(va, cb, Rb, hb),
        _points_to_box(vb, ca, Ra, ha),
        _segments(ea[:, 0], ea[:, 1] - ea[:, 0], eb[:, 0], eb[:, 1] - eb[:, 0]),
    )

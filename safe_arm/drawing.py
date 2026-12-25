"""Shapes and words as pen lines.

Shapes are short formulas. Words are written with a font of this computer: the
letters are drawn once in memory, thinned to their centre lines, and followed
like a pen would. Windows arranges the letters, so accents and Hindi come out right.
This module knows nothing about the robot.
"""

from __future__ import annotations

import functools
import math
import sys

import numpy as np

T = np.linspace(0, 2 * math.pi, 73)


def _ring(x=0.0, y=0.0, r=1.0, a=0.0, b=2 * math.pi, n=48, ry=None):
    t = np.linspace(a, b, n)
    return np.c_[x + r * np.cos(t), y + (r if ry is None else ry) * np.sin(t)]


def _line(*p):
    return np.array(p, float)


def _star():
    t = math.pi / 2 + np.arange(11) * math.pi / 5
    r = np.where(np.arange(11) % 2, 0.40, 1.0)
    return [np.c_[r * np.cos(t), r * np.sin(t)]]


def _heart():
    y = 13 * np.cos(T) - 5 * np.cos(2 * T) - 2 * np.cos(3 * T) - np.cos(4 * T)
    return [np.c_[16 * np.sin(T) ** 3 / 17, y / 17 + 0.1]]


def _flower():
    t = np.linspace(0, 2 * math.pi, 145)
    r = 0.70 + 0.30 * np.cos(6 * t)
    return [np.c_[r * np.cos(t), r * np.sin(t)], _ring(r=0.22)]


def _spiral():
    t = np.linspace(0, 6 * math.pi, 160)
    return [np.c_[t * np.cos(t), t * np.sin(t)] / t[-1]]


def _sun():
    rays = [
        _line((0.68 * math.cos(a), 0.68 * math.sin(a)), (math.cos(a), math.sin(a)))
        for a in np.arange(8) * math.pi / 4
    ]
    return [_ring(r=0.5), *rays]


def _fish():
    top = [(x, 0.45 * math.sin(math.pi * (x + 0.5) / 1.5)) for x in np.linspace(1.0, -0.5, 24)]
    return [
        _line(*top, (-1, 0.42), (-0.82, 0), (-1, -0.42), *[(x, -y) for x, y in top[::-1]]),
        _ring(0.62, 0.12, 0.05, n=14),
    ]


def _cat():
    face = [(-0.62, 0.42), (-0.60, 1.0), (-0.22, 0.68), (0.22, 0.68), (0.60, 1.0), (0.62, 0.42)]
    chin = [
        (0.78 * math.cos(a), 0.78 * math.sin(a) - 0.05)
        for a in np.linspace(0.65, -math.pi - 0.65, 40)
    ]
    lines = [
        _line(*face, *chin, face[0]),
        _ring(-0.30, 0.16, 0.08, n=16),
        _ring(0.30, 0.16, 0.08, n=16),
        _line((-0.09, -0.12), (0.09, -0.12), (0, -0.24), (-0.09, -0.12)),
        _ring(-0.13, -0.24, 0.13, 0, -math.pi, 14),
        _ring(0.13, -0.24, 0.13, math.pi, 2 * math.pi, 14),
    ]
    return lines + [
        _line((s * 0.42, y), (s * 1.0, y * 1.7 + 0.12)) for s in (-1, 1) for y in (-0.12, -0.24)
    ]


def _robot():
    arm = _line((-0.55, -0.62), (-0.55, -0.15), (-0.10, 0.72), (0.62, 0.42), (0.62, 0.02))
    return [
        _line((-0.95, -1), (-0.15, -1), (-0.15, -0.62), (-0.95, -0.62), (-0.95, -1)),
        arm,
        _ring(-0.55, -0.15, 0.10, n=20),
        _ring(-0.10, 0.72, 0.10, n=20),
        _ring(0.62, 0.42, 0.10, n=20),
        _line((0.40, -0.35), (0.40, 0.02), (0.84, 0.02), (0.84, -0.35)),
    ]


def _tree():
    t = np.linspace(-0.45 * math.pi, 1.45 * math.pi, 110)
    r = 0.62 + 0.07 * np.cos(7 * t)
    crown = np.c_[r * np.cos(t), 0.36 + r * np.sin(t)]
    return [
        np.vstack(
            [
                [(0.12, -1.0)],
                crown[:1] * (0, 1) + (0.12, 0),
                crown[4:-4],
                crown[-1:] * (0, 1) - (0.12, 0),
                [(-0.12, -1.0)],
            ]
        ),
        _line((-0.5, -1), (0.5, -1)),
    ]


def _boat():
    return [
        _line((-0.95, -0.35), (0.95, -0.35), (0.62, -0.80), (-0.62, -0.80), (-0.95, -0.35)),
        _line((0, -0.35), (0, 0.95)),
        _line((0.06, 0.88), (0.70, -0.20), (0.06, -0.20), (0.06, 0.88)),
        _line((-0.06, 0.70), (-0.52, -0.20), (-0.06, -0.20), (-0.06, 0.70)),
        np.c_[np.linspace(-1, 1, 40), -0.94 + 0.05 * np.sin(np.linspace(0, 6 * math.pi, 40))],
    ]


SHAPES = {
    "circle": lambda: [_ring(n=73)],
    "square": lambda: [
        _line((-0.85, -0.85), (0.85, -0.85), (0.85, 0.85), (-0.85, 0.85), (-0.85, -0.85))
    ],
    "triangle": lambda: [_line((-0.95, -0.75), (0.95, -0.75), (0, 0.9), (-0.95, -0.75))],
    "star": _star,
    "heart": _heart,
    "flower": _flower,
    "spiral": _spiral,
    "sun": _sun,
    "moon": lambda: [
        np.vstack(
            [_ring(r=0.95, a=0.95, b=2 * math.pi - 0.95), _ring(0.42, 0, 0.78, 4.55, 1.733, 40)[1:]]
        )
    ],
    "house": lambda: [
        _line((-0.75, 0.15), (-0.75, -0.9), (0.75, -0.9), (0.75, 0.15), (-0.75, 0.15)),
        _line((-0.98, 0.15), (0, 0.98), (0.98, 0.15)),
        _line((-0.18, -0.9), (-0.18, -0.35), (0.18, -0.35), (0.18, -0.9)),
        _line((0.36, -0.10), (0.60, -0.10), (0.60, -0.36), (0.36, -0.36), (0.36, -0.10)),
    ],
    "smiley": lambda: [
        _ring(n=73),
        _ring(-0.36, 0.30, 0.09, n=16),
        _ring(0.36, 0.30, 0.09, n=16),
        _ring(0, -0.05, 0.58, math.pi + 0.35, 2 * math.pi - 0.35, 30),
    ],
    "fish": _fish,
    "cat": _cat,
    "tree": _tree,
    "boat": _boat,
    "robot": _robot,
}
SHAPE_WORDS = {
    "circle": ("circle", "ring", "round"),
    "square": ("square", "box"),
    "triangle": ("triangle",),
    "star": ("star",),
    "heart": ("heart", "love heart"),
    "flower": ("flower",),
    "spiral": ("spiral",),
    "sun": ("sun",),
    "moon": ("moon",),
    "house": ("house", "home"),
    "smiley": ("smiley", "smiley face", "smile", "face", "happy face"),
    "fish": ("fish",),
    "cat": ("cat",),
    "tree": ("tree",),
    "boat": ("boat", "ship"),
    "robot": ("robot", "robot arm", "yourself"),
}


def shape(name: str) -> list[np.ndarray]:
    """Lines inside a square from -1 to 1. The second number points up."""
    return [np.asarray(s, float) for s in SHAPES[name]()]


# ---- words -----------------------------------------------------------
HEIGHT = 150  # pixels per line of text while thinning


def _windows_picture(text: str, indic: bool) -> np.ndarray:
    """Lets Windows draw the text, because it knows how to join and order Hindi letters."""
    import ctypes as ct
    from ctypes import wintypes as wt

    gdi, user = ct.WinDLL("gdi32"), ct.WinDLL("user32")
    for f, res, args in (
        (gdi.CreateCompatibleDC, wt.HDC, [wt.HDC]),
        (gdi.SelectObject, wt.HGDIOBJ, [wt.HDC, wt.HGDIOBJ]),
        (
            gdi.CreateDIBSection,
            wt.HBITMAP,
            [wt.HDC, ct.c_void_p, wt.UINT, ct.POINTER(ct.c_void_p), wt.HANDLE, wt.DWORD],
        ),
        (gdi.CreateFontW, wt.HFONT, [ct.c_int] * 5 + [wt.DWORD] * 8 + [wt.LPCWSTR]),
        (gdi.DeleteObject, wt.BOOL, [wt.HGDIOBJ]),
        (gdi.DeleteDC, wt.BOOL, [wt.HDC]),
        (gdi.SetTextColor, wt.DWORD, [wt.HDC, wt.DWORD]),
        (gdi.SetBkMode, ct.c_int, [wt.HDC, ct.c_int]),
        (user.DrawTextW, ct.c_int, [wt.HDC, wt.LPCWSTR, ct.c_int, ct.POINTER(wt.RECT), wt.UINT]),
    ):
        f.restype, f.argtypes = res, args

    class Header(ct.Structure):
        _fields_ = [
            ("size", wt.DWORD),
            ("w", wt.LONG),
            ("h", wt.LONG),
            ("planes", wt.WORD),
            ("bits", wt.WORD),
            ("rest", wt.DWORD * 6),
        ]

    w, h, bits = 220 + 130 * len(text), 2 * HEIGHT, ct.c_void_p()
    dc = gdi.CreateCompatibleDC(None)
    pic = gdi.CreateDIBSection(dc, ct.byref(Header(40, w, -h, 1, 32)), 0, ct.byref(bits), None, 0)
    font = gdi.CreateFontW(
        -HEIGHT,
        0,
        0,
        0,
        300 if indic else 400,
        0,
        0,
        0,
        1,
        0,
        0,
        4,
        0,
        "Nirmala UI" if indic else "Ink Free",
    )
    old = gdi.SelectObject(dc, pic), gdi.SelectObject(dc, font)
    try:
        gdi.SetTextColor(dc, 0xFFFFFF)
        gdi.SetBkMode(dc, 1)
        # One line, no clipping, "&" is a letter
        user.DrawTextW(dc, text, -1, ct.byref(wt.RECT(60, 20, w, h)), 0x20 | 0x100 | 0x800)
        gdi.GdiFlush()
        return (
            np.frombuffer((ct.c_ubyte * (w * h * 4)).from_address(bits.value), np.uint8).reshape(
                h, w, 4
            )[:, :, 1]
            > 110
        )
    finally:
        for o in old:
            gdi.SelectObject(dc, o)
        gdi.DeleteObject(font), gdi.DeleteObject(pic), gdi.DeleteDC(dc)


def _picture(text: str) -> np.ndarray:
    indic = any("\u0900" <= c <= "\u097f" for c in text)
    if sys.platform == "win32":
        return _windows_picture(text, indic)
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(HEIGHT)
    img = Image.new("L", (220 + 130 * len(text), 2 * HEIGHT))
    ImageDraw.Draw(img).text((60, 20), text, 255, font=font)
    return np.array(img) > 110


_AROUND = [(-1, 0), (0, 1), (1, 0), (0, -1), (-1, 1), (1, 1), (1, -1), (-1, -1)]


def _trace(thin: np.ndarray) -> list[np.ndarray]:
    """Follows one-pixel-wide lines. At a crossing it goes on as straight as it can, like a pen."""
    left = {(int(r), int(c)) for r, c in np.argwhere(thin)}
    near = lambda p: [(p[0] + a, p[1] + b) for a, b in _AROUND if (p[0] + a, p[1] + b) in left]
    ends = sorted((p for p in left if len(near(p)) == 1), key=lambda p: (p[1], p[0]))
    out = []

    def walk(p):
        path = [p]
        left.discard(p)
        while True:
            q = path[-1]
            if len(path) > 5:
                back = path[-min(len(path), 9)]
                d = (q[0] - back[0], q[1] - back[1])
                score = lambda n: -((n[0] - q[0]) * d[0] + (n[1] - q[1]) * d[1]) / math.hypot(
                    n[0] - q[0], n[1] - q[1]
                )
            else:
                score = lambda n: 0
            nxt = min(near(q), key=score, default=None)
            if nxt is None:
                return path
            path.append(nxt)
            left.discard(nxt)

    for p in ends:
        if p in left:
            out.append(walk(p))
    while left:  # closed loops, and what the first pass left over
        out.append(walk(min(left, key=lambda p: (p[1], p[0]))))
    return _join([np.array(s, float) for s in out])


def _join(parts: list[np.ndarray]) -> list[np.ndarray]:
    """Two pieces that meet and point the same way are one pen line."""

    def way(s, end):  # direction in which a piece leaves its end
        a, b = (s[-1], s[-min(len(s), 10)]) if end else (s[0], s[min(len(s), 10) - 1])
        d = a - b
        return d / max(1e-9, np.hypot(*d))

    while True:
        best = None
        for i, a in enumerate(parts):
            for j, b in enumerate(parts):
                if i >= j or len(a) < 5 or len(b) < 5:
                    continue
                for ea in (0, 1):
                    for eb in (0, 1):
                        gap = np.hypot(*(a[-ea] - b[-eb]))
                        bend = float(way(a, ea) @ way(b, eb))  # -1 is perfectly straight on
                        if gap < 5 and bend < -0.75 and (best is None or bend < best[0]):
                            best = (bend, i, j, ea, eb)
        if best is None:
            return parts
        _, i, j, ea, eb = best
        a, b = parts[i] if ea else parts[i][::-1], parts[j][::-1] if eb else parts[j]
        parts = [s for k, s in enumerate(parts) if k not in (i, j)] + [np.vstack([a, b])]


@functools.lru_cache(64)
def lettering(text: str) -> tuple[np.ndarray, ...]:
    """Pen lines for a text. One unit is the height of a line; x runs right and y runs up."""
    import cv2

    pic = _picture(text)
    if not pic.any():
        return ()
    thin = cv2.ximgproc.thinning(pic.astype(np.uint8) * 255) > 0
    lines = []
    for s in _trace(thin):
        length = np.hypot(*np.diff(s, axis=0).T).sum() if len(s) > 1 else 0
        if length < 0.045 * HEIGHT and pic[tuple(s[0].astype(int))] and _attached(s, thin):
            continue  # a hair left over from thinning, not a dot
        if len(s) < 4:
            s = s[0] + 0.02 * HEIGHT * np.array([(0, 0), (1, 1), (0, 2), (-1, 1), (0, 0)])
        k = min(7, len(s) // 2 * 2 - 1)
        if k >= 3:  # smooth away the pixel steps, but keep both ends
            pad = np.pad(s, ((k // 2, k // 2), (0, 0)), mode="edge")
            s = np.vstack(
                [
                    s[:1],
                    np.stack([np.convolve(pad[:, i], np.ones(k) / k, "valid") for i in (0, 1)], 1)[
                        1:-1
                    ],
                    s[-1:],
                ]
            )
        lines.append(np.c_[s[:, 1], -s[:, 0]] / HEIGHT)
    if not lines:
        return ()
    low = np.vstack(lines).min(axis=0)
    lines = [s - low for s in lines]
    wide = np.vstack(lines).max(axis=0)[0]
    # From left to right, and the long top line of a Hindi word last, as people write it.
    return tuple(
        sorted(
            lines,
            key=lambda s: (
                np.ptp(s[:, 0]) > 0.6 * wide and np.ptp(s[:, 1]) < 0.15 and wide > 1,
                s[:, 0].min(),
            ),
        )
    )


def _attached(s, thin) -> bool:
    """True when a short piece touches another line."""
    r0, c0 = s.min(axis=0).astype(int) - 2
    r1, c1 = s.max(axis=0).astype(int) + 3
    return int(thin[max(r0, 0) : r1, max(c0, 0) : c1].sum()) > len(s) + 1


def even(line: np.ndarray, step: float) -> np.ndarray:
    """The same line with points at even distances. Corners stay."""
    d = np.hypot(*np.diff(line, axis=0).T)
    keep = np.concatenate([[True], d > 1e-9])
    line, d = line[keep], d[keep[1:]]
    parts = [
        np.linspace(a, b, max(1, int(math.ceil(n / step))), endpoint=False)
        for a, b, n in zip(line, line[1:], d)
    ]
    return np.vstack([*parts, line[-1:]])

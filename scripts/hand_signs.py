"""How often are the three hand signs taken for what they are? A jointed hand is drawn in 3D and seen from many sides,
with the small errors a hand detector makes. No camera and no pictures of people are needed.

    python scripts/hand_signs.py [tries per hand] [first seed]
Writes results/hand_signs.json. A drawn hand is not a real one: this finds wrong rules, it does not replace trying it live.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.config import ROOT
from safe_arm.hand import CLOSE, pinch
from safe_arm.palm import FRAMES_NEEDED, SteeringStop, ThumbSign, is_open_palm, is_thumbs_up

# First point of each finger, in palm lengths
KNUCKLE = {5: (0.25, 0.95), 9: (0.05, 1.0), 13: (-0.15, 0.95), 17: (-0.33, 0.85)}
BONES = {
    5: (0.45, 0.27, 0.21),
    9: (0.50, 0.31, 0.22),
    13: (0.46, 0.29, 0.22),
    17: (0.36, 0.22, 0.19),
}
HANDS = (
    "thumbs up",
    "open palm",
    "pinch",
    "pinch, other fingers folded",
    "fist",
    "pointing",
    "relaxed hand",
    "hand around a mug",
)
FPS = 15


def unit(v) -> np.ndarray:
    return np.asarray(v, float) / np.linalg.norm(v)


def turn(axis: str, degrees: float) -> np.ndarray:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return np.array(
        {
            "x": [[1, 0, 0], [0, c, -s], [0, s, c]],
            "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]],
            "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]],
        }[axis]
    )


def joints(kind: str, rng) -> np.ndarray:
    """21 points of a right hand with the fingers up, palm length 1. Every joint differs a little from hand to hand."""
    bent = lambda m, s=8: m + rng.normal(0, s)
    fist, flat = [(bent(80), bent(95), bent(55)) for _ in range(4)], [
        (bent(3), bent(4), bent(3)) for _ in range(4)
    ]
    root, spread, tip = np.array([0.24, 0.20, 0.05]), [0.0] * 4, False

    def thumb(*ways):
        p = [root]
        for bone, way in zip((0.42, 0.36, 0.28), ways):
            p.append(p[-1] + bone * unit(np.array(way) + rng.normal(0, 0.06, 3)))
        return p

    # The thumb lies over the fingers
    across = ((0.45, 0.6, 0.65), (-0.2, 0.5, 0.8), (-0.85, 0.3, 0.35))
    if kind == "thumbs up":
        fingers, t = fist, thumb((0.8, 0.55, 0.15), (0.97, 0.2, 0.05), (0.99, 0.08, 0.0))
    elif kind == "open palm":
        fingers, t, spread = (
            flat,
            thumb((0.75, 0.6, 0.1), (0.8, 0.6, 0.05), (0.75, 0.65, 0)),
            [0.2, 0.05, -0.1, -0.28],
        )
    elif kind == "pointing":
        fingers, t = [flat[0], *fist[1:]], thumb(*across)
    elif kind == "relaxed hand":
        fingers, t = [(bent(35, 12), bent(45, 12), bent(25, 8)) for _ in range(4)], thumb(
            (0.6, 0.7, 0.35), (0.5, 0.85, 0.2), (0.4, 0.9, 0.15)
        )
    elif kind == "hand around a mug":
        fingers, t = [(bent(65), bent(75), bent(40)) for _ in range(4)], thumb(
            (0.55, 0.65, 0.5), (0.35, 0.85, 0.35), (0.2, 0.95, 0.2)
        )
    elif kind.startswith("pinch"):
        others = fist[1:] if "folded" in kind else [(bent(12), bent(15), bent(8)) for _ in range(3)]
        fingers, t, tip = [(bent(50, 5), bent(60, 5), bent(20, 5)), *others], None, True
    else:
        fingers, t = fist, thumb(*across)
    p = np.zeros((21, 3))
    for angles, k, side in zip(fingers, KNUCKLE, spread):
        p[k], a = (*KNUCKLE[k], 0), 0.0
        for j, (bone, da) in enumerate(zip(BONES[k], angles)):
            a += math.radians(da)
            p[k + j + 1] = p[k + j] + bone * np.array(
                [math.sin(side) * math.cos(a), math.cos(side) * math.cos(a), math.sin(a)]
            )
    # The thumb meets the first finger
    if tip:
        end, m = p[8] + rng.normal(0, 0.03, 3), root + 0.42 * unit((0.6, 0.6, 0.5))
        t = [root, m, (m + end) / 2 + 0.12 * unit((0.6, 0.2, 0.2)), end]
    p[1:5] = t
    return p


def view(kind: str, rng) -> np.ndarray:
    """The same hand, left or right, seen from a random side, in picture points."""
    p, side = joints(kind, rng), rng.choice([-1, 1])
    p[:, 0] *= side
    # The forearm is level, the thumb on top
    if kind in ("thumbs up", "hand around a mug"):
        p = p @ turn("z", side * 90).T
    p = (
        p
        @ turn("y", rng.uniform(-65, 65)).T
        @ turn("x", rng.uniform(-25, 25)).T
        @ turn("z", rng.uniform(-22, 22)).T
    )
    if kind == "relaxed hand":
        p = p @ turn("z", rng.uniform(-180, 180)).T
    size = rng.uniform(60, 170)
    # Depth is estimated too small
    p = p * size * (1, -1, -rng.uniform(0.6, 1.0))
    return p + (320, 240, 0)


def seen(p: np.ndarray, rng) -> list:
    """What the detector reports for one picture: small errors, larger ones in depth."""
    size = np.linalg.norm(p[9] - p[0])
    return (p + rng.normal(0, 1, (21, 3)) * size * (0.025, 0.025, 0.08)).tolist()


def held(kind: str, rng, seconds: float = 3.0) -> dict:
    """Somebody holds this hand in front of the camera for three seconds. When does the robot stop, or go on after a stop, if at all?"""
    p, sign, steering, when, row = view(kind, rng), ThumbSign(), SteeringStop(), {}, [0, 0]
    for i in range(int(seconds * FPS)):
        t, hand = i / FPS, [seen(p, rng)]
        palms = is_open_palm(hand[0]), steering.update(hand, t)
        for j, name in enumerate(("stops", "stops while steering")):
            row[j] = row[j] + 1 if palms[j] else 0
            if row[j] >= FRAMES_NEEDED:
                when.setdefault(name, t)
        if sign.update(hand, palms[0], t):
            when.setdefault("goes on", t)
    return when


def measure(n: int, first: int) -> dict:
    out = {}
    for i, kind in enumerate(HANDS):
        rng = np.random.default_rng([first, i])
        shots = [seen(view(kind, rng), rng) for _ in range(n)]
        tries = [held(kind, rng) for _ in range(n // 10)]
        share = lambda rule: round(100 * float(np.mean([rule(h) for h in shots])), 1)
        out[kind] = dict(
            pictures=n,
            thumbs_up_percent=share(is_thumbs_up),
            open_palm_percent=share(is_open_palm),
            pinched_percent=share(lambda h: pinch(h) < CLOSE),
            held_for_3_s=len(tries),
        )
        for name in ("stops", "stops while steering", "goes on"):
            t = [w[name] for w in tries if name in w]
            out[kind][name] = dict(
                times=len(t),
                within_half_a_second=sum(v <= 0.5 for v in t),
                median_s=round(float(np.median(t)), 2) if t else None,
                slowest_s=round(max(t), 2) if t else None,
            )
    return out


if __name__ == "__main__":
    n, first = int(sys.argv[1]) if len(sys.argv) > 1 else 4000, (
        int(sys.argv[2]) if len(sys.argv) > 2 else 0
    )
    rows = measure(n, first)
    (ROOT / "results" / "hand_signs.json").write_text(
        json.dumps(
            dict(
                about="drawn 3D hands with detector noise, not real people",
                first_seed=first,
                hands=rows,
            ),
            indent=1,
        )
    )
    for k, v in rows.items():
        print(
            f"{k:28} thumb {v['thumbs_up_percent']:5.1f} %  palm {v['open_palm_percent']:5.1f} %  pinched {v['pinched_percent']:5.1f} %  of {v['held_for_3_s']}:",
            "  ".join(
                f"{name} {v[name]['times']} ({v[name]['median_s']} s, {v[name]['slowest_s']} s)"
                for name in ("stops", "stops while steering", "goes on")
            ),
        )

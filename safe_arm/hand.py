"""Turns webcam hand points into a place on the table and a grab or release.

It produces wishes only. The live controller and the safety checker decide what
the robot does. An open palm is not handled here: it goes straight to the stop latch.
"""
from __future__ import annotations

import math

from .palm import AREA, hand_size

LEFT, RIGHT, TOP, BOTTOM = AREA     # part of the picture that covers the whole table
X_NEAR, X_FAR, Y_HALF = 0.10, 0.50, 0.40
CLOSE, OPEN = 0.32, 0.50       # thumb tip to index tip, compared with the size of the hand
CONFIRM = 3                    # pictures in a row
CALM, QUICK = 0.20, 0.80      # smoothing: strong for a still hand, weak for a fast one


def pinch(p) -> float:
    return math.dist(p[4], p[8]) / hand_size(p)


class HandPilot:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.point: tuple[float, float] | None = None
        self.closed, self._count, self._known = False, 0, False
        self.shape: list | None = None               # the hand's outline for the 3D glove; only for drawing

    def update(self, hands, width: int, height: int, palm: bool):
        """Returns (point on the table or None, "grab", "release" or None)."""
        if not hands or palm:
            self.point, self.shape, self._count = None, None, 0
            return None, None
        p = max(hands, key=hand_size)         # the nearest hand
        s = hand_size(p)
        self.shape = [[round(-(q[0] - p[5][0]) / s, 3), round((q[1] - p[5][1]) / s, 3), round((q[2] - p[5][2]) / s, 3)] for q in p]
        # The knuckle hardly moves during a pinch, so grabbing does not shift the aim.
        u, v = 1 - p[5][0] / width, p[5][1] / height                 # mirrored, like a mirror
        y = ((u - LEFT) / (RIGHT - LEFT) * 2 - 1) * Y_HALF
        x = X_NEAR + (v - TOP) / (BOTTOM - TOP) * (X_FAR - X_NEAR)
        x, y = max(X_NEAR, min(X_FAR, x)), max(-Y_HALF, min(Y_HALF, y))
        if self.point:
            k = 0.0 if self._count else min(QUICK, CALM + 8 * math.dist(self.point, (x, y)))      # hold the aim during a pinch
            x, y = (a + k * (b - a) for a, b in zip(self.point, (x, y)))
        self.point = (x, y)

        gap, event = pinch(p), None
        if not self._known:                                          # do not grab just because a hand appeared
            self.closed, self._known = gap < CLOSE, True
        change = gap > OPEN if self.closed else gap < CLOSE
        self._count = self._count + 1 if change else 0
        if self._count >= CONFIRM:
            self.closed, self._count = not self.closed, 0
            event = "grab" if self.closed else "release"
        return self.point, event

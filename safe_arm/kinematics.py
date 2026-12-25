"""Closed-form inverse kinematics. The gripper points straight down, unless it is told to lean.

Poses are cylindrical, because that is how this arm naturally moves:
(r, theta, z, yaw) = distance from the base, base angle, height, finger heading.
tilt leans the hand outwards, away from the base (for pouring and waving).
"""

from __future__ import annotations

import math

import numpy as np

from . import config as C


class Unreachable(ValueError):
    """No joint angles put the gripper there."""


def wrap(a: float) -> float:
    return (a + math.pi) % (2 * math.pi) - math.pi


def ik(r: float, theta: float, z: float, yaw: float, tilt: float = 0.0) -> np.ndarray:
    # The wrist: how far out, and how high above the shoulder
    rw = r - C.HAND * math.sin(tilt)
    zc = z + C.HAND * math.cos(tilt) - C.SHOULDER_Z
    d2 = rw * rw + zc * zc
    c3 = (d2 - C.UPPER**2 - C.FORE**2) / (2 * C.UPPER * C.FORE)
    if not -1.0 <= c3 <= 1.0:
        raise Unreachable(f"no arm pose reaches r={r:.3f} m, z={z:.3f} m")
    q3 = math.acos(c3)  # elbow-up solution
    q2 = math.atan2(rw, zc) - math.atan2(C.FORE * math.sin(q3), C.UPPER + C.FORE * math.cos(q3))
    q4 = math.pi - tilt - q2 - q3  # keeps the hand vertical, or at its tilt
    return np.array([theta, q2, q3, q4, wrap(theta - yaw)])


def fk(q: np.ndarray) -> np.ndarray:
    """Gripper-tip position for any joint angles (used by the tests)."""
    q1, q2, q3, q4 = q[:4]
    r = C.UPPER * math.sin(q2) + C.FORE * math.sin(q2 + q3) + C.HAND * math.sin(q2 + q3 + q4)
    z = (
        C.SHOULDER_Z
        + C.UPPER * math.cos(q2)
        + C.FORE * math.cos(q2 + q3)
        + C.HAND * math.cos(q2 + q3 + q4)
    )
    return np.array([r * math.cos(q1), r * math.sin(q1), z])


def to_cyl(x: float, y: float) -> tuple[float, float]:
    return math.hypot(x, y), math.atan2(y, x)

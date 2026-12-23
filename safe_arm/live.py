"""Live control: the gripper follows a point given by a hand or the mouse.

The point is only a wish. A hundred times a second this module works out one
small step towards it, places a private copy of the arm there, and measures the
whole arm and the held object against the forbidden zone. A step that comes too
close is not made; the arm slides along the edge instead. Live control stays at
crossing height. Picking up and putting down are full plans from the checker.
"""
from __future__ import annotations

import math

import numpy as np

from . import config as C
from .kinematics import Unreachable, fk, ik, to_cyl, wrap
from .planner import object_yaw
from .safety import SafetyChecker

DT = 0.010                     # seconds per step
SPEED = np.array([0.36, 0.42, 0.30, 2.2])       # reach, sideways, height (m/s), wrist (rad/s)
ACCEL = np.array([1.6, 1.8, 1.4, 12.0])
GAIN = 6.0


def clamp_target(x: float, y: float) -> tuple[float, float]:
    """The nearest point the gripper can hover over."""
    y = max(-C.Y_ABS_MAX, min(C.Y_ABS_MAX, y))
    r, th = to_cyl(max(x, 0.02), y)
    r = max(C.R_MIN + 0.005, min(C.R_MAX - 0.005, r))
    return r * math.cos(th), r * math.sin(th)


class Live:
    def __init__(self, scene) -> None:
        self.checker = SafetyChecker(scene)
        self.target: tuple[float, float] | None = None
        self.paused = False          # while a command is being checked
        self.blocked = False         # the last step was limited by the forbidden zone
        self.vel = np.zeros(4)

    def halt(self) -> None:
        self.vel[:] = 0

    def _wish(self, p: np.ndarray, held, objects) -> np.ndarray:
        r, th, z, roll = p
        if self.target is None:
            goal_r, goal_th = r, th
        else:
            goal_r, goal_th = to_cyl(*self.target)
        y = r * math.sin(th)
        crossing = y * goal_r * math.sin(goal_th) < 0 and r * math.cos(th) > 0
        goal_roll = roll
        if crossing:                              # the zone is in between: pull back, turn, reach out
            goal_roll = 0.0
            if r > C.DETOUR_R + 0.004 or abs(roll) > 0.15:
                goal_th = th
            goal_r = C.DETOUR_R
        elif held is None:
            x = r * math.cos(th)
            near = [o for o in objects.values() if math.hypot(o[0] - x, o[1] - y) < 0.07]
            goal_roll = wrap(th - object_yaw(near[0][3], th)) if near else 0.0
        return np.array([goal_r - r, (goal_th - th) * max(r, 0.15), C.TRANSIT_Z - z, goal_roll - roll])

    def step(self, qpos: np.ndarray, q: np.ndarray, held: str | None, objects: dict) -> np.ndarray:
        """Joint angles 10 ms from now."""
        tip = fk(q)
        p = np.array([math.hypot(tip[0], tip[1]), q[0], tip[2], q[4]])
        top = SPEED * (C.CARRY_SPEED if held else 1.0)
        want = np.clip(GAIN * self._wish(p, held, objects), -top, top)
        self.vel += np.clip(want - self.vel, -ACCEL * DT, ACCEL * DT)
        scale = np.array([1, 1 / max(p[0], 0.15), 1, 1]) * DT
        gap = self.checker.pose_gap(qpos, q, held)
        # Already inside the margin (after a stop, say)? Then no step may bring it any closer.
        floor = min(C.VESSEL_MARGIN, gap) if gap > 0 else C.VESSEL_MARGIN
        self.blocked = False
        # The full step first, then each direction alone: that is what makes it slide along the edge.
        for keep in ((1, 1, 1, 1), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)):
            d = self.vel * keep * scale
            if not d.any():
                continue
            new = p + d
            try:
                nq = ik(new[0], new[1], new[2], new[1] - new[3])
            except Unreachable:
                continue
            most = np.abs(nq - q).max() / (C.MAX_JOINT_SPEED * DT)
            if most > 1:
                nq = q + (nq - q) / most
            lim = self.checker.limits
            if np.all(nq >= lim[:, 0]) and np.all(nq <= lim[:, 1]) and self.checker.pose_gap(qpos, nq, held) >= floor:
                self.vel *= keep
                return nq
            self.blocked = True
        self.halt()
        return q

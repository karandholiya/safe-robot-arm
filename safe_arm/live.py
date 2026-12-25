"""Live control: the gripper follows a point given by a hand or the mouse.

The point is only a wish. A hundred times a second this module works out one
small step towards it, places a private copy of the arm there, and measures the
whole arm and the held object against the forbidden zone. A step that comes too
close is not made; the arm slides along the edge instead, also around a corner.

The arm stays at crossing height, with three exceptions: a pen may go down on the
paper, a sponge on the spill, and closed fingers on a key. There every step is also
measured against everything that stands on the table. Picking up and putting down
are always full plans from the checker.
"""

from __future__ import annotations

import collections
import math

import numpy as np

from . import config as C
from .kinematics import Unreachable, fk, ik, to_cyl, wrap
from .planner import object_yaw
from .safety import SafetyChecker
from .skills import PEN_GAP, PRESS, TIP

DT = 0.010  # seconds per step
SPEED = np.array([0.36, 0.42, 0.30, 2.2])  # reach, sideways, height (m/s), wrist (rad/s)
ACCEL = np.array([1.6, 1.8, 1.4, 12.0])
GAIN = 6.0
# m/s along a line, and the brisker acceleration for fine work
DRAW_SPEED, QUICK = 0.15, np.array([4.0, 4.0, 5.0, 12.0])
AHEAD = 0.004  # the pen aims this far along the line
# Before pulling back from the zone's edge, the arm moves aside until it has this much room
ROOM = C.VESSEL_MARGIN + 0.015
UP, LOWERING, WORKING = 0, 1, 2  # the pen or the finger


def clamp_target(x: float, y: float) -> tuple[float, float]:
    """The nearest point the gripper can hover over."""
    y = max(-C.Y_ABS_MAX, min(C.Y_ABS_MAX, y))
    r, th = to_cyl(max(x, 0.02), y)
    r = max(C.R_MIN + 0.005, min(C.R_MAX - 0.005, r))
    return r * math.cos(th), r * math.sin(th)


def _shrink(box, by: float) -> tuple:
    return box[0] + by, box[1] - by, box[2] + by, box[3] - by


def _within(p, box) -> bool:
    return box[0] <= p[0] <= box[1] and box[2] <= p[1] <= box[3]


def _into(p, box) -> tuple[float, float]:
    return max(box[0], min(box[1], p[0])), max(box[2], min(box[3], p[1]))


class Live:
    def __init__(self, scene) -> None:
        self.checker = SafetyChecker(scene)
        self.world = scene.world
        (x, _, _), (dx, dy, _) = scene.model.geom_pos[scene.zone], scene.model.geom_size[scene.zone]
        # Nearest and furthest x, half width
        self.zone = x - dx, x + dx, dy
        self.target: tuple[float, float] | None = None
        self.paused = False  # while a command is being checked
        self.blocked = False  # the last step was limited by the forbidden zone
        self.vel = np.zeros(4)
        # Your lines that are still to be drawn: [points, finished]
        self.lines: collections.deque = collections.deque(maxlen=60)
        # Keys that are still to be pressed
        self.strikes: collections.deque = collections.deque(maxlen=16)
        self.fist = False  # keys are pressed with closed fingers
        self._phase = UP
        self._key: str | None = None

    def halt(self) -> None:
        self.vel[:] = 0
        self.lines.clear()
        self.strikes.clear()
        self._phase = UP

    # ---- what you ask for ----
    def pen(self, down: bool) -> None:
        """Starts or ends a line at the place you point at."""
        if down and self.target and _within(self.target, self.paper):
            self.lines.append([[self.target], False])
        elif self.lines:
            self.lines[-1][1] = True

    def aim(self, x: float, y: float) -> None:
        self.target = (x, y)
        if self.lines and not self.lines[-1][1]:
            points = self.lines[-1][0]
            p = _into((x, y), self.paper)
            if math.dist(points[-1], p) > 0.0015 and len(points) < 3000:
                points.append(p)

    @property
    def paper(self) -> tuple:
        return _shrink(self.world.paper, 0.004) if self.world.paper else ()

    # ---- where the hand may go low ----
    def _bench(self, held, z, objects, spot) -> tuple | None:
        """(area, height between two touches, working height) for the tool in the hand, or None."""
        w = self.world
        if held in w.pens or held in w.wipes:
            # From the lower end of the tool up to the steered point
            tip = z - (objects[held][2] - w.objects[held].rest_z)
            if held in w.wipes:
                return _shrink(w.spill, 0.008), tip + 0.0006, tip + 0.0006
            return self.paper, tip + PEN_GAP + 0.014, tip + PEN_GAP
        if (
            held is None
            and w.keys
            and (key := self.strikes[0] if self.strikes else self._near_key(spot))
        ):
            self._key = key
            x, y, top, _ = w.keys[key]
            # All keys of a piano, or just the drum
            near = [k for k in w.keys.values() if abs(k[2] - top) < 1e-6]
            box = (
                min(k[0] for k in near) - 0.02,
                max(k[0] for k in near) + 0.02,
                min(k[1] for k in near) - 0.02,
                max(k[1] for k in near) + 0.02,
            )
            return box, top + TIP + 0.019, top + TIP - PRESS
        return None

    def _near_key(self, spot) -> str | None:
        k = min(self.world.keys, key=lambda n: math.dist(self.world.keys[n][:2], spot))
        return k if math.dist(self.world.keys[k][:2], spot) < 0.03 else None

    def _touch(self, xy, z, hover, low):
        """The next goal of a line or a key press: place, height, and speed along a line."""
        if self.lines:
            points, finished = self.lines[0]
            if self._phase == UP:
                self._phase = LOWERING if math.dist(xy, points[0]) < 0.0015 else UP
                return points[0], hover, None
            if self._phase == LOWERING:
                self._phase = WORKING if z < low + 0.0008 else LOWERING
                return points[0], low, None
            while len(points) > 1 and math.dist(xy, points[0]) < AHEAD:
                points.pop(0)
            left = math.dist(xy, points[0]) + sum(
                math.dist(a, b) for a, b in zip(points, points[1:])
            )
            if finished and left < 0.0012:
                self.lines.popleft()
                self._phase = UP
                return xy, hover, None
            a, b = np.subtract(points[0], xy), np.subtract(
                points[min(3, len(points) - 1)], points[0]
            )
            na, nb = np.linalg.norm(a), np.linalg.norm(b)
            bend = (
                math.acos(max(-1, min(1, float(a @ b) / (na * nb))))
                if na > 1e-5 and nb > 1e-5
                else 0
            )
            return points[0], low, min(DRAW_SPEED / (1 + 1.6 * bend), GAIN * left)
        x, y, *_ = self.world.keys[self.strikes[0]]
        if self._phase == UP:
            self._phase = LOWERING if math.dist(xy, (x, y)) < 0.003 and z > hover - 0.008 else UP
            return (x, y), hover, None
        if z < low + 0.0012:
            self.strikes.popleft()
            self._phase = UP
        return (x, y), low, None

    # ---- one step ----
    def _wish(self, p: np.ndarray, held, objects, gap: float) -> tuple[np.ndarray, bool]:
        """The way still to go, and whether this is fine work close to the table. gap: distance to the zone now."""
        r, th, z, roll = p
        xy, high = (r * math.cos(th), r * math.sin(th)), self.world.high
        goal, up, along, fine = self.target or xy, high, None, False
        bench = self._bench(held, z, objects, goal) if self.world.skills else None
        self.fist = bool(bench) and held is None
        if bench:
            box, hover, low = bench
            if (self.lines or self.strikes) and _within(xy, box):
                goal, up, along = self._touch(xy, z, hover, low)
                fine = True
            elif self.lines or self.strikes:
                goal = self.lines[0][0][0] if self.lines else self.world.keys[self.strikes[0]][:2]
            elif _within(goal, box) and _within(xy, box):
                up, fine = hover, True
            # Let the key come up before moving on
            if held is None and z < hover - 0.006 and self._phase == UP:
                goal = xy
        # Leave a low place upwards, not sideways
        if z < high - 0.012 and not fine:
            goal = _into(goal, box) if bench and _within(xy, box) else xy
        goal_r, goal_th = to_cyl(*goal)
        y = r * math.sin(th)
        x0, x1, half = self.zone
        # You point at the zone itself: stay on this side of it
        over = x0 < goal_r * math.cos(goal_th) < x1 and abs(goal_r * math.sin(goal_th)) < half
        crossing = y * goal_r * math.sin(goal_th) < 0 and r * math.cos(th) > 0 and not over
        goal_roll, aside = roll, 0.0
        # The zone is in between: pull back, turn, reach out
        if crossing:
            goal_roll = 0.0
            if r > C.DETOUR_R + 0.004 or abs(roll) > 0.15:
                goal_th = th
                # Pulling back or turning the wrist can swing a corner towards the zone
                aside = math.copysign(2 * max(0.0, ROOM - gap), y)
            goal_r = C.DETOUR_R
        elif held is None:
            if bench:
                goal_roll = wrap(th - object_yaw(self.world.keys[self._key][3] or math.pi / 2, th))
            else:
                near = [o for o in objects.values() if math.hypot(o[0] - xy[0], o[1] - y) < 0.07]
                goal_roll = wrap(th - object_yaw(near[0][3], th)) if near else 0.0
        way = np.array(
            [goal_r - r, (goal_th - th) * max(r, 0.15) + aside, up - z, goal_roll - roll]
        )
        # Keep the direction of the line, whatever the speed
        if along is not None:
            way[:2] *= along / GAIN / max(np.linalg.norm(way[:2]), 1e-6)
        return way, fine

    def step(self, qpos: np.ndarray, q: np.ndarray, held: str | None, objects: dict) -> np.ndarray:
        """Joint angles 10 ms from now."""
        # Nobody has pointed at anything yet, also right after a stop
        if self.target is None:
            self.vel[:] = 0
            return q
        tip = fk(q)
        p = np.array([math.hypot(tip[0], tip[1]), q[0], tip[2], q[4]])
        c, low = self.checker, p[2] < self.world.high - 0.001
        gap = c.pose_gap(qpos, q, held)
        way, fine = self._wish(p, held, objects, gap)
        top = SPEED * (C.CARRY_SPEED if held else 1.0)
        gain = np.full(4, GAIN)
        if fine:
            gain[2] = 14.0
            gain[:2] = GAIN if self._phase == WORKING else 10.0
        want = np.clip(gain * way, -top, top)
        accel = (QUICK if fine else ACCEL) * DT
        self.vel += np.clip(want - self.vel, -accel, accel)
        scale = np.array([1, 1 / max(p[0], 0.15), 1, 1]) * DT
        # Already inside the margin (after a stop, say)? Then no step may bring it any closer.
        # 1e-6: a rounding error is not an approach
        floor = min(C.VESSEL_MARGIN - 1e-6, gap) if gap > 0 else C.VESSEL_MARGIN
        near = ("keys", self._key) if self.fist else ()
        clear = min(C.OBSTACLE_MARGIN, c.low_gap(held, near)) if low else 0.0
        self.blocked = False
        # The full step first. Then the same step moved away from the zone, also without going
        # up or down, because the camera on the hand can stick out over the zone. Then each
        # direction alone.
        for keep, slide in (
            ((1, 1, 1, 1), False),
            ((1, 1, 1, 1), True),
            ((1, 1, 0, 1), True),
            ((0, 1, 0, 0), False),
            ((1, 0, 0, 0), False),
            ((0, 0, 1, 0), False),
            ((0, 0, 0, 1), False),
        ):
            d = self.vel * keep * scale
            if slide:
                d = self._slide(qpos, held, p, d, floor)
            if not d.any():
                continue
            try:
                nq = self._joints(p + d)
            except Unreachable:
                continue
            most = np.abs(nq - q).max() / (C.MAX_JOINT_SPEED * DT)
            if most > 1:
                nq = q + (nq - q) / most
            lim = c.limits
            if (
                np.all(nq >= lim[:, 0])
                and np.all(nq <= lim[:, 1])
                and c.pose_gap(qpos, nq, held) >= floor
                and (not low or c.low_gap(held, near) >= clear - 1e-6)
            ):
                self.vel = d / scale
                return nq
            self.blocked = True
        self.vel[:] = 0
        return q

    @staticmethod
    def _joints(p: np.ndarray) -> np.ndarray:
        return ik(p[0], p[1], p[2], p[1] - p[3])

    def _slide(self, qpos, held, p, d, floor: float) -> np.ndarray:
        """The same step, moved away from the zone until there is room for it: at a corner, or while the wrist turns,
        the hand pulls back a little. This only proposes a step. Like every other one it is measured before it is made.
        """
        gap = lambda e: self.checker.pose_gap(qpos, self._joints(p + e), held)
        # One metre at the gripper
        out, side = np.array([1.0, 0, 0, 0]), np.array([0, 1 / max(p[0], 0.15), 0, 0])
        try:
            # Trial moves show which way the zone lies
            here, small = gap(0 * d), [math.copysign(0.0005, v) for v in d[:2]]
            a, b = (gap(out * small[0]) - here) / small[0], (gap(side * small[1]) - here) / small[1]
            if a * a + b * b < 0.05:
                return 0 * d
            for _ in range(3):
                missing = floor + 2e-5 - gap(d)
                if missing <= 0:
                    break
                d = d + (a * out + b * side) / (a * a + b * b) * missing
        except Unreachable:
            return 0 * d
        return d

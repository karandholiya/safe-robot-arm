"""Plans for everything beyond picking up: drawing, music, pouring, wiping, waving.

Like planner.py this only proposes. Every plan is a list of arm poses, and the
safety checker measures each pose before anything moves.
"""

from __future__ import annotations

import math

import numpy as np

from . import config as C
from . import drawing, music
from .kinematics import ik, to_cyl, wrap
from .planner import Builder, Move, Plan, Pose, RobotState, object_yaw, turned

PEN_GAP = 0.0008  # the pen tip glides this far above the table
HOP = 0.007  # pen lift between two lines
DRAW_SPEED, HOP_SPEED, ACCEL = 0.12, 0.30, 1.5  # m/s, m/s, m/s^2
TIP = 0.008  # the finger pads end this far below the point that is steered
PRESS = 0.0065  # how far a key is pushed down
WIPE_SPEED = 0.22
POUR_TILT = math.radians(114)
POUR_OUT = 0.042  # how far beyond the glass the cup is held
SWINGS, BACK = 2, 0.72  # how often the cup tips back to free jammed pearls, and how far
JOINT_TOP = C.MAX_JOINT_SPEED * 0.92


def joints(points: np.ndarray, yaw=None, tilt=None) -> np.ndarray:
    """Joint angles for points (x, y, z). yaw is the finger heading; None keeps the wrist straight."""
    out = []
    for i, (x, y, z) in enumerate(points):
        r, th = to_cyl(x, y)
        out.append(ik(r, th, z, th if yaw is None else yaw, 0.0 if tilt is None else tilt[i]))
    return np.array(out)


def pace(q: np.ndarray, xyz: np.ndarray, top) -> np.ndarray:
    """When to be at each sample: slow in the corners, and never above a speed limit."""
    d = np.diff(xyz, axis=0)
    ds = np.maximum(np.linalg.norm(d, axis=1), 1e-7)
    cap = np.minimum(
        top,
        JOINT_TOP * C.CARRY_SPEED * ds / np.maximum(np.abs(np.diff(q, axis=0)).max(axis=1), 1e-9),
    )
    u = d / ds[:, None]
    turn = np.arccos(np.clip((u[1:] * u[:-1]).sum(axis=1), -1, 1))
    v = np.zeros(len(q))
    v[1:-1] = np.minimum(
        np.minimum(cap[1:], cap[:-1]),
        np.sqrt(ACCEL * np.minimum(ds[1:], ds[:-1]) / np.maximum(turn, 1e-3)),
    )
    for i in range(len(ds)):
        v[i + 1] = min(v[i + 1], math.sqrt(v[i] ** 2 + 2 * ACCEL * ds[i]))
    for i in range(len(ds) - 1, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * ACCEL * ds[i]))
    return np.concatenate([[0], np.cumsum(2 * ds / np.maximum(v[1:] + v[:-1], 0.01))])


def unhurried(q: np.ndarray, t: np.ndarray) -> np.ndarray:
    """The same move, slowed down as a whole if a joint would be too fast."""
    return t * max(1.0, np.abs(np.diff(q, axis=0) / np.diff(t)[:, None]).max() / JOINT_TOP)


def follow(b: Builder, label: str, points: np.ndarray, top, near=(), yaw=None) -> None:
    """Adds one timed move along points, starting where the arm is."""
    q = joints(points, yaw)
    b.plan.steps.append(Move(label, q, b.held, near, pace(q, points, top)))
    x, y, z = points[-1]
    r, th = to_cyl(x, y)
    b.pose = Pose(r, th, z, th if yaw is None else yaw)


# ---- drawing and writing ----------------------------------------------
# Half the width in metres. Nobody asked for a size?
DRAWING = {"small": (0.022,), "big": (0.078,), "": (0.038, 0.030, 0.022)}
# Then it may be smaller when the paper fills up.
LETTERS = {"small": (0.034,), "big": (0.13,), "": (0.075, 0.055, 0.040)}


def layout(
    kind: str, name: str, world, facts_ink: list, at=None, size: str = ""
) -> tuple[list, str]:
    """Places the lines on the paper. Returns (lines in metres, "") or ([], why not)."""
    for how_big in (DRAWING if kind == "draw" else LETTERS)[size]:
        lines, why = _fit(kind, name, world, facts_ink, at, how_big, size == "big")
        if why != "full":
            break
    return lines, why


def _fit(
    kind: str, name: str, world, facts_ink: list, at, scale: float, big: bool
) -> tuple[list, str]:
    x0, x1, y0, y1 = world.paper
    edge = 0.012
    # The paper's right is +y, its top is towards the robot
    room_w, room_h = y1 - y0 - 2 * edge, x1 - x0 - 2 * edge
    if kind == "draw":
        lines, w, h = [s * scale for s in drawing.shape(name)], 2 * scale, 2 * scale
    else:
        lines, w, h = _text_block(name, room_w, room_h * (1.0 if big else 0.45), scale)
        if not lines:
            return [], "long"
    if at:
        cx, cy = at
        if not (x0 + h / 2 <= cx <= x1 - h / 2 and y0 + w / 2 <= cy <= y1 - w / 2):
            return [], "edge"
    else:
        ink = np.array([p[:2] for p in facts_ink]) if facts_ink else np.zeros((0, 2))
        spots = [
            (cx, cy)
            for cx in np.linspace(
                x0 + edge + h / 2, x1 - edge - h / 2, max(1, round(room_h / max(h, 0.03) * 3))
            )
            for cy in np.linspace(
                y0 + edge + w / 2, y1 - edge - w / 2, max(1, round(room_w / max(w, 0.03) * 3))
            )
        ]
        free = [
            (cx, cy)
            for cx, cy in spots
            if not (
                (np.abs(ink[:, 0] - cx) < h / 2 + 0.004) & (np.abs(ink[:, 1] - cy) < w / 2 + 0.004)
            ).any()
        ]
        if not free:
            return [], "full"
        cx, cy = free[0]
    return [np.c_[cx - s[:, 1], cy + s[:, 0]] for s in lines], ""


def _text_block(text: str, room_w: float, room_h: float, largest: float):
    """The text in one to three rows, as large as it fits, centred on (0, 0)."""
    words, best = text.split(), None
    for rows in range(1, min(3, len(words)) + 1):
        split = [" ".join(w) for w in np.array_split(np.array(words, dtype=object), rows)]
        blocks = [drawing.lettering(s) for s in split]
        if not all(blocks):
            return [], 0, 0
        sizes = [np.vstack(bl).max(axis=0) for bl in blocks]
        em = min(
            largest,
            room_w / max(s[0] for s in sizes),
            room_h / (sum(s[1] for s in sizes) + 0.25 * (rows - 1)),
        )
        if best is None or em > best[0] * 1.15:
            best = (em, blocks, sizes)
    em, blocks, sizes = best
    if em < 0.024:
        return [], 0, 0
    w, h = max(s[0] for s in sizes) * em, (sum(s[1] for s in sizes) + 0.25 * (len(blocks) - 1)) * em
    lines, top = [], h / 2
    for bl, (bw, bh) in zip(blocks, sizes):
        lines += [np.c_[s[:, 0] * em - bw * em / 2, s[:, 1] * em + top - bh * em] for s in bl]
        top -= (bh + 0.25) * em
    return lines, w, h


def plan_draw(state: RobotState, world, pen: str, lines: list, about: dict, route: str) -> Plan:
    b = Builder(state, route)
    slip = state.slip if b.held == pen else (0.0, 0.0)  # how the pen really sits in the hand
    if b.held and b.held != pen:
        b.place(b.held, *world.objects[b.held].tray_slot, True)
    if b.held != pen:
        b.pick(pen)
        # From the pen's tip up to the steered point
        over = world.objects[pen].rest_z
    else:
        over = state.pose.z - (state.objects[pen][2] - world.objects[pen].rest_z)
    low, up = over + PEN_GAP, over + PEN_GAP + HOP
    lines = [drawing.even(s, 0.002) for s in lines]
    wanted = lines
    if any(slip):
        lines = [np.array([p - turned(slip, math.atan2(p[1], p[0])) for p in s]) for s in lines]
    x, y = lines[0][0]
    r, th = to_cyl(x, y)
    b.travel(Pose(r, th, up, th))
    pts, top = [[x, y, b.pose.z]], []

    def go(p, speed, step=0.003):
        a = np.array(pts[-1])
        n = max(1, int(math.ceil(np.linalg.norm(np.array(p) - a) / step)))
        for k in range(1, n + 1):
            pts.append(list(a + (np.array(p) - a) * k / n))
            top.append(speed)

    for s in lines:
        ax, ay, az = pts[-1]
        if az < up - 1e-9:
            go((ax, ay, up), HOP_SPEED)
        go((*s[0], up), HOP_SPEED)
        go((*s[0], low), HOP_SPEED)
        for p in s[1:]:
            pts.append([*p, low])
            top.append(DRAW_SPEED)
    go((*lines[-1][-1], b.high), HOP_SPEED, 0.005)
    follow(b, about["kind"], np.array(pts), np.array(top), ("paper",))
    b.plan.about = about | dict(lines=wanted)
    return b.plan


# ---- keys: a piano, a bell ----------------------------------------------
def _ease(u):
    u = np.clip(u, 0, 1)
    return u**3 * (10 - 15 * u + 6 * u * u)


def plan_keys(state: RobotState, world, notes: list, about: dict, route: str) -> Plan:
    """Presses keys in time. The tune is slowed down when the arm would otherwise break its speed limit."""
    b = Builder(state, route)
    if state.width > 0.001:
        b.grip("close hand", 0.0)
    x, y, top, yaw = world.keys[notes[0][0]]
    yaw = object_yaw(math.pi / 2 if yaw is None else yaw, to_cyl(x, y)[1])
    r, th = to_cyl(x, y)
    b.travel(
        Pose(r, th, top + TIP + 0.012, yaw),
        z=max(b.high, state.pose.z) if b.route == "around" else None,
    )
    b.to(b.pose.at(z=top + TIP + 0.012), "lower", ("keys",))
    beat = music.TEMPO
    for _ in range(30):
        q, t, hits = _tune_path(world, notes, beat, yaw)
        if np.abs(np.diff(q, axis=0) / np.diff(t)[:, None]).max() <= JOINT_TOP:
            break
        beat *= 1.06
    b.plan.steps.append(Move(about["kind"], q, None, ("keys",), t))
    x, y, top, _ = world.keys[notes[-1][0]]
    r, th = to_cyl(x, y)
    b.pose = Pose(r, th, top + TIP + 0.012, yaw)
    b.to(b.pose.at(z=b.high), "rise", ("keys",))
    b.plan.about = about | dict(notes=hits, beat=round(beat, 3))
    return b.plan


def _tune_path(world, notes, beat, yaw, dt=0.01, down=0.10, up=0.10):
    begin = np.concatenate([[0], np.cumsum([n * beat for _, n in notes])])[:-1] + down + 0.15
    hold = np.array([min(0.45 * n * beat, 0.30) for _, n in notes])
    t = np.arange(0, begin[-1] + hold[-1] + up + 0.1, dt)
    spot = np.array([world.keys[k][:3] for k, _ in notes])
    xyz = np.zeros((len(t), 3))
    xyz[:, :2] = spot[0, :2]
    press = np.zeros(len(t))
    for i in range(len(notes)):
        press = np.maximum(
            press,
            np.minimum(
                _ease((t - begin[i] + down) / down), 1 - _ease((t - begin[i] - hold[i]) / up)
            ),
        )
        if i:  # sideways while the finger is up
            a, e = begin[i - 1] + hold[i - 1] + 0.55 * up, begin[i] - 0.55 * down
            xyz[:, :2] += _ease((t - a) / (e - a))[:, None] * (spot[i, :2] - spot[i - 1, :2])
    high = spot[0, 2] + TIP + 0.012
    xyz[:, 2] = high - press * (0.012 + PRESS)
    return joints(xyz, yaw), t, [(k, float(b)) for (k, _), b in zip(notes, begin)]


# ---- pouring ----------------------------------------------------------------
def plan_pour(state: RobotState, world, about: dict, route: str) -> Plan:
    cup, gx, gy, height = world.pours
    b = Builder(state, route)
    home = state.objects[cup]
    if b.held != cup:
        b.pick(cup)
        home = (home[0], home[1])
    else:
        home = world.home_of(cup)
    r, th = to_cyl(gx, gy)
    start = Pose(r + POUR_OUT, th, height, th)
    b.travel(start, z=max(b.high, height))
    b.to(start, "line up", ("glass",))
    # Tip slowly, then twice tip back a little and out again: pearls jam in a narrow cup like
    # grain in a funnel, and only a real swing lets them fall into a new order. The mouth of the
    # cup turns towards the arm.
    tilt = [0, 0.6, 1.0, 1.0, *(BACK, 1.05, 1.05) * SWINGS, 0]
    when = np.cumsum([0, 2.3, 1.8, 0.3, *(0.45, 0.45, 0.3) * SWINGS, 3.7])
    t = np.arange(0, when[-1] + 0.01, 0.02)
    k = np.clip(np.searchsorted(when, t, "right") - 1, 0, len(when) - 2)
    a, e = np.array(tilt)[k], np.array(tilt)[k + 1]
    lean = (a + (e - a) * _ease((t - when[k]) / (when[k + 1] - when[k]))) * POUR_TILT
    q = np.array([ik(start.r, th, height, th, f) for f in lean])
    b.plan.steps.append(
        Move("pour", q, cup, ("glass", *(o for o in state.objects if o != cup)), unhurried(q, t))
    )
    b.place(cup, *home, False)
    b.plan.about = about
    return b.plan


# ---- wiping -------------------------------------------------------------------
def plan_wipe(state: RobotState, world, about: dict, route: str) -> Plan:
    tool = world.wipes[0]
    b = Builder(state, route)
    home = state.objects[tool][:2] if b.held != tool else world.home_of(tool)
    if b.held != tool:
        b.pick(tool)
    spec = world.objects[tool]
    x0, x1, y0, y1 = world.spill
    low = max(spec.rest_z, C.GRASP_Z) + 0.0006
    rows = np.linspace(x0 + 0.020, x1 - 0.020, max(2, math.ceil((x1 - x0) / 0.045)))
    line = []
    for i, x in enumerate(rows):
        ends = (y0 + 0.012, y1 - 0.012)
        line += [(x, ends[i % 2]), (x, ends[1 - i % 2])]
    line += [line[-2]]
    flat = drawing.even(np.array(line), 0.004)
    r, th = to_cyl(*flat[0])
    yaw = object_yaw(0.0 if b.grip_yaw == 0 or abs(b.grip_yaw) > 1 else -b.grip_yaw, th)
    b.travel(Pose(r, th, low, yaw))
    b.to(Pose(r, th, low, yaw), "lower")
    follow(b, "wipe", np.c_[flat, np.full(len(flat), low)], WIPE_SPEED, (), yaw)
    b.to(b.pose.at(z=b.high), "lift")
    b.place(tool, *home, False)
    b.plan.about = about
    return b.plan


# ---- looking, waving, dancing ---------------------------------------------------
def plan_look(state: RobotState, x: float, y: float, route: str) -> Plan:
    """Holds the arm's camera over a place."""
    b = Builder(state, route)
    r, th = to_cyl(x, y)
    r = min(max(r, C.R_MIN + 0.005), C.R_MAX)
    b.travel(Pose(r, th, b.high, state.pose.yaw if state.holding else th))
    return b.plan


# Metres from the base: each row of the scan sees about 5 cm to both sides
ROWS = (0.43, 0.33, 0.24)


def plan_scan(state: RobotState, route: str) -> Plan:
    """Sweeps the arm's camera over both halves of the table, in three rows each. The robot takes pictures on the way."""
    b = Builder(state, route)
    first = 1 if state.pose.theta >= 0 else -1
    for side in (first, -first):
        near, far = 0.44, 1.24
        b.travel(Pose(ROWS[0], near * side, b.high, near * side))
        r, th = [], []
        for i, row in enumerate(ROWS):
            a, e = (near, far) if i % 2 == 0 else (far, near)
            if i:  # change to the next row
                r += list(np.linspace(ROWS[i - 1], row, 20)[1:-1])
                th += [a] * 18
            r += [row] * 60
            th += list(np.linspace(a, e, 60))
        q = np.array([ik(x, t * side, b.high, t * side) for x, t in zip(r, th)])
        way = np.concatenate([[0], np.cumsum(np.abs(np.diff(q, axis=0)).max(axis=1))])
        # Smooth start and stop, 1 rad/s at most in between
        u = np.linspace(0, 1, 500)
        t = np.interp(way / way[-1], _ease(u), u) * way[-1] * 1.875
        b.plan.steps.append(Move("scan", q, None, (), unhurried(q, t)))
        b.pose = Pose(r[-1], th[-1] * side, b.high, th[-1] * side)
    b.plan.about = dict(kind="scan")
    return b.plan


def keyframes(b: Builder, label: str, frames: list, beat: float) -> None:
    """A smooth, timed move through poses given as (beats, r, angle, height, tilt, wrist)."""
    p = b.pose
    at = [(0, p.r, p.theta, p.z, p.tilt, wrap(p.theta - p.yaw))] + frames
    q, t, now = [], [], 0.0
    for a, e in zip(at, at[1:]):
        long = e[0] * beat
        u = np.arange(0, long, 0.02) / long
        for w in _ease(u):
            r, th, z, tilt, roll = (a[i] + (e[i] - a[i]) * w for i in range(1, 6))
            q.append(ik(r, th, z, th - roll, tilt))
        t += list(now + u * long)
        now += long
    _, r, th, z, tilt, roll = at[-1]
    q.append(ik(r, th, z, th - roll, tilt))
    q = np.array(q)
    b.plan.steps.append(Move(label, q, b.held, (), unhurried(q, np.array([*t, now]))))
    b.pose = Pose(r, th, z, wrap(th - roll), tilt)


def plan_wave(state: RobotState, route: str) -> Plan:
    b = Builder(state, route)
    b.to(b.pose.at(z=max(b.high, b.pose.z)), "rise", b.everything)
    b.step_aside()
    side = b.pose.theta if b.route == "direct" else -0.6
    up = math.radians(135)
    frames = [(5.0, 0.27, side, 0.58, up, 0.0)]
    frames += [(0.9, 0.27, side + 0.19 * s, 0.58, up, 0.0) for s in (1, -1, 1, -1)]
    frames += [(0.7, 0.27, side, 0.58, up, 0.0), (5.0, 0.22, side, 0.30, 0.0, 0.0)]
    keyframes(b, "wave", frames, 0.55)
    b.plan.about = dict(kind="wave")
    return b.plan


def plan_dance(state: RobotState, route: str) -> Plan:
    """A pattern of the five joints on a beat of 0.6 s, always starting and ending in the same pose."""
    b = Builder(state, route)
    side = (
        -0.62
        if route != "direct"
        else (state.pose.theta if abs(state.pose.theta) > 0.45 else -0.62)
    )
    b.travel(Pose(0.23, side, 0.33, side), z=0.33)
    keyframes(b, "dance", [(4, 0.27, side, 0.42, 0.75, 0.0)], 0.6)
    p = b.pose
    q0, t = ik(p.r, p.theta, p.z, p.yaw, p.tilt), np.arange(0, 14.41, 0.02)
    soft = _ease(t / 1.2) * _ease((14.4 - t) / 1.2)
    s = lambda beats, shift=0.0: np.sin(2 * math.pi * (t / (0.6 * beats) + shift))
    part = lambda a, e: _ease((t - a) / 0.8) * _ease((e - t) / 0.8)
    one, two, three = part(-1, 5.0), part(4.6, 9.8), part(9.4, 16)
    q = np.stack(
        [
            (0.26 * one + 0.12 * two + 0.24 * three) * s(4),
            0.07 * one * s(2) + 0.10 * two * s(4, 0.25) + 0.09 * three * s(4, 0.25),
            0.10 * one * s(2, 0.25) + 0.16 * two * s(4) + 0.14 * three * s(4),
            0.16 * one * s(4, 0.25) + 0.24 * two * s(2) + 0.26 * three * s(4, 0.5),
            0.40 * one * s(4, 0.5) + 0.50 * two * s(4) + 0.45 * three * s(4, 0.25),
        ],
        axis=1,
    )
    q = q0 + q * soft[:, None]
    b.plan.steps.append(Move("dance", q, b.held, (), unhurried(q, t)))
    keyframes(b, "dance", [(4, 0.23, side, 0.33, 0.0, 0.0)], 0.6)
    b.plan.about = dict(kind="dance")
    return b.plan

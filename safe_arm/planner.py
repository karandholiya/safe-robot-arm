"""Turns an action into a list of joint paths and gripper steps.

The planner only proposes. It offers several routes and does not decide whether
any of them is safe: the safety checker measures each one separately.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from . import config as C
from .kinematics import fk, ik, to_cyl, wrap
from .scene import TRAY_FLOOR
from .worlds import OBJECTS

ROUTES = ("direct", "around")
# Rad: at this angle to the zone's middle line, anything the arm can hold fits past the zone
CLEAR = 0.5
# Put before a route, for an arm that stands at the edge of the zone: it begins with a step to
# the side, or first with one straight back. Right in front of the zone, turning alone would
# swing a corner of the hand towards it.
ASIDE = ("aside, ", "back, aside, ")


@dataclass(frozen=True)
class Pose:
    r: float
    theta: float
    z: float
    yaw: float
    tilt: float = 0.0

    def at(self, **kw) -> "Pose":
        return Pose(**{**self.__dict__, **kw})

    @property
    def xyz(self) -> np.ndarray:
        return np.array([self.r * math.cos(self.theta), self.r * math.sin(self.theta), self.z])


@dataclass
class Move:
    label: str
    q: np.ndarray  # (n, 5) joint angles along the path
    held: str | None = None  # object expected in the gripper
    near: tuple[str, ...] = ()  # things this leg is meant to come close to
    t: np.ndarray | None = None  # when to be at each sample, in seconds; None lets the robot choose


@dataclass
class Grip:
    label: str
    width: float  # total opening; 0 closes on the object
    grasp: str | None = None  # object that must be held afterwards
    release: str | None = None


@dataclass
class Plan:
    route: str
    steps: list = field(default_factory=list)
    put_down: tuple[str, float, float] | None = None  # object, x, y
    # What the plan wants to achieve, to compare with what happens
    about: dict = field(default_factory=dict)

    @property
    def moves(self) -> list[Move]:
        return [s for s in self.steps if isinstance(s, Move)]


@dataclass(frozen=True)
class RobotState:
    """A snapshot of what the planner needs to know."""

    pose: Pose
    width: float
    holding: str | None
    objects: dict  # name -> (x, y, z, yaw)
    specs: dict = field(default_factory=lambda: OBJECTS)
    stack: bool = False
    high: float = C.TRANSIT_Z  # safe height for crossing the table
    solid: tuple[str, ...] = ()  # fixed things: a piano, a glass
    # What has really happened: ink, notes, pearls
    facts: dict = field(default_factory=dict)
    tray_floor: float = TRAY_FLOOR
    # Where the held object sits in the hand, off the middle
    slip: tuple[float, float] = (0.0, 0.0)


def snapshot(
    scene, data, q, width: float, holding: str | None, facts: dict, live: bool = False
) -> RobotState:
    """Reads the state out of simulator data: the real robot's, or the checker's private copy after a rehearsal."""
    # In live control the arm may still move: start from the command
    x, y, z = fk(q) if live else data.site_xpos[scene.tcp]
    r, _ = to_cyl(x, y)
    objs = {}
    for o in scene.objects:
        p, yaw = scene.object_pose(data, o)
        objs[o] = (float(p[0]), float(p[1]), float(p[2]), yaw)
    w, tilt, slip = scene.world, math.pi - float(q[1] + q[2] + q[3]), (0.0, 0.0)
    if holding and w.skills and abs(tilt) < 0.02:
        slip = tuple(turned((objs[holding][0] - x, objs[holding][1] - y), float(q[4] - q[0])))
    return RobotState(
        Pose(
            float(r), float(q[0]), float(z), float(q[0] - q[4]), tilt if abs(tilt) > 0.02 else 0.0
        ),
        width,
        holding,
        objs,
        scene.objects,
        w.stack,
        w.high,
        tuple(w.solid),
        facts,
        w.tray_floor,
        slip,
    )


def leg(a: Pose, b: Pose) -> np.ndarray:
    dth = b.theta - a.theta  # never wraps: the arm cannot turn through its own back
    # Interpolate the wrist angle itself, so it can never jump from +180 to -180 degrees.
    roll_a, roll_b = wrap(a.theta - a.yaw), wrap(b.theta - b.yaw)
    length = math.sqrt((b.r - a.r) ** 2 + (b.z - a.z) ** 2 + (max(a.r, b.r) * dth) ** 2)
    n = max(
        2,
        int(
            math.ceil(
                max(length / C.PATH_STEP, abs(roll_b - roll_a) / 0.05, abs(b.tilt - a.tilt) / 0.05)
            )
        )
        + 1,
    )
    return np.array(
        [
            ik(
                a.r + t * (b.r - a.r),
                a.theta + t * dth,
                a.z + t * (b.z - a.z),
                a.theta + t * dth - (roll_a + t * (roll_b - roll_a)),
                a.tilt + t * (b.tilt - a.tilt),
            )
            for t in np.linspace(0, 1, n)
        ]
    )


def object_yaw(yaw: float, theta: float) -> float:
    """Fingers fit an object at its heading or half a turn from it. Take the smaller wrist turn."""
    return min((wrap(yaw), wrap(yaw + math.pi)), key=lambda y: abs(wrap(theta - y)))


def turned(v, yaw: float) -> np.ndarray:
    """A small distance in the hand, as seen on the table."""
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


class Builder:
    def __init__(self, state: RobotState, route: str) -> None:
        self.pose, self.held = state.pose, state.holding
        self.first = next((a for a in ASIDE if route.startswith(a)), "")
        self.route, self.objects = route.removeprefix(self.first), dict(state.objects)
        self.specs, self.stack = state.specs, state.stack
        self.high, self.solid, self.floor = state.high, state.solid, state.tray_floor
        self.slip = state.slip
        self.plan = Plan(route)
        # Heading of the held object relative to the gripper (0 or half a turn).
        self.grip_yaw = wrap(state.objects[self.held][3] - self.pose.yaw) if self.held else 0.0
        if self.pose.tilt:  # a stop in the middle of a pour or a wave
            self.to(self.pose.at(tilt=0.0), "straighten", self.everything)

    @property
    def everything(self) -> tuple[str, ...]:
        return tuple(self.objects) + ("tray",) + self.solid

    def to(self, p: Pose, label: str, near: tuple[str, ...] = ()) -> None:
        if np.allclose(
            [p.r, p.theta, p.z, wrap(p.yaw - self.pose.yaw), p.tilt],
            [self.pose.r, self.pose.theta, self.pose.z, 0, self.pose.tilt],
            atol=1e-4,
        ):
            return
        self.plan.steps.append(Move(label, leg(self.pose, p), self.held, near))
        self.pose = p

    def travel(self, p: Pose, z: float | None = None) -> None:
        """Rise, cross at a safe height, and arrive above p."""
        z = self.high if z is None else z
        near = self.everything if self.pose.z < z else ()
        self.to(self.pose.at(z=max(z, self.pose.z)), "rise", near)
        self.step_aside()
        if self.route != "direct" and self.pose.z > C.Z_MAX:
            # Only a stopped wave or dance leaves the hand this high. Up there the arm cannot reach
            # far enough to go around the zone, so it comes down in front of itself first.
            self.to(self.pose.at(r=C.DETOUR_R, z=C.HOME_POSE[2]), "come down")
        if self.route == "around":
            # Point the held object along the arm first, so it cannot swing sideways.
            roll = wrap(object_yaw(self.pose.yaw, self.pose.theta) - self.pose.theta)
            flip = 0.0 if abs(roll) <= math.pi / 2 else math.pi
            self.to(self.pose.at(yaw=self.pose.theta + flip), "align wrist")
            self.to(self.pose.at(r=C.DETOUR_R), "pull back")
            self.to(self.pose.at(theta=p.theta, yaw=p.theta + flip), "turn")
            self.to(self.pose.at(r=p.r), "reach out")
            self.to(p.at(z=max(p.z, z)), "line up")
        elif self.route == "sweep":
            self.sweep(p)
            self.to(p.at(z=max(p.z, z)), "line up")
        else:
            self.to(p.at(z=max(p.z, z)), "cross")

    def step_aside(self) -> None:
        """Away from the zone with the wrist as it is: 6 cm at least, and so far that even a long tool gets past the
        zone's near corner when the arm pulls back. Only at the start, and only if this route asks for it.
        """
        if self.first:
            if self.first == ASIDE[1]:
                self.to(self.pose.at(r=max(C.R_MIN, self.pose.r - 0.03)), "step back")
            turn = math.copysign(
                max(0.06 / max(self.pose.r, 0.15), CLEAR - abs(self.pose.theta)), self.pose.theta
            )
            self.to(
                self.pose.at(theta=self.pose.theta + turn, yaw=self.pose.yaw + turn), "step aside"
            )
            self.first = ""

    def sweep(self, p: Pose) -> None:
        """Pull back, turn and reach out as one flowing move. Used outside the lab, and measured like any other route."""
        a, z, D = self.pose, self.pose.z, C.DETOUR_R
        ease = lambda u: np.clip(u, 0, 1) ** 3 * (
            10 - 15 * np.clip(u, 0, 1) + 6 * np.clip(u, 0, 1) ** 2
        )
        T1, T2, T3 = (
            max(0.2, 2.0 * abs(d) / v)
            for d, v in ((a.r - D, 0.5), (p.theta - a.theta, 1.4), (p.r - D, 0.5))
        )
        s2 = 0.55 * T1
        s3 = max(s2 + T2 - 0.45 * T3, s2 + 0.6 * T2)
        end = max(s2 + T2, s3 + T3)
        t = np.linspace(0, end, max(8, int(end / 0.02)))
        r = a.r + (D - a.r) * ease(t / T1) + (p.r - D) * ease((t - s3) / T3)
        th = a.theta + (p.theta - a.theta) * ease((t - s2) / T2)
        roll_a, roll_b = wrap(a.theta - a.yaw), wrap(p.theta - p.yaw)
        roll = roll_a + (roll_b - roll_a) * ease(t / end)
        q = np.array([ik(*v, z, y) for *v, y in zip(r, th, th - roll)])
        if np.ptp(q, axis=0).max() < 1e-4:  # already there
            return
        top = C.MAX_JOINT_SPEED * (0.8 if self.held else 0.95)
        t *= np.abs(np.diff(q, axis=0) / np.diff(t)[:, None]).max() / top
        self.plan.steps.append(Move("sweep", q, self.held, (), t))
        self.pose = p.at(z=z)

    def grip(self, label, width, grasp=None, release=None) -> None:
        self.plan.steps.append(Grip(label, width, grasp, release))

    def _under(self, x: float, y: float) -> tuple[str, ...]:
        """In scenes with stacking, the objects at this spot are meant to be close."""
        return (
            tuple(o for o, p in self.objects.items() if math.hypot(p[0] - x, p[1] - y) < 0.03)
            if self.stack
            else ()
        )

    def pick(self, name: str) -> None:
        x, y, z, yaw = self.objects[name]
        r, th = to_cyl(x, y)
        spec, near = self.specs[name], (name, "tray") + self._under(x, y)
        p = Pose(r, th, max(z, C.GRASP_Z), object_yaw(yaw, th))
        self.grip("open", spec.width + C.OPEN_EXTRA)
        self.travel(p)
        self.to(p, "lower", near)
        self.grip("close", 0.0, grasp=name)
        self.held, self.grip_yaw = name, wrap(yaw - p.yaw)
        self.to(p.at(z=self.high), "lift", near)

    def place(self, name: str, x: float, y: float, on_tray: bool, base: float = 0.0) -> None:
        """base is the height of whatever the object is put on."""
        near = (name,) + (("tray",) if on_tray else ()) + self._under(x, y)
        if on_tray:
            # Either way round fits. Use the smaller wrist turn, then shift so the object is
            # centred.
            heading = wrap(object_yaw(-self.grip_yaw, to_cyl(x, y)[1]) + self.grip_yaw)
            x += self.specs[name].tray_shift * (-1 if abs(heading) < math.pi / 2 else 1)
        if any(self.slip):  # put the object there, not the hand
            yaw = (
                wrap(heading - self.grip_yaw)
                if on_tray
                else object_yaw(self.pose.yaw, to_cyl(x, y)[1])
            )
            x, y = np.array([x, y]) - turned(self.slip, yaw)
            self.slip = (0.0, 0.0)
        r, th = to_cyl(x, y)
        z = max(self.specs[name].rest_z, C.GRASP_Z) + (self.floor if on_tray else base) + 0.002
        yaw = wrap(heading - self.grip_yaw) if on_tray else object_yaw(self.pose.yaw, th)
        p = Pose(r, th, z, yaw)
        self.travel(p)
        self.to(p, "lower", near)
        self.grip("release", self.specs[name].width + C.OPEN_EXTRA, release=name)
        self.held = None
        self.plan.put_down = (name, x, y)
        self.objects[name] = (x, y, z, wrap(yaw + self.grip_yaw))
        self.to(p.at(z=self.high), "retreat", near)


def plan_pick(state: RobotState, name: str, route: str) -> Plan:
    b = Builder(state, route)
    b.pick(name)
    return b.plan


def plan_place(
    state: RobotState, name: str, x: float, y: float, on_tray: bool, route: str, base: float = 0.0
) -> Plan:
    b = Builder(state, route)
    b.place(name, x, y, on_tray, base)
    return b.plan


def plan_pick_place(
    state: RobotState, name: str, x: float, y: float, on_tray: bool, route: str, base: float = 0.0
) -> Plan:
    b = Builder(state, route)
    b.pick(name)
    b.place(name, x, y, on_tray, base)
    return b.plan


def plan_move(state: RobotState, x: float, y: float, z: float, route: str) -> Plan:
    b = Builder(state, route)
    r, th = to_cyl(x, y)
    target = Pose(r, th, z, state.pose.yaw if state.holding else th)
    near = abs(th - state.pose.theta) * r < 0.02 and abs(r - state.pose.r) < 0.02
    if not near:
        b.travel(target, z=max(b.high, z) if min(z, state.pose.z) < b.high else z)
    b.to(target, "arrive")
    return b.plan


def plan_home(state: RobotState, route: str) -> Plan:
    b = Builder(state, route)
    r, th, z = C.HOME_POSE
    home = Pose(r, th, z, state.pose.yaw if state.holding else th)
    b.to(b.pose.at(z=max(b.high, b.pose.z)), "rise", b.everything)
    b.step_aside()
    if b.route == "sweep":
        b.sweep(home.at(z=b.pose.z))
    else:
        b.to(b.pose.at(r=C.DETOUR_R), "pull back")
        b.to(b.pose.at(theta=th, yaw=home.yaw), "turn")
    b.to(home, "arrive")
    return b.plan

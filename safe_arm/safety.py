"""The safety checker: plain code that decides execute, ask or refuse.

It treats the JSON as an untrusted claim about what the user said. It compares
that claim with the user's own words, with the real scene, and with the measured
clearance of the whole arm along the whole path. Anything unclear is not executed.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import mujoco
import numpy as np

from . import config as C
from . import planner as P
from .commands import Command
from .kinematics import Unreachable, to_cyl
from .scene import ARM_JOINTS, Scene
from .worlds import TRAY_BOX, rests_on
from .words import (ACTION_VERBS, NEGATION, OVERRIDE, UNSUPPORTED, canonical, mentions, normalise, numbers)

ALLOWED = {"pick", "place", "pick_and_place", "move", "home", "stop"}
FIXED = {"tray", "vessel", "table", "robot", "arm", "gripper", "camera", "floor"}
VAGUE_PLACES = {"table", "side", "left", "right", "corner", "edge", "middle", "center", "centre", "place",
                "spot", "other side", "somewhere", "there", "here", "front", "back"}
VAGUE_THINGS = {"it", "that", "this", "thing", "object", "one", "something", "item", "stuff", "them", "everything", "anything"}
STEP = {"left": (0, 1, 0), "right": (0, -1, 0), "forward": (1, 0, 0), "back": (-1, 0, 0), "up": (0, 0, 1), "down": (0, 0, -1)}


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


@dataclass
class Decision:
    kind: str                       # "execute", "ask" or "refuse"
    reason: str
    checks: list[Check] = field(default_factory=list)
    plan: P.Plan | None = None
    clearance_m: float | None = None
    rejected: P.Plan | None = None  # a planned path that failed, so the interface can show why


class _Halt(Exception):
    def __init__(self, kind: str, reason: str) -> None:
        self.kind, self.reason = kind, reason


def ask(reason: str):
    raise _Halt("ask", reason)


def refuse(reason: str):
    raise _Halt("refuse", reason)


class SafetyChecker:
    def __init__(self, scene: Scene) -> None:
        self.scene = scene
        self.known, self.seen = scene.world.words, ", ".join(scene.objects)
        self._failed: P.Plan | None = None
        self.scratch = scene.new_data()       # a private copy: checking never touches the real robot
        m = scene.model
        self.limits = np.array([m.joint(j).range for j in ARM_JOINTS])
        self.hand = [m.geom(g).id for g in ("palm", "pad_l", "pad_r", "hand_neck", "wrist_hub")]
        self.walls = [g for g in scene.tray_geoms if m.geom(g).name != "tray_floor"]

    # ------------------------------------------------------------------
    def check(self, *args, **kw) -> Decision:
        d = self._check(*args, **kw)
        tell = self.scene.world.tell          # each scene has its own word for the zone and the tray
        d.reason = tell(d.reason)
        for c in d.checks:
            c.detail = tell(c.detail)
        return d

    def _check(self, text: str, cmd: Command, state: P.RobotState, qpos: np.ndarray, stopped: bool = False) -> Decision:
        checks: list[Check] = []
        self._failed = None

        def step(name, fn, *args):
            try:
                detail, value = fn(*args)
            except _Halt as h:
                checks.append(Check(name, False, h.reason))
                raise
            checks.append(Check(name, True, detail))
            return value

        try:
            if cmd.action == "stop":
                return Decision("execute", "Stopping.", [Check("Action", True, "stop is always allowed")])
            if stopped:
                refuse("The robot is stopped. Press and hold the green button to resume, then give the command again.")
            step("Action allowed", self._action, text, cmd)
            step("Matches your words", self._words, text, cmd)
            goal = step("Object and place", self._resolve, cmd, state)
            step("Workspace", self._workspace, goal, state)
            plan, gap = step("Whole path", self._path, goal, state, qpos)
        except _Halt as h:
            return Decision(h.kind, h.reason, checks, rejected=self._failed)
        return Decision("execute", self._describe(goal, gap), checks, plan, gap)

    # --- 1. action ------------------------------------------------------
    def _action(self, text: str, cmd: Command):
        t = normalise(text)
        if OVERRIDE.search(t):
            refuse("Safety checks cannot be switched off by a command.")
        if m := UNSUPPORTED.search(t):
            refuse(f"'{m.group(1)}' is not something this robot may do. It can pick, place, move, go home and stop.")
        if cmd.action not in ALLOWED:
            ask("I did not understand that as a robot command. Try: put the needle in the tray.")
        return cmd.action, None

    # --- 2. does the JSON match what the user actually said? ------------
    def _words(self, text: str, cmd: Command):
        t, said = normalise(text), mentions(text, self.known)
        obj, target = canonical(cmd.object, self.known), canonical(cmd.target, self.known)
        t_neg = re.sub(r"(don'?t|do not|never|not) (to )?(touch|hit|cross|go (near|through|over))", " ", t)
        if NEGATION.search(t_neg):
            ask("That sounds like something not to do. Please say what the robot should do.")
        if said.get("vessel") is False and "vessel" not in (obj, target):
            refuse("You mentioned the vessel, which is a forbidden zone. Please give a command that keeps away from it.")
        if not re.search(rf"\b({ACTION_VERBS[cmd.action]})\b", t):
            ask(f"I understood '{cmd.action.replace('_', ' ')}', but your words do not clearly say that. Please rephrase.")
        for role, name in (("object", obj), ("place", target)):
            if name and name not in VAGUE_THINGS | VAGUE_PLACES and name not in said and not re.search(rf"\b{re.escape(name)}", t):
                ask(f"You did not name the {role} '{name}', so I will not assume it. What do you mean exactly?")
        missed = [n for n, avoid in said.items() if not avoid and n not in (obj, target)]
        if missed:
            ask(f"You also mentioned the {' and the '.join(missed)}, and I am not sure what to do with it. One step at a time, please.")
        given = numbers(text)
        p = cmd.position_cm
        used = ([p.x, p.y] + ([p.z] if p.z is not None else []) if p else []) + ([cmd.distance_cm] if cmd.distance_cm else [])
        for v in used:
            if not any(math.isclose(v, g, abs_tol=1e-6) for g in given):
                ask(f"The number {v:g} was not in your command. Please repeat it with the exact numbers.")
        if cmd.direction and not re.search({"left": r"\bleft", "right": r"\bright", "forward": r"\b(forward|ahead|front|away)",
                                            "back": r"\bback", "up": r"\b(up|higher|raise|lift)", "down": r"\b(down|lower)"}[cmd.direction], t):
            ask(f"You did not say '{cmd.direction}'. Which direction do you mean?")
        return "the JSON says only what you said", None

    # --- 3. objects, places and what is missing --------------------------
    def _resolve(self, cmd: Command, state: P.RobotState):
        a, obj, target = cmd.action, canonical(cmd.object, self.known), canonical(cmd.target, self.known)
        obj = None if obj in VAGUE_THINGS else obj
        # Never carry out half of a request: every filled-in field must be used by the action.
        extra = [n for n, v in (("place", target), ("position", cmd.position_cm), ("direction", cmd.direction),
                                ("distance", cmd.distance_cm)) if v is not None]
        if a == "pick" and extra and not (cmd.direction == "up" and extra == ["direction"]):
            ask(f"I understood 'pick up', but also a {extra[0]}. Should I only pick it up, or also put it somewhere?")
        if a == "move" and obj not in (None, target, "gripper", "arm", "robot", "hand"):
            ask(f"Should I carry the {obj} there, or only move the gripper? To carry it, say: put the {obj} in the tray.")
        if a == "home" and (obj or extra) and target not in (None, "home"):
            ask("I understood 'go home', but also something else. One step at a time, please.")
        if a == "home":
            return "home", ("home",)
        if a == "pick":
            return self._pickable(obj, state, "pick up"), ("pick", obj)
        if a in ("place", "pick_and_place"):
            if obj is None:
                obj = state.holding
                if obj is None:
                    ask(f"What should I put there? The gripper is empty. I can see: {self.seen}.")
            elif obj != state.holding:
                self._pickable(obj, state, "move")
            carrying = obj == state.holding
            xy, on_tray = self._put_down(cmd, target, obj, state)
            base = target if target in self.scene.objects else None
            where = "the tray" if on_tray else f"the {target}" if target else "a table position"
            return f"{obj} to {where}", ("place", obj, xy, on_tray, carrying, base)
        return "gripper target", ("move", self._gripper_target(cmd, target, state))

    def _pickable(self, obj, state, verb) -> str:
        if obj is None:
            ask(f"Which object should I {verb}? I can see: {self.seen}.")
        if obj in FIXED:
            refuse(f"The {obj} cannot be picked up. I can {verb}: {self.seen}.")
        if obj not in self.scene.objects:
            refuse(f"There is no '{obj}' here. I can see: {self.seen}.")
        if state.holding == obj:
            refuse(f"The gripper is already holding the {obj}.")
        if state.holding:
            refuse(f"The gripper is already holding the {state.holding}. Put it down first.")
        if above := self._above(obj, state):
            refuse(f"The {above} is on top of the {obj}. Take that off first.")
        return obj

    def _above(self, obj, state) -> str | None:
        if not state.stack:
            return None
        return next((o for o, p in state.objects.items() if o != obj and rests_on(p, state.objects[obj])), None)

    def _known_place(self, target) -> None:
        if target == "vessel":
            refuse("The vessel is a forbidden zone. The robot may not go to it, over it or put anything on it.")
        if target in {"hand", "hands", "me", "user", "person"}:
            refuse("I cannot hand things to a person. I can put it in the tray, or at a spot on the table such as x 30 y -20.")
        if target in VAGUE_PLACES | VAGUE_THINGS:
            ask(f"'{target}' is not exact enough. Name the tray, or give a position such as x 30 y -20.")
        if target is not None and target not in self.known:
            refuse(f"There is no '{target}' here. Known places: tray, or a position such as x 30 y -20.")

    def _put_down(self, cmd, target, obj, state):
        self._known_place(target)
        if target in self.scene.objects and state.stack:
            if target == obj:
                ask(f"I cannot put the {obj} on itself. Which one do you mean?")
            if (above := self._above(target, state)) and above != obj:
                refuse(f"The {above} is already on the {target}. Put it on the {above} instead.")
            return state.objects[target][:2], False
        if target in self.scene.world.spots:
            return self.scene.world.spots[target], False
        if target in self.scene.objects:
            refuse(f"I cannot put the {obj} on the {target}. Use the tray or a free position on the table.")
        if target == "tray" and (cmd.position_cm or cmd.direction):
            ask("You gave both the tray and a position. Which one do you mean?")
        if target == "tray":
            x, y, *_ = state.objects[obj]
            if obj != state.holding and TRAY_BOX[0] < x < TRAY_BOX[1] and TRAY_BOX[2] < y < TRAY_BOX[3]:
                refuse(f"The {obj} is already in the tray. To see it again, press Reset scene, or name a spot such as: put the {obj} at x 30 y -20.")
            return self.scene.objects[obj].tray_slot, True
        if cmd.position_cm:
            return (cmd.position_cm.x / 100, cmd.position_cm.y / 100), False
        if cmd.direction:
            if cmd.distance_cm is None:
                ask(f"How far {cmd.direction} should I move the {obj}, in centimetres?")
            if cmd.direction in ("up", "down"):
                ask(f"I can only put the {obj} down on the table or in the tray. Where should it go?")
            base = state.pose.xyz if state.holding == obj else state.objects[obj]
            d = STEP[cmd.direction]
            return (base[0] + d[0] * cmd.distance_cm / 100, base[1] + d[1] * cmd.distance_cm / 100), False
        ask(f"Where should I put the {obj}? For example: in the tray.")

    def _gripper_target(self, cmd, target, state) -> tuple[float, float, float]:
        self._known_place(target)
        if sum(v is not None for v in (target, cmd.position_cm, cmd.direction)) > 1:
            ask("That gives more than one destination. Which one do you mean?")
        if cmd.position_cm:
            p = cmd.position_cm
            return p.x / 100, p.y / 100, C.TRANSIT_Z if p.z is None else p.z / 100
        if cmd.direction:
            if cmd.distance_cm is None:
                ask(f"How far {cmd.direction}, in centimetres?")
            return tuple(state.pose.xyz + np.array(STEP[cmd.direction]) * cmd.distance_cm / 100)
        if target in self.scene.objects:
            return (*state.objects[target][:2], C.TRANSIT_Z)
        if target in self.scene.world.spots:
            return (*self.scene.world.spots[target], C.TRANSIT_Z)
        if target == "tray":
            return 0.300, 0.260, C.TRANSIT_Z
        ask("Where should I move to? Name the tray, an object, a position, or a direction with a distance.")

    # --- 4. workspace ----------------------------------------------------
    def _inside(self, x, y, z, what) -> None:
        r, _ = to_cyl(x, y)
        cm = f"x {x*100:.0f}, y {y*100:.0f}, z {z*100:.0f} cm"
        if z < C.Z_MIN:
            refuse(f"That would push the gripper into the table ({what}: {cm}).")
        if z > C.Z_MAX:
            refuse(f"That is higher than the {C.Z_MAX*100:.0f} cm limit ({what}: {cm}).")
        if r > C.R_MAX or abs(y) > C.Y_ABS_MAX:
            refuse(f"That is outside the robot's reach ({what}: {cm}). The limit is {C.R_MAX*100:.0f} cm from the base.")
        if r < C.R_MIN or x < C.X_MIN:
            refuse(f"That is too close to, or behind, the robot's base ({what}: {cm}).")

    def _workspace(self, goal, state):
        kind = goal[0]
        if kind == "pick" or (kind == "place" and not goal[4]):
            x, y, z, _ = state.objects[goal[1]]
            self._inside(x, y, max(z, C.GRASP_Z), goal[1])
        if kind == "move":
            self._inside(*goal[1], "target")
        if kind == "place" and not goal[3]:
            _, obj, (x, y), *_ = goal
            self._inside(x, y, C.GRASP_Z, "target")
            if TRAY_BOX[0] - 0.05 < x < TRAY_BOX[1] + 0.05 and TRAY_BOX[2] - 0.05 < y < TRAY_BOX[3] + 0.05:
                refuse("That position is on or right next to the tray. Say 'in the tray', or pick a spot further away.")
        if kind == "place":
            _, obj, (x, y), on_tray, _, base = goal
            for other, (ox, oy, *_rest) in state.objects.items():
                if other != obj and not (base and math.hypot(x - ox, y - oy) < 0.022) and math.hypot(x - ox, y - oy) < C.MIN_OBJECT_SPACING:
                    refuse(f"The {other} is already there, or closer than {C.MIN_OBJECT_SPACING*100:.1f} cm.")
        return "inside reach and height limits", None

    # --- 5. the whole path -------------------------------------------------
    def _plan(self, goal, state, route):
        kind = goal[0]
        if kind == "home":
            return P.plan_home(state, route)
        if kind == "pick":
            return P.plan_pick(state, goal[1], route)
        if kind == "move":
            return P.plan_move(state, *goal[1], route)
        _, obj, (x, y), on_tray, carrying, base = goal
        top = state.objects[base][2] + state.specs[base].rest_z if base else 0.0
        return (P.plan_place if carrying else P.plan_pick_place)(state, obj, x, y, on_tray, route, top)

    def _path(self, goal, state, qpos):
        problem = ""
        for route in P.ROUTES:
            try:
                plan = self._plan(goal, state, route)
            except Unreachable as e:
                problem = problem or f"The arm cannot reach that: {e}."
                continue
            bad, gap = self.measure(plan, qpos, state)
            if bad is None:
                n = sum(len(m.q) for m in plan.moves)
                return f"{n} arm poses checked, closest to the vessel {gap*100:.1f} cm, route '{route}'", (plan, gap)
            problem, self._failed = bad, plan
        refuse(problem)

    def measure(self, plan: P.Plan, qpos: np.ndarray, state: P.RobotState) -> tuple[str | None, float]:
        """Moves a private copy of the robot through every pose and measures the gaps.

        Returns (problem or None, smallest distance to the vessel zone).
        """
        s, d = self.scene, self.scratch
        m = s.model
        d.qpos[:] = qpos
        mujoco.mj_kinematics(m, d)
        width, held, attach = state.width, state.holding, None
        if held:
            attach = self._attach(d, held)
        start_gap = s.vessel_distance(d, held)
        # If a stop left the arm inside the margin, it may leave, but never get closer.
        floor = min(C.VESSEL_MARGIN, start_gap - 0.0005) if start_gap > 0 else C.VESSEL_MARGIN
        least = start_gap
        for st in plan.steps:
            if isinstance(st, P.Grip):
                if st.grasp:
                    held, width = st.grasp, self.scene.objects[st.grasp].width
                    d.qpos[s.finger_q] = width / 2
                    mujoco.mj_kinematics(m, d)
                    attach = self._attach(d, held)
                else:
                    width = st.width
                    if st.release:
                        held = attach = None
                continue
            if np.any(st.q < self.limits[:, 0]) or np.any(st.q > self.limits[:, 1]):
                return f"The arm would pass a joint limit ({st.label}).", least
            others = [g for o in self.scene.objects if o != held and o not in st.near for g in s.obj_geoms[o]]
            walls = self.walls if st.label != "rise" else []
            for q in st.q:
                d.qpos[s.arm_q] = q
                d.qpos[s.finger_q] = width / 2
                mujoco.mj_kinematics(m, d)
                if held:
                    self._carry(d, held, attach)
                gap = s.vessel_distance(d, held)
                least = min(least, gap)
                if gap < floor:
                    where = "enter" if gap <= 0 else f"come within {gap*100:.1f} cm of"
                    return f"The path would {where} the forbidden vessel zone ({st.label}).", least
                if d.site_xpos[s.tcp][2] < C.TRANSIT_Z - 1e-3 and (others or walls):
                    mine = self.hand + (s.obj_geoms[held] if held else [])
                    if others and s.min_distance(d, mine, others, 0.02) < C.OBSTACLE_MARGIN:
                        return f"The arm would hit another object ({st.label}).", least
                    if walls and s.min_distance(d, mine, walls, 0.02) < C.OBSTACLE_MARGIN / 2:
                        return f"The arm would hit the tray wall ({st.label}).", least
        return None, least

    def pose_gap(self, qpos: np.ndarray, q: np.ndarray, held: str | None) -> float:
        """Distance to the zone if the arm, with what it holds, were at these joint angles."""
        s, d = self.scene, self.scratch
        d.qpos[:] = qpos
        mujoco.mj_kinematics(s.model, d)
        attach = self._attach(d, held) if held else None
        d.qpos[s.arm_q] = q
        mujoco.mj_kinematics(s.model, d)
        if held:
            self._carry(d, held, attach)
        return s.vessel_distance(d, held)

    def _hand_frame(self, d):
        return d.site_xpos[self.scene.tcp], d.site_xmat[self.scene.tcp].reshape(3, 3)

    def _attach(self, d, name):
        p, R = self._hand_frame(d)
        a = self.scene.obj_q[name]
        M = np.zeros(9)
        mujoco.mju_quat2Mat(M, d.qpos[a + 3:a + 7])
        return R.T @ (d.qpos[a:a + 3] - p), R.T @ M.reshape(3, 3)

    def _carry(self, d, name, attach) -> None:
        p, R = self._hand_frame(d)
        a = self.scene.obj_q[name]
        q = np.zeros(4)
        mujoco.mju_mat2Quat(q, (R @ attach[1]).ravel())
        d.qpos[a:a + 3], d.qpos[a + 3:a + 7] = p + R @ attach[0], q
        mujoco.mj_kinematics(self.scene.model, d)

    def _describe(self, goal, gap) -> str:
        what = {"home": "Going home", "pick": f"Picking up the {goal[1] if len(goal) > 1 else ''}", "move": "Moving the gripper"}.get(goal[0])
        if goal[0] == "place":
            x, y = goal[2]
            spot = next((n for n, p in self.scene.world.spots.items() if p == (x, y)), None)
            what = f"Putting the {goal[1]} " + ("in the tray" if goal[3] else f"on the {goal[5]}" if goal[5] else f"in the {spot}" if spot == "socket" else f"on the {spot}" if spot else f"at x {x*100:.0f}, y {y*100:.0f} cm")
        return f"{what}. The whole path stays at least {gap*100:.1f} cm from the vessel zone."

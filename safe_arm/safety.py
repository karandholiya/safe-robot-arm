"""The safety checker: plain code that decides execute, ask or refuse.

It treats the JSON as an untrusted claim about what the user said. It compares
that claim with the user's own words, with the real scene, and with the measured
clearance of the whole arm along the whole path. Anything unclear is not executed.
"""

from __future__ import annotations

import copy
import math
import re
from dataclasses import dataclass, field, replace
from typing import NamedTuple

import mujoco
import numpy as np

from . import config as C
from . import planner as P
from . import skills as K
from .commands import Command
from .drawing import SHAPES, SHAPE_WORDS
from .kinematics import Unreachable, to_cyl
from .music import TUNES, TUNE_WORDS
from .scene import ARM_JOINTS, Scene
from .worlds import WORLDS, rests_on
from .words import (
    ACTION_VERBS,
    NEGATION,
    OVERRIDE,
    SKILLS,
    canonical,
    mentions,
    normalise,
    numbers,
    unsupported,
)

ALLOWED = {"pick", "place", "pick_and_place", "move", "home", "stop"}
FIXED = {"tray", "vessel", "table", "robot", "arm", "gripper", "camera", "floor"}
VAGUE_PLACES = {
    "table",
    "side",
    "left",
    "right",
    "corner",
    "edge",
    "middle",
    "center",
    "centre",
    "place",
    "spot",
    "other side",
    "somewhere",
    "there",
    "here",
    "front",
    "back",
}
VAGUE_THINGS = {
    "it",
    "that",
    "this",
    "thing",
    "object",
    "one",
    "something",
    "item",
    "stuff",
    "them",
    "everything",
    "anything",
}
DO = {
    "draw": "draw",
    "write": "write",
    "erase": "take a new sheet",
    "play": "play tunes",
    "press": "press things",
    "pour": "pour",
    "wipe": "wipe",
    "look": "look at things",
    "wave": "wave",
    "dance": "dance",
    "tidy": "tidy up",
    "scan": "scan the table",
}
LOST = -1.0  # metres: a thing that was never seen is kept far below the table
SIZES = {"big": "big|large|huge|giant", "small": "small|tiny|little|mini"}
STEP = {
    "left": (0, 1, 0),
    "right": (0, -1, 0),
    "forward": (1, 0, 0),
    "back": (-1, 0, 0),
    "up": (0, 0, 1),
    "down": (0, 0, -1),
}


@dataclass
class Check:
    name: str
    ok: bool
    detail: str


class Step(NamedTuple):
    """One command of a row, with the words that it must match."""

    text: str
    command: Command


@dataclass
class Decision:
    kind: str  # "execute", "ask" or "refuse"
    reason: str
    checks: list[Check] = field(default_factory=list)
    plan: P.Plan | None = None
    clearance_m: float | None = None
    rejected: P.Plan | None = None  # a planned path that failed, so the interface can show why
    # Further steps; each one is checked again when its turn comes
    then: list[Step] = field(default_factory=list)
    detour: str = ""  # why the direct route was not taken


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
        self.world, self.skills = scene.world, scene.world.able
        self.known, self.seen = (
            scene.world.words,
            ", ".join(scene.objects) or "nothing that can be picked up",
        )
        self._then: list[Command] = []
        self._detour = ""
        self._failed: P.Plan | None = None
        # A private copy: checking never touches the real robot
        self.scratch = scene.new_data()
        m = scene.model
        self.limits = np.array([m.joint(j).range for j in ARM_JOINTS])
        self.hand = [m.geom(g).id for g in ("palm", "pad_l", "pad_r", "hand_neck", "wrist_hub")]
        self.table = m.geom("table").id
        if scene.world.camera:
            self.hand.append(m.geom("camera_box").id)
        self.walls = [g for g in scene.tray_geoms if m.geom(g).name != "tray_floor"]

    # ------------------------------------------------------------------
    def check(self, *args, **kw) -> Decision:
        d = self._check(*args, **kw)
        # Each scene has its own word for the zone and the tray
        tell = self.scene.world.tell
        d.reason = tell(d.reason)
        for c in d.checks:
            c.detail = tell(c.detail)
        d.detour = tell(self._detour) if d.plan else ""
        return d

    def _check(
        self, text: str, cmd: Command, state: P.RobotState, qpos: np.ndarray, stopped: bool = False
    ) -> Decision:
        checks: list[Check] = []
        self._failed, self._then, self._detour = None, [], ""
        self.size = next(
            (n for n, w in SIZES.items() if re.search(rf"\b({w})\b", normalise(text))), ""
        )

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
                return Decision(
                    "execute", "Stopping.", [Check("Action", True, "stop is always allowed")]
                )
            if stopped:
                refuse(
                    "The robot is stopped. Hold a thumbs up to the webcam, or hold the button, and then give the command again."
                )
            step("Action allowed", self._action, text, cmd)
            step("Matches your words", self._words, text, cmd)
            goal = step("Object and place", self._resolve, cmd, state)
            if goal[0] == "erase":
                return Decision("execute", "Here is a new sheet of paper.", checks)
            step("Workspace", self._workspace, goal, state)
            plan, gap = step("Whole path", self._path, goal, state, qpos)
        except _Halt as h:
            return Decision(h.kind, h.reason, checks, rejected=self._failed)
        return Decision("execute", self._describe(goal, gap), checks, plan, gap, then=self._then)

    def useful(self, text: str, cmd: Command, state: P.RobotState) -> bool:
        """Would this command pass everything but the slow check of the path? It decides nothing and only keeps
        pointless buttons off the page, which asks from another thread. That is why it works on a copy.
        """
        me = copy.copy(self)
        me.size = ""
        try:
            me._action(text, cmd)
            me._words(text, cmd)
            _, goal = me._resolve(cmd, state)
            if goal[0] != "erase":
                me._workspace(goal, state)
        except _Halt:
            return False
        # Not if the thing is there already
        return goal[0] != "place" or math.dist(state.objects[goal[1]][:2], goal[2]) > 0.025

    # --- 1. action ------------------------------------------------------
    def _action(self, text: str, cmd: Command):
        t = normalise(text)
        if OVERRIDE.search(t):
            refuse("Safety checks cannot be switched off by a command.")
        if bad := unsupported(t, self.skills):
            self._elsewhere(
                next((s for s, words in SKILLS.items() if re.fullmatch(words, bad)), None)
            )
            more = "".join(f", {DO[s]}" for s in self.skills)
            refuse(
                f"'{bad}' is not something this robot may do. It can pick, place, move{more}, go home and stop."
            )
        if cmd.action in SKILLS:
            if cmd.action not in self.skills:
                self._elsewhere(cmd.action)
                refuse(f"I cannot {DO[cmd.action]} in this scene.")
            return cmd.action, None
        if cmd.action not in ALLOWED:
            ask(
                f"I did not understand that as a robot command. Try: {self.world.demo[0] if self.skills else 'put the needle in the tray'}."
            )
        return cmd.action, None

    def _elsewhere(self, skill) -> None:
        """A skill that belongs to another scene: say where to find it."""
        if not self.skills or skill in self.skills:
            return
        there = [w.title for w in WORLDS.values() if skill in w.able]
        if there:
            refuse(
                f"There is nothing here to {DO[skill].split()[0]}. Open the scene '{there[0]}' for that."
            )

    # --- 2. does the JSON match what the user actually said? ------------
    def _words(self, text: str, cmd: Command):
        t, said = normalise(text), mentions(text, self.known)
        obj, target = canonical(cmd.object, self.known), canonical(cmd.target, self.known)
        # "write stop at the scroll": the words are not a place
        if cmd.action in ("draw", "write", "play"):
            return self._skill_words(t, said, cmd)
        t_neg = re.sub(
            r"(don'?t|do not|never|not) (to )?(touch|hit|cross|go (near|through|over))", " ", t
        )
        if NEGATION.search(t_neg):
            ask("That sounds like something not to do. Please say what the robot should do.")
        if said.get("vessel") is False and "vessel" not in (obj, target):
            refuse(
                "You mentioned the vessel, which is a forbidden zone. Please give a command that keeps away from it."
            )
        if not re.search(rf"\b({ACTION_VERBS[cmd.action]})\b", t):
            ask(
                f"I understood '{cmd.action.replace('_', ' ')}', but your words do not clearly say that. Please rephrase."
            )
        for role, name in (("object", obj), ("place", target)):
            if (
                name
                and name not in VAGUE_THINGS | VAGUE_PLACES
                and name not in said
                and not re.search(rf"\b{re.escape(name)}", t)
            ):
                ask(
                    f"You did not name the {role} '{name}', so I will not assume it. What do you mean exactly?"
                )
        used_here = (
            obj,
            target,
            *(
                {"pearls", "cup", "glass"}
                if cmd.action == "pour"
                else (
                    {"spill", "sponge"}
                    if cmd.action == "wipe"
                    else {"paper"} if cmd.action == "erase" else ()
                )
            ),
        )
        missed = [
            n
            for n, avoid in said.items()
            if not avoid and n not in used_here and cmd.action != "tidy"
        ]
        if cmd.action == "press":
            key, named = re.sub(
                r"\b(the|key|note)\b", " ", normalise(cmd.object or cmd.target or "")
            ).strip(), self._keys_named(t)
            missed += [k for k in named if k.lower() != key]
            if not named and key in {k.lower() for k in self.world.keys}:
                ask(
                    f"You did not name the object '{key}', so I will not assume it. What do you mean exactly?"
                )
        if missed:
            ask(
                f"You also mentioned the {' and the '.join(missed)}, and I am not sure what to do with it. One step at a time, please."
            )
        given = numbers(text)
        p = cmd.position_cm
        used = ([p.x, p.y] + ([p.z] if p.z is not None else []) if p else []) + (
            [cmd.distance_cm] if cmd.distance_cm else []
        )
        for v in used:
            if not any(math.isclose(v, g, abs_tol=1e-6) for g in given):
                ask(
                    f"The number {v:g} was not in your command. Please repeat it with the exact numbers."
                )
        if cmd.direction and not re.search(
            {
                "left": r"\bleft",
                "right": r"\bright",
                "forward": r"\b(forward|ahead|front|away)",
                "back": r"\bback",
                "up": r"\b(up|higher|raise|lift)",
                "down": r"\b(down|lower)",
            }[cmd.direction],
            t,
        ):
            ask(f"You did not say '{cmd.direction}'. Which direction do you mean?")
        return "the JSON says only what you said", None

    def _keys_named(self, t: str) -> list[str]:
        """The keys in the user's words, longest name first, so "high C" is never read as "C"."""
        found = []
        for k in sorted(self.world.keys, key=len, reverse=True):
            # "a key" is not the key A
            t, n = re.subn(
                rf"\b{re.escape(k.lower())}\b" + (r"(?! \w)" if k == "A" else ""), " ", t
            )
            found += [k] * bool(n)
        return found

    def _skill_words(self, t: str, said: dict, cmd: Command):
        if not re.search(rf"\b({ACTION_VERBS[cmd.action]})\b", t):
            ask(
                f"I understood '{DO[cmd.action]}', but your words do not clearly say that. Please rephrase."
            )
        what = normalise(cmd.object or "")
        if NEGATION.search(t.replace(what, " ") if what else t):
            ask("That sounds like something not to do. Please say what the robot should do.")
        known = SHAPE_WORDS if cmd.action == "draw" else TUNE_WORDS if cmd.action == "play" else {}
        if (
            what
            and what not in t
            and not any(
                re.search(rf"\b{re.escape(w)}", t) for w in known.get(canonical(what, known), ())
            )
        ):
            ask(f"You did not say '{what}'. What should I {cmd.action}?")
        tool = canonical(cmd.tool, self.known)
        if cmd.action != "play":
            rest = mentions(t.replace(what, " ", 1) if what else t, self.known)
            pens = [n for n, avoid in rest.items() if n in self.world.pens and not avoid]
            if tool and tool not in pens:
                ask(f"You did not name the {tool}. Which pen should I use?")
            if [p for p in pens if p != tool]:
                ask(
                    f"You also mentioned the {' and the '.join(p for p in pens if p != tool)}. Which pen should I use?"
                )
            if "vessel" in rest and not rest["vessel"]:
                refuse(
                    "You mentioned the vessel, which is a forbidden zone. Please give a command that keeps away from it."
                )
        for v in ([cmd.position_cm.x, cmd.position_cm.y] if cmd.position_cm else []):
            if not any(math.isclose(v, g, abs_tol=1e-6) for g in numbers(t)):
                ask(
                    f"The number {v:g} was not in your command. Please repeat it with the exact numbers."
                )
        return "the JSON says only what you said", None

    # --- 3. objects, places and what is missing --------------------------
    def _resolve(self, cmd: Command, state: P.RobotState):
        a, obj, target = (
            cmd.action,
            canonical(cmd.object, self.known),
            canonical(cmd.target, self.known),
        )
        obj, target = self._which(obj, state), self._which(target, state)
        self._found(state, obj, target)
        if a in SKILLS:
            return self._skill(cmd, a, obj, target, state)
        obj = None if obj in VAGUE_THINGS else obj
        # Never carry out half of a request: every filled-in field must be used by the action.
        extra = [
            n
            for n, v in (
                ("place", target),
                ("position", cmd.position_cm),
                ("direction", cmd.direction),
                ("distance", cmd.distance_cm),
            )
            if v is not None
        ]
        if a == "pick" and extra and not (cmd.direction == "up" and extra == ["direction"]):
            ask(
                f"I understood 'pick up', but also a {extra[0]}. Should I only pick it up, or also put it somewhere?"
            )
        if a == "move" and obj not in (None, target, "gripper", "arm", "robot", "hand"):
            ask(
                f"Should I carry the {obj} there, or only move the gripper? To carry it, say: put the {obj} in the tray."
            )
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

    def _found(self, state, *names) -> None:
        """When the robot works from its own camera, it knows only the things that it has found."""
        for n in names:
            if n in state.objects and state.objects[n][2] < LOST:
                ask(f"I have not found the {n} with my camera. Say: scan the table.")

    def _which(self, name, state) -> str | None:
        """'the pen' when there are four pens: the one in the hand, or a question."""
        if name is None or name in self.known:
            return name
        family = [o for o in self.scene.objects if o.split()[-1] == re.sub(r"s$", "", name) != o]
        if family and state.holding not in family:
            ask(f"Which {name} do you mean? I can see: {', '.join(family)}.")
        return state.holding if family else name

    # --- 3b. the same for the skills of this scene -------------------------
    def _skill(self, cmd: Command, a: str, obj, target, state: P.RobotState):
        w, held = self.world, state.holding
        obj = None if obj in VAGUE_THINGS else obj
        if a in ("draw", "write"):
            pen = (
                canonical(cmd.tool, self.known)
                if cmd.tool
                else held if held in w.pens else w.pens[-1]
            )
            if pen not in w.pens:
                refuse(f"There is no '{cmd.tool}' here. I have: {', '.join(w.pens)}.")
            self._found(state, pen)
            if held and held not in w.pens:
                refuse(f"The gripper is already holding the {held}. Put it down first.")
            if a == "draw":
                name = canonical(cmd.object, SHAPE_WORDS)
                if name is None or name in VAGUE_THINGS:
                    ask(f"What should I draw? I know: {', '.join(SHAPES)}.")
                if name not in SHAPES:
                    refuse(f"I have not learned to draw '{name}' yet. I know: {', '.join(SHAPES)}.")
            else:
                name = (cmd.object or "").strip(" .\"'\u201c\u201d")
                if not name:
                    ask("What should I write? For example: write hello.")
            at = (cmd.position_cm.x / 100, cmd.position_cm.y / 100) if cmd.position_cm else None
            lines, why = K.layout(a, name, w, state.facts.get("paper", []), at, self.size)
            if why == "full":
                ask("There is no free space left on the paper for that. Say: new paper.")
            if why == "edge":
                refuse(
                    "That would go over the edge of the paper. Choose a place nearer to its middle."
                )
            if why:
                ask(
                    "That is too long for the paper, or has letters I cannot write. Try a shorter text."
                )
            return f"{a}: {name}, {pen}", (a, pen, lines, name)
        if a == "erase":
            return "a new sheet", ("erase",)
        if a == "play":
            name = canonical(cmd.object, TUNE_WORDS)
            if name is None or name in VAGUE_THINGS or name in ("music", "song", "tune", "piano"):
                ask(f"What should I play? I know: {', '.join(TUNES)}.")
            if name not in TUNES:
                refuse(f"I have not learned '{name}' yet. I know: {', '.join(TUNES)}.")
            self._empty(state)
            return f"tune: {name}", ("keys", TUNES[name], dict(kind="play", name=name))
        if a == "press":
            keys = {k.lower(): k for k in w.keys}
            name = keys.get(
                re.sub(
                    r"\b(the|key|note)\b", " ", normalise(cmd.object or cmd.target or "")
                ).strip()
            )
            if name is None:
                (ask if obj is None else refuse)(f"I can press: {', '.join(w.keys)}.")
            self._empty(state)
            return f"press: {name}", ("keys", [(name, 1)], dict(kind="press", name=name))
        if a == "pour":
            if obj not in (None, "pearls", w.pours[0]) or target not in (None, "glass"):
                refuse(f"I can only pour the pearls from the {w.pours[0]} into the glass.")
            if held not in (None, w.pours[0]):
                refuse(f"The gripper is already holding the {held}. Put it down first.")
            if state.facts["in_glass"] >= 0.8 * state.facts["pearls"]:
                refuse("The pearls are already in the glass. Press Reset to start again.")
            self._found(state, w.pours[0])
            return "pearls into the glass", ("pour",)
        if a == "wipe":
            if obj not in (None, "spill", "table") and target not in ("spill", "table"):
                refuse(f"I can only wipe the spill. I cannot wipe the {obj}.")
            if held not in (None, *w.wipes):
                refuse(f"The gripper is already holding the {held}. Put it down first.")
            self._found(state, *w.wipes)
            return "the spill", ("wipe",)
        if a == "look":
            target = target or obj
            if target is None and not cmd.position_cm:
                ask(
                    f"What should I look at? I can see: {', '.join([*self.scene.objects, *w.spots, *w.keys])}."
                )
            if target == "vessel":
                refuse(
                    "I would have to hold the camera over the vessel, and that is a forbidden zone. You can see it from the side in the big view."
                )
            if target and target == held:
                refuse(
                    f"The {target} is in my hand, right in front of my camera. You see it in the arm camera's picture."
                )
            return f"look at {target or 'a position'}", (
                "look",
                target,
                self._where(cmd, target, state),
            )
        if a == "scan":
            self._empty(state)
            return "the whole table", ("scan",)
        if a == "tidy":
            self._found(state, *state.objects)
            self._then = self.leftovers(state)
            if not self._then:
                refuse("Everything is already in its place.")
            first, self._then = self._then[0], self._then[1:]
            return self._resolve(first, state)
        if held not in w.pens:
            # To wave or dance the hand turns over. Small things slip then, and a cup would spill.
            self._empty(state)
        return a, (a,)

    def _empty(self, state) -> None:
        if state.holding:
            refuse(f"The gripper is already holding the {state.holding}. Put it down first.")

    def _where(self, cmd, target, state) -> tuple[float, float]:
        w = self.world
        if target in ("spill", "glass", "paper", "piano"):
            box = w.spill if target == "spill" else w.paper if target == "paper" else ()
            return (
                ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2)
                if box
                else w.glass[:2] if target == "glass" else (0.27, -0.205)
            )
        if target in w.keys:
            return w.keys[target][:2]
        if target == "tray" and not w.tray:
            a, b, c, d = w.tray_box
            return (a + b) / 2, (c + d) / 2
        return self._gripper_target(
            cmd.model_copy(update=dict(target=target, direction=None)), target, state
        )[:2]

    def leftovers(self, state) -> list[Command]:
        """What is still to do to have everything in its place. Plain code, no language model."""
        w, out, put = (
            self.world,
            [],
            lambda o, t: Command(action="pick_and_place", object=o, target=t),
        )
        away = lambda o: math.dist(state.objects[o][:2], w.homes[o]) > 0.012
        if w.stack:
            names = list(state.objects)
            towers = {
                o: 1
                + sum(rests_on(state.objects[o], p) for q, p in state.objects.items() if q != o)
                for o in names
            }
            top = max(names, key=towers.get)
            under = [o for o in names if o == top or rests_on(state.objects[top], state.objects[o])]
            for o in sorted((o for o in names if o not in under), key=lambda o: -towers[o]):
                out.append(put(o, top))
                top = o
            return out
        for g in w.goals:
            x, y, z, _ = state.objects.get(g.object, (0, 0, 0, 0))
            if g.kind == "spot" and math.dist((x, y), w.spots[g.spot]) > 0.025:
                out.append(put(g.object, g.spot))
            if g.kind == "tray" and not (
                w.tray_box[0] < x < w.tray_box[1] and w.tray_box[2] < y < w.tray_box[3]
            ):
                out.append(put(g.object, "tray"))
        if w.pens and state.holding:
            out.append(put(state.holding, "tray"))
        if w.spill and state.facts["wiped"] < 0.9:
            out.append(Command(action="wipe"))
        out += [
            Command(
                action="pick_and_place",
                object=o,
                position_cm=dict(x=100 * w.homes[o][0], y=100 * w.homes[o][1]),
            )
            for o in ((*w.wipes, *w.pours[:1]))
            if away(o) and not (o in w.wipes and out)
        ]
        # First what is in the hand, then what lies in the way of the others
        out.sort(key=lambda c: c.object != state.holding)
        order = []
        while out:
            order.append(next((c for c in out if not self._in_the_way(c, out, state)), out[0]))
            out.remove(order[-1])
        return order

    def _in_the_way(self, cmd: Command, others: list[Command], state) -> bool:
        """Does something that still has to move lie where this thing belongs?"""
        w, p = self.world, cmd.position_cm
        place = (
            (p.x / 100, p.y / 100)
            if p
            else w.spots.get(cmd.target)
            or cmd.object in w.objects
            and w.objects[cmd.object].tray_slot
        )
        return bool(place) and any(
            c.object != cmd.object
            and c.object in state.objects
            and math.dist(state.objects[c.object][:2], place) < C.MIN_OBJECT_SPACING
            for c in others
        )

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
        return next(
            (o for o, p in state.objects.items() if o != obj and rests_on(p, state.objects[obj])),
            None,
        )

    def _known_place(self, target) -> None:
        if target == "vessel":
            refuse(
                "The vessel is a forbidden zone. The robot may not go to it, over it or put anything on it."
            )
        if target in {"hand", "hands", "me", "user", "person"}:
            refuse(
                "I cannot hand things to a person. I can put it in the tray, or at a spot on the table such as x 30 y -20."
            )
        if target in VAGUE_PLACES | VAGUE_THINGS:
            ask(
                f"'{target}' is not exact enough. Name the tray, or give a position such as x 30 y -20."
            )
        if target is not None and target not in self.known:
            places = (
                ["tray"] * (self.world.tray or bool(self.world.upright)) + list(self.world.spots)
                if self.skills
                else ["tray"]
            )
            refuse(
                f"There is no '{target}' here. Known places: {', '.join([*places, 'or a position such as x 30 y -20'])}."
            )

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
        if self.world.upright and target != "tray":
            refuse(f"The {obj} can only stand in the tray. Say: put the {obj} in the tray.")
        if target != "tray" and (
            target in self.world.solid
            or target in self.world.keys
            or target in ("paper", "piano", "glass", "spill")
        ):
            refuse(
                f"I cannot put the {obj} there. Name a free position on the table, such as x 30 y -20."
            )
        if target in self.scene.objects:
            refuse(
                f"I cannot put the {obj} on the {target}. Use the tray or a free position on the table."
            )
        if target == "tray" and (cmd.position_cm or cmd.direction):
            ask("You gave both the tray and a position. Which one do you mean?")
        if target == "tray":
            x, y, *_ = state.objects[obj]
            box = self.world.tray_box
            if not self.world.tray and not self.world.upright:
                refuse(
                    "There is no tray in this scene. Name a free position on the table, such as x 30 y -20."
                )
            if obj != state.holding and box[0] < x < box[1] and box[2] < y < box[3]:
                refuse(
                    f"The {obj} is already in the tray. To see it again, press Reset, or name a spot such as: put the {obj} at x 30 y -20."
                )
            return self.scene.objects[obj].tray_slot, True
        if cmd.position_cm:
            return (cmd.position_cm.x / 100, cmd.position_cm.y / 100), False
        if cmd.direction:
            if cmd.distance_cm is None:
                ask(f"How far {cmd.direction} should I move the {obj}, in centimetres?")
            if cmd.direction in ("up", "down"):
                ask(
                    f"I can only put the {obj} down on the table or in the tray. Where should it go?"
                )
            base = state.pose.xyz if state.holding == obj else state.objects[obj]
            d = STEP[cmd.direction]
            return (
                base[0] + d[0] * cmd.distance_cm / 100,
                base[1] + d[1] * cmd.distance_cm / 100,
            ), False
        ask(f"Where should I put the {obj}? For example: in the tray.")

    def _gripper_target(self, cmd, target, state) -> tuple[float, float, float]:
        self._known_place(target)
        if sum(v is not None for v in (target, cmd.position_cm, cmd.direction)) > 1:
            ask("That gives more than one destination. Which one do you mean?")
        if cmd.position_cm:
            p = cmd.position_cm
            return p.x / 100, p.y / 100, self.world.high if p.z is None else p.z / 100
        if cmd.direction:
            if cmd.distance_cm is None:
                ask(f"How far {cmd.direction}, in centimetres?")
            return tuple(state.pose.xyz + np.array(STEP[cmd.direction]) * cmd.distance_cm / 100)
        if target in self.scene.objects:
            return (*state.objects[target][:2], self.world.high)
        if target in self.scene.world.spots:
            return (*self.scene.world.spots[target], self.world.high)
        if target == "tray" and self.world.tray:
            return 0.300, 0.260, self.world.high
        if target in self.known and target != "tray" or target == "tray" and self.world.upright:
            return (*self._where(cmd, target, state), self.world.high)
        ask(
            "Where should I move to? Name the tray, an object, a position, or a direction with a distance."
        )

    # --- 4. workspace ----------------------------------------------------
    def _inside(self, x, y, z, what) -> None:
        r, _ = to_cyl(x, y)
        cm = f"x {x*100:.0f}, y {y*100:.0f}, z {z*100:.0f} cm"
        if z < C.Z_MIN:
            refuse(f"That would push the gripper into the table ({what}: {cm}).")
        if z > C.Z_MAX:
            refuse(f"That is higher than the {C.Z_MAX*100:.0f} cm limit ({what}: {cm}).")
        if r > C.R_MAX or abs(y) > C.Y_ABS_MAX:
            refuse(
                f"That is outside the robot's reach ({what}: {cm}). The limit is {C.R_MAX*100:.0f} cm from the base."
            )
        if r < C.R_MIN or x < C.X_MIN:
            refuse(f"That is too close to, or behind, the robot's base ({what}: {cm}).")

    def _workspace(self, goal, state):
        kind = goal[0]
        if kind == "pick" or (kind == "place" and not goal[4]):
            x, y, z, _ = state.objects[goal[1]]
            self._inside(x, y, max(z, C.GRASP_Z), goal[1])
        if kind == "move":
            self._inside(*goal[1], "target")
        box, inside = (
            self.world.tray_box,
            lambda x, y, by=0.0: box[0] - by < x < box[1] + by and box[2] - by < y < box[3] + by,
        )
        if kind == "place" and not goal[3]:
            _, obj, (x, y), *_ = goal
            self._inside(x, y, C.GRASP_Z, "target")
            # On top of something, the path check measures the wall
            if self.world.tray and inside(x, y, 0.05) and not goal[5]:
                refuse(
                    "That position is on or right next to the tray. Say 'in the tray', or pick a spot further away."
                )
        if kind == "place":
            _, obj, (x, y), on_tray, _, base = goal
            for other, (ox, oy, *_rest) in state.objects.items():
                # A stand has its own place for each thing
                if on_tray and self.world.upright:
                    break
                # Behind the tray's wall: the path check measures it exactly
                if on_tray and self.skills and not inside(ox, oy):
                    continue
                if (
                    other != obj
                    and not (base and math.hypot(x - ox, y - oy) < 0.022)
                    and math.hypot(x - ox, y - oy) < C.MIN_OBJECT_SPACING
                ):
                    refuse(
                        f"The {other} is already there, or closer than {C.MIN_OBJECT_SPACING*100:.1f} cm."
                    )
        return "inside reach and height limits", None

    # --- 5. the whole path -------------------------------------------------
    def _plan(self, goal, state, route):
        kind, w = goal[0], self.world
        if kind in ("draw", "write"):
            return K.plan_draw(state, w, goal[1], goal[2], dict(kind=kind, name=goal[3]), route)
        if kind == "keys":
            return K.plan_keys(state, w, goal[1], goal[2], route)
        if kind == "pour":
            return K.plan_pour(state, w, dict(kind="pour"), route)
        if kind == "wipe":
            return K.plan_wipe(state, w, dict(kind="wipe"), route)
        if kind == "look":
            return K.plan_look(state, *goal[2], route)
        if kind in ("wave", "dance", "scan"):
            return getattr(K, f"plan_{kind}")(state, route)
        if kind == "home":
            return P.plan_home(state, route)
        if kind == "pick":
            return P.plan_pick(state, goal[1], route)
        if kind == "move":
            return P.plan_move(state, *goal[1], route)
        _, obj, (x, y), on_tray, carrying, base = goal
        top = state.objects[base][2] + state.specs[base].rest_z if base else 0.0
        return (P.plan_place if carrying else P.plan_pick_place)(
            state, obj, x, y, on_tray, route, top
        )

    def _path(self, goal, state, qpos):
        problem = ""
        # Outside the lab the way round the zone may also be one flowing move.
        routes = (
            P.ROUTES
            if not self.skills
            else ("sweep", "direct") if goal[0] == "home" else ("direct", "sweep", "around")
        )
        # Near the zone: turning a long object on the spot can bring it 4 cm closer
        if self.pose_gap(qpos, qpos[self.scene.arm_q], state.holding) < C.VESSEL_MARGIN + 0.045:
            routes += tuple(a + r for a in P.ASIDE for r in routes)
        for route in routes:
            try:
                plan = self._plan(goal, state, route)
            except Unreachable as e:
                problem = problem or f"The arm cannot reach that: {e}."
                continue
            bad, gap = self.measure(plan, qpos, state)
            if bad is None:
                n = sum(len(m.q) for m in plan.moves)
                self._detour = problem
                return (
                    f"{n} arm poses checked, closest to the vessel {gap*100:.1f} cm, route '{route}'",
                    (plan, gap),
                )
            problem, self._failed = bad, plan
        refuse(problem)

    def after(
        self, d: Decision, state: P.RobotState, qpos: np.ndarray
    ) -> tuple[P.RobotState, np.ndarray]:
        """The table as it should look once an approved plan is done, so that the next step can be checked before
        anything moves. Call it right after check(): the private copy then stands at the end of that plan.
        """
        facts = dict(state.facts)
        if d.plan is None:  # a new sheet of paper
            return replace(state, facts=facts | dict(paper=[])), qpos
        held, width, about = state.holding, state.width, d.plan.about
        for st in d.plan.steps:
            if isinstance(st, P.Grip):
                held, width = st.grasp or (None if st.release else held), st.width
        kind = about.get("kind")
        if kind in ("draw", "write"):
            facts["paper"] = [
                *facts.get("paper", []),
                *(p for line in about["lines"] for p in line),
            ]
        if kind == "pour":
            facts["in_glass"] = facts["pearls"]
        if kind == "wipe":
            facts["wiped"] = 1.0
        facts["done"] = [
            *facts.get("done", []),
            dict(kind=kind, name=about.get("name", ""), ok=True),
        ]
        q = self.scratch.qpos.copy()
        return P.snapshot(self.scene, self.scratch, q[self.scene.arm_q], width, held, facts), q

    def measure(
        self, plan: P.Plan, qpos: np.ndarray, state: P.RobotState
    ) -> tuple[str | None, float]:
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
            others = [
                g
                for o in self.scene.objects
                if o != held and o not in st.near
                for g in s.obj_geoms[o]
            ]
            others += [g for name, gs in s.solid.items() if name not in st.near for g in gs]
            walls, poses = self.walls if st.label != "rise" else [], st.q
            limits, thing = (C.OBSTACLE_MARGIN, C.OBSTACLE_MARGIN / 2), (
                s.obj_geoms[held] if held else []
            )
            parts = [(self.hand + thing, *limits)]
            # A thing that leans on the tray wall may be lifted along it, but it never gets
            # closer. The hand keeps its full distance
            if held and st.label == "lift":
                parts = [
                    (self.hand, *limits),
                    (
                        thing,
                        *(
                            min(v, s.min_distance(d, thing, what, 0.02) - 0.0003)
                            for v, what in zip(limits, (others, walls))
                        ),
                    ),
                ]
            if st.t is not None:
                way, most = np.abs(np.diff(st.q, axis=0)), C.MAX_JOINT_SPEED * 1.001
                if (way > most * np.diff(st.t)[:, None] + 1e-9).any():
                    return (
                        f"The arm would have to move faster than its speed limit ({st.label}).",
                        least,
                    )
                poses = st.q[self._spread(st.q)]
            for q in poses:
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
                leaning = abs(q[1] + q[2] + q[3] - math.pi) > 0.02
                if (d.site_xpos[s.tcp][2] < state.high - 1e-3 or leaning) and (
                    others or walls or leaning
                ):
                    for mine, room, wall_room in parts:
                        if (
                            leaning
                            and s.min_distance(d, mine, [self.table], 0.02) < C.OBSTACLE_MARGIN
                        ):
                            return f"The arm would hit the table ({st.label}).", least
                        if others and s.min_distance(d, mine, others, 0.02) < room:
                            return f"The arm would hit another object ({st.label}).", least
                        if walls and s.min_distance(d, mine, walls, 0.02) < wall_room:
                            return f"The arm would hit the tray wall ({st.label}).", least
        return None, least

    @staticmethod
    def _spread(q: np.ndarray, most: float = 0.02) -> np.ndarray:
        """Timed moves have very many samples. Measure one for every 0.02 rad of joint movement (6 mm or less at the hand)."""
        far = np.concatenate([[0], np.cumsum(np.abs(np.diff(q, axis=0)).max(axis=1))])
        return np.unique(np.append(np.searchsorted(far, np.arange(0, far[-1], most)), len(q) - 1))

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

    def low_gap(self, held: str | None, near: tuple = ()) -> float:
        """Distance from the hand to everything on the table, in the pose that pose_gap() measured last."""
        s = self.scene
        others = [g for o in s.objects if o != held for g in s.obj_geoms[o]] + [
            g for n, gs in s.solid.items() if n not in near for g in gs
        ]
        mine = self.hand + (s.obj_geoms[held] if held else [])
        return s.min_distance(self.scratch, mine, others + self.walls, 0.02)

    def _hand_frame(self, d):
        return d.site_xpos[self.scene.tcp], d.site_xmat[self.scene.tcp].reshape(3, 3)

    def _attach(self, d, name):
        p, R = self._hand_frame(d)
        a = self.scene.obj_q[name]
        M = np.zeros(9)
        mujoco.mju_quat2Mat(M, d.qpos[a + 3 : a + 7])
        return R.T @ (d.qpos[a : a + 3] - p), R.T @ M.reshape(3, 3)

    def _carry(self, d, name, attach) -> None:
        p, R = self._hand_frame(d)
        a = self.scene.obj_q[name]
        q = np.zeros(4)
        mujoco.mju_mat2Quat(q, (R @ attach[1]).ravel())
        d.qpos[a : a + 3], d.qpos[a + 3 : a + 7] = p + R @ attach[0], q
        mujoco.mj_kinematics(self.scene.model, d)

    def _describe(self, goal, gap) -> str:
        kind = goal[0]
        skill = {
            "draw": lambda: f"Drawing: {goal[3]}, with the {goal[1]}",
            "write": lambda: f"Writing '{goal[3]}' with the {goal[1]}",
            "keys": lambda: (
                f"Playing: {goal[2]['name']}"
                if goal[2]["kind"] == "play"
                else f"Pressing: {goal[2]['name']}"
            ),
            "pour": lambda: "Pouring the pearls into the glass",
            "wipe": lambda: "Wiping the counter",
            "wave": lambda: "Hello! Waving",
            "dance": lambda: "Dancing",
            "scan": lambda: "Looking over the whole table with my camera",
            "look": lambda: f"Looking at the {goal[1]}" if goal[1] else "Looking at that spot",
        }.get(kind)
        if skill:
            return (
                f"{skill()}. The whole path stays at least {gap*100:.1f} cm from the vessel zone."
            )
        what = {
            "home": "Going home",
            "pick": f"Picking up the {goal[1] if len(goal) > 1 else ''}",
            "move": "Moving the gripper",
        }.get(goal[0])
        if goal[0] == "place":
            x, y = goal[2]
            spot = next((n for n, p in self.scene.world.spots.items() if p == (x, y)), None)
            what = f"Putting the {goal[1]} " + (
                "in the tray"
                if goal[3]
                else (
                    f"on the {goal[5]}"
                    if goal[5]
                    else (
                        self.scene.world.place(spot)
                        if spot
                        else f"at x {x*100:.0f}, y {y*100:.0f} cm"
                    )
                )
            )
        return f"{what}. The whole path stays at least {gap*100:.1f} cm from the vessel zone."

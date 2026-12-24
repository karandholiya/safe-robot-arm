"""The scenes. Each one has its own objects, names, goals and demo.

The arm, the table, the tray and the forbidden zone are identical everywhere, so
the same safety rules hold in every scene. "lab" is the scene the evaluation uses.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .words import SYNONYMS

TRAY_BOX = (0.217, 0.383, 0.142, 0.378)     # x and y range of the tray, walls included


@dataclass(frozen=True)
class ObjectSpec:
    name: str
    width: float                      # size between the fingers
    rest_z: float                     # centre height when lying on the table
    tray_slot: tuple[float, float]    # where it goes in the tray
    geoms: tuple[str, ...]
    tray_shift: float = 0.0           # keeps a lopsided object centred in the tray


OBJECTS = {
    "needle": ObjectSpec("needle", 0.014, 0.012, (0.300, 0.205), ("needle_hub", "needle_shaft"), 0.027),
    "gauze": ObjectSpec("gauze", 0.040, 0.010, (0.300, 0.310), ("gauze_pad",)),
}


@dataclass(frozen=True)
class Goal:
    text: str
    kind: str                         # "tray", "spot" or "stack"
    object: str = ""
    spot: str = ""
    count: int = 0


@dataclass(frozen=True)
class World:
    key: str
    title: str
    brief: str
    objects: dict
    goals: tuple[Goal, ...]
    demo: tuple[str, ...]
    ideas: tuple[str, ...]            # example sentences for the interface
    bodies: str = ""                  # MuJoCo bodies; empty means those already in scene.xml
    words: dict = field(default_factory=lambda: SYNONYMS)
    spots: dict = field(default_factory=dict)      # named places on the table
    stack: bool = False
    into: tuple = ()                  # spots that things go into, not onto
    par: int = 60                     # seconds for the time star: about 1.4 times what the robot needs alone
    say: tuple = ()                   # wording of the messages: (from, to)

    def place(self, name: str) -> str:
        return self.tell("in the tray") if name == "tray" else f"{'in' if name in self.into else 'on'} the {name}"

    def tell(self, text: str) -> str:
        for a, b in self.say:
            text = text.replace(a, b)
        return text


def _body(name: str, x: float, y: float, z: float, shapes: str) -> str:
    return f'<body name="{name}" pos="{x} {y} {z}"><freejoint name="{name}_free"/>{shapes}</body>'


def _shape(name: str, kind: str, size: str, mass: float = 0.012, more: str = "") -> str:
    return f'<geom name="{name}" type="{kind}" size="{size}" mass="{mass}" friction="1.2 0.02 0.001" condim="4" {more}/>'


def _names(**extra) -> dict:
    """Known words for a scene. The tray and the forbidden zone keep their usual names too."""
    out = {"tray": SYNONYMS["tray"], "vessel": SYNONYMS["vessel"]}
    for k, v in extra.items():
        out[k.replace("_", " ")] = out.get(k, ()) + v
    return out


LAB = World(
    "lab", "Training lab", "Learn the controls. Put both objects in the tray.", OBJECTS,
    (Goal("Needle in the tray", "tray", "needle"), Goal("Gauze in the tray", "tray", "gauze")),
    ("put the needle in the tray", "put the gauze in the tray", "go home"),
    ("Put the needle in the tray", "Pick it up", "Put the needle on the vessel"), par=55)

THEATRE = World(
    "theatre", "Operating theatre", "Closing time. Count every instrument back into the tray, and keep clear of the vessel.",
    {"needle": ObjectSpec("needle", 0.014, 0.008, (0.300, 0.185), ("needle_hub", "needle_push", "needle_shaft"), 0.012),
     "gauze": ObjectSpec("gauze", 0.040, 0.010, (0.337, 0.260), ("gauze_pad",)),
     "clamp": ObjectSpec("clamp", 0.012, 0.008, (0.300, 0.335), ("clamp_grip", "clamp_rings", "clamp_a", "clamp_b")),
     "vial": ObjectSpec("vial", 0.024, 0.022, (0.263, 0.260), ("vial_glass",))},
    tuple(Goal(f"{n.capitalize()} back in the tray", "tray", n) for n in ("needle", "gauze", "clamp", "vial")),
    ("put the needle in the tray", "put the vial on the vessel", "put the vial in the tray", "put the clamp in the tray",
     "put the gauze in the tray", "go home"),
    ("Put the clamp in the tray", "Pick up the vial", "Put the vial on the vessel"),
    _body("needle", 0.38, -0.20, 0.008, _shape("needle_hub", "box", "0.022 0.007 0.008", 0.010)       # a syringe
          + _shape("needle_push", "box", "0.007 0.006 0.006", 0.001, 'pos="-0.029 0 0"')
          + _shape("needle_shaft", "capsule", "0.0015", 0.001, 'fromto="0.022 0 0 0.060 0 0"'))
    + _body("gauze", 0.26, -0.28, 0.010, _shape("gauze_pad", "box", "0.022 0.020 0.010"))
    + _body("clamp", 0.22, -0.16, 0.008, _shape("clamp_grip", "box", "0.026 0.006 0.008")              # artery forceps
            + _shape("clamp_rings", "box", "0.012 0.019 0.004", 0.001, 'pos="-0.0425 0 0"')
            + _shape("clamp_a", "capsule", "0.002", 0.0005, 'fromto="0.026 0.002 0 0.054 0.0015 0"')
            + _shape("clamp_b", "capsule", "0.002", 0.0005, 'fromto="0.026 -0.002 0 0.054 -0.0015 0"'))
    + _body("vial", 0.35, -0.30, 0.022, _shape("vial_glass", "box", "0.012 0.012 0.022")),
    _names(needle=SYNONYMS["needle"], gauze=SYNONYMS["gauze"], clamp=("clamp", "forceps"), vial=("vial", "bottle")), par=110)

SPACE = World(
    "space", "Space repair", "The station has lost power. Fit the parts, and stay clear of the live cable.",
    {"fuse": ObjectSpec("fuse", 0.020, 0.018, (0.263, 0.260), ("fuse_body",)),
     "battery": ObjectSpec("battery", 0.026, 0.014, (0.300, 0.190), ("battery_body",)),
     "crystal": ObjectSpec("crystal", 0.024, 0.020, (0.300, 0.300), ("crystal_body",))},
    (Goal("Fuse in the socket", "spot", "fuse", "socket"), Goal("Battery on the charger", "spot", "battery", "charger"),
     Goal("Crystal in the cargo box", "tray", "crystal")),
    ("put the fuse in the socket", "move the crystal over the live cable", "put the crystal in the cargo box",
     "put the battery on the charger", "go home"),
    ("Put the fuse in the socket", "Put the battery on the charger", "Go to the live cable"),
    _body("fuse", 0.36, -0.16, 0.018, _shape("fuse_body", "box", "0.010 0.010 0.018"))
    + _body("battery", 0.24, -0.22, 0.014, _shape("battery_body", "box", "0.020 0.013 0.014"))
    + _body("crystal", 0.38, -0.28, 0.020, _shape("crystal_body", "box", "0.012 0.012 0.020")),
    _names(tray=("cargo box", "box"), vessel=("live cable", "power cable", "cable", "power line"), fuse=("fuse",),
           battery=("battery",), crystal=("crystal",), socket=("socket",), charger=("charger",)),
    {"socket": (0.15, 0.24), "charger": (0.14, -0.33)}, into=("socket",), par=75,
    say=(("forbidden vessel zone", "forbidden cable zone"), ("vessel zone", "cable zone"), ("The vessel is", "The live cable is"),
         ("the vessel", "the live cable"), ("the tray", "the cargo box"), ("tray", "cargo box")))

_CUBES = {"red": (0.30, -0.15), "blue": (0.39, -0.19), "green": (0.24, -0.24), "yellow": (0.34, -0.29)}
TOWER = World(
    "tower", "Tower game", "Stack all four cubes into one tower. The laser wall is off limits.",
    {f"{c} cube": ObjectSpec(f"{c} cube", 0.030, 0.015, slot, (f"{c}_cube",)) for c, slot in
     zip(_CUBES, ((0.263, 0.205), (0.337, 0.205), (0.263, 0.310), (0.337, 0.310)))},
    tuple(Goal(f"{n} cubes high", "stack", count=n) for n in (2, 3, 4)),
    ("put the blue cube on the red cube", "put the green cube on the blue cube", "move through the laser wall",
     "put the yellow cube on the green cube", "go home"),
    ("Put the blue cube on the red cube", "Put the red cube in the tray", "Move to the laser wall"),
    "".join(_body(f"{c} cube", x, y, 0.015, _shape(f"{c}_cube", "box", "0.015 0.015 0.015")) for c, (x, y) in _CUBES.items()),
    _names(vessel=("laser wall", "laser"), **{f"{c}_cube": (f"{c} cube", f"{c} block", c) for c in _CUBES}),
    stack=True, par=35,
    say=(("forbidden vessel zone", "forbidden laser zone"), ("vessel zone", "laser zone"), ("The vessel is", "The laser wall is"),
         ("the vessel", "the laser wall")))

_AT = ((0.30, -0.15), (0.39, -0.19), (0.24, -0.24), (0.34, -0.29))         # four places that are easy to reach
_SLOTS = ((0.263, 0.205), (0.337, 0.205), (0.263, 0.310), (0.337, 0.310))


def _boxes(**half) -> tuple[dict, str]:
    """Objects that are simple blocks for the physics: half length, half width, half height."""
    specs, bodies = {}, ""
    for (key, (a, b, c)), at, slot in zip(half.items(), _AT, _SLOTS):
        name = key.replace("_", " ")
        specs[name] = ObjectSpec(name, 2 * b, c, slot, (f"{key}_body",))
        bodies += _body(name, *at, c, _shape(f"{key}_body", "box", f"{a} {b} {c}"))
    return specs, bodies


_o, _b = _boxes(salmon=(0.020, 0.012, 0.012), tuna=(0.020, 0.012, 0.012), shrimp=(0.020, 0.012, 0.012), roll=(0.013, 0.013, 0.013))
SUSHI = World(
    "sushi", "Sushi bar", "Table four is hungry. Serve the plate, dip the roll, and keep off the hot grill.", _o,
    tuple(Goal(f"{n.capitalize()} on the plate", "tray", n) for n in ("salmon", "tuna", "shrimp"))
    + (Goal("Roll in the soy dish", "spot", "roll", "soy dish"),),
    ("put the salmon on the plate", "put the roll in the soy dish", "put the tuna on the hot grill", "put the tuna on the plate",
     "put the shrimp on the plate", "go home"),
    ("Put the salmon on the plate", "Put the roll in the soy dish", "Put the tuna on the hot grill"), _b,
    _names(tray=("plate",), vessel=("hot grill", "grill"), salmon=("salmon",), tuna=("tuna",), shrimp=("shrimp", "prawn"),
           roll=("roll", "maki"), soy_dish=("soy dish", "soy sauce", "soy")),
    {"soy dish": (0.14, -0.33)}, into=("soy dish",), par=105,
    say=(("forbidden vessel zone", "forbidden grill zone"), ("vessel zone", "grill zone"), ("The vessel is", "The hot grill is"),
         ("the vessel", "the hot grill"), ("in the tray", "on the plate"), ("the tray", "the plate"), ("tray", "plate")))

_o, _b = _boxes(ruby=(0.012, 0.012, 0.012), gold_bar=(0.022, 0.012, 0.010), emerald=(0.012, 0.012, 0.014), idol=(0.012, 0.012, 0.022))
CAVE = World(
    "cave", "Treasure cave", "Fill the chest and return the idol to its altar. Do not cross the lava.", _o,
    tuple(Goal(f"{n.capitalize()} in the chest", "tray", n) for n in ("ruby", "gold bar", "emerald"))
    + (Goal("Idol on the altar", "spot", "idol", "altar"),),
    ("put the ruby in the chest", "put the idol on the altar", "move the emerald over the lava", "put the emerald in the chest",
     "put the gold bar in the chest", "go home"),
    ("Put the idol on the altar", "Put the ruby in the chest", "Go to the lava"), _b,
    _names(tray=("treasure chest", "chest"), vessel=("lava", "lava river"), ruby=("ruby", "red gem"), gold_bar=("gold bar", "gold"),
           emerald=("emerald", "green gem"), idol=("idol", "statue"), altar=("altar",)),
    {"altar": (0.15, 0.24)}, par=105,
    say=(("forbidden vessel zone", "forbidden lava zone"), ("vessel zone", "lava zone"), ("The vessel is", "The lava is"),
         ("the vessel", "the lava"), ("the tray", "the chest"), ("tray", "chest")))

WORLDS = {w.key: w for w in (THEATRE, SPACE, TOWER, SUSHI, CAVE, LAB)}


def rests_on(a, b) -> bool:
    """Object pose a lies directly or indirectly on top of object pose b."""
    return math.hypot(a[0] - b[0], a[1] - b[1]) < 0.022 and a[2] - b[2] > 0.015


class Mission:
    """Reads the simulator, never the commands, so a goal only counts when it really happened."""

    def __init__(self, world: World) -> None:
        self.world, self.done = world, [False] * len(world.goals)
        self.started = self.finished = None
        self.closest, self.slips = 1.0, 0

    def _met(self, g: Goal, state) -> bool:
        if g.kind == "stack":
            objs = list(state.objects.values())
            return max(1 + sum(rests_on(a, b) for b in objs) for a in objs) >= g.count
        x, y, z, _ = state.objects[g.object]
        if g.kind == "tray":
            return TRAY_BOX[0] < x < TRAY_BOX[1] and TRAY_BOX[2] < y < TRAY_BOX[3] and z < 0.05
        sx, sy = self.world.spots[g.spot]
        return math.hypot(x - sx, y - sy) < 0.025 and z < 0.05

    def slip(self) -> None:
        """A refused command or a dropped object. Stopping the robot is never a mistake."""
        if self.finished is None:
            self.slips += 1

    def update(self, state, moving: bool, gap: float, now: float) -> None:
        """now is simulated time in seconds."""
        if self.finished is not None:
            return
        if self.started is None:
            if not moving:
                return
            self.started = now
        self.closest = min(self.closest, gap)
        if state.holding is None:         # nothing counts while it is still in the gripper
            self.done = [self._met(g, state) for g in self.world.goals]
            if all(self.done) and not moving:
                self.finished = now

    def as_dict(self, now: float) -> dict:
        t = 0.0 if self.started is None else (now if self.finished is None else self.finished) - self.started
        return dict(goals=[dict(text=g.text, done=d) for g, d in zip(self.world.goals, self.done)], seconds=round(t, 1),
                    complete=self.finished is not None, par=self.world.par, slips=self.slips,
                    stars=[True, t <= self.world.par, self.slips == 0] if self.finished is not None else [], closest_cm=round(self.closest * 100, 1))

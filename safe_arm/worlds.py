"""The scenes. Each one has its own objects, names, goals and demo.

The arm, the table and the forbidden zone are identical everywhere, so the same
safety rules hold in every scene. "lab" is the scene the evaluation uses. It knows
only the basic actions; the other scenes add skills such as drawing or pouring.
"""

from __future__ import annotations

import functools
import math
import re
from dataclasses import dataclass, field

from . import config as C
from .music import KEYS, TUNES
from .words import SYNONYMS

TRAY_BOX = (0.217, 0.383, 0.142, 0.378)  # x and y range of the tray, walls included


@dataclass(frozen=True)
class ObjectSpec:
    name: str
    width: float  # size between the fingers
    rest_z: float  # centre height when lying on the table
    tray_slot: tuple[float, float]  # where it goes in the tray
    geoms: tuple[str, ...]
    tray_shift: float = 0.0  # keeps a lopsided object centred in the tray


OBJECTS = {
    "needle": ObjectSpec(
        "needle", 0.014, 0.012, (0.300, 0.205), ("needle_hub", "needle_shaft"), 0.027
    ),
    "gauze": ObjectSpec("gauze", 0.040, 0.010, (0.300, 0.310), ("gauze_pad",)),
}


@dataclass(frozen=True)
class Goal:
    text: str
    kind: str  # "tray", "spot" or "stack", or a skill such as "draw"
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
    ideas: tuple[str, ...]  # example sentences for the interface
    bodies: str = ""  # MuJoCo bodies; empty means those already in scene.xml
    words: dict = field(default_factory=lambda: SYNONYMS)
    spots: dict = field(default_factory=dict)  # named places on the table
    stack: bool = False
    into: tuple = ()  # spots that things go into, not onto
    # Seconds for the time star: about 1.4 times what the robot needs alone
    par: int = 60
    say: tuple = ()  # wording of the messages: (from, to)
    # What the robot can do here besides picking and placing
    skills: tuple = ("look", "wave", "dance", "tidy")
    camera: bool = True  # the arm carries its own camera
    tray: bool = True  # the standard tray is on the table
    tray_box: tuple = TRAY_BOX
    tray_floor: float = 0.004
    high: float = C.TRANSIT_Z  # crossing height; higher where tall things stand
    fixtures: str = ""  # MuJoCo bodies that stay where they are: a piano, a glass
    solid: dict = field(default_factory=dict)  # their names -> the shapes the arm must not hit
    upright: str = ""  # objects that can only stand in this holder
    paper: tuple = ()  # x and y range of the paper
    pens: tuple = ()
    # Things to press: name -> x, y, height, finger heading
    keys: dict = field(default_factory=dict)
    tunes: tuple = ()
    # What is poured from, x and y of the glass, height of the hand
    pours: tuple = ()
    glass: tuple = ()  # x, y, half width, height
    spill: tuple = ()  # x and y range
    wipes: tuple = ()  # what wipes it

    @functools.cached_property
    def homes(self) -> dict:
        """Where every object starts."""
        at = re.findall(r'<body name="([\w ]+)" pos="(\S+) (\S+) \S+"><freejoint', self.bodies)
        return {n: (float(x), float(y)) for n, x, y in at}

    def home_of(self, name: str) -> tuple[float, float]:
        return self.homes[name]

    def place(self, name: str) -> str:
        return (
            self.tell("in the tray")
            if name == "tray"
            else f"{'in' if name in self.into else 'on'} the {name}"
        )

    @functools.cached_property
    def wishes(self) -> tuple[str, ...]:
        """For every goal, the sentence that asks for it."""
        if self.stack:
            things = list(self.objects)
            return tuple(f"Put the {b} on the {a}" for a, b in zip(things, things[1:]))
        return tuple(self._wish(g) for g in self.goals)

    def _wish(self, g: Goal) -> str:
        name = {"twinkle": "Twinkle Twinkle"}.get(g.object, g.object)
        return {
            "draw": f"Draw a {name or 'flower'}",
            "write": "Write hello",
            "play": f"Play {name or 'Ode to Joy'}",
            "press": f"{'Ring' if name == 'bell' else 'Hit'} the {name}",
            "pour": "Pour the pearls into the glass",
            "wipe": "Wipe the counter",
            "home": "Tidy up",
        }.get(g.kind) or f"Put the {name} {self.place(g.spot or 'tray')}"

    @property
    def able(self) -> tuple:
        """The skills, and scanning the table wherever the arm has a camera and there is something to find."""
        return self.skills + ("scan",) * bool(self.skills and self.camera and self.objects)

    @property
    def zone(self) -> str:
        """What the forbidden zone is here: "vessel", "live cable", "lava" ..."""
        return self.tell("The vessel is")[4:-3]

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
    "lab",
    "Training lab",
    "Learn the controls. Put both objects in the tray.",
    OBJECTS,
    (Goal("Needle in the tray", "tray", "needle"), Goal("Gauze in the tray", "tray", "gauze")),
    ("put the needle in the tray", "put the gauze in the tray", "go home"),
    ("Put the needle in the tray", "Pick it up", "Put the needle on the vessel"),
    par=55,
    skills=(),
    camera=False,
)

THEATRE = World(
    "theatre",
    "Operating theatre",
    "Closing time. Count every instrument back into the tray, and keep clear of the vessel.",
    {
        "needle": ObjectSpec(
            "needle",
            0.014,
            0.008,
            (0.300, 0.185),
            ("needle_hub", "needle_push", "needle_shaft"),
            0.012,
        ),
        "gauze": ObjectSpec("gauze", 0.040, 0.010, (0.337, 0.260), ("gauze_pad",)),
        "clamp": ObjectSpec(
            "clamp",
            0.012,
            0.008,
            (0.300, 0.335),
            ("clamp_grip", "clamp_rings", "clamp_a", "clamp_b"),
        ),
        "vial": ObjectSpec("vial", 0.024, 0.022, (0.263, 0.260), ("vial_glass",)),
    },
    tuple(
        Goal(f"{n.capitalize()} back in the tray", "tray", n)
        for n in ("needle", "gauze", "clamp", "vial")
    ),
    (
        "put the needle in the tray",
        "put the vial on the vessel",
        "put the vial in the tray",
        "put the clamp in the tray",
        "put the gauze in the tray",
        "go home",
    ),
    ("Put the clamp in the tray", "Pick up the vial", "Put the vial on the vessel"),
    # A syringe
    _body(
        "needle",
        0.38,
        -0.20,
        0.008,
        _shape("needle_hub", "box", "0.022 0.007 0.008", 0.010)
        + _shape("needle_push", "box", "0.007 0.006 0.006", 0.001, 'pos="-0.029 0 0"')
        + _shape("needle_shaft", "capsule", "0.0015", 0.001, 'fromto="0.022 0 0 0.060 0 0"'),
    )
    + _body("gauze", 0.26, -0.28, 0.010, _shape("gauze_pad", "box", "0.022 0.020 0.010"))
    # Artery forceps
    + _body(
        "clamp",
        0.22,
        -0.16,
        0.008,
        _shape("clamp_grip", "box", "0.026 0.006 0.008")
        + _shape("clamp_rings", "box", "0.012 0.019 0.004", 0.001, 'pos="-0.0425 0 0"')
        + _shape("clamp_a", "capsule", "0.002", 0.0005, 'fromto="0.026 0.002 0 0.054 0.0015 0"')
        + _shape("clamp_b", "capsule", "0.002", 0.0005, 'fromto="0.026 -0.002 0 0.054 -0.0015 0"'),
    )
    + _body("vial", 0.35, -0.30, 0.022, _shape("vial_glass", "box", "0.012 0.012 0.022")),
    _names(
        needle=SYNONYMS["needle"],
        gauze=SYNONYMS["gauze"],
        clamp=("clamp", "forceps"),
        vial=("vial", "bottle"),
    ),
    par=110,
)

SPACE = World(
    "space",
    "Space repair",
    "The station has lost power. Fit the parts, and stay clear of the live cable.",
    {
        "fuse": ObjectSpec("fuse", 0.020, 0.018, (0.263, 0.260), ("fuse_body",)),
        "battery": ObjectSpec("battery", 0.026, 0.014, (0.300, 0.190), ("battery_body",)),
        "crystal": ObjectSpec("crystal", 0.024, 0.020, (0.300, 0.300), ("crystal_body",)),
    },
    (
        Goal("Fuse in the socket", "spot", "fuse", "socket"),
        Goal("Battery on the charger", "spot", "battery", "charger"),
        Goal("Crystal in the cargo box", "tray", "crystal"),
    ),
    (
        "put the fuse in the socket",
        "move the crystal over the live cable",
        "put the crystal in the cargo box",
        "put the battery on the charger",
        "go home",
    ),
    ("Put the fuse in the socket", "Put the battery on the charger", "Go to the live cable"),
    _body("fuse", 0.36, -0.16, 0.018, _shape("fuse_body", "box", "0.010 0.010 0.018"))
    + _body("battery", 0.24, -0.22, 0.014, _shape("battery_body", "box", "0.020 0.013 0.014"))
    + _body("crystal", 0.38, -0.28, 0.020, _shape("crystal_body", "box", "0.012 0.012 0.020")),
    _names(
        tray=("cargo box", "box"),
        vessel=("live cable", "power cable", "cable", "power line"),
        fuse=("fuse",),
        battery=("battery",),
        crystal=("crystal",),
        socket=("socket",),
        charger=("charger",),
    ),
    {"socket": (0.15, 0.24), "charger": (0.14, -0.33)},
    into=("socket",),
    par=75,
    say=(
        ("forbidden vessel zone", "forbidden cable zone"),
        ("vessel zone", "cable zone"),
        ("The vessel is", "The live cable is"),
        ("the vessel", "the live cable"),
        ("the tray", "the cargo box"),
        ("tray", "cargo box"),
    ),
)

_CUBES = {
    "red": (0.30, -0.15),
    "blue": (0.39, -0.19),
    "green": (0.24, -0.24),
    "yellow": (0.34, -0.29),
}
TOWER = World(
    "tower",
    "Tower game",
    "Stack all four cubes into one tower. The laser wall is off limits.",
    {
        f"{c} cube": ObjectSpec(f"{c} cube", 0.030, 0.015, slot, (f"{c}_cube",))
        for c, slot in zip(_CUBES, ((0.263, 0.205), (0.337, 0.205), (0.263, 0.310), (0.337, 0.310)))
    },
    tuple(Goal(f"{n} cubes high", "stack", count=n) for n in (2, 3, 4)),
    (
        "put the blue cube on the red cube",
        "put the green cube on the blue cube",
        "move through the laser wall",
        "put the yellow cube on the green cube",
        "go home",
    ),
    ("Put the blue cube on the red cube", "Put the red cube in the tray", "Move to the laser wall"),
    "".join(
        _body(f"{c} cube", x, y, 0.015, _shape(f"{c}_cube", "box", "0.015 0.015 0.015"))
        for c, (x, y) in _CUBES.items()
    ),
    _names(
        vessel=("laser wall", "laser"),
        **{f"{c}_cube": (f"{c} cube", f"{c} block", c) for c in _CUBES},
    ),
    stack=True,
    par=35,
    say=(
        ("forbidden vessel zone", "forbidden laser zone"),
        ("vessel zone", "laser zone"),
        ("The vessel is", "The laser wall is"),
        ("the vessel", "the laser wall"),
    ),
)

# Four places that are easy to reach
_AT = ((0.30, -0.15), (0.39, -0.19), (0.24, -0.24), (0.34, -0.29))
_SLOTS = ((0.263, 0.205), (0.337, 0.205), (0.263, 0.310), (0.337, 0.310))


def _boxes(**half) -> tuple[dict, str]:
    """Objects that are simple blocks for the physics: half length, half width, half height."""
    specs, bodies = {}, ""
    for (key, (a, b, c)), at, slot in zip(half.items(), _AT, _SLOTS):
        name = key.replace("_", " ")
        specs[name] = ObjectSpec(name, 2 * b, c, slot, (f"{key}_body",))
        bodies += _body(name, *at, c, _shape(f"{key}_body", "box", f"{a} {b} {c}"))
    return specs, bodies


_o, _b = _boxes(
    salmon=(0.020, 0.012, 0.012),
    tuna=(0.020, 0.012, 0.012),
    shrimp=(0.020, 0.012, 0.012),
    roll=(0.013, 0.013, 0.013),
)
SUSHI = World(
    "sushi",
    "Sushi bar",
    "Table four is hungry. Serve the plate, dip the roll, and keep off the hot grill.",
    _o,
    tuple(Goal(f"{n.capitalize()} on the plate", "tray", n) for n in ("salmon", "tuna", "shrimp"))
    + (Goal("Roll in the soy dish", "spot", "roll", "soy dish"),),
    (
        "put the salmon on the plate",
        "put the roll in the soy dish",
        "put the tuna on the hot grill",
        "put the tuna on the plate",
        "put the shrimp on the plate",
        "go home",
    ),
    (
        "Put the salmon on the plate",
        "Put the roll in the soy dish",
        "Put the tuna on the hot grill",
    ),
    _b,
    _names(
        tray=("plate",),
        vessel=("hot grill", "grill"),
        salmon=("salmon",),
        tuna=("tuna",),
        shrimp=("shrimp", "prawn"),
        roll=("roll", "maki"),
        soy_dish=("soy dish", "soy sauce", "soy"),
    ),
    {"soy dish": (0.14, -0.33)},
    into=("soy dish",),
    par=105,
    say=(
        ("forbidden vessel zone", "forbidden grill zone"),
        ("vessel zone", "grill zone"),
        ("The vessel is", "The hot grill is"),
        ("the vessel", "the hot grill"),
        ("in the tray", "on the plate"),
        ("the tray", "the plate"),
        ("tray", "plate"),
    ),
)

_o, _b = _boxes(
    ruby=(0.012, 0.012, 0.012),
    gold_bar=(0.022, 0.012, 0.010),
    emerald=(0.012, 0.012, 0.014),
    idol=(0.012, 0.012, 0.022),
)
CAVE = World(
    "cave",
    "Treasure cave",
    "Fill the chest and return the idol to its altar. Do not cross the lava.",
    _o,
    tuple(
        Goal(f"{n.capitalize()} in the chest", "tray", n) for n in ("ruby", "gold bar", "emerald")
    )
    + (Goal("Idol on the altar", "spot", "idol", "altar"),),
    (
        "put the ruby in the chest",
        "put the idol on the altar",
        "move the emerald over the lava",
        "put the emerald in the chest",
        "put the gold bar in the chest",
        "go home",
    ),
    ("Put the idol on the altar", "Put the ruby in the chest", "Go to the lava"),
    _b,
    _names(
        tray=("treasure chest", "chest"),
        vessel=("lava", "lava river"),
        ruby=("ruby", "red gem"),
        gold_bar=("gold bar", "gold"),
        emerald=("emerald", "green gem"),
        idol=("idol", "statue"),
        altar=("altar",),
    ),
    {"altar": (0.15, 0.24)},
    par=105,
    say=(
        ("forbidden vessel zone", "forbidden lava zone"),
        ("vessel zone", "lava zone"),
        ("The vessel is", "The lava is"),
        ("the vessel", "the lava"),
        ("the tray", "the chest"),
        ("tray", "chest"),
    ),
)

# ---- an art studio: pens in a stand, a sheet of paper, and a very old scroll nobody may touch ----
FIRM = 'solref="0.004 1"'  # a stiffer contact, so a pen does not creep in the grip
_PENS = ("red pen", "blue pen", "green pen", "black pen")
_PEN_AT = {p: (0.300, 0.16 + 0.05 * i) for i, p in enumerate(_PENS)}


def _pen(name: str) -> str:
    k = name.split()[0]
    return _body(
        name,
        *_PEN_AT[name],
        0.0575,
        _shape(f"{k}_barrel", "box", "0.007 0.007 0.045", more=FIRM)
        + _shape(
            f"{k}_tip",
            "capsule",
            "0.002",
            0.001,
            'fromto="0 0 -0.045 0 0 -0.0555" contype="0" conaffinity="0"',
        ),
    )


def _fixed(name: str, x: float, y: float, z: float, shapes: str) -> str:
    return f'<body name="{name}" pos="{x} {y} {z}">{shapes}</body>'


def _box(
    name: str, x: float, y: float, z: float, a: float, b: float, c: float, more: str = ""
) -> str:
    return f'<geom name="{name}" type="box" pos="{x:.5f} {y:.5f} {z:.5f}" size="{a:.5f} {b:.5f} {c:.5f}" {more}/>'


_STAND = (
    [("stand_floor", 0, 0, 0.00625, 0.022, 0.103, 0.00625)]
    + [
        (f"stand_side{i}", s * 0.01575, 0, 0.02125, 0.00625, 0.103, 0.00875)
        for i, s in enumerate((1, -1))
    ]
    + [
        (
            f"stand_block{i}",
            0,
            -0.10 + 0.05 * i,
            0.02125,
            0.0095,
            0.0155 if 0 < i < 4 else 0.0125,
            0.00875,
        )
        for i in range(5)
    ]
)
_STAND[3], _STAND[7] = ("stand_block0", 0, -0.09375, 0.02125, 0.0095, 0.00925, 0.00875), (
    "stand_block4",
    0,
    0.09375,
    0.02125,
    0.0095,
    0.00925,
    0.00875,
)
STUDIO = World(
    "studio",
    "Art studio",
    "The robot is an artist. Ask for a drawing or a word, but nobody touches the old scroll.",
    {
        p: ObjectSpec(
            p, 0.014, 0.0575, _PEN_AT[p], (f"{p.split()[0]}_barrel", f"{p.split()[0]}_tip")
        )
        for p in _PENS
    },
    (
        Goal("Draw a heart", "draw", "heart"),
        Goal("Write a word", "write"),
        Goal("Draw anything else", "draw"),
        Goal("All pens back in the stand", "home"),
    ),
    (
        "draw a heart with the red pen",
        "move to the old scroll",
        "write hello with the blue pen",
        "draw a flower with the green pen",
        "put the pen in the stand",
        "go home",
    ),
    ("Draw a star with the red pen", "Write hello", "Draw a cat", "Go to the old scroll"),
    "".join(_pen(p) for p in _PENS),
    _names(
        tray=("pen stand", "stand", "holder"),
        vessel=("old scroll", "scroll", "papyrus"),
        **{
            p.replace(" ", "_"): (
                p,
                p.replace("pen", "marker"),
                p.replace("pen", "one"),
                p.split()[0],
            )
            for p in _PENS
        },
        paper=("paper", "sheet"),
    ),
    par=150,
    say=(
        ("forbidden vessel zone", "forbidden scroll zone"),
        ("vessel zone", "scroll zone"),
        ("The vessel is", "The old scroll is"),
        ("the vessel", "the old scroll"),
        ("the tray wall", "the pen stand"),
        ("the tray", "the pen stand"),
        ("tray", "pen stand"),
    ),
    skills=("draw", "write", "erase", "look", "wave", "dance", "tidy"),
    tray=False,
    tray_box=(0.278, 0.322, 0.135, 0.335),
    tray_floor=0.0,
    high=0.185,
    fixtures=_fixed("stand", 0.300, 0.235, 0, "".join(_box(*g) for g in _STAND)),
    solid={"tray": tuple(g[0] for g in _STAND)},
    upright="stand",
    paper=(0.165, 0.365, -0.345, -0.115),
    pens=_PENS,
)

# ---- a music room: a small piano with real, springy keys, and a drum ----
_KEY_AT = {k: (0.283, round(-0.315 + 0.022 * i, 3)) for i, k in enumerate(KEYS)}


def _key(
    name: str, x: float, y: float, z: float, shape: str, travel: float = 0.008, spring: float = 60
) -> str:
    j = name.replace(" ", "_").lower()
    return (
        f'<body name="{name}" pos="{x} {y} {z}" gravcomp="1"><joint name="{j}_key" type="slide" axis="0 0 1" range="{-travel} 0" '
        f'stiffness="{spring}" damping="1.2" armature="0.004"/>{shape}</body>'
    )


_PIANO = [
    ("piano_bed", 0.268, -0.205, 0.0125, 0.045, 0.128, 0.0125),
    ("piano_back", 0.205, -0.205, 0.036, 0.018, 0.128, 0.036),
    ("piano_low", 0.268, -0.3305, 0.024, 0.045, 0.0035, 0.024),
    ("piano_high", 0.268, -0.0795, 0.024, 0.045, 0.0035, 0.024),
]
_BLACK = [f"black_{i}" for i in (0, 1, 3, 4, 6, 7, 8)]
MUSIC = World(
    "music",
    "Music room",
    "A small piano, a drum and a robot with rhythm. The silver flute is not to be touched.",
    {},
    (
        Goal("Play Twinkle Twinkle", "play", "twinkle"),
        Goal("Play another tune", "play"),
        Goal("Hit the drum", "press", "drum"),
    ),
    (
        "play twinkle twinkle",
        "move to the silver flute",
        "play ode to joy",
        "hit the drum",
        "go home",
    ),
    ("Play Twinkle Twinkle", "Play Happy Birthday", "Hit the drum", "Go to the silver flute"),
    words=_names(vessel=("silver flute", "flute"), piano=("piano", "keyboard"), drum=("drum",)),
    par=75,
    say=(
        ("forbidden vessel zone", "forbidden flute zone"),
        ("vessel zone", "flute zone"),
        ("The vessel is", "The silver flute is"),
        ("the vessel", "the silver flute"),
    ),
    skills=("play", "press", "look", "wave", "dance"),
    tray=False,
    high=0.17,
    fixtures=_fixed(
        "piano",
        0,
        0,
        0,
        "".join(_box(*g) for g in _PIANO)
        + "".join(
            _box(
                n,
                0.243,
                _KEY_AT["low G"][1] + 0.011 + 0.022 * int(n[6:]),
                0.0525,
                0.020,
                0.0052,
                0.0065,
            )
            for n in _BLACK
        ),
    )
    + "".join(
        _key(
            k,
            x,
            y,
            0.037,
            f'<geom name="key_{i}" type="box" pos="-0.015 0 0" size="0.0445 0.0103 0.008" mass="0.02"/>',
        )
        for i, (k, (x, y)) in enumerate(_KEY_AT.items())
    )
    + _fixed(
        "drum body",
        0.30,
        0.24,
        0.0225,
        '<geom name="drum_shell" type="cylinder" size="0.058 0.0225"/>',
    )
    + _key(
        "drum",
        0.30,
        0.24,
        0.054,
        '<geom name="drum_skin" type="cylinder" size="0.052 0.003" mass="0.02"/>',
        0.006,
        260,
    ),
    solid={
        "piano": tuple(g[0] for g in _PIANO) + tuple(_BLACK),
        "keys": tuple(f"key_{i}" for i in range(len(KEYS))) + ("drum_skin",),
        "drum body": ("drum_shell",),
    },
    keys={k: (x, y, 0.045, math.pi / 2) for k, (x, y) in _KEY_AT.items()}
    | {"drum": (0.30, 0.24, 0.057, None)},
    tunes=tuple(TUNES),
)

# ---- a bubble tea bar: loose pearls to pour, a spill to wipe, a bell to ring ----
_GLASS = (0.240, -0.320, 0.0275, 0.060)
_CUP = _shape("cup_floor", "box", "0.015 0.015 0.0015", 0.006, 'pos="0 0 -0.0235"') + "".join(
    _shape(f"cup_side{i}", "box", s, 0.004, f'pos="{p}" {FIRM}')
    for i, (s, p) in enumerate(
        (
            ("0.0015 0.015 0.0235", "0.0135 0 0.0015"),
            ("0.0015 0.015 0.0235", "-0.0135 0 0.0015"),
            ("0.012 0.0015 0.0235", "0 0.0135 0.0015"),
            ("0.012 0.0015 0.0235", "0 -0.0135 0.0015"),
        )
    )
)
_PEARLS = "".join(
    f'<body name="pearl_{i}" pos="{0.36 + (i % 3 - 1) * 0.0075:.4f} {-0.17 + (i // 3 % 3 - 1) * 0.0075:.4f} {0.0075 + (i // 9) * 0.0085:.4f}"><freejoint/>'
    f'<geom name="pearl_g{i}" type="sphere" size="0.0036" mass="0.0004" friction="0.4 0.002 0.0001" condim="3" {FIRM}/></body>'
    for i in range(18)
)
CAFE = World(
    "cafe",
    "Bubble tea bar",
    "Pour the pearls, wipe the counter and ring the bell. The steam pipe is burning hot.",
    {
        "cup": ObjectSpec(
            "cup", 0.030, 0.025, (0.300, 0.205), ("cup_floor", *(f"cup_side{i}" for i in range(4)))
        ),
        "sponge": ObjectSpec("sponge", 0.040, 0.012, (0.300, 0.310), ("sponge_body",)),
    },
    (
        Goal("Pearls in the glass", "pour"),
        Goal("Counter wiped clean", "wipe"),
        Goal("Ring the bell", "press", "bell"),
    ),
    (
        "pour the pearls into the glass",
        "move the sponge over the steam pipe",
        "wipe the counter",
        "ring the bell",
        "go home",
    ),
    ("Pour the pearls into the glass", "Wipe the counter", "Ring the bell", "Go to the steam pipe"),
    _body("cup", 0.36, -0.17, 0.025, _CUP)
    + _body(
        "sponge", 0.20, -0.18, 0.012, _shape("sponge_body", "box", "0.030 0.020 0.012", more=FIRM)
    )
    + _PEARLS,
    _names(
        vessel=("steam pipe", "hot pipe", "pipe"),
        cup=("cup", "small cup"),
        sponge=("sponge", "cloth"),
        glass=("glass", "tall glass"),
        pearls=("pearls", "boba", "tapioca pearls", "bubbles"),
        spill=("spill", "counter", "puddle", "mess"),
        bell=("bell", "service bell"),
    ),
    par=75,
    say=(
        ("forbidden vessel zone", "forbidden steam zone"),
        ("vessel zone", "steam zone"),
        ("The vessel is", "The steam pipe is"),
        ("the vessel", "the steam pipe"),
    ),
    skills=("pour", "wipe", "press", "look", "wave", "dance", "tidy"),
    tray=False,
    high=0.17,
    fixtures=_fixed(
        "glass",
        _GLASS[0],
        _GLASS[1],
        0,
        '<geom name="glass_floor" type="cylinder" pos="0 0 0.004" size="0.0275 0.004"/>'
        + "".join(
            f'<geom name="glass_{i}" type="box" pos="{0.0275 * math.cos(i * math.pi / 4):.5f} {0.0275 * math.sin(i * math.pi / 4):.5f} 0.03" '
            f'size="0.0012 0.0118 0.03" euler="0 0 {i * math.pi / 4:.5f}"/>'
            for i in range(8)
        ),
    )
    + _fixed(
        "bell body",
        0.165,
        0.150,
        0.010,
        '<geom name="bell_dome" type="cylinder" size="0.030 0.010"/>',
    )
    + _key(
        "bell",
        0.165,
        0.150,
        0.030,
        '<geom name="bell_button" type="cylinder" size="0.008 0.006" mass="0.01"/>',
        0.007,
        90,
    ),
    solid={
        "glass": ("glass_floor", *(f"glass_{i}" for i in range(8))),
        "bell body": ("bell_dome",),
        "keys": ("bell_button",),
    },
    keys={"bell": (0.165, 0.150, 0.036, None)},
    pours=("cup", _GLASS[0], _GLASS[1], 0.135),
    glass=_GLASS,
    spill=(0.235, 0.365, 0.150, 0.310),
    wipes=("sponge",),
)

WORLDS = {w.key: w for w in (THEATRE, STUDIO, MUSIC, CAFE, SPACE, TOWER, SUSHI, CAVE, LAB)}


def rests_on(a, b) -> bool:
    """Object pose a lies directly or indirectly on top of object pose b."""
    return math.hypot(a[0] - b[0], a[1] - b[1]) < 0.022 and a[2] - b[2] > 0.015


# Measured by watch.py while it happened
MEASURED = ("draw", "write", "play", "press", "pour", "wipe")


class Mission:
    """Reads the simulator, never the commands, so a goal only counts when it really happened."""

    def __init__(self, world: World) -> None:
        self.world, self.done = world, [False] * len(world.goals)
        self.started = self.finished = None
        self.closest, self.slips = 1.0, 0

    def _met(self, g: Goal, state) -> bool:
        if g.kind in MEASURED:
            facts, mine = state.facts, [
                r for r in state.facts.get("done", ()) if r["kind"] == g.kind and r["ok"]
            ]
            if g.kind == "press":
                return g.object in facts.get("pressed", ())
            if g.kind == "pour":
                return facts["in_glass"] >= 0.8 * facts["pearls"]
            if g.kind == "wipe":
                return facts["wiped"] >= 0.9
            others = {o.object for o in self.world.goals if o.kind == g.kind and o.object}
            return any(
                r["name"] == g.object if g.object else g.kind == "write" or r["name"] not in others
                for r in mine
            )
        if g.kind == "home":  # everything stands where it started, after some work
            return bool(state.facts.get("done")) and all(
                math.hypot(p[0] - self.world.homes[o][0], p[1] - self.world.homes[o][1]) < 0.012
                and p[2] < state.specs[o].rest_z + 0.004
                for o, p in state.objects.items()
            )
        if g.kind == "stack":
            objs = list(state.objects.values())
            return max(1 + sum(rests_on(a, b) for b in objs) for a in objs) >= g.count
        x, y, z, _ = state.objects[g.object]
        if g.kind == "tray":
            a, b, c, d = self.world.tray_box
            return a < x < b and c < y < d and z < 0.05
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
        # An object does not count as delivered while it is still in the gripper
        free = state.holding is None
        self.done = [
            self._met(g, state) if free or g.kind in MEASURED else d
            for g, d in zip(self.world.goals, self.done)
        ]
        if free and all(self.done) and not moving:
            self.finished = now

    def as_dict(self, now: float) -> dict:
        t = (
            0.0
            if self.started is None
            else (now if self.finished is None else self.finished) - self.started
        )
        return dict(
            goals=[dict(text=g.text, done=d) for g, d in zip(self.world.goals, self.done)],
            seconds=round(t, 1),
            complete=self.finished is not None,
            par=self.world.par,
            slips=self.slips,
            stars=[True, t <= self.world.par, self.slips == 0] if self.finished is not None else [],
            closest_cm=round(self.closest * 100, 1),
        )

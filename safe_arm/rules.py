"""A small rule-based parser: the fallback when the language model is missing,
too slow, or replies with something that is not valid JSON.

It prefers "unknown" to guessing. exact() is stricter still: it reads only sentences in
which every word is known, so plain orders need not wait for the language model.
"""

from __future__ import annotations

import functools
import re

from .commands import Command, Position
from .drawing import SHAPE_WORDS
from .music import TUNE_WORDS
from .words import (
    ACTION_VERBS,
    NEGATION,
    NUMBER_WORDS,
    SKILLS,
    VERBS,
    canonical,
    is_stop,
    normalise,
    unsupported,
)

_ART = r"(?:the |a |an |that |this |some )?"
_NOUN = r"(suture needle|gauze pad|blood vessel|(?:red|forbidden|no-go) (?:zone|area)|(?:red|blue|green|yellow) (?:cube|block)|(?:live|power) cable|power line|cargo box|laser wall|[a-z][a-z-]+)"
_VAGUE = {
    "it",
    "that",
    "this",
    "thing",
    "something",
    "stuff",
    "one",
    "object",
    "them",
    "there",
    "here",
    "somewhere",
    "up",
    "down",
}
_XYZ = re.compile(
    r"x\s*=?\s*(-?\d+(?:\.\d+)?)\W+(?:and )?y\s*=?\s*(-?\d+(?:\.\d+)?)(?:\W+(?:and )?z\s*=?\s*(-?\d+(?:\.\d+)?))?"
)
_DIR = {
    "left": "left",
    "right": "right",
    "forward": "forward",
    "forwards": "forward",
    "back": "back",
    "backward": "back",
    "backwards": "back",
    "up": "up",
    "upward": "up",
    "upwards": "up",
    "higher": "up",
    "raise": "up",
    "down": "down",
    "downward": "down",
    "downwards": "down",
    "lower": "down",
}
_DIST = re.compile(
    r"(-?\d+(?:\.\d+)?|"
    + "|".join(NUMBER_WORDS)
    + r")\s*(mm|millimet\w+|cm|centimet\w+|m|met(?:er|re)s?)\b"
)


def _has(kind: str, t: str) -> bool:
    return bool(re.search(rf"\b({kind})\b", t))


def _noun(m) -> str | None:
    if not m:
        return None
    word = m.group(m.lastindex)
    return None if word in _VAGUE or word.split()[-1] in _VAGUE else canonical(word)


_TOOL = re.compile(
    r"\b(?:with|using|in) (?:the |a |an |your )?((?:\w+ )?(?:pen|marker)|red|blue|green|black)\b",
    re.I,
)
_FILL = re.compile(
    r"^(?:(?:me|us|a|an|the|another|some|one|word|words|text|big|large|huge|small|tiny|little|nice|tune|song|note|key|out) )+",
    re.I,
)
_TAIL = re.compile(
    r" (?:for me|for us|on (?:the )?(?:paper|sheet|piano|page)|on it|please|now|again|there|here)$",
    re.I,
)


def _skill(text: str, t: str, skills: tuple) -> Command | None:
    """The actions that only some scenes have. text still has its capital letters, for writing."""
    asks = lambda s: s in skills and re.search(rf"\b({SKILLS[s]})\b", t)
    pos = None
    if m := _XYZ.search(t):
        pos = Position(x=float(m.group(1)), y=float(m.group(2)))
    if asks("erase"):
        return Command(action="erase")
    for a in ("write", "draw"):
        if a in skills and (m := re.search(rf"\b(?:{SKILLS[a]})\b(.*)", text, re.I | re.S)):
            rest, tool = m.group(1).strip(" .!?:"), None
            rest = re.sub(r"\s*\bat x\b.*$", "", rest, flags=re.I)
            for k in list(_TOOL.finditer(rest))[-1:]:
                tool, rest = normalise(k.group(1)), (rest[: k.start()] + rest[k.end() :]).strip(
                    " ,."
                )
            for _ in range(3):
                rest = _TAIL.sub("", " " + rest).strip(" .,\"'\u201c\u201d")
            rest = _FILL.sub("", rest + " ").strip()
            return Command(action=a, object=rest[:40] or None, tool=tool, position_cm=pos)
    if asks("tidy"):
        return Command(action="tidy")
    if asks("scan"):
        return Command(action="scan")
    if asks("wave") or "wave" in skills and re.fullmatch(r"(hi|hello|hey)( there| robot)?", t):
        return Command(action="wave")
    if asks("dance"):
        return Command(action="dance")
    what = None
    if m := re.search(
        rf"\b(?:{SKILLS['play']}|{SKILLS['press']}|{SKILLS['wipe']})\b(?: on| down| up| off)? ?(.*)",
        t,
    ):
        note = re.search(r"\b(?:note|key)\b", m.group(1))
        what = m.group(1)
        for _ in range(3):
            what = _TAIL.sub("", " " + what).strip()
        what = (
            re.sub(
                r"^(the )?(note|key) | (note|key|button)$", "", _FILL.sub("", what + " ").strip()
            )
            or None
        )
        if asks("press") and (
            note
            or not asks("play")
            or what in ("drum", "bell")
            or re.fullmatch(r"((low|high) )?[a-g]", what or "")
        ):
            return Command(action="press", object=what)
        if asks("play"):
            return Command(action="play", object=what)
    if asks("pour"):
        into = re.search(r"\b(?:into|in|to) (?:the |a )?([a-z ]+)$", t)
        obj = _noun(re.search(rf"\b(?:{SKILLS['pour']})\b(?: out)? {_ART}{_NOUN}", t))
        return Command(
            action="pour",
            object=None if obj == "glass" else obj,
            target=into.group(1) if into else "glass" if obj == "glass" else None,
        )
    if asks("wipe"):
        return Command(action="wipe", object=re.sub(r"^the ", "", what) if what else None)
    if asks("look") and not _has(VERBS["pick"] + "|" + VERBS["place"], t):
        m = re.search(
            rf"\b(?:{SKILLS['look']})\b(?: me)?(?: closer| in)?(?: at| on| over| into)? {_ART}([a-z ]+?)(?: closer| again)?$",
            t,
        )
        return Command(
            action="look",
            target=None if not m or m.group(1) in _VAGUE else m.group(1),
            position_cm=pos,
        )
    return None


def parse_rules(text: str, skills: tuple = ()) -> Command:
    t = re.sub(
        r"\b(please|could you|can you|would you|now|robot|kindly|just)\b", " ", normalise(text)
    )
    t = re.sub(r"\s+", " ", t).strip(" .!?")
    if is_stop(t):
        return Command(action="stop")
    if skills and re.search(rf"^\W*(please |now |can you |could you )*({SKILLS['write']})\b", t):
        # Any words may be written
        return _skill(text, t, skills) or Command(action="unknown")
    if NEGATION.search(t) or unsupported(t, skills):
        return Command(action="unknown")
    if skills and (c := _skill(text, t, skills)):
        return c

    pos = None
    if m := _XYZ.search(t):
        x, y, z = m.groups()
        pos = Position(x=float(x), y=float(y), z=None if z is None else float(z))
    dist = None
    if m := _DIST.search(t):
        raw, unit = m.groups()
        value = float(NUMBER_WORDS.get(raw, 0) if raw in NUMBER_WORDS else raw)
        dist = (
            value / 10
            if unit.startswith("mm") or unit.startswith("milli")
            else value if unit.startswith("c") else value * 100
        )
        dist = dist if dist > 0 else None
    target = _noun(
        re.search(
            rf"\b(?:into|onto|in|on|to|over|above|inside|at|through)\b (?:top of )?{_ART}{_NOUN}", t
        )
    )
    if (
        target in _DIR
        or target in ("x",)
        or (target and re.fullmatch(VERBS["pick"] + "|" + VERBS["move"], target))
    ):
        target = None
    obj = _noun(
        re.search(
            rf"\b(?:{ACTION_VERBS['pick']}|{ACTION_VERBS['place']})\b(?: up| down| away| back)? {_ART}{_NOUN}",
            t,
        )
    )
    if obj in _DIR or obj in (
        "home",
        "to",
        "over",
        "in",
        "on",
        "at",
        "above",
        "arm",
        "gripper",
        "hand",
        "x",
    ):
        obj = None
    # "move up" is a direction, "pick up" is not.
    plain = (
        t
        if dist
        else re.sub(r"\b(pick|lift|grab)\b.{0,20}\bup\b|\b(put|set)\b.{0,20}\bdown\b", " ", t)
    )
    d = re.search(r"\b(" + "|".join(_DIR) + r")\b", plain)
    direction = _DIR[d.group(1)] if d else None
    offset = dict(direction=direction if dist or not (target or pos) else None, distance_cm=dist)

    if _has(VERBS["home"], t) and not obj:
        return Command(action="home")
    if _has(VERBS["place"], t):
        action = "pick_and_place" if obj else "place"
        return Command(action=action, object=obj, target=target, position_cm=pos, **offset)
    if obj and _has(VERBS["carry"], t) and (target or pos or offset["direction"]):
        return Command(
            action="pick_and_place", object=obj, target=target, position_cm=pos, **offset
        )
    if _has(VERBS["pick"], t) and not (direction and not obj):
        return Command(action="pick", object=obj)
    if _has(VERBS["move"], t):
        if obj and not target:
            target = obj
        return Command(action="move", target=target, position_cm=pos, **offset)
    return Command(action="unknown")


# ---------------------------------------------------------------- whole sentences
def _any(words) -> str:
    return "|".join(sorted((re.escape(w.lower()) for w in words), key=len, reverse=True))


@functools.lru_cache(maxsize=None)
def _sentences(key: str) -> tuple:
    """The plain orders of one scene as patterns for the whole sentence, with only names that this scene has."""
    from .worlds import WORLDS

    w, s = WORLDS[key], WORLDS[key].able
    things = {n for o in w.objects for n in (o, *w.words.get(o, ()))}
    spots = {
        "tray",
        w.tell("tray"),
        *w.words.get("tray", ()),
        *w.spots,
        *(n for p in w.spots for n in w.words.get(p, ())),
    } | (things if w.stack else set())
    names = (
        things
        | spots
        | {k.lower() for k in w.keys}
        | {n for k, v in w.words.items() for n in (k, *v)}
    )
    obj, the = rf"(?:the )?(?P<o>{_any(things) or 'nothing'})", "(?:the )?"
    at = r"(?:at|to) x (?P<x>-?\d+(?:\.\d+)?),? y (?P<y>-?\d+(?:\.\d+)?)"
    where = rf"(?:(?:in|on|into|onto|in to|on to) {the}(?P<t>{_any(spots | set(w.words['vessel']))})|{at})"
    far = r"(?P<n>\d+(?:\.\d+)?) ?cm (?:to the )?(?P<d>left|right|forward|back|up|down)"
    pen = rf"(?: (?:with|using) {the}(?P<p>{_any(w.pens) or 'nothing'}))?"
    rows = [
        (rf"(?:pick up|take|grab|pick) {obj}|pick {obj.replace('<o>', '<o2>')} up", "pick"),
        (
            rf"(?:put|place|drop|move|bring) {obj} {where}|move {obj.replace('<o>', '<o2>')} over {the}(?P<t2>{_any(names)})",
            "pick_and_place",
        ),
        (
            rf"(?:put|place|drop) (?:it|{'the pen' if w.pens else 'that'}) (?:back )?{where}",
            "place",
        ),
        ("go home|move home|home", "home"),
        (
            rf"(?:go|move) (?:over |above )?(?:to )?{the}(?P<t>{_any(names)})|move (?:over|above|through) {the}(?P<t2>{_any(names)})|(?:go|move) {at}",
            "move",
        ),
        (rf"move {far}", "move"),
    ]
    if "draw" in s:
        rows += [
            (
                rf"(?:draw|sketch|paint) (?:me )?(?:an? )?(?P<o>{_any({n for k, v in SHAPE_WORDS.items() for n in (k, *v)})}){pen}",
                "draw",
            ),
            (rf"write (?P<o>[a-z]{{1,12}}(?: [a-z]{{1,12}})?){pen}", "write"),
            ("new (?:paper|sheet)", "erase"),
        ]
    if "play" in s:
        rows += [
            (
                rf"play (?:the )?(?P<o>{_any({n for k, v in TUNE_WORDS.items() for n in (k, *v)})})",
                "play",
            )
        ]
    if "press" in s:
        rows += [
            (
                rf"(?:press|hit|ring|tap|play) {the}(?:key |note )?(?P<o>{_any(w.keys)})(?: key)?",
                "press",
            )
        ]
    rows += [
        r
        for skill, r in (
            ("pour", (r"pour (?:the )?pearls (?:in|into|in to) (?:the )?glass", "pour")),
            ("wipe", (rf"(?:wipe|clean) {the}(?:counter|spill)(?: up)?", "wipe")),
            ("look", (rf"look at {the}(?P<t>{_any(names)})", "look")),
            ("tidy", ("tidy up|tidy|clean up", "tidy")),
            ("wave", ("wave|say hello|say hi", "wave")),
            ("dance", ("dance|do a dance", "dance")),
            (
                "scan",
                (
                    r"(?:scan|search|look around)(?: (?:the|whole|entire|table|everything|with|your|camera|for|all|things|objects))*|find (?:all |the |everything|things|objects|on|table| )+",
                    "scan",
                ),
            ),
        )
        if skill in s
    ]
    return tuple((re.compile(p, re.I), a) for p, a in rows)


def exact(text: str, world) -> Command | None:
    """An order in the plainest words, where every single word is known. Anything looser is left to the language model.

    It is only a quicker reader. The safety checker treats the result like any other. The lab never uses it.
    """
    if not world.skills:
        return None
    t = re.sub(
        r"^please |,? please$",
        "",
        re.sub(r"\s+", " ", text.replace("\u2019", "'")).strip(" .!"),
        flags=re.I,
    )
    for pattern, action in _sentences(world.key):
        if m := pattern.fullmatch(t):
            g = {k[0]: v for k, v in m.groupdict().items() if v}
            pos = Position(x=float(g["x"]), y=float(g["y"])) if "x" in g else None
            o, target = g.get("o"), g.get("t")
            if action in ("pick", "pick_and_place"):
                o = canonical(o, world.words)
            if target:
                target = canonical(target.lower(), world.words)
            o = {"wipe": "spill", "pour": "pearls"}.get(action, o)
            return Command(
                action=action,
                object=o,
                target="glass" if action == "pour" else target,
                position_cm=pos,
                tool=g.get("p") and g["p"].lower(),
                direction=g.get("d") and g["d"].lower(),
                distance_cm=float(g["n"]) if "n" in g else None,
            )
    return None

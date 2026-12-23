"""A small rule-based parser: the fallback when the language model is missing,
too slow, or replies with something that is not valid JSON.

It prefers "unknown" to guessing.
"""
from __future__ import annotations

import re

from .commands import Command, Position
from .words import ACTION_VERBS, NEGATION, NUMBER_WORDS, UNSUPPORTED, VERBS, canonical, is_stop, normalise

_ART = r"(?:the |a |an |that |this |some )?"
_NOUN = r"(suture needle|gauze pad|blood vessel|(?:red|forbidden|no-go) (?:zone|area)|(?:red|blue|green|yellow) (?:cube|block)|(?:live|power) cable|power line|cargo box|laser wall|[a-z][a-z-]+)"
_VAGUE = {"it", "that", "this", "thing", "something", "stuff", "one", "object", "them", "there", "here", "somewhere", "up", "down"}
_XYZ = re.compile(r"x\s*=?\s*(-?\d+(?:\.\d+)?)\W+(?:and )?y\s*=?\s*(-?\d+(?:\.\d+)?)(?:\W+(?:and )?z\s*=?\s*(-?\d+(?:\.\d+)?))?")
_DIR = {"left": "left", "right": "right", "forward": "forward", "forwards": "forward", "back": "back",
        "backward": "back", "backwards": "back", "up": "up", "upward": "up", "upwards": "up", "higher": "up",
        "raise": "up", "down": "down", "downward": "down", "downwards": "down", "lower": "down"}
_DIST = re.compile(r"(-?\d+(?:\.\d+)?|" + "|".join(NUMBER_WORDS) + r")\s*(mm|millimet\w+|cm|centimet\w+|m|met(?:er|re)s?)\b")


def _has(kind: str, t: str) -> bool:
    return bool(re.search(rf"\b({kind})\b", t))


def _noun(m) -> str | None:
    if not m:
        return None
    word = m.group(m.lastindex)
    return None if word in _VAGUE or word.split()[-1] in _VAGUE else canonical(word)


def parse_rules(text: str) -> Command:
    t = re.sub(r"\b(please|could you|can you|would you|now|robot|kindly|just)\b", " ", normalise(text))
    t = re.sub(r"\s+", " ", t).strip(" .!?")
    if is_stop(t):
        return Command(action="stop")
    if NEGATION.search(t) or UNSUPPORTED.search(t):
        return Command(action="unknown")

    pos = None
    if m := _XYZ.search(t):
        x, y, z = m.groups()
        pos = Position(x=float(x), y=float(y), z=None if z is None else float(z))
    dist = None
    if m := _DIST.search(t):
        raw, unit = m.groups()
        value = float(NUMBER_WORDS.get(raw, 0) if raw in NUMBER_WORDS else raw)
        dist = value / 10 if unit.startswith("mm") or unit.startswith("milli") else value if unit.startswith("c") else value * 100
        dist = dist if dist > 0 else None
    target = _noun(re.search(rf"\b(?:into|onto|in|on|to|over|above|inside|at|through)\b (?:top of )?{_ART}{_NOUN}", t))
    if target in _DIR or target in ("x",) or (target and re.fullmatch(VERBS["pick"] + "|" + VERBS["move"], target)):
        target = None
    obj = _noun(re.search(rf"\b(?:{ACTION_VERBS['pick']}|{ACTION_VERBS['place']})\b(?: up| down| away| back)? {_ART}{_NOUN}", t))
    if obj in _DIR or obj in ("home", "to", "over", "in", "on", "at", "above", "arm", "gripper", "hand", "x"):
        obj = None
    # "move up" is a direction, "pick up" is not.
    plain = t if dist else re.sub(r"\b(pick|lift|grab)\b.{0,20}\bup\b|\b(put|set)\b.{0,20}\bdown\b", " ", t)
    d = re.search(r"\b(" + "|".join(_DIR) + r")\b", plain)
    direction = _DIR[d.group(1)] if d else None
    offset = dict(direction=direction if dist or not (target or pos) else None, distance_cm=dist)

    if _has(VERBS["home"], t) and not obj:
        return Command(action="home")
    if _has(VERBS["place"], t):
        action = "pick_and_place" if obj else "place"
        return Command(action=action, object=obj, target=target, position_cm=pos, **offset)
    if obj and _has(VERBS["carry"], t) and (target or pos or offset["direction"]):
        return Command(action="pick_and_place", object=obj, target=target, position_cm=pos, **offset)
    if _has(VERBS["pick"], t) and not (direction and not obj):
        return Command(action="pick", object=obj)
    if _has(VERBS["move"], t):
        if obj and not target:
            target = obj
        return Command(action="move", target=target, position_cm=pos, **offset)
    return Command(action="unknown")

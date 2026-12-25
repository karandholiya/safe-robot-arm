"""Several steps in one sentence: "draw a star, then write hello and put the pen back".

This file only cuts the sentence into single commands. Every one of them takes the normal way: a reader,
then the safety checker. The training lab never uses it, so the evaluation measures what it always did.
"""

from __future__ import annotations

import re

from .drawing import SHAPE_WORDS
from .languages import read
from .rules import exact
from .talk import is_question
from .words import canonical, is_stop

MOST = 8
_THEN = re.compile(
    r"\s*(?:;|[,.]?\s*(?<![\w\u0900-\u097f])(?:(?:and|et|y|e|और|aur)\s+)?"
    r"(?:then|after that|afterwards|puis|ensuite|apr[eè]s (?:[cç]a|cela)|luego|despu[eé]s(?! de)|"
    r"फिर|उसके बाद|इसके बाद|phir|uske baad)(?![\w\u0900-\u097f]),?)\s*",
    re.I,
)
_AND = re.compile(
    r"\s*(?:,\s*(?:and|et|y|e|और|aur)?|(?<![\w\u0900-\u097f])(?:and|et|y|e|और|aur)(?![\w\u0900-\u097f])|\.)\s+",
    re.I,
)
_FIRST = re.compile(
    r"^\s*(?:first|d'abord|primero|पहले|pehle)(?![\w\u0900-\u097f]),?\s*(?:of all,?\s*)?", re.I
)
_QUOTED = re.compile(r"\"[^\"]*\"|\u201c[^\u201d]*\u201d|\u00ab[^\u00bb]*\u00bb")
_LIST = re.compile(r"(put|place|bring|move) (?:the )?(.+?) ((?:in|into|on|onto|to) the .+)", re.I)
_DRAW = re.compile(r"draw (.+?)( with the .+)?", re.I)
_BACK = re.compile(r"(?:put|bring|place) (?:the )?(.+?) back(?: again| (?:in|to) its place)?", re.I)
_BARE = re.compile(r"^(?:also |too |the |an? |one |some )+|(?: too| as well| also)$", re.I)


def _cut(pattern: re.Pattern, text: str) -> list[str]:
    """Cuts at every match outside quotation marks."""
    quoted, out, at = [m.span() for m in _QUOTED.finditer(text)], [], 0
    for m in pattern.finditer(text):
        if not any(a < m.start() < b for a, b in quoted):
            out.append(text[at : m.start()])
            at = m.end()
    return [p for p in (s.strip(" ,;.") for s in [*out, text[at:]]) if p]


def _names(text: str, words) -> list[str] | None:
    """ "a star, a heart and the moon" as names, or None if anything else is in it."""
    found = [
        canonical(_BARE.sub("", p.strip()).strip().lower(), words)
        for p in re.split(r",\s*(?:and\s+)?|\s+and\s+", text)
        if p.strip()
    ]
    return found if found and all(f in set(words) for f in found) else None


def _spread(english: str, world) -> list[str]:
    """ "put the ruby and the coin in the chest" is two commands, "draw a star and a heart" as well."""
    t = english.strip(" .!")
    if (
        (m := _LIST.fullmatch(t))
        and (names := _names(m[2], world.words))
        and len(names) > 1
        and all(n in world.objects for n in names)
    ):
        return [f"{m[1].lower()} the {n} {m[3]}" for n in names]
    if (
        world.pens
        and (m := _DRAW.fullmatch(t))
        and (names := _names(m[1], SHAPE_WORDS))
        and len(names) > 1
    ):
        return [f"draw a {n}{m[2] or ''}" for n in names]
    return [english]


def _back(part: str, world, held: str | None = None) -> str:
    """ "put the pen back" with the place where it belongs."""
    if not (m := _BACK.fullmatch(part.strip(" .!"))):
        return part
    name = canonical(m[1].lower(), world.words)
    if world.pens and name in ("it", "pen", *world.pens):
        return f"put {'it' if name in ('it', 'pen') else 'the ' + name} in the pen stand"
    name = held if name == "it" else name
    if name in world.homes:
        x, y = world.homes[name]
        return f"put the {name} at x {100 * x:g} y {100 * y:g}"
    return part


def _short(part: str, before: str, world) -> str:
    """ "then the emerald" repeats the sentence before it with another object."""
    part = _back(part, world)
    if exact(part, world) or not before:
        return part
    verb = before.split()[0]
    if verb in ("put", "place", "bring", "move") and exact(f"{verb} {part}", world):
        return f"{verb} {part}"
    if (
        (m := _LIST.fullmatch(before))
        and (n := _names(part, world.words))
        and len(n) == 1
        and n[0] in world.objects
    ):
        return f"{m[1]} the {n[0]} {m[3]}"
    if (
        world.pens
        and (m := _DRAW.fullmatch(before))
        and (n := _names(part, SHAPE_WORDS))
        and len(n) == 1
    ):
        return f"draw a {n[0]}{m[2] or ''}"
    if world.pens and verb == "draw" and re.fullmatch(r"an? [\w ]+", part):
        # Not a known shape: the checker will say so
        return f"draw {part}"
    return part


def _known(text: str, lang: str, world) -> list[str] | None:
    """Cuts at "and" and commas, but only if every single piece is then a complete, fully known command."""
    parts = _cut(_AND, text)
    if len(parts) < 2 or len(parts) > MOST:
        return None
    joints = [m.group() for m in _AND.finditer(text)]
    best: list[list[str] | None] = [[]] + [None] * len(parts)
    for end in range(1, len(parts) + 1):  # the way with the most pieces wins
        for begin in range(end):
            if best[begin] is None:
                continue
            piece = (
                parts[begin]
                if end - begin == 1
                else (
                    " and ".join(parts[begin:end])
                    if len(joints) < len(parts) - 1
                    else "".join(
                        p + j for p, j in zip(parts[begin:end], [*joints[begin : end - 1], ""])
                    )
                )
            )
            english = read(piece, lang, world)
            many = [
                _short(e, best[begin][-1] if best[begin] else "", world)
                for e in _spread(english, world)
            ]
            if all(exact(e, world) for e in many) and (
                best[end] is None or len(best[begin]) + len(many) > len(best[end])
            ):
                best[end] = best[begin] + many
    return best[-1]


def split(text: str, lang: str, world, held: str | None = None) -> list[str]:
    """The single commands in simple English. One command, a question or a stop word stays in one piece. held: what "it" is."""
    whole = [read(text, lang, world)]
    if world.skills:
        whole = [_back(whole[0], world, held)]
    if not world.skills or is_stop(text) or is_question(whole[0]):
        return whole
    out: list[str] = []
    for part in _cut(_THEN, _FIRST.sub("", text)):
        for english in _known(part, lang, world) or _spread(read(part, lang, world), world):
            if is_question(english):
                return whole
            out.append(_short(english, out[-1] if out else "", world))
    return out if len(out) > 1 else whole

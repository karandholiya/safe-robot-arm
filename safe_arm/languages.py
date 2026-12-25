"""French, Spanish and Hindi around an English core.

read()   turns a sentence into simple English with plain phrase tables. The same
         language model and the same safety checker then work on that English, so
         no language gets a weaker check. A word that is not known stays as it is,
         and the checker asks about it.
say()    turns the program's English messages into the chosen language.

The tables are in phrases.py. Both directions are ordinary code: the same sentence
always gives the same result.
"""

from __future__ import annotations

import functools
import re

from . import phrases as T
from .words import fold, is_stop

LANGS = {"en": "English", "fr": "Français", "es": "Español", "hi": "हिन्दी"}
COLUMN = {"fr": 0, "es": 1, "hi": 2}
_TOKEN = re.compile(
    r"-?\d+(?:[.,]\d+)?|[A-Za-z\u00c0-\u024f\u0900-\u0963\u0970-\u097f]+['\u2019]?|\S"
)
_COLOURS = ("red", "blue", "green", "black", "yellow", "purple", "orange", "white")


# ---------------------------------------------------------------- reading
def _hindi_forms(stem: str) -> list[str]:
    """Every polite and plain way to ask with this verb: rakho, rakhiye, rakhna, rakh ..."""
    first, _, last = stem.rpartition("_")
    a = last[-1]
    if "\u0900" <= a <= "\u097f":
        ends = (
            ("", "ओ", "इए", "इये", "ना", "एं", "ए", "ते", "ता", "ती", "ने", "या", "ई", "ऊं")
            if a in "\u093e\u0942\u0941\u0940" or not ("\u0915" <= a <= "\u0939")
            else (
                "",
                "ो",
                "िए",
                "िये",
                "ना",
                "ें",
                "े",
                "ते",
                "ता",
                "ती",
                "ने",
                "ा",
                "ी",
                "ूं",
                "ाओ",
                "ाइए",
            )
        )
    else:
        ends = (
            "",
            "o",
            "iye",
            "iyega",
            "ie",
            "na",
            "ein",
            "e",
            "ne",
            "te",
            "ta",
            "ti",
            "do",
            "dena",
        )
    return [(first + "_" if first else "") + last + e for e in ends]


@functools.lru_cache(maxsize=None)
def _table(lang: str) -> dict:
    """(words) -> list of (kind, English). More than one entry means the scene decides."""
    out: dict = {}

    def add(phrase: str, kind: str, english: str) -> None:
        key = tuple(fold(w) for w in phrase.replace("_", " ").split())
        entry = out.setdefault(key, [])
        if key and (kind, english) not in entry:
            entry.append((kind, english))

    col = COLUMN[lang]
    for kind, block in (("thing", T.READ_NAMES), ("shape", T.READ_SHAPES), ("tune", T.READ_TUNES)):
        for line in block.strip().splitlines():
            name, words = line.split(" = ")
            for w in words.split("; ")[col].split(", "):
                add(w, kind, name)
            add(name, kind, name)
    for line in T.READ_WORDS[lang].strip().splitlines():
        head, words = line.split(" = ")
        kind, _, english = head.partition(" ")
        for w in words.split():
            for form in _hindi_forms(w[1:]) if w.startswith("*") else [w]:
                add(form, kind, english)
    for unit, words in T.UNITS.items():
        for w in (unit, *words.split()):
            add(w, "unit", unit)
    return out


_NUMBERS = {
    lang: {fold(w): n for n, w in enumerate(words.split())}
    | {fold(w): n for w, n in T.MORE_NUMBERS.items()}
    for lang, words in T.NUMBERS.items()
}


@functools.lru_cache(maxsize=None)
def _keys(lang: str) -> dict:
    names = [p.rsplit(" ", 1) for p in T.READ_KEYS.split("; ")[COLUMN[lang]].split(", ")]
    return {fold(a): b.strip("_") for a, b in names} | {k: k.upper() for k in "cdefgab"}


class _Item:
    __slots__ = ("kind", "en", "a", "b", "glued")

    def __init__(self, kind, en, a, b, glued=False):
        self.kind, self.en, self.a, self.b, self.glued = kind, en, a, b, glued

    def __repr__(self):
        return f"{self.kind}:{self.en}"


def _split(text: str) -> list[tuple[str, int, int]]:
    """Words with their places in the text, so that text to write can be copied exactly."""
    return [(m.group(), m.start(), m.end()) for m in _TOKEN.finditer(text)]


def _clitic(word: str, table: dict) -> list[tuple[str, str]] | None:
    """Spanish joins the pronoun to the verb: "ponlo" is "pon" + "lo"."""
    for end, it in (
        ("melos", 1),
        ("melas", 1),
        ("melo", 1),
        ("mela", 1),
        ("los", 1),
        ("las", 1),
        ("lo", 1),
        ("la", 1),
        ("nos", 0),
        ("me", 0),
        ("te", 0),
        ("se", 0),
    ):
        stem = word[: -len(end)]
        if word.endswith(end) and len(stem) > 1:
            verbs = [e for e in table.get((stem,), ()) if e[0] == "V"]
            if verbs:
                return verbs[:1] + ([("I", "it")] if it else [])
    return None


def _items(text: str, lang: str, world) -> list[_Item]:
    table, words = _table(lang), _split(text)
    folded = [fold(w.rstrip("'\u2019")) for w, *_ in words]
    known = (
        {w for names in world.words.values() for w in names}
        | set(world.words)
        | set(world.objects)
        | set(world.spots)
    )
    fits = {
        "thing": lambda n: n in known,
        "shape": lambda n: "draw" in world.skills,
        "tune": lambda n: bool(world.tunes),
    }
    longest = max(map(len, table))
    out, i = [], 0
    while i < len(words):
        w, a, b = words[i]
        glued = i > 0 and words[i - 1][0] == "-"
        num = re.fullmatch(r"-?\d+(?:[.,]\d+)?", w)
        minus = (
            folded[i] in ("moins", "menos", "minus", "माइनस", "ऋण")
            and i + 1 < len(words)
            and words[i + 1][0][0].isdigit()
        )
        if minus:
            out.append(_Item("num", "-" + words[i + 1][0].replace(",", "."), a, words[i + 1][2]))
            i += 2
            continue
        if num:
            out.append(_Item("num", w.replace(",", "."), a, b))
            i += 1
            continue
        after = folded[i + 1] if i + 1 < len(words) else ""
        if folded[i] in ("x", "y", "z") and (
            after in ("=", "-", ":")
            or re.fullmatch(r"-?\d+(?:[.,]\d+)?", after or "")
            or after in ("moins", "menos", "minus")
        ):
            out.append(_Item("axis", folded[i], a, b))
            i += 1 + (after in ("=", ":"))
            continue
        if folded[i] in _NUMBERS[lang] and table.get((after,), [("", "")])[0][0] == "unit":
            out.append(_Item("num", str(_NUMBERS[lang][folded[i]]), a, b))
            i += 1
            continue
        if not re.search(r"\w", w) and not ("\u0900" <= w[0] <= "\u097f"):
            i += 1  # punctuation
            continue
        for n in range(min(longest + 2, len(words) - i), 0, -1):
            entry = table.get(tuple(folded[i : i + n]))
            # "au-dessus" and "au dessus" are the same
            if n > 1 and entry is None and "-" in folded[i : i + n]:
                joined = [f for f in folded[i : i + n] if f != "-"]
                entry = table.get(tuple(joined)) if folded[i] != "-" != folded[i + n - 1] else None
            if entry:
                here = [e for e in entry if e[0] in fits and fits[e[0]](e[1])]
                pick = (
                    next((e for e in here if e[1] == "glass"), None)
                    or next(iter(here), None)
                    or next((e for e in entry if e[0] not in fits), None)
                    or entry[0]
                )
                # "pose-le"
                if pick[0] == "X" and glued and folded[i] in ("le", "la", "les"):
                    pick = ("I", "it")
                if pick[1]:
                    out.append(_Item(*pick, a, words[i + n - 1][2], glued))
                elif pick[0] == "X":
                    out.append(_Item("X", folded[i], a, words[i + n - 1][2], glued))
                i += n
                break
        else:
            parts = _clitic(folded[i], table) if lang == "es" else None
            out += (
                [_Item(k, e, a, b) for k, e in parts]
                if parts
                else [_Item("?", w.rstrip("'\u2019"), a, b)]
            )
            i += 1
    return out


def _join(items: list[_Item], world, lang: str) -> list[_Item]:
    """Colours and sizes go before their noun, "le vert" becomes a pen, notes get their English letters."""
    out: list[_Item] = []
    i = 0
    while i < len(items):
        it = items[i]
        near = lambda k, j: 0 <= j < len(items) and items[j].kind == k
        # Pen or cube, with its colour before or after it
        if it.kind == "O":
            colour = (
                out.pop().en if out and out[-1].kind == "A" and out[-1].en in _COLOURS else None
            )
            if colour is None and near("A", i + 1) and items[i + 1].en in _COLOURS:
                i += 1
                colour = items[i].en
            out.append(_Item("thing", f"{colour} {it.en}" if colour else it.en, it.a, items[i].b))
        elif (
            it.kind in ("shape", "thing", "?")
            and near("A", i + 1)
            and not near("O", i + 2)
            and lang != "hi"
        ):
            out += [items[i + 1], it]
            i += 1
        else:
            out.append(it)
        i += 1
    # A colour on its own means a pen or a cube
    for i, it in enumerate(out):
        alone = (
            it.kind == "A"
            and it.en in _COLOURS
            and not (i + 1 < len(out) and out[i + 1].kind in ("shape", "thing", "?"))
        )
        if alone and world.pens:
            it.kind, it.en = "thing", f"{it.en} pen"
        elif alone and world.stack:
            it.kind, it.en = "thing", f"{it.en} cube"
    return out


def _question(text: str, items: list[_Item], lang: str) -> str | None:
    plain = " ".join(
        re.findall(r"[^\s.,;:!\u00a1\u00bf\u0964'\u2019-]+", fold(text).replace("?", " ?"))
    ).strip()
    for pattern, english in T.ASKED[lang]:
        if re.search(fold(pattern), plain):
            if "{it}" in english:
                named = next((i.en for i in items if i.kind in ("thing", "O")), None) or next(
                    (i.en for i in items if i.kind == "?"), None
                )
                return english.format(it=f"the {named}" if named else "it")
            return english
    return None


def why_stopped(text: str, lang: str) -> bool:
    """ "Pourquoi t'es-tu arrete ?" is a question, although it holds a stop word."""
    return lang in COLUMN and _question(text, [], lang) == "why did you stop"


def _writing(text: str, items: list[_Item], lang: str) -> str | None:
    """ "Ecris bonne annee en bleu": the words to write stay exactly as they are; only the pen around them is translated."""
    verb = next((k for k, i in enumerate(items) if i.kind == "V" and i.en == "write"), None)
    if verb is None:
        return None
    pens = [k for k, i in enumerate(items) if i.kind == "thing" and i.en.endswith("pen")]
    if lang == "hi":  # pen first, the verb last
        body = items[:verb]
        k = next(
            (k for k in pens if k < verb and k + 1 < verb and items[k + 1].en in ("with", "into")),
            None,
        )
        pen = items[k].en if k is not None else None
        body = body[k + 2 :] if k is not None else body
        while body and body[0].kind == "X":
            body = body[1:]
        while body and body[-1].en in ("onto", "object") or len(body) > 1 and body[-1].kind == "X":
            body = body[:-2] if len(body) > 1 and body[-2].en == "paper" else body[:-1]
    else:
        body, pen = items[verb + 1 :], None
        with_pen = [k for k in pens if k > verb + 1]
        if with_pen:
            k = start = with_pen[-1]
            while start - 1 > verb and items[start - 1].kind in ("X", "P"):
                start -= 1
            if k == len(items) - 1 or all(i.kind == "X" for i in items[k + 1 :]):
                body, pen = items[verb + 1 : start], items[k].en
        while (
            body
            and body[0].kind == "X"
            and body[0].en
            in (
                "le",
                "la",
                "l",
                "el",
                "un",
                "une",
                "me",
                "moi",
                "nous",
                "nos",
                "mot",
                "s",
                "il",
                "te",
                "plait",
            )
        ):
            body = body[1:]
    if not body:
        return "write" + (f" with the {pen}" if pen else "")
    words = text[body[0].a : body[-1].b].strip(" .,:;\"'\u00ab\u00bb\u201c\u201d")
    return f"write {words}" + (f" with the {pen}" if pen else "")


def _noun(it: _Item) -> str:
    if it.kind == "shape":
        return f"a {it.en}"
    if it.kind in ("thing", "O"):
        return f"the {it.en}"
    return it.en


def _music(items: list[_Item], lang: str, world, text: str) -> str | None:
    """Notes: "appuie sur la note sol", "toca la tecla mi", "joue do aigu"."""
    if (
        not world.keys
        or len(world.keys) < 3
        or not any(
            i.kind == "V" and i.en in ("play", "press", "hit", "touch") or i.kind == "K"
            for i in items
        )
        or any(i.kind == "tune" for i in items)
    ):
        return None
    names, words = _keys(lang), [fold(w.rstrip("'\u2019")) for w, *_ in _split(text)]
    if any(i.kind == "thing" and i.en in ("drum", "piano") for i in items):
        return None
    found = [w for w in words if w in names]
    # Usually just "the"
    if (
        "la" in found
        and lang != "hi"
        and (len(found) > 1 or not any(i.kind == "K" for i in items) and words[-1] != "la")
    ):
        found = [w for w in found if w != "la"]
    if len(found) != 1:
        return None
    low = any(w in ("grave", "bas", "bajo", "नीचे", "neeche") for w in words)
    high = any(w in ("aigu", "haut", "agudo", "alto", "ऊंचा", "ऊपर", "upar") for w in words)
    return f"press the key {'low ' if low else 'high ' if high else ''}{names[found[0]]}"


def _romance(items: list[_Item], lang: str, world) -> str:
    """French and Spanish have nearly the English word order."""
    out: list[str] = []
    verb = None
    neg = any(i.kind == "N" and i.en == "not" for i in items)
    verbs = [i for i in items if i.kind == "V"]
    place = any(i.kind in ("P",) or i.kind == "axis" for i in items)
    for k, it in enumerate(items):
        nxt = next((j for j in items[k + 1 :] if j.kind != "X"), None)
        en = it.en
        if it.kind == "X" or it.kind == "N" and en == "not":
            pronoun = en in (
                ("le", "la", "les", "l") if lang == "fr" else ("lo", "la", "los", "las")
            )
            if (
                pronoun
                and nxt is not None
                and nxt.kind == "V"
                and nxt.en not in ("do",)
                and items[k + 1] is nxt
                and not (verb and verb.en == "do")
            ):
                out.append("<it>")  # "tu peux le prendre"
            continue
        if it.kind == "V":
            if en == "touch" and lang == "es":  # "toca" is play, press or touch
                rest = [i for i in items[k + 1 :]]
                en = (
                    "play"
                    if any(i.kind == "tune" for i in rest)
                    else (
                        "hit"
                        if any(i.en == "drum" for i in rest)
                        else "ring" if any(i.en == "bell" for i in rest) else "touch"
                    )
                )
            if en == "do" and any(v.en in ("dance", "ring", "draw") for v in verbs):
                continue
            if en in ("pour", "put") and world.pours and any(i.en == "pearls" for i in items):
                en = "pour"
            if en == "go" and nxt is not None and nxt.kind == "V":
                continue
            if (
                en == "pick up"
                and place
                and verb is None
                and not any(v is not it for v in verbs)
                and any(i.kind == "P" and i.en in ("into", "onto") for i in items)
            ):
                en = "put"
            verb = it
            out.append(en)
            if out[-2:-1] == ["<it>"]:
                out[-2:] = [en, "it"] if en != "pick up" else ["pick", "it", "up"]
        elif it.kind == "I":
            if out and out[-1] == "pick up":
                out[-1:] = ["pick", "it", "up"]
            else:
                out.append("it")
        elif it.kind == "P":
            moving = verb is not None and verb.en in (
                "move",
                "go",
                "move up",
                "move down",
                "look at",
                "pick up",
            )
            en = {
                "above": "above" if moving or verb is None else "on",
                "into": "in",
                "onto": "on",
                "to": "to",
            }.get(en, en)
            if nxt is not None and nxt.kind == "axis":
                en = (
                    "at"
                    if not (
                        verb
                        and verb.en in ("go", "move")
                        and not any(i.kind in ("thing", "I") for i in items)
                    )
                    else "to"
                )
            if (
                nxt is not None
                and nxt.kind == "thing"
                and nxt.en.endswith("pen")
                and en in ("in", "with")
            ):
                en = "with"
            if en == "to" and (nxt is None or nxt.kind in ("V", "num")):
                continue
            if en in ("on", "above", "in", "with", "to", "through", "next to") and nxt is None:
                continue
            if out and out[-1] in ("press", "hit", "look at") and en in ("on", "to", "in"):
                continue
            if out and out[-1] in ("to", "on", "in") and en in ("on", "in", "to", "above"):
                out.pop()
            out.append(en)
        elif it.kind == "K":
            out.append("the key")
        elif it.kind == "axis":
            out.append(en)
        elif it.kind == "A" and nxt is not None and nxt.kind == "shape":
            out.append(f"a {en}")
            nxt.kind = "bare"
        elif it.kind == "A" and nxt is not None and nxt.kind == "?":
            out.append(f"the {en}")
        elif it.kind == "D" and out and out[-1] == f"move {en}":
            continue
        elif it.kind in ("shape", "thing"):
            if (
                it.kind == "shape"
                and verb is not None
                and verb.en not in ("draw", "do")
                and world.words.get(en)
            ):
                en = en
            out.append(_noun(it))
        else:
            out.append(en)
    text = " ".join(w for w in out if w != "<it>")
    text = re.sub(r"\b(move (?:up|down|forward|back)) (?:a )?(the [a-z]+)", r"\1 \2", text)
    text = re.sub(r"\bpick up (?:up)\b", "pick up", text)
    return ("do not " if neg else "") + text


_HINDI_VERB = {
    "into": {"put": "in", "drop": "in", "pour": "into", "move": "to", "go": "to"},
    "onto": {"go": "to", "press": "", "hit": "", "look at": ""},
}


def _hindi(items: list[_Item], world) -> str:
    """The verb comes last and the small words come after their noun, so each part is collected and put in English order."""
    clauses: list[list[_Item]] = [[]]
    for it in items:
        if it.kind == "C" and any(i.kind in ("V", "E", "J") for i in clauses[-1]):
            clauses.append([])
        elif it.kind == "J":
            clauses[-1].append(_Item("V", it.en, it.a, it.b))
            clauses.append([])
        else:
            clauses[-1].append(it)
    out = [
        _hindi_clause(c, world, k > 0)
        for k, c in enumerate(clauses)
        if any(i.kind != "X" for i in c)
    ]
    return " and ".join(o for o in out if o)


def _hindi_clause(items: list[_Item], world, later: bool) -> str:
    verbs = [i for i in items if i.kind == "V"]
    main = [v for v in verbs if v.en not in ("give me",)]
    verb = (main or verbs or [None])[-1]
    neg = "do not " if any(i.kind == "N" and i.en == "not" for i in items) else ""
    en = verb.en if verb else ""
    if any(i.kind == "E" for i in items):
        return neg + "new paper"
    objects, tail, where, tool = [], [], [], []
    pending: list[str] = []
    move = ""
    k = 0
    while k < len(items):
        it = items[k]
        if it.kind == "axis":  # x 20 y -36 (par)
            xy = []
            while k < len(items) and items[k].kind in ("axis", "num"):
                xy.append(items[k].en)
                k += 1
            where.append(
                ("to " if en in ("go", "move") and not pending and not objects else "at ")
                + " ".join(xy)
            )
            continue
        if it.kind == "num":
            unit = items[k + 1].en if k + 1 < len(items) and items[k + 1].kind == "unit" else ""
            tail.append(f"{it.en} {unit}".strip())
            k += 1 + bool(unit)
            continue
        if it.kind == "D":
            move = it.en
        elif it.kind == "P":
            noun = pending.pop() if pending else ""
            if it.en == "object":
                objects.append(noun)
            elif it.en == "with":
                if noun and noun.endswith("pen"):
                    tool.append(f"with {noun}")
                elif noun and en in ("wipe", "pour"):
                    tool.append(f"with {noun}")
                # "from": put X from Y is not something we do
                elif noun:
                    where.append(f"from {noun}")
            elif noun.endswith("pen") and it.en == "into" and en in ("draw", "write"):
                tool.append(f"with {noun}")
            elif noun:
                word = {"into": "in", "onto": "on", "to": "to"}.get(it.en, it.en)
                word = _HINDI_VERB.get(it.en, {}).get(en, word)
                where.append(f"{word} {noun}".strip())
        elif it.kind in ("shape", "thing", "tune", "?", "A", "I", "W", "K"):
            word = "it" if it.kind == "I" else _noun(it) if it.kind != "K" else "the key"
            if pending and pending[-1].startswith("+"):
                pending[-1] = (
                    f"the {pending[-1][1:]} {it.en}"
                    if it.kind != "shape"
                    else f"a {pending[-1][1:]} {it.en}"
                )
            elif it.kind == "A":
                pending.append("+" + it.en)
            elif (
                pending
                and it.kind == "?"
                and pending[-1].split()[-1].isalpha()
                and k
                and items[k - 1].kind == "?"
            ):
                pending[-1] += " " + it.en
            else:
                pending.append(word)
        k += 1
    objects += [p.lstrip("+") for p in pending]
    objects = [o for o in objects if o and o != "it"] or (
        ["it"] if any(o == "it" for o in objects) else []
    )
    if verb is None:
        return neg + " ".join([*objects, *where, *tool, *tail, move]).strip()
    if en == "drop":
        en = "pour" if world.pours and "the pearls" in objects else "put"
    if en == "play" and any(o in ("the drum", "the bell") for o in objects):
        en = "hit" if "the drum" in objects else "ring"
    if en == "pick up" and where and not neg:  # "take it to the tray"
        en = "put"
    if en in ("move", "go") and move:
        dist = " ".join(tail)
        return neg + " ".join(
            w for w in (f"move {objects[0]}" if objects else "move", move, dist) if w
        )
    if en == "put" and move and objects and tail:
        return neg + f"move {objects[0]} {move} {' '.join(tail)}"
    if en == "go home" or en in ("wave", "dance", "tidy up"):
        return neg + en
    if en in ("put", "move") and not objects and where and later:
        objects = ["it"]
    if en == "go":
        en = "move"
    if en == "look at" and not objects and where:
        objects, where = [re.sub(r"^(in|on|to|above|at) ", "", where[0])], []
    if en == "pick up" and objects == ["it"]:
        return neg + "pick it up"
    if en == "press" and any(o == "the key" for o in objects):
        objects = [" ".join(sorted(objects, key=lambda o: o != "the key"))]
    said = " and ".join(o for o in objects) if len(objects) > 1 else "".join(objects)
    return neg + " ".join(w for w in (en, said, *where, *tool, *tail) if w)


def read(text: str, lang: str, world) -> str:
    """The sentence in simple English. English text comes back unchanged."""
    text = text.strip()[:300]
    if lang not in COLUMN or not text or looks_english(text):
        return text
    if is_stop(text):
        return "stop"
    items = _join(_items(text, lang, world), world, lang)
    asked = _question(text, items, lang)
    commands = [i for i in items if i.kind in ("V", "E") and i.en not in ("do", "give me", "wave")]
    if (
        asked
        and (asked not in ("hello", "thank you") or not commands)
        and not (
            commands
            and not text.endswith("?")
            and asked
            in (
                "is it safe",
                "are you real",
                "what is left to do",
                "how do i use my hand",
                "how did it go",
            )
        )
    ):
        return asked
    if (w := _writing(text, items, lang)) is not None:
        return w
    if (m := _music(items, lang, world, text)) is not None:
        return ("do not " if any(i.kind == "N" for i in items) else "") + m
    english = _hindi(items, world) if lang == "hi" else _romance(items, lang, world)
    return re.sub(r"\s+", " ", english).strip()


# ---------------------------------------------------------------- speaking
def _article(name: str, form: str, lang: str) -> str:
    """The name with the small word that the sentence needs in front of it."""
    entry = T.NAMES.get(name.lower())
    if entry is None:
        return name
    word = entry[COLUMN[lang]]
    if lang == "hi":
        direct, _, oblique = word.partition("|")
        return (oblique or direct) if form == "o" else direct
    gender, word = word.split(":", 1)
    if not form or not gender:
        return word
    many, she = "p" in gender, "f" in gender
    if lang == "fr":
        vowel = fold(word)[0] in "aeiouh" and not many
        art = {
            "le": "les " if many else "l'" if vowel else "la " if she else "le ",
            "du": "des " if many else "de l'" if vowel else "de la " if she else "du ",
            "au": "aux " if many else "à l'" if vowel else "à la " if she else "au ",
            "un": "des " if many else "une " if she else "un ",
        }[form.lower()]
    else:
        art = {
            "el": ("las " if she else "los ") if many else "la " if she else "el ",
            "del": ("de las " if she else "de los ") if many else "de la " if she else "del ",
            "al": ("a las " if she else "a los ") if many else "a la " if she else "al ",
            "un": ("unas " if she else "unos ") if many else "una " if she else "un ",
        }[form.lower()]
    out = art + word
    return out[0].upper() + out[1:] if form[0].isupper() else out


def _place(text: str, lang: str) -> str:
    """ "in the tray", "on the charger", "at x 30, y -20 cm"."""
    if m := re.fullmatch(r"(in|on|over|above) the (.+)", text):
        prep, name = m.groups()
        if lang == "hi":
            return f"{_article(name, 'o', lang)} {'में' if prep == 'in' else 'पर' if prep == 'on' else 'के ऊपर'}"
        return (
            {"fr": {"in": "dans ", "on": "sur "}, "es": {"in": "en ", "on": "en "}}[lang].get(
                prep, ""
            )
            + _article(name, "le" if lang == "fr" else "el", lang)
            if prep in ("in", "on")
            else (
                f"au-dessus {_article(name, 'du', lang)}"
                if lang == "fr"
                else f"encima {_article(name, 'del', lang)}"
            )
        )
    if m := re.fullmatch(r"at (x .+?)( cm)?", text):
        cm = m.group(2) or ""
        return (
            f"à {m.group(1)}{cm}"
            if lang == "fr"
            else (
                f"en {m.group(1)}{cm}"
                if lang == "es"
                else f"{m.group(1)}{' सेमी' if cm else ''} पर"
            )
        )
    if text == "in place":
        return {"fr": "à sa place", "es": "en su sitio", "hi": "अपनी जगह पर"}[lang]
    return text


def _verbs(text: str, lang: str) -> str:
    out = T.VERBS.get(text.lower())
    if out:
        return out[COLUMN[lang]]
    return _article(text, "", lang)


_KIND = {
    "n": r"-?\d+(?:\.\d+)?",
    "m": r"-?\d+(?:\.\d+)?",
    "k": r"-?\d+(?:\.\d+)?",
    "a": r"[^.?!{}\u201c]+?",
    "b": r"[^.?!{}\u201c]+?",
    "d": r"[^.?!{}\u201c]+?",
    "z": r"[^.?!]+?",
    "w": r"(?:in|on|over|above) the [^.?!,]+?|at x -?[\d.]+,? y -?[\d.]+(?: cm)?|in place",
}


def _patterns() -> tuple:
    return _compiled((*T.SAY, *T.COMMANDS))


@functools.lru_cache(maxsize=None)
def _compiled(table: tuple) -> tuple:
    out = []
    for english, *others in table:
        parts, pos, slots = [], 0, []
        for m in re.finditer(r"\{(\w)\}", english):
            slots.append(m.group(1))
            parts += [
                re.escape(english[pos : m.start()]),
                (
                    f"(?P<{m.group(1)}>{_KIND.get(m.group(1), r'.+?')})"
                    if slots.count(m.group(1)) == 1
                    else f"(?P={m.group(1)})"
                ),
            ]
            pos = m.end()
        parts.append(re.escape(english[pos:]))
        out.append((len(re.sub(r"\{\w\}", "", english)), re.compile("".join(parts), re.S), others))
    # The most exact text first
    return tuple((p, o) for _, p, o in sorted(out, key=lambda e: -e[0]))


def _fill(text: str, lang: str, table: tuple) -> str | None:
    """The first pattern that fits, with its gaps filled in the other language."""
    for pattern, others in table:
        if m := pattern.fullmatch(text):
            found = m.groupdict()
            if "{x}" in "".join(others) and say(found["x"], lang) == found["x"]:
                continue
            return re.sub(
                r"\{(\w)(?::(\w+))?\}",
                lambda s: _slot(s.group(1), s.group(2) or "", found[s.group(1)], lang),
                others[COLUMN[lang]],
            )
    return None


def _button(text: str, lang: str) -> str | None:
    """A command on a button, or several with "then" between them. Read back, it means the same."""
    row = [p[0].lower() + p[1:] for p in text.split(", then ")]
    parts = [_fill(p, lang, _compiled(tuple(T.COMMANDS))) for p in row]
    if None in parts:
        return None
    out = {"fr": ", puis ", "es": ", luego ", "hi": ", फिर "}[lang].join(parts)
    return out[0].upper() + out[1:]


def _slot(kind: str, form: str, value: str, lang: str) -> str:
    if kind in "nmk":
        return value.replace(".", ",") if lang in ("fr", "es") else value
    if kind in "abdz":
        many = re.split(r" and the | and ", value)
        joined = {"fr": " et ", "es": " y ", "hi": " और "}[lang]
        return joined.join(_article(v, form, lang) for v in many)
    if kind == "w":
        return _place(value, lang)
    if kind == "l":
        return ", ".join(
            T.VERBS[v][COLUMN[lang]] if v in T.VERBS and v not in T.NAMES else _article(v, "", lang)
            for v in re.split(r", (?:and )?", value)
        )
    if kind == "v":
        return _verbs(value, lang)
    if kind in "ts":
        return text_of(value, lang)
    if kind == "g":  # goals
        return "; ".join(text_of(v, lang) for v in value.split("; "))
    if kind == "p":
        name, _, rest = value.partition(": ")
        return f"{_article(name, '', lang)}: {rest}" if rest else value
    if kind in "cx":
        return say(value, lang)
    return value


def text_of(text: str, lang: str) -> str:
    """A fixed text such as a scene title, or a goal like "Fuse in the socket". Unknown texts stay English."""
    if lang not in COLUMN:
        return text
    if text in T.TEXTS:
        return T.TEXTS[text][COLUMN[lang]]
    if (m := re.fullmatch(r"(.+?)(?: back)? ((?:in|on) the .+)", text)) and m.group(
        1
    ).lower() in T.NAMES:
        out = f"{_article(m.group(1), '', lang)} {_place(m.group(2), lang)}"
        return out[0].upper() + out[1:]
    return text


@functools.lru_cache(maxsize=4096)
def say(text: str, lang: str) -> str:
    """The message in another language. One without a translation stays English, so nothing is ever hidden."""
    if lang not in COLUMN or not text:
        return text
    if text in T.TEXTS:
        return text_of(text, lang)
    # Buttons start with a capital letter: "Put it in the tray" is an order, "put it in the tray" a label.
    if text[0].isupper() and (button := _button(text, lang)):
        return button
    return _fill(text, lang, _patterns()) or text


def names(things, lang: str) -> dict:
    """Every form of the names on the page: {"needle": {"": "aiguille", "le": "l'aiguille", ...}}."""
    forms = {"fr": ("", "le", "du"), "es": ("", "el", "del"), "hi": ("", "o")}.get(lang, ())
    return {n.lower(): {f: _article(n, f, lang) for f in forms} for n in things} if forms else {}


_ENGLISH = re.compile(
    r"\b(the|with|into|your|what|where|is|are|my|it|please|how|you)\b|^(go home|new paper|tidy up|wave|hello|write \w+|draw an? .+|play .+)$",
    re.I,
)


def looks_english(text: str) -> bool:
    """English typed while another language is chosen."""
    return bool(_ENGLISH.search(text.strip(" .!?")))

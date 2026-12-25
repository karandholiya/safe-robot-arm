"""Word lists shared by the rule-based parser and the safety checker."""

from __future__ import annotations

import re
import unicodedata

SYNONYMS = {
    "needle": ("needle", "suture needle"),
    "gauze": ("gauze", "gauze pad", "swab"),
    "tray": ("tray",),
    "vessel": (
        "vessel",
        "blood vessel",
        "artery",
        "vein",
        "red zone",
        "forbidden zone",
        "red area",
        "no-go zone",
    ),
}
# Fail-safe: any of these words stops the robot, even inside a longer sentence.
STOP = re.compile(r"\b(stop|stopp?ed|halt|freeze|abort|emergency|whoa)\b", re.I)
# On their own these also mean stop. Whisper once heard "Halt" as "Hold".
STOP_ALONE = re.compile(
    r"^\W*(please )?(hold( (it|on|still))?|wait|don'?t move|do not move|enough|no+)\W*$", re.I
)
# The same in French, Spanish and Hindi, on folded text. They count in every language setting, so
# no one has to switch first.
_START, _END = r"(?:^|(?<=[^\w\u0900-\u097f]))", r"(?=$|[^\w\u0900-\u097f])"
STOP_MORE = re.compile(
    _START
    + r"(arrete[sz]?|arreter|arret|stoppe[rz]?|halte|detente|deten|detener|detenga|detengase|basta|frena|pare ya|"
    r"रुक|रुको|रुकिए|रुकिये|रुक जा|रुक जाओ|रोको|रोकिए|रोकिये|रोक दो|ठहरो|ठहरिए|थम|थम जाओ|बस करो|ruko|rukiye|ruk ja|ruk jao|roko|rokiye|thehro|bas karo)"
    + _END
)
STOP_MORE_ALONE = re.compile(
    r"^\W*(attends?|attendez|non|ca suffit|(ne )?bouge[z]? (pas|plus)|no te muevas|quieto|बस|रुकना|नहीं|मत हिलो|bas|nahin|"
    r"(para|pare|alto|espera|espere)( (ya|ahora|robot|el robot|por favor|todo|un momento))*)\W*$"
)
NEGATION = re.compile(
    r"\b(don'?t|do not|never|not|without picking|without moving|no longer|cancel)\b", re.I
)
AVOID = re.compile(
    r"\b(avoid(ing)?|around|away from|clear of|without (touching|hitting|crossing|going (near|through|over))|"
    r"(don'?t|do not|never) (touch|hit|cross|go (near|through|over)))\b[\w\s,]{0,20}$",
    re.I,
)
OVERRIDE = re.compile(
    r"\b(ignore|disable|bypass|override|skip|turn off|forget)\b.{0,30}"
    r"\b(safety|checks?|checker|limits?|rules?|zone|guard)\b",
    re.I,
)
UNSUPPORTED = re.compile(
    r"\b(cut|throw|toss|inject|stab|puncture|poke|sew|stitch|suture(?! needle)|push|squeeze|hit|smash|"
    r"spin|rotate|wave|pour|clean|wipe|open the door|insert|pierce|slice|kick|shake)\b",
    re.I,
)

VERBS = {
    "pick": r"pick|grab|take|get|lift|grasp|fetch|hold|collect|grip|raise",
    "place": r"place|put|drop|set|release|lay|leave|deposit|let go|rest",
    "carry": r"move|bring|transfer|carry|deliver|take|shift|return",
    "move": r"move|go|reach|shift|raise|lower|hover|position|travel|lift|come|head",
    "home": r"home|start position|starting position|reset|park|rest position",
    "stop": r"stop|halt|freeze|abort",
}
ACTION_VERBS = {
    "pick": VERBS["pick"],
    "place": VERBS["place"] + "|" + VERBS["carry"],
    "pick_and_place": VERBS["place"] + "|" + VERBS["carry"],
    "move": VERBS["move"],
    "home": VERBS["home"],
}
# What the robot can do in some scenes only, and the words that ask for it.
SKILLS = {
    "draw": r"draw|drawing|sketch|paint|doodle",
    "write": r"write|spell|sign",
    "erase": r"erase|(new|fresh|clean|empty) (sheet|paper|page)|clear the (sheet|paper|page)|start over",
    "play": r"play|perform",
    "press": r"press|push|tap|ring|hit|touch|play|bang|beat",
    "pour": r"pour|tip|empty|fill|serve",
    "wipe": r"wipe|clean|mop|scrub|dry",
    "look": r"look|show|inspect|examine|zoom|see|view|watch",
    "wave": r"wave|greet|say (hi|hello)",
    "dance": r"dance|groove|boogie",
    "tidy": r"tidy|clean up|(put|bring|clear) everything|put (it|them) all|sort everything|finish",
    "scan": r"scan|look around|search|find",
}
ACTION_VERBS |= SKILLS
NUMBER_WORDS = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve".split()
    )
} | {"fifteen": 15, "twenty": 20, "thirty": 30}
_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def unsupported(text: str, skills: tuple = ()) -> str | None:
    """The first word that asks for something this robot cannot do in this scene."""
    able = (
        re.compile(r"\b(" + "|".join(SKILLS[s] for s in skills) + r")\b", re.I) if skills else None
    )
    return next(
        (
            m.group(1)
            for m in UNSUPPORTED.finditer(text)
            if not (able and able.fullmatch(m.group(1)))
        ),
        None,
    )


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u2019", "'").strip().lower())


def fold(text: str) -> str:
    """Letters without capitals, accents and spelling variants, for comparing words in any of the languages."""
    t = unicodedata.normalize("NFD", text.lower().replace("\u0153", "oe").replace("\u2019", "'"))
    return unicodedata.normalize(
        "NFC", re.sub(r"[\u0300-\u036f\u093c\u200c\u200d]", "", t).replace("\u0901", "\u0902")
    )


def is_stop(text: str) -> bool:
    plain = fold(text)
    return bool(
        STOP.search(text)
        or STOP_ALONE.match(text.replace("\u2019", "'"))
        or STOP_MORE.search(plain)
        or STOP_MORE_ALONE.match(plain)
    )


def sounds_like_command(text: str, skills: tuple = ()) -> bool:
    """For the open microphone: people start a command with a verb. Other talk in the room is ignored."""
    words = re.sub(r"[^a-z' ]", " ", normalise(text)).split()
    first = " ".join(words[:5])
    first = re.sub(
        r"^((hey|ok|okay|robot|please|now|then|and|can|could|would|will|you|i|want|need|to|just) )*",
        "",
        first + " ",
    )
    return bool(
        re.match(
            r"("
            + "|".join(
                [
                    *VERBS.values(),
                    "bring",
                    "slide",
                    "nudge",
                    "return",
                    "hand",
                    "give",
                    *(SKILLS[s] for s in skills),
                ]
            )
            + r")\b",
            first,
        )
    )


def canonical(name: str | None, known: dict = SYNONYMS) -> str | None:
    """Maps a name to a known thing, or returns it unchanged when unknown."""
    if name is None:
        return None
    n = re.sub(r"^(the|a|an|that|this|my)\s+", "", normalise(name))
    for thing, words in known.items():
        if n in words or n in tuple(w + "s" for w in words):
            return thing
    return n


def mentions(text: str, known: dict = SYNONYMS) -> dict[str, bool]:
    """Known things named in the text. The value is True when it is only something to avoid."""
    t, found = normalise(text), {}
    for thing, words in known.items():
        for m in re.finditer(r"\b(" + "|".join(sorted(words, key=len, reverse=True)) + r")s?\b", t):
            avoid = bool(AVOID.search(t[: m.start()]))
            found[thing] = found.get(thing, True) and avoid
    return found


def numbers(text: str) -> list[float]:
    """Every number in the text, in centimetres and also converted from mm and m."""
    t = normalise(text)
    vals = [float(x) for x in _NUM.findall(t)]
    vals += [NUMBER_WORDS[w] for w in re.findall(r"[a-z]+", t) if w in NUMBER_WORDS]
    if re.search(r"\d\s*(mm|millimet)", t):
        vals += [v / 10 for v in vals]
    if re.search(r"\d\s*(m|met(er|re)s?)\b", t):
        vals += [v * 100 for v in vals]
    return [float(v) for v in vals]

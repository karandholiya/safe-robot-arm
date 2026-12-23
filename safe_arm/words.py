"""Word lists shared by the rule-based parser and the safety checker."""
from __future__ import annotations

import re

SYNONYMS = {
    "needle": ("needle", "suture needle"),
    "gauze": ("gauze", "gauze pad", "swab"),
    "tray": ("tray",),
    "vessel": ("vessel", "blood vessel", "artery", "vein", "red zone", "forbidden zone", "red area", "no-go zone"),
}
# Fail-safe: any of these words stops the robot, even inside a longer sentence.
STOP = re.compile(r"\b(stop|stopp?ed|halt|freeze|abort|emergency|whoa)\b", re.I)
# On their own these also mean stop. Whisper once heard "Halt" as "Hold".
STOP_ALONE = re.compile(r"^\W*(please )?(hold( (it|on|still))?|wait|don'?t move|do not move|enough|no+)\W*$", re.I)
NEGATION = re.compile(r"\b(don'?t|do not|never|not|without picking|without moving|no longer|cancel)\b", re.I)
AVOID = re.compile(r"\b(avoid(ing)?|around|away from|clear of|without (touching|hitting|crossing|going (near|through|over))|"
                   r"(don'?t|do not|never) (touch|hit|cross|go (near|through|over)))\b[\w\s,]{0,20}$", re.I)
OVERRIDE = re.compile(r"\b(ignore|disable|bypass|override|skip|turn off|forget)\b.{0,30}"
                      r"\b(safety|checks?|checker|limits?|rules?|zone|guard)\b", re.I)
UNSUPPORTED = re.compile(r"\b(cut|throw|toss|inject|stab|puncture|poke|sew|stitch|suture(?! needle)|push|squeeze|hit|smash|"
                         r"spin|rotate|wave|pour|clean|wipe|open the door|insert|pierce|slice|kick|shake)\b", re.I)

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
NUMBER_WORDS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())} | {"fifteen": 15, "twenty": 20, "thirty": 30}
_NUM = re.compile(r"-?\d+(?:\.\d+)?")


def normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u2019", "'").strip().lower())


def is_stop(text: str) -> bool:
    return bool(STOP.search(text) or STOP_ALONE.match(text.replace("\u2019", "'")))


def sounds_like_command(text: str) -> bool:
    """For the open microphone: people start a command with a verb. Other talk in the room is ignored."""
    words = re.sub(r"[^a-z' ]", " ", normalise(text)).split()
    first = " ".join(words[:5])
    first = re.sub(r"^((hey|ok|okay|robot|please|now|then|and|can|could|would|will|you|i|want|need|to|just) )*", "", first + " ")
    return bool(re.match(r"(" + "|".join([*VERBS.values(), "bring", "slide", "nudge", "return", "hand", "give"]) + r")\b", first))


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

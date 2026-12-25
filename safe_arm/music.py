"""Tunes for the small piano. All of them are old enough to be free for everyone.

Each note is (key, length in beats). The keys run from the G below middle C to the C above it.
"""

from __future__ import annotations

KEYS = ("low G", "low A", "low B", "C", "D", "E", "F", "G", "A", "B", "high C")
_KEY = dict(zip("g a b C D E F G A B H".split(), KEYS))


def _tune(text: str) -> list[tuple[str, float]]:
    """ "C C G2" means two notes of one beat and one of two. "/" halves a note."""
    out = []
    for w in text.split():
        n = 0.5 if w[1:] == "/" else float(w[1:] or 1)
        out.append((_KEY[w[0]], n))
    return out


TUNES = {
    "twinkle": _tune("C C G G A A G2 F F E E D D C2"),
    "ode to joy": _tune("E E F G G F E D C C D E E1.5 D/ D2"),
    "frere jacques": _tune("C D E C C D E C E F G2 E F G2"),
    "jingle bells": _tune("E E E2 E E E2 E G C D E3"),
    "happy birthday": _tune("g/ g/ a g C b2 g/ g/ a g D C2"),
    "au clair de la lune": _tune("C C C D E2 D2 C E D D C2"),
    "la cucaracha": _tune("g/ g/ g/ C1.5 E g/ g/ g/ C1.5 E"),
    "scale": _tune("C D E F G A B H2"),
}
TUNE_WORDS = {
    "twinkle": ("twinkle twinkle little star", "twinkle twinkle", "twinkle"),
    "ode to joy": ("ode to joy", "beethoven"),
    "frere jacques": ("frere jacques", "frère jacques", "brother john"),
    "jingle bells": ("jingle bells", "jingle bell"),
    "happy birthday": ("happy birthday", "birthday song"),
    "au clair de la lune": ("au clair de la lune",),
    "la cucaracha": ("la cucaracha", "cucaracha"),
    "scale": ("scale", "do re mi", "sa re ga ma"),
}
TEMPO = 0.60  # seconds per beat. The planner goes slower when the arm would have to rush.

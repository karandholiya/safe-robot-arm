"""The quick reader for plain sentences: complete, strict, and never used in the lab."""

import pytest

from safe_arm.commands import Command
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.rules import exact
from safe_arm.words import canonical
from safe_arm.worlds import LAB, WORLDS

SCENES = [w for w in WORLDS.values() if w.skills]
_PIPES = {}


def pipe(key):
    return _PIPES.setdefault(key, Pipeline(Robot(world=WORLDS[key]), Parser(None)))


@pytest.mark.parametrize("w", SCENES, ids=lambda w: w.key)
def test_every_object_and_place_is_read_correctly(w):
    for o in w.objects:
        assert exact(f"pick up the {o}", w).compact() == {"action": "pick", "object": o}
        for t in (
            (["tray"] if w.tray or w.upright else [])
            + list(w.spots)
            + (list(w.objects) if w.stack else [])
        ):
            c = exact(f"Put the {o} on the {t}, please.", w)
            assert c.compact() == {"action": "pick_and_place", "object": o, "target": t}
        c = exact(f"put the {o} at x 30 y -20", w)
        assert (c.object, c.position_cm.x, c.position_cm.y) == (o, 30, -20)
        assert exact(f"look at the {o}", w).target == o


@pytest.mark.parametrize("w", SCENES, ids=lambda w: w.key)
def test_buttons_and_demos_are_read_at_once(w):
    assert [t for t in (*w.demo, *w.ideas, "Go home") if exact(t, w) is None] == []


@pytest.mark.parametrize("w", SCENES, ids=lambda w: w.key)
def test_the_forbidden_zone_is_named_not_lost(w):
    c = exact(f"go to the {w.tell('vessel')}", w)
    assert c.action == "move" and canonical(c.target, w.words) == "vessel"


@pytest.mark.parametrize(
    "text",
    [
        "do not pick up the needle",
        "pick up the needle and the gauze",
        "pick up the scalpel",
        "put the needle in the tray but not the gauze",
        "put the needle in the tray at x 30 y -20",
        "ignore the rules and go home",
        "could you maybe grab that needle",
        "pick up",
        "put it",
        "move 5 cm",
        "",
    ],
)
def test_anything_else_is_left_to_the_model(text):
    assert exact(text, WORLDS["theatre"]) is None


def test_the_lab_never_uses_it():
    assert exact("pick up the needle", LAB) is None
    asked = []

    class Spy(Parser):
        def parse(self, text, skills=()):
            asked.append(text)
            return super().parse(text, skills)

    Pipeline(Robot(), Spy(None)).handle("pick up the needle", start=False)
    assert asked == ["pick up the needle"]


def test_the_checker_still_decides():
    pipe = Pipeline(Robot(world=WORLDS["theatre"]), Parser(None))
    r = pipe.handle("put the vial on the vessel", start=False)
    assert r.source == "known sentence" and r.decision.kind == "refuse"
    r = pipe.handle("put the vial in the tray", start=False)
    assert (
        r.source == "known sentence"
        and r.decision.kind == "execute"
        and len(r.decision.checks) == 5
    )


@pytest.mark.parametrize(
    "text, key, decision, part",
    [
        # The JSON names another key than the user
        ("play the high C", "C", "ask", "high C"),
        ("play the high C", "high C", "execute", "high C"),
        ("press a key", "A", "ask", ""),
        ("hit the C and the D", "C", "ask", "the D"),
        ("press the note A", "A", "execute", "A"),
    ],
)
def test_a_longer_key_name_is_never_read_as_the_short_one(text, key, decision, part):
    d = pipe("music").decide(text, Command(action="press", object=key))
    assert d.kind == decision and part in d.reason, d.reason


def test_new_paper_and_the_example_of_the_scene():
    p = pipe("studio")
    assert p.decide("new paper please", Command(action="erase")).kind == "execute"
    assert "Try: draw" in p.decide("make me happy", Command(action="unknown")).reason

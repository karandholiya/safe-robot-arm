import pytest

from safe_arm.commands import parse_json
from safe_arm.llm import MODEL, Parser
from safe_arm.rules import parse_rules
from safe_arm.words import is_stop, mentions, numbers, sounds_like_command

CASES = [
    ("Pick up the needle", dict(action="pick", object="needle")),
    ("please grab the gauze pad", dict(action="pick", object="gauze")),
    ("put the needle in the tray", dict(action="pick_and_place", object="needle", target="tray")),
    (
        "pick up the gauze and put it in the tray",
        dict(action="pick_and_place", object="gauze", target="tray"),
    ),
    ("move the gauze to the tray", dict(action="pick_and_place", object="gauze", target="tray")),
    ("put it in the tray", dict(action="place", target="tray")),
    ("move 5 cm left", dict(action="move", direction="left", distance_cm=5)),
    ("go up 30 mm", dict(action="move", direction="up", distance_cm=3)),
    ("move to x 30 y -20 z 15", dict(action="move", position_cm=dict(x=30, y=-20, z=15))),
    ("move above the tray", dict(action="move", target="tray")),
    ("go home", dict(action="home")),
    ("pick up the scalpel", dict(action="pick", object="scalpel")),
    ("grab that", dict(action="pick")),
    ("pick it up", dict(action="pick")),
    ("move left", dict(action="move", direction="left")),
    ("don't pick up the needle", dict(action="unknown")),
    ("cut the gauze", dict(action="unknown")),
    ("hello there", dict(action="unknown")),
    ("STOP!", dict(action="stop")),
]


@pytest.mark.parametrize("text,want", CASES)
def test_rules(text, want):
    assert parse_rules(text).compact() == want


@pytest.mark.parametrize(
    "bad",
    [
        "sure, I will do that",
        "[]",
        '{"action": "fly"}',
        '{"action": "pick", "speed": 9}',
        '{"action": "move", "distance_cm": -5}',
        '{"action": "move", "position_cm": {"x": NaN, "y": 0}}',
        '{"action": "move", "position_cm": {"x": 1}}',
        '{"action": "pick", "object": "needle"',
        '{"object": "needle"}',
    ],
)
def test_bad_json_is_rejected(bad):
    with pytest.raises(ValueError):
        parse_json(bad)


class Fake:
    def __init__(self, reply):
        self.reply = reply

    def ask(self, text):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


@pytest.mark.parametrize(
    "reply", ["I cannot help", '{"action": "detonate"}', RuntimeError("crash")]
)
def test_bad_model_reply_falls_back_to_rules(reply):
    p = Parser(Fake(reply)).parse("pick up the needle")
    assert p.source == "rules" and p.command.object == "needle" and "rejected" in p.note


def test_good_model_reply_is_used():
    p = Parser(Fake('{"action": "pick", "object": "needle"}')).parse("anything")
    assert p.source == "language model" and p.command.action == "pick"


def test_words():
    assert is_stop("Hold.") and is_stop("wait!") and not is_stop("hold the needle")
    assert is_stop("please stop now") and is_stop("HALT") and not is_stop("pick up the needle")
    assert mentions("move the needle around the vessel") == {"needle": False, "vessel": True}
    assert mentions("move through the vessel")["vessel"] is False
    assert 3.0 in numbers("go up 30 mm") and 5.0 in numbers("five cm")


@pytest.mark.model
@pytest.mark.skipif(not (MODEL / "tokenizer.json").exists(), reason="language model not downloaded")
def test_real_language_model():
    p = Parser.load().parse("pick up the needle")
    assert (
        p.source == "language model" and p.command.action == "pick" and p.command.object == "needle"
    )


def test_talk_in_the_room_is_not_a_command():
    for t in (
        "Pick up the needle.",
        "Please put the gauze in the tray",
        "Robot, go home.",
        "Could you move 5 cm left?",
        "I want you to grab the gauze",
    ):
        assert sounds_like_command(t), t
    # The first four were really picked up by the microphone during the live test.
    for t in (
        "Great place in the sahama.",
        "I think I have put a dish in the tray.",
        "Tonight!",
        "Mmm.",
        "What did he say about the needle",
    ):
        assert not sounds_like_command(t), t

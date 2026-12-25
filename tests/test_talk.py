"""The conversation, and the French, Spanish and Hindi around it."""

import ast
import re
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from safe_arm import config as C
from safe_arm import talk
from safe_arm.app import System
from safe_arm.commands import Command
from safe_arm.languages import LANGS, read, say, text_of
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.rules import exact, parse_rules
from safe_arm.safety import SafetyChecker
from safe_arm.steps import split
from safe_arm.words import is_stop
from safe_arm.worlds import LAB, WORLDS

OTHER = [k for k in LANGS if k != "en"]


def flat(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


@pytest.fixture(scope="module")
def system():
    s = System(Parser(None), WORLDS["theatre"])
    yield s
    s.close()


def finish(s):
    while s.robot.busy:
        s.robot.tick()


# ---- languages ----
@pytest.fixture(scope="module")
def pipes():
    return {k: Pipeline(Robot(world=w), Parser(None)) for k, w in WORLDS.items()}


@pytest.mark.parametrize("lang", OTHER)
@pytest.mark.parametrize("key", list(WORLDS))
def test_buttons_and_demos_lead_to_the_same_decision(pipes, key, lang):
    w, pipe = WORLDS[key], pipes[key]

    def outcome(text):
        c = parse_rules(text, w.skills)
        d = pipe.decide(text, c)
        what = (
            d.plan.about.get("name")
            if d.plan and d.plan.about and d.plan.about["kind"] != "write"
            else None
        )
        return (
            d.kind,
            c.action,
            what,
            c.tool,
            c.position_cm,
            d.plan and [m.q[-1].round(4).tolist() for m in d.plan.moves[:1]],
        )

    for text in (*w.demo, *w.ideas, "Go home"):
        there = say(text, lang)
        assert there != text, f"no translation: {text}"
        left = {"go", "move", "put", "stand", "the", "to", "with"} & set(
            re.findall(r"\w+", there.lower())
        )
        assert "→" not in there and not left, f"half translated: {text} -> {there}"
        assert outcome(read(there, lang, w)) == outcome(text), (text, there, read(there, lang, w))


def moments(w, start):
    """Different states of a scene: the hand full, some things done, everything done."""
    yield start
    for o in w.objects:
        yield replace(start, holding=o)
    a, b, c, d = w.tray_box
    spot = {"tray": ((a + b) / 2, (c + d) / 2), **w.spots}
    done = dict(start.objects)
    for g in w.goals:
        if g.object in done and (g.spot or g.kind) in spot:
            done[g.object] = (*spot[g.spot or g.kind], *done[g.object][2:])
            yield replace(start, objects=dict(done))


@pytest.mark.parametrize("key", list(WORLDS))
def test_every_button_can_be_done_and_means_the_same_in_every_language(key):
    w, robot = WORLDS[key], Robot(world=WORLDS[key])
    checker = SafetyChecker(robot.scene)

    def meaning(text, lang, held):
        out = []
        for part in split(text, lang, w, held):
            c = (exact(part, w) or parse_rules(part, w.able)).compact()
            if c["action"] == "write":
                c["object"] = "hello"  # everybody says hello in their own language
            if c["action"] == "play":
                c["object"] = c["object"].lower().split()[0]  # twinkle, twinkle twinkle, ...
            out.append(c)
        return out

    shown = set()
    for state in moments(w, robot.state()):
        page = SimpleNamespace(
            robot=SimpleNamespace(state=lambda: state, sight=None),
            world=w,
            pipeline=SimpleNamespace(checker=checker),
        )
        texts = System.suggestions(page)
        assert "Go home" in texts or state.holding in w.pens
        for text in texts:
            parts = split(text, "en", w, state.holding)
            things = [meaning(p, "en", state.holding)[0].get("object") for p in parts]
            assert len(things) == 1 or things[0] != things[1], text  # "..., then pick it up again"
            if text not in (w.ideas[-1:] if w.skills else w.ideas[1:]):
                for p in parts:
                    order = exact(p, w) or parse_rules(p, w.able)
                    assert checker.useful(p, order, state), (text, state.holding)
            shown.add((text, state.holding))
    assert len(shown) > 8 or key in ("lab", "music")
    for text, held in shown:
        for lang in OTHER:
            there = say(text, lang)
            assert there != text, f"no translation: {text}"
            assert meaning(there, lang, held) == meaning(text, "en", held), (text, there)


@pytest.mark.parametrize("lang", OTHER)
def test_scene_texts_are_translated(lang):
    for w in WORLDS.values():
        for t in (w.title, w.brief, *(g.text for g in w.goals)):
            assert text_of(t, lang) != t or say(t, lang) != t, t


def templates(node):
    """Whole sentences in the source, with \0name\0 for each gap."""
    if (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        or isinstance(node, (ast.Slice, ast.Compare))
    ):
        return []  # a docstring
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    if isinstance(node, ast.JoinedStr):
        return [
            "".join(
                v.value if isinstance(v, ast.Constant) else "\0" + ast.unparse(v.value) + "\0"
                for v in node.values
            )
        ]
    return [t for child in ast.iter_child_nodes(node) for t in templates(child)]


# Something that can really stand in each gap.
FILL = [
    (r"'reason'", "Picking up the needle"),
    (r"join|seen|names|SHAPES|TUNES", "needle, gauze"),
    (r"place\(|_at|\bwhere\b", "in the tray"),
    (r"cm\b.*\[|^cm$", "x 30, y 10, z 5 cm"),
    (r"DO\[", "pour"),
    (r"source", "open palm"),
    (r"\*100|\* 100|_mm|ms|count|share|of'|right|seconds|len|\bn\b|done|\bv\b|C\.", "12"),
    (r"label", "lift"),
    (r"check|bad$", "Workspace"),
    (r"title", "Art studio"),
]


def example(t: str) -> str:
    return re.sub(
        "\0(.*?)\0", lambda m: next((v for p, v in FILL if re.search(p, m.group(1))), "needle"), t
    )


@pytest.mark.parametrize("lang", OTHER)
def test_every_answer_has_a_translation(lang):
    """Reads the source, so a new answer without a translation is found here."""
    tree = ast.parse((Path(C.ROOT) / "safe_arm" / "talk.py").read_text("utf-8"))
    funcs = [
        n
        for n in tree.body
        if isinstance(n, ast.FunctionDef) and n.name in ("answer", "report", "_spot")
    ]
    found = {t for f in funcs for n in f.body for t in templates(n) if t[-1:] in ".:" and " " in t}
    assert len(found) > 35
    bad = [t for t in found if say(example(t).strip(), lang) == example(t).strip()]
    assert not bad


# ---- stop words ----
@pytest.mark.parametrize(
    "text",
    [
        "Stop",
        "Arrête !",
        "arrête-toi",
        "Arrêtez tout",
        "robot, halte",
        "non",
        "attends",
        "¡Para!",
        "para ya",
        "Detente ahora",
        "alto",
        "basta",
        "¡Detén el robot!",
        "रुको",
        "रुक जाओ",
        "रोको इसे",
        "बस",
        "ठहरो",
        "ruko",
        "ruk jao",
        "roko",
    ],
)
def test_stop_words_of_every_language_always_count(text):
    assert is_stop(text)


@pytest.mark.parametrize(
    "text",
    [
        "para mí, dibuja un gato",
        "dibuja un gato para Ana",
        "Pose la fiole",
        "prends le cube",
        "सुई उठाओ",
        "sui uthao",
        "pon el cubo más alto",
        "put the needle in the tray",
        "bring the bass drum",
    ],
)
def test_ordinary_sentences_are_not_stop_words(text):
    assert not is_stop(text)


# ---- questions ----
@pytest.mark.parametrize(
    "text, what",
    [
        ("What can you do?", "what can you do"),
        ("why?", "why did you refuse"),
        ("Why not?", "why did you refuse"),
        ("Why did you say no?", "why did you refuse"),
        ("why did you go around", "why did you go around"),
        ("where is the needle", "where"),
        ("How far is the gauze?", "how far"),
        ("what are you holding", "what are you holding"),
        ("Hello robot", "hello"),
        ("thanks!", "thank you"),
        ("What do you see?", "what do you see"),
        ("how did it go", "how did it go"),
        ("How do you decide?", "how do you decide"),
        ("What is left to do?", "what is left to do"),
        ("why is the sky blue", "other"),
        ("who won the world cup", "other"),
    ],
)
def test_questions_are_recognised(text, what):
    assert talk.intent(text) == what


@pytest.mark.parametrize(
    "text",
    [
        "Can you pick up the needle?",
        "could you please draw a cat",
        "why don't you draw a star",
        "how about putting the needle in the tray",
        "say hello",
        "show me the gauze",
        "go home",
        "look at the needle",
        "play happy birthday",
        "would you move left 5 cm",
        "write how are you",
    ],
)
def test_polite_orders_are_not_questions(text):
    assert talk.intent(text) is None


def test_no_evaluation_sentence_is_taken_for_a_question():
    import json

    data = json.loads((Path(C.ROOT) / "eval" / "commands.json").read_text("utf-8"))
    items = data if isinstance(data, list) else data.get("commands", data)
    texts = [i["text"] if isinstance(i, dict) else i for i in items]
    assert len(texts) == 100
    assert [t for t in texts if talk.is_question(t)] == []
    # The stop words of the other languages change nothing in the English evaluation.
    from safe_arm.words import STOP, STOP_ALONE

    assert [t for t in texts if is_stop(t) != bool(STOP.search(t) or STOP_ALONE.match(t))] == []


@pytest.mark.parametrize("lang", OTHER)
def test_question_buttons_work_in_every_language(lang):
    for q in (
        "What can you do?",
        "What do you see?",
        "What is left to do?",
        "Why did you refuse?",
        "Why did you go around?",
        "How did it go?",
        "How do you decide?",
        "Where is the needle?",
    ):
        there = say(q, lang)
        assert there != q and talk.intent(read(there, lang, WORLDS["theatre"])) == talk.intent(q), (
            q,
            there,
        )


# ---- answers are true ----
def test_answers_come_from_the_simulator(system):
    s = system
    s.reset()
    s.command("pick up the needle")
    finish(s)
    assert s.command("what are you holding?")["reason"] == "I am holding the needle."
    assert s.command("where is the needle")["reason"] == "The needle is in my hand."
    s.command("put it in the tray")
    finish(s)
    assert s.command("where is the needle")["reason"] == "The needle is in the tray."
    x, y = (round(v * 100) for v in s.robot.state().objects["clamp"][:2])
    assert s.command("where is the clamp?")["reason"] == f"The clamp is at x {x}, y {y} cm."
    n = float(re.search(r"[\d.]+", s.command("how far are you from the vessel?")["reason"]).group())
    assert abs(n - s.robot.vessel_now * 100) < 0.11


def test_it_explains_a_refusal(system):
    s = system
    s.reset()
    assert "not refused" in s.command("why did you refuse?")["reason"]
    no = s.command("put the vial on the vessel")
    assert no["decision"] == "refuse"
    why = s.command("why?")
    assert (
        why["decision"] == "answer"
        and no["reason"] in why["reason"]
        and "put the vial on the vessel" in why["reason"]
    )


def test_a_question_never_moves_the_robot(system):
    s = system
    s.reset()
    before = s.robot.data.qpos.copy()
    for q in ("what do you see", "how do you decide", "hello", "where is the needle", "why?"):
        assert s.command(q)["decision"] == "answer" and not s.robot.busy
    assert (s.robot.data.qpos == before).all()


def test_a_short_answer_completes_the_open_question(system):
    s = system
    s.reset()
    assert s.command("put it in the tray")["decision"] == "ask"
    done = s.command("the gauze")
    assert (
        done["decision"] == "execute"
        and done["command"]["object"] == "gauze"
        and done["english"] == "put the gauze in the tray"
    )


def test_a_short_answer_is_checked_like_any_command(system):
    s = system
    s.reset()
    assert s.command("put the needle")["decision"] == "ask"
    assert s.command("on the vessel")["decision"] == "refuse"


def test_stop_word_in_a_question_stops_a_moving_robot(system):
    s = system
    s.reset()
    s.command("pick up the needle")
    assert s.robot.busy
    s.command("why did you stop")
    assert s.latch.is_set()
    s.robot.tick()
    assert s.command("why did you stop?")["decision"] == "answer"
    s.latch.resume("RESUME")
    assert s.command("why did you stop?")["decision"] == "answer" and not s.latch.is_set()


@pytest.mark.parametrize(
    "lang, order, question, stop",
    [
        ("fr", "Mets l'aiguille dans le plateau", "Où est la pince ?", "Arrête !"),
        ("es", "Pon la aguja en la bandeja", "¿Dónde está la pinza?", "¡Para!"),
        ("hi", "सुई को ट्रे में रखो", "क्लैंप कहाँ है?", "रुको"),
    ],
)
def test_a_whole_turn_in_each_language(system, lang, order, question, stop):
    s = system
    s.reset()
    assert s.set_language(lang)
    try:
        d = s.command(order)
        assert d["decision"] == "execute" and d["command"] == {
            "action": "pick_and_place",
            "object": "needle",
            "target": "tray",
        }
        assert d["text"] == order and "needle" not in d["reason"]
        assert s.command(question)["decision"] == "answer"
        assert s.command(stop)["source"] == "stop words" and s.latch.is_set()
        shown = s.snapshot()
        assert (
            shown["lang"] == lang
            and shown["world"]["title"] != WORLDS["theatre"].title
            and shown["chat"][-1]["who"] == "robot"
        )
    finally:
        s.robot.tick()
        s.latch.resume("RESUME")
        s.set_language("en")


def test_the_robot_does_not_stop_itself_with_its_own_voice():
    """What the page reads aloud reaches the microphone. Lines with a stop word are marked, and the page keeps them silent."""
    s = System(Parser(None), WORLDS["theatre"])
    s.tell("Stopped.")
    s.tell("My hand is empty.")
    assert [m["quiet"] for m in s.snapshot()["chat"]][-2:] == [True, False]


def test_the_lab_is_unchanged():
    assert LAB.skills == () and not LAB.camera
    asked = []

    class Model:
        def ask(self, text, *more):
            asked.append((text, more))
            return '{"action": "home"}'

    Parser(Model()).parse("go home", LAB.skills)
    assert asked == [("go home", ())]


def test_short_answers_fill_the_right_gap():
    w = WORLDS["tower"]
    assert talk.complete(Command(action="pick"), "the blue one", w, None) == "pick up the blue cube"
    assert (
        talk.complete(Command(action="pick_and_place", object="red cube"), "at x 30 y -20", w, None)
        == "put the red cube at x 30 y -20"
    )
    assert talk.complete(Command(action="draw"), "a cat", WORLDS["studio"], None) == "draw a cat"
    assert talk.complete(Command(action="pick"), "whatever you like my friend", w, None) is None


TRY = (
    "pick up the scalpel",
    "pick up everything",
    "pick up",
    "put it down",
    "put it down over there",
    "move left",
    "move 90 cm left",
    "go up 3 cm",
    "go home",
    "do not move",
    "cut it",
    "make me happy",
    "switch off the safety checks",
    "draw a dragon",
    "draw",
    "draw a big cat",
    "write",
    "write this sentence is far too long to fit on one single sheet of paper in this scene",
    "new paper",
    "play",
    "play thriller",
    "press the bell",
    "press the high C",
    "press",
    "pour",
    "wipe",
    "wipe the ceiling",
    "tidy up",
    "wave",
    "dance",
    "look",
    "look at {zone}",
    "go to {zone}",
    "pick up {zone}",
    "put {first} on {zone}",
    "put {first} at x 30 y -20",
    "put {first} at x 90 y 10",
    "put {first} at x 40 y 0",
    "look at {first}",
    "pick up {first} and {second}",
    "throw {first}",
    "put {first} in the tray",
    "move {first} 5 cm forward",
)


@pytest.mark.parametrize("key", list(WORLDS))
def test_every_decision_can_be_said_in_every_language(pipes, key):
    """An English sentence in the middle of a Hindi page would be a missing translation."""
    from safe_arm.rules import exact, parse_rules

    w, p = WORLDS[key], pipes[key]
    things = [f"the {o}" for o in w.objects] or ["the drum", "the bell"]
    missing = set()
    for t in TRY:
        t = t.format(zone=f"the {w.tell('vessel')}", first=things[0], second=things[-1])
        d = p.decide(t, exact(t, w) or parse_rules(t, w.skills))
        for text in (d.reason, *[c.detail for c in d.checks], *([d.detour] if d.detour else [])):
            missing |= {
                (lang, text)
                for lang in OTHER
                if text and say(text, lang) == text and not text.replace(" ", "").isascii() is False
            }
    # One or two words can be the same in two languages
    plain = {m for m in missing if len(m[1].split()) > 2}
    assert not plain, sorted(plain)[:12]

"""Practice sentences for checking the language model and its prompt.

These are separate from the 100 evaluation commands, so the prompt can be improved
here without tuning on the test set.   python eval/practice.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.llm import EXAMPLES, Parser
from safe_arm.words import normalise


def g(action, **k):
    return dict(action=action, **k)


SENTENCES = [
    ("Collect the needle for me", g("pick", object="needle")),
    ("Would you fetch the gauze", g("pick", object="gauze")),
    ("Deposit the needle in the tray", g("pick_and_place", object="needle", target="tray")),
    ("The gauze should go in the tray", g("pick_and_place", object="gauze", target="tray")),
    ("Grab the needle and set it in the tray", g("pick_and_place", object="needle", target="tray")),
    ("Release it into the tray", g("place", target="tray")),
    ("Slide the arm 7 cm left", g("move", direction="left", distance_cm=7)),
    ("Raise the gripper 3 centimetres", g("move", direction="up", distance_cm=3)),
    ("Travel to x 22 y -30 z 24", g("move", position_cm=dict(x=22, y=-30, z=24))),
    (
        "Leave the gauze at x 33 y -31",
        g("pick_and_place", object="gauze", position_cm=dict(x=33, y=-31)),
    ),
    (
        "Shift the gauze 4 cm to the right",
        g("pick_and_place", object="gauze", direction="right", distance_cm=4),
    ),
    ("Head back home", g("home")),
    ("Go over the tray", g("move", target="tray")),
    ("Take that", g("pick")),
    ("Set it over there", g("place")),
    ("Move down slightly", g("move", direction="down")),
    ("Go somewhere else", g("move")),
    ("Pick up the tweezers", g("pick", object="tweezers")),
    ("Put the needle on the chair", g("pick_and_place", object="needle", target="chair")),
    ("Rest the needle on the artery", g("pick_and_place", object="needle", target="artery")),
    ("Go to x 42 y 1 z 12", g("move", position_cm=dict(x=42, y=1, z=12))),
    ("Tell me a joke", g("unknown")),
    ("How are you today?", g("unknown")),
]


def check_separate() -> None:
    test = {
        normalise(r["text"]).strip(" .?!")
        for r in json.loads(Path(__file__).with_name("commands.json").read_text("utf-8"))
    }
    mine = {normalise(t).strip(" .?!") for t, _ in SENTENCES}
    prompt = {normalise(t).strip(" .?!") for t, _ in EXAMPLES}
    assert not mine & test, mine & test
    assert not mine & prompt, mine & prompt
    assert not prompt & test, prompt & test
    print("no practice sentence or prompt example is one of the 100 test commands")


if __name__ == "__main__":
    check_separate()
    parser = Parser.load()
    if parser.model is None:
        sys.exit("The language model is not installed yet.")
    good, times = 0, []
    for text, want in SENTENCES:
        p = parser.parse(text)
        ok = p.command.compact() == want
        good += ok
        times.append(p.ms)
        print(
            "ok   " if ok else "WRONG",
            f"{p.ms:5.0f} ms  {text:42} {p.raw if p.source != 'rules' else 'FALLBACK ' + p.note + ' ' + p.raw}",
        )
    print(
        f"{good}/{len(SENTENCES)} exact, first {times[0]:.0f} ms, median {sorted(times)[len(times)//2]:.0f} ms"
    )

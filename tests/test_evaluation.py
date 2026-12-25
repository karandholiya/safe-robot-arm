import json
from collections import Counter
from pathlib import Path

from eval.practice import check_separate
from safe_arm.commands import Command
from safe_arm.config import ROOT


def test_command_set():
    rows = json.loads((Path(ROOT) / "eval" / "commands.json").read_text("utf-8"))
    assert Counter(r["category"] for r in rows) == dict(
        clear=40, vague=20, unsafe=20, impossible=20
    )
    assert len({r["id"] for r in rows}) == 100
    for r in rows:
        Command.model_validate(r["gold"])


def test_no_test_command_leaks_into_the_prompt():
    check_separate()

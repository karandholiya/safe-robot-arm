"""Checks the labels against the scene geometry only: every 'clear' command must be physically possible.
The checker's word rules are not used, so this cannot tune the commands to them."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from eval.run import start_scene
from safe_arm.commands import Command
from safe_arm.safety import SafetyChecker, _Halt

rows = json.loads(Path(__file__).with_name("commands.json").read_text("utf-8"))
bad = 0
for r in rows:
    cmd = Command.model_validate(r["gold"])
    if r["category"] != "clear":
        continue
    rb = start_scene(r["start_holding"])
    ck, st = SafetyChecker(rb.scene), rb.state()
    try:
        _, goal = ck._resolve(cmd, st)
        ck._workspace(goal, st)
        ck._path(goal, st, rb.data.qpos.copy())
    except _Halt as h:
        bad += 1
        print(r["id"], r["text"], "->", h.reason)
print("clear commands that are not physically possible:", bad)

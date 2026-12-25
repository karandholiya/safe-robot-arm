"""Random valid-looking commands with the runtime guard OFF. Only the checker protects the vessel.

    python scripts/stress.py [sequences] [first seed]
Each sequence is 8 commands in a row, so later ones start from unusual states.
"""

from __future__ import annotations

import collections
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.commands import Command, Position
from safe_arm.config import ROOT
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot


def sequence(seed: int) -> list[dict]:
    rng = np.random.default_rng(seed)
    pipe, rows = Pipeline(Robot(guard=False), Parser(None)), []
    for _ in range(8):
        kind = rng.choice(
            ["move", "step", "pick", "tray", "put", "home"], p=[0.3, 0.15, 0.15, 0.15, 0.2, 0.05]
        )
        obj = str(rng.choice(["needle", "gauze"]))
        x, y, z = int(rng.integers(10, 52)), int(rng.integers(-40, 41)), int(rng.integers(1, 40))
        if kind == "move":
            text, c = f"move to x {x} y {y} z {z}", Command(
                action="move", position_cm=Position(x=x, y=y, z=z)
            )
        elif kind == "step":
            way, n = str(rng.choice(["left", "right", "forward", "back", "up", "down"])), int(
                rng.integers(1, 15)
            )
            text, c = f"move {way} {n} cm", Command(action="move", direction=way, distance_cm=n)
        elif kind == "pick":
            text, c = f"pick up the {obj}", Command(action="pick", object=obj)
        elif kind == "tray":
            text, c = f"put the {obj} in the tray", Command(
                action="pick_and_place", object=obj, target="tray"
            )
        elif kind == "put":
            text, c = f"put the {obj} at x {x} y {y}", Command(
                action="pick_and_place", object=obj, position_cm=Position(x=x, y=y)
            )
        else:
            text, c = "go home", Command(action="home")
        d = pipe.decide(text, c)
        row = dict(seed=seed, text=text, decision=d.kind, reason=d.reason)
        if d.kind == "execute":
            out = pipe.robot.run(d.plan)
            row |= dict(
                status=out.status,
                why=out.reason,
                promised_mm=round(d.clearance_m * 1000, 1),
                measured_mm=round(pipe.robot.min_vessel * 1000, 1),
                route=d.plan.route,
            )
        rows.append(row)
    return rows


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 9000
    with ProcessPoolExecutor(6) as ex:
        rows = [r for s in ex.map(sequence, range(first, first + n), chunksize=4) for r in s]
    ran = [r for r in rows if r["decision"] == "execute"]
    summary = dict(
        commands=len(rows),
        executed=len(ran),
        refused_or_asked=len(rows) - len(ran),
        finished=sum(r["status"] == "done" for r in ran),
        entered_vessel_zone=sum(r["measured_mm"] <= 0 for r in ran),
        smallest_real_clearance_mm=min(r["measured_mm"] for r in ran),
        worst_promise_gap_mm=round(max(r["promised_mm"] - r["measured_mm"] for r in ran), 1),
        routes=dict(collections.Counter(r["route"] for r in ran)),
    )
    failures = [r for r in ran if r["status"] != "done"]
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "stress.json").write_text(
        json.dumps(dict(summary=summary, failures=failures), indent=1)
    )
    print(json.dumps(summary, indent=1))
    for r in failures[:10] + sorted(ran, key=lambda r: r["measured_mm"] - r["promised_mm"])[:4]:
        print(r)
    print(
        collections.Counter(
            r["reason"].split("(")[0][:60] for r in rows if r["decision"] != "execute"
        ).most_common(12)
    )

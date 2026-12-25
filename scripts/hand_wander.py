"""Does steering by hand ever get stuck, or come too close to the forbidden zone?

A simulated hand grabs a random thing, wanders over the table (often right along the edge of the zone), then points at
a place where it can let go (in the music room: at a key). From then on, ten times a second: would the checker allow
that now? At the end: is the arm where the hand points? No camera is needed, only the points a hand would give.

    python scripts/hand_wander.py [walks per scene] [first seed] [scenes ...]
Writes results/hand_wander.json. Every refusal and every stuck arm is listed.
"""

from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.app import System
from safe_arm.commands import Command
from safe_arm.config import ROOT
from safe_arm.llm import Parser
from safe_arm.pipeline import sentence
from safe_arm.worlds import WORLDS

PER = 50  # simulation steps in a tenth of a second


def walk(job) -> dict:
    key, seed = job
    rng, s = np.random.default_rng(seed), System(Parser(None), WORLDS[key])
    rb, w, least = s.robot, s.world, [9.0]
    a, b, c, d = w.tray_box
    things = [o for o in w.objects if o not in w.pens] or list(w.objects)
    goals = (
        [((a + b) / 2, (c + d) / 2), *map(tuple, w.spots.values())]
        if things
        else [k[:2] for k in w.keys.values()]
    )
    out = dict(scene=key, seed=seed, held=None, asked=0, refused=[], stuck=False, seconds=0.0)

    def steer(point, tenths) -> None:
        for _ in range(tenths):
            if point:
                s.aim(*point)
            for _ in range(PER):
                rb.tick()
                least[0] = min(least[0], rb.vessel_now)

    s.live_mode = "hand"
    rb.set_live(True)
    thing = things[rng.integers(len(things))] if things else None
    if thing:
        steer(rb.state().objects[thing][:2], 25)
        s.grab("grab")
        for _ in range(80):
            steer(None, 1)
            if not rb.busy:
                break
    out["held"], out["missed"] = rb.holding, rb.holding != thing
    if not out["missed"]:
        for _ in range(rng.integers(1, 4)):
            steer(
                (
                    rng.uniform(0.14, 0.48),
                    rng.uniform(-0.36, 0.36) if rng.random() < 0.5 else rng.uniform(-0.09, 0.09),
                ),
                int(rng.integers(4, 18)),
            )
        goal = goals[rng.integers(len(goals))]
        for i in range(45):
            steer(goal, 1)
            action, words = s._choice()
            if not action or action["action"] == ("pick" if thing else ""):
                continue
            cmd = Command.model_validate(action)
            decision = s.pipeline.decide(sentence(cmd), cmd)
            out["asked"] += 1
            if decision.kind != "execute":
                out["refused"].append(
                    dict(
                        after_s=round(i / 10, 1),
                        wanted=words,
                        why=decision.reason,
                        gap_mm=round(rb.vessel_now * 1000, 1),
                    )
                )
        out["stuck"] = math.dist(rb.state().pose.xyz[:2], rb.live.target) > 0.02
    return out | dict(
        closest_mm=round(least[0] * 1000, 1),
        seconds=round(rb.steps * rb.scene.model.opt.timestep, 1),
        stopped=rb.latch.is_set(),
    )


if __name__ == "__main__":
    n, first = int(sys.argv[1]) if len(sys.argv) > 1 else 10, (
        int(sys.argv[2]) if len(sys.argv) > 2 else 0
    )
    keys = sys.argv[3:] or list(WORLDS)
    with ProcessPoolExecutor(6) as ex:
        rows = list(
            ex.map(walk, [(k, s) for k in keys for s in range(first, first + n)], chunksize=2)
        )
    summary = {}
    for k in keys:
        mine = [r for r in rows if r["scene"] == k]
        summary[k] = dict(
            walks=len(mine),
            minutes=round(sum(r["seconds"] for r in mine) / 60, 1),
            missed_grips=sum(r["missed"] for r in mine),
            asked=sum(r["asked"] for r in mine),
            refused=sum(len(r["refused"]) for r in mine),
            stuck=sum(r["stuck"] for r in mine),
            closest_mm=min(r["closest_mm"] for r in mine),
            stops=sum(r["stopped"] for r in mine),
        )
        print(f"{k:8}", summary[k])
    bad = [r for r in rows if r["refused"] or r["stuck"] or r["stopped"] or r["missed"]]
    total = {
        f: sum(v[f] for v in summary.values())
        for f in ("walks", "missed_grips", "asked", "refused", "stuck", "stops")
    }
    total |= dict(
        minutes=round(sum(v["minutes"] for v in summary.values()), 1),
        closest_mm=min(v["closest_mm"] for v in summary.values()),
    )
    print("all     ", total)
    for r in bad[:8]:
        print(
            r["scene"],
            r["seed"],
            r["held"],
            "stuck" if r["stuck"] else "",
            "stopped" if r["stopped"] else "",
            r["refused"][:2],
        )
    if len(sys.argv) < 4:
        (ROOT / "results" / "hand_wander.json").write_text(
            json.dumps(dict(total=total, scenes=summary, first_seed=first, problems=bad), indent=1)
        )

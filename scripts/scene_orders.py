"""Plays every scene in every possible order of its tasks, in the simulator.

    python scripts/scene_orders.py
"""
import collections
import itertools
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.config import ROOT
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.worlds import WORLDS


def words(g) -> str:
    """The sentence that asks for a goal."""
    return {"draw": f"draw a {g.object or 'flower'}", "write": "write hello", "play": f"play {g.object or 'ode to joy'}", "press": f"press the {g.object}",
            "pour": "pour the pearls into the glass", "wipe": "wipe the counter"}.get(g.kind) or f"put the {g.object} in the {g.spot or 'tray'}"


def jobs():
    for w in WORLDS.values():
        if w.stack:
            for order in itertools.permutations(w.objects):
                yield w.key, tuple(f"put the {b} on the {a}" for a, b in zip(order, order[1:]))
        else:
            tasks, last = [words(g) for g in w.goals if g.kind != "home"], ("tidy up",) * any(g.kind == "home" for g in w.goals)
            yield from ((w.key, o + last) for o in itertools.permutations(tasks))


def play(job):
    key, texts = job
    p = Pipeline(Robot(world=WORLDS[key]), Parser(None))
    rows = []
    for t in texts:
        d = p.handle(t, start=False).decision
        out = p.robot.run(d.plan) if d.plan else None
        for c in d.then:                                     # "tidy up" is several jobs; each one is checked when its turn comes
            if out and out.status == "done":
                d = p.decide(*c)
                out = p.robot.run(d.plan) if d.plan else None
        rows.append(dict(scene=key, text=t, ok=bool(out and out.status == "done"), why=out.reason if out else d.reason,
                         gap_mm=round(p.robot.min_vessel * 1000, 1)))
        rows[-1]["seconds"] = round(p.robot.steps * p.robot.scene.model.opt.timestep, 1)
        if not rows[-1]["ok"]:
            break
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as ex:
        games = list(ex.map(play, jobs(), chunksize=2))
    summary = {}
    for key in WORLDS:
        mine = [g for g in games if g[0]["scene"] == key]
        summary[key] = dict(orders=len(mine), completed=sum(g[-1]["ok"] for g in mine), closest_mm=min(r["gap_mm"] for g in mine for r in g),
                            robot_seconds=[min(g[-1]["seconds"] for g in mine), max(g[-1]["seconds"] for g in mine)])
    bad = [g[-1] for g in games if not g[-1]["ok"]]
    (ROOT / "results" / "scene_orders.json").write_text(json.dumps(dict(summary=summary, failures=bad), indent=1))
    print(json.dumps(summary, indent=1))
    print(collections.Counter((b["scene"], b["text"], b["why"]) for b in bad).most_common(12))

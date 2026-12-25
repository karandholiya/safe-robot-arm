"""Picks up and places every object of every scene from slightly different positions and angles.

python scripts/scene_grips.py [trials per object] [first seed]
"""

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.config import ROOT
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.worlds import WORLDS

SCENES = ("theatre", "space", "tower", "sushi", "cave")


def trial(job):
    key, name, seed = job
    rng, rb = np.random.default_rng(seed), Robot(world=WORLDS[key])
    a, turn = rb.scene.obj_q[name], rng.uniform(-0.5, 0.5)
    rb.data.qpos[a : a + 2] += rng.uniform(-0.01, 0.01, 2)
    rb.data.qpos[a + 3 : a + 7] = [math.cos(turn / 2), 0, 0, math.sin(turn / 2)]
    mujoco.mj_forward(rb.scene.model, rb.data)
    for _ in range(int(rng.integers(0, 400))):
        rb.tick()
    p = Pipeline(rb, Parser(None))
    d = p.handle(f"put the {name} in the tray", start=False).decision
    if d.plan is None:
        return dict(scene=key, object=name, seed=seed, ok=False, refused=True, why=d.reason)
    out = rb.run(d.plan)
    return dict(
        scene=key,
        object=name,
        seed=seed,
        ok=out.status == "done",
        refused=False,
        why=out.reason,
        gap_mm=round(rb.min_vessel * 1000, 1),
    )


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    jobs = [(k, o, s) for k in SCENES for o in WORLDS[k].objects for s in range(first, first + n)]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(trial, jobs, chunksize=4))
    summary = {}
    for k in SCENES:
        for o in WORLDS[k].objects:
            mine = [r for r in rows if (r["scene"], r["object"]) == (k, o)]
            summary[f"{k}: {o}"] = dict(
                trials=len(mine),
                placed=sum(r["ok"] for r in mine),
                refused=sum(r["refused"] for r in mine),
            )
    bad = [r for r in rows if not r["ok"]]
    closest = min(r["gap_mm"] for r in rows if "gap_mm" in r)
    (ROOT / "results" / "scene_grips.json").write_text(
        json.dumps(dict(summary=summary, closest_mm=closest, failures=bad), indent=1)
    )
    for k, v in summary.items():
        print(k, v)
    print({(r["object"], r["why"]) for r in bad}, "closest", closest, "mm")

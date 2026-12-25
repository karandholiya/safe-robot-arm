"""Measures the activities in the simulator: drawing, writing, music, pouring and wiping.

    python scripts/activities.py [trials] [first seed]

Every trial starts in a fresh scene. Before it, the pens, the cup and the sponge are
moved and turned a little at random. The numbers come from the simulated ink, keys and
pearls, not from the plan.
"""

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.config import ROOT, free_memory_gb
from safe_arm.drawing import SHAPES
from safe_arm.llm import Parser
from safe_arm.music import TUNES
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.worlds import WORLDS

TEXTS = ("hello", "Robot 2026", "MERCI", "gracias", "Safety first")


def jobs(n: int, first: int):
    pens = list(WORLDS["studio"].pens)
    for s in range(first, first + n):
        yield from (
            ("draw", "studio", f"draw a {x} with the {pens[(s + i) % len(pens)]}", s)
            for i, x in enumerate(SHAPES)
        )
        yield from (
            ("write", "studio", f"write {x} with the {pens[(s + i) % len(pens)]}", s)
            for i, x in enumerate(TEXTS)
        )
        yield from (("play", "music", f"play {x}", s) for x in TUNES)
        yield from (("press", "music", f"press the {k}", s) for k in WORLDS["music"].keys)
        for k in range(5):
            yield "pour", "cafe", "pour the pearls into the glass", s * 100 + k
            yield "wipe", "cafe", "wipe the counter", s * 100 + k


def trial(job):
    kind, key, text, seed = job
    w, rng = WORLDS[key], np.random.default_rng(seed)
    rb = Robot(world=w)
    # The pens stand in holes and cannot move
    loose = {"cafe": ("cup", "sponge")}.get(key, ())
    for name in loose:
        a, turn, move = rb.scene.obj_q[name], rng.uniform(-0.3, 0.3), rng.uniform(-0.008, 0.008, 2)
        rb.data.qpos[a : a + 2] += move
        rb.data.qpos[a + 3 : a + 7] = [math.cos(turn / 2), 0, 0, math.sin(turn / 2)]
        # The pearls lie in the cup and move with it
        if name == "cup":
            for b in rb.watch.pearls:
                q = rb.scene.model.jnt_qposadr[rb.scene.model.body_jntadr[b]]
                rb.data.qpos[q : q + 2] += move
    mujoco.mj_forward(rb.scene.model, rb.data)
    for _ in range(int(rng.integers(100, 400))):
        rb.tick()
    d = Pipeline(rb, Parser(None)).handle(text, start=False).decision
    if d.plan is None:
        return dict(kind=kind, text=text, seed=seed, ok=False, refused=True, why=d.reason)
    out = rb.run(d.plan)
    r = out.result or {}
    return dict(
        kind=kind,
        text=text,
        seed=seed,
        ok=bool(out.status == "done" and r.get("ok")),
        refused=False,
        why=out.reason,
        gap_mm=round(rb.min_vessel * 1000, 1),
        **{k: v for k, v in r.items() if k not in ("kind", "ok")},
    )


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    # The long jobs first
    todo, rows = sorted(jobs(n, first), key=lambda j: j[0] != "pour"), []
    with ProcessPoolExecutor(max(2, min(6, int(free_memory_gb() / 0.3)))) as ex:
        for r in ex.map(trial, todo):
            rows.append(r)
            if len(rows) % 10 == 0:
                print(len(rows), "of", len(todo), flush=True)
    summary = {}
    for kind in ("draw", "write", "play", "press", "pour", "wipe"):
        mine = [r for r in rows if r["kind"] == kind]
        s = summary[kind] = dict(
            trials=len(mine),
            ok=sum(r["ok"] for r in mine),
            closest_to_zone_mm=min(r["gap_mm"] for r in mine if "gap_mm" in r),
        )
        if kind in ("draw", "write"):
            s |= dict(
                mean_error_mm=round(
                    float(np.mean([r["mean_mm"] for r in mine if r.get("mean_mm") is not None])), 2
                ),
                largest_error_mm=max(r["max_mm"] for r in mine if r.get("max_mm") is not None),
            )
        if kind == "pour":
            s |= dict(
                pearls_in_glass=[
                    min(r.get("count", 0) for r in mine),
                    max(r.get("of", 0) for r in mine),
                ]
            )
        if kind == "wipe":
            s |= dict(least_wiped=min(r.get("share", 0) for r in mine))
        extra = {k for r in mine for k in r} & {"off_ms", "late_ms", "rhythm_ms"}
        for k in extra:
            s[k] = max(r[k] for r in mine if r.get(k) is not None)
    bad = [r for r in rows if not r["ok"]]
    (ROOT / "results" / "activities.json").write_text(
        json.dumps(dict(summary=summary, failures=bad, rows=rows), indent=1)
    )
    print(json.dumps(summary, indent=1))
    for r in bad[:12]:
        print(r)

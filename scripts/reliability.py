"""Measures how reliably the arm picks and places from random starting layouts.

    python scripts/reliability.py [trials per object] [first seed]
Writes results/reliability.json with every failure listed.
"""

from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm import config as C
from safe_arm.planner import plan_home, plan_pick_place
from safe_arm.robot import Robot
from safe_arm.scene import OBJECTS


def trial(args) -> dict:
    name, seed = args
    rng = np.random.default_rng(seed)
    rb = Robot()
    a = rb.scene.obj_q
    while True:  # random spots on the right-hand side of the table, not overlapping
        pos = {o: rng.uniform([0.18, -0.34], [0.42, -0.14]) for o in OBJECTS}
        radii = [math.hypot(*p) for p in pos.values()]
        gap = np.linalg.norm(pos["needle"] - pos["gauze"])
        if gap > 0.12 and min(radii) > 0.22 and max(radii) < 0.46:
            break
    for o, p in pos.items():
        yaw = rng.uniform(-math.pi, math.pi)
        rb.data.qpos[a[o] : a[o] + 7] = [
            *p,
            OBJECTS[o].rest_z,
            math.cos(yaw / 2),
            0,
            0,
            math.sin(yaw / 2),
        ]
    for _ in range(100):
        rb.tick()
    slot = OBJECTS[name].tray_slot
    try:
        plan = plan_pick_place(rb.state(), name, *slot, True, "around")
        out = rb.run(plan)
        x, y, *_ = rb.state().objects[name]
        err = math.hypot(x - plan.put_down[1], y - plan.put_down[2])
        home = rb.run(plan_home(rb.state(), "around")).status
        ok = out.status == "done" and err < 0.015 and home == "done"
        return dict(
            object=name,
            seed=seed,
            ok=ok,
            error_mm=round(err * 1000, 2),
            status=out.status,
            reason=out.reason,
            vessel_mm=round(rb.min_vessel * 1000, 1),
            start=[*map(float, pos[name])],
        )
    except Exception as e:
        return dict(
            object=name,
            seed=seed,
            ok=False,
            status="error",
            reason=repr(e),
            start=[*map(float, pos[name])],
        )


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 5000  # seeds never used while fixing bugs
    jobs = [(o, s) for o in OBJECTS for s in range(first, first + n)]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(trial, jobs, chunksize=5))
    summary = {}
    for o in OBJECTS:
        mine = [r for r in rows if r["object"] == o]
        errs = [r["error_mm"] for r in mine if r["ok"]]
        summary[o] = dict(
            trials=len(mine),
            success=sum(r["ok"] for r in mine),
            median_error_mm=float(np.median(errs)) if errs else None,
            max_error_mm=max(errs, default=None),
        )
    out = C.ROOT / "results" / "reliability.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(
        json.dumps(dict(summary=summary, failures=[r for r in rows if not r["ok"]]), indent=1)
    )
    print(json.dumps(summary, indent=1))
    for r in [r for r in rows if not r["ok"]][:12]:
        print(r)

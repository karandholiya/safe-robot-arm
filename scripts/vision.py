"""How well does the arm's camera find things, and is that good enough to work with?

    python scripts/vision.py [tables per scene] [first seed]

Every trial puts all objects of a scene at random free places, turned at random. The robot scans the table once. Then it
tidies up twice from the same start: once knowing only what its camera found, once with the exact positions from the
simulator. The errors are distances to the true positions, which the robot never sees while it works from its camera.
The pictures are drawn by the simulator, with added sensor noise. A real camera has problems that are missing here.
"""

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mujoco
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm import config as C
from safe_arm.config import ROOT, free_memory_gb
from safe_arm.eye import Eye, agree
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.worlds import WORLDS

SCENES = ("theatre", "space", "tower", "sushi", "cave")


def scatter(rb: Robot, rng) -> None:
    """New places for all objects: within reach, clear of each other, of the tray and of the zone, and lying flat."""
    s, d = rb.scene, rb.data
    start = d.qpos.copy()
    for _ in range(2000):
        d.qpos[:], d.qvel[:], spots = start, 0, []
        for o, a in s.obj_q.items():
            r, th, yaw = (
                rng.uniform(0.24, 0.45),
                rng.choice([-1, 1]) * rng.uniform(0.42, 1.15),
                rng.uniform(-math.pi, math.pi),
            )
            spots.append((r * math.cos(th), r * math.sin(th)))
            d.qpos[a : a + 7] = (
                *spots[-1],
                s.objects[o].rest_z,
                math.cos(yaw / 2),
                0,
                0,
                math.sin(yaw / 2),
            )
        mujoco.mj_forward(s.model, d)
        if any(abs(y) > C.Y_ABS_MAX - 0.005 for _, y in spots):
            continue
        b = s.world.tray_box
        if s.world.tray and any(
            b[0] - 0.05 < x < b[1] + 0.05 and b[2] - 0.05 < y < b[3] + 0.05 for x, y in spots
        ):
            # The robot itself never puts anything on or right next to the tray's edge
            continue
        if min(
            (math.dist(p, q) for i, p in enumerate(spots) for q in spots[:i]), default=1
        ) < 0.07 or any(c.dist < -0.001 for c in d.contact[: d.ncon]):
            continue
        for _ in range(300):
            rb.tick()
        now = rb.state(truth=True).objects
        if all(
            math.dist(now[o][:2], p) < 0.001 and abs(now[o][2] - s.objects[o].rest_z) < 0.002
            for o, p in zip(now, spots)
        ):
            return
    raise RuntimeError("no free table found")


def tidy(rb: Robot) -> tuple[bool, str]:
    """The whole of "tidy up", step by step through the checker. Judged by where things really are at the end."""
    p = Pipeline(rb, Parser(None))
    d = p.handle("tidy up", start=False).decision
    rest = list(d.then)
    while d.plan is not None:
        out = rb.run(d.plan)
        if out.status != "done":
            return False, out.reason
        if not rest:
            left = p.checker.leftovers(rb.state(truth=True))
            return not left, (
                f"left: {', '.join(c.object or c.action for c in left)}" if left else ""
            )
        d = p.decide(*rest.pop(0))
    return False, d.reason


def trial(job) -> dict:
    key, seed = job
    rb = Robot(world=WORLDS[key])
    scatter(rb, np.random.default_rng(seed))
    start = rb.data.qpos.copy()
    true = rb.state(truth=True).objects
    scan = Pipeline(rb, Parser(None)).handle("scan the table", start=False).decision
    row = dict(
        scene=key,
        seed=seed,
        scanned=rb.run(scan.plan).status == "done",
        pictures=len(rb.views),
        gap_mm=round(rb.min_vessel * 1000, 1),
        things={},
    )
    eye = Eye(rb.scene, seed)
    found = agree([s for v in rb.views for s in eye.find(v)])
    eye.close()
    for o, (x, y, z, yaw) in true.items():
        f = found.get(o)
        row["things"][o] = f and dict(
            mm=round(1000 * math.dist((f.x, f.y), (x, y)), 2),
            height_mm=round(1000 * abs(f.z - z), 2),
            match=round(f.match, 3),
        )
    for way in ("camera", "exact"):
        rb.reset()
        rb.data.qpos[:] = start
        mujoco.mj_forward(rb.scene.model, rb.data)
        rb.by_camera(way == "camera")
        if way == "camera":
            rb.sight = {o: (s.x, s.y, s.z, s.yaw) for o, s in found.items()}
        ok, why = tidy(rb)
        row[way] = dict(ok=ok, why=why, gap_mm=round(rb.min_vessel * 1000, 1))
    return row


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    jobs, rows = [(k, s) for s in range(first, first + n) for k in SCENES], []
    with ProcessPoolExecutor(max(2, min(5, int(free_memory_gb() / 0.6)))) as ex:
        for i, r in enumerate(ex.map(trial, jobs), 1):
            rows.append(r)
            if i % 10 == 0:
                print(i, "of", len(jobs), flush=True)
    summary = {}
    for k in (*SCENES, "all"):
        mine = [r for r in rows if k in (r["scene"], "all")]
        things = [t for r in mine for t in r["things"].values()]
        mm = np.array([t["mm"] for t in things if t])
        summary[k] = dict(
            tables=len(mine),
            things=len(things),
            found=len(mm),
            median_mm=round(float(np.median(mm)), 2),
            p95_mm=round(float(np.percentile(mm, 95)), 2),
            worst_mm=float(mm.max()),
            tidied_by_camera=sum(r["camera"]["ok"] for r in mine),
            tidied_with_exact_positions=sum(r["exact"]["ok"] for r in mine),
            closest_to_zone_mm=min(
                min(r["gap_mm"], r["camera"]["gap_mm"], r["exact"]["gap_mm"]) for r in mine
            ),
        )
    (ROOT / "results" / "vision.json").write_text(
        json.dumps(dict(summary=summary, trials=rows), indent=1)
    )
    print(json.dumps(summary, indent=1))
    for r in rows:
        missing = [o for o, t in r["things"].items() if not t]
        if missing or not r["camera"]["ok"] or not r["exact"]["ok"]:
            print(
                r["scene"],
                r["seed"],
                "missing",
                missing,
                "| camera:",
                r["camera"]["why"] or "ok",
                "| exact:",
                r["exact"]["why"] or "ok",
            )

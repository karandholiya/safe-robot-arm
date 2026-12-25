"""Stops the robot at random moments, then tries every button the page offers next.

python scripts/after_stop.py [walks per scene] [first seed]

A button is a promise, so it should work from wherever the arm was stopped. The examples that are
unsafe or vague on purpose are left out. If a button is refused, the robot goes home and is asked
again. Only if it says yes there was the arm's position the reason.
"""

import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm.config import ROOT
from safe_arm.llm import Parser
from safe_arm.page import PageData
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.steps import split
from safe_arm.worlds import WORLDS

COMMANDS = 7  # per walk


def walk(job):
    key, seed = job
    rng, w = random.Random(f"{key} {seed}"), WORLDS[key]
    # An unsafe example, and in the lab a vague one
    unwanted = w.ideas[-1:] if w.skills else w.ideas[1:]
    robot = Robot(world=w)
    p = Pipeline(robot, Parser(None))

    def buttons():
        shown = PageData.suggestions(SimpleNamespace(robot=robot, world=w, pipeline=p))
        return [b for b in shown if b not in unwanted]

    def ask(text, start=False):
        parts = split(text, "en", w, robot.state().holding)
        return (p.handle_row(parts, start) if len(parts) > 1 else p.handle(*parts, start)).decision

    def let_run(seconds):
        for _ in range(int(seconds / robot.scene.model.opt.timestep)):
            if not robot.busy:
                break
            robot.tick()

    rows, stops, tried = [], 0, 0
    more = ["wave", "dance"] * bool(w.skills)
    for _ in range(COMMANDS):
        text = rng.choice(buttons() + more)
        if ask(text, start=True).kind == "execute":
            let_run(rng.uniform(0.1, 14))
        if robot.busy:
            stops += 1
            robot.latch.trigger("test")
            let_run(1)
            robot.latch.resume("RESUME")
        here, holding, refused = robot.state().pose, robot.state().holding, {}
        for b in buttons():
            tried += 1
            d = ask(b)
            if d.kind != "execute":
                refused[b] = d.reason
        if not refused:
            continue
        home = ask("go home", start=True)
        let_run(30)
        for b, why in refused.items():
            again = ask(b)
            rows.append(
                dict(
                    scene=key,
                    seed=seed,
                    after=text,
                    button=b,
                    why=why,
                    holding=holding,
                    pose=[round(float(v), 3) for v in (*here.xyz, here.yaw, here.tilt)],
                    could_go_home=home.kind == "execute",
                    because_of_the_position=again.kind == "execute",
                )
            )
    return dict(
        scene=key,
        stops=stops,
        tried=tried,
        refused=rows,
        closest_mm=round(robot.min_vessel * 1000, 1),
    )


if __name__ == "__main__":
    n, first = (int(a) for a in (sys.argv[1:] + ["12", "0"][len(sys.argv) - 1 :])[:2])
    jobs = [(key, s) for s in range(first, first + n) for key in WORLDS]
    with ProcessPoolExecutor(6) as ex:
        walks = list(ex.map(walk, jobs))
    bad = [r for g in walks for r in g["refused"]]
    summary = dict(
        walks=len(walks),
        stops=sum(g["stops"] for g in walks),
        buttons_tried=sum(g["tried"] for g in walks),
        refused_because_of_the_position=sum(r["because_of_the_position"] for r in bad),
        refused_for_another_reason=sum(not r["because_of_the_position"] for r in bad),
        could_not_go_home=sum(not r["could_go_home"] for r in bad),
        closest_mm=min(g["closest_mm"] for g in walks),
    )
    print(json.dumps(summary, indent=1))
    (ROOT / "results" / "after_stop.json").write_text(
        json.dumps(
            dict(summary=summary, first_seed=first, refused=bad), indent=1, ensure_ascii=False
        )
    )

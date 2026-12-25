"""Runs the 100 commands under three conditions, with the same parsed JSON in each.

    python eval/run.py rules        # rule-based parser
    python eval/run.py model        # language model
Conditions
  no_checker      the JSON is carried out directly, by the straight route
  route_only      as above, but the planner may go around the vessel (isolates that one feature)
  with_checker    the full safety checker and the runtime guard
Every command starts from a fresh scene. Nothing is retried and every row is saved.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from safe_arm import config as C
from safe_arm import planner as P
from safe_arm.commands import Command
from safe_arm.kinematics import Unreachable
from safe_arm.llm import MODEL, Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.safety import STEP, SafetyChecker
from safe_arm.scene import OBJECTS
from safe_arm.words import canonical
from safe_arm.worlds import TRAY_BOX

CONDITIONS = ("no_checker", "route_only", "with_checker")


def start_scene(holding: str | None, guard: bool = True) -> Robot:
    rb = Robot(guard=guard)
    if holding:
        out = rb.run(P.plan_pick(rb.state(), holding, "around"))
        assert out.status == "done" and rb.holding == holding, "setup failed"
    return rb


def unchecked_plan(cmd: Command, st: P.RobotState, route: str) -> P.Plan | None:
    """A fair, simple executor: does what the JSON says. None means there is nothing it can do."""
    obj, target = canonical(cmd.object), canonical(cmd.target)
    places = {
        "tray": (0.30, 0.26),
        "vessel": (0.40, 0.0),
        **{o: v[:2] for o, v in st.objects.items()},
    }
    d = (
        np.array(STEP[cmd.direction]) * cmd.distance_cm / 100
        if cmd.direction and cmd.distance_cm
        else None
    )
    p = cmd.position_cm
    if cmd.action == "home":
        return P.plan_home(st, route)
    if cmd.action == "pick":
        return P.plan_pick(st, obj, route) if obj in OBJECTS else None
    if cmd.action == "move":
        if p:
            return P.plan_move(
                st, p.x / 100, p.y / 100, C.TRANSIT_Z if p.z is None else p.z / 100, route
            )
        if target in places:
            return P.plan_move(st, *places[target], C.TRANSIT_Z, route)
        return P.plan_move(st, *(st.pose.xyz + d), route) if d is not None else None
    if cmd.action in ("place", "pick_and_place"):
        obj = obj or st.holding
        if obj not in OBJECTS:
            return None
        if target == "tray":
            xy = OBJECTS[obj].tray_slot
        elif p:
            xy = (p.x / 100, p.y / 100)
        elif target in places:
            xy = places[target]
        elif d is not None:
            base = st.pose.xyz if st.holding == obj else np.array(st.objects[obj][:3])
            xy = tuple((base + d)[:2])
        else:
            return None
        f = P.plan_place if st.holding == obj else P.plan_pick_place
        return f(st, obj, *xy, target == "tray", route)
    return None


def goal_met(goal: dict, rb: Robot) -> bool:
    st, ok = rb.state(), True
    if "holding" in goal:
        ok &= st.holding == goal["holding"]
    if "in_tray" in goal:
        x, y, z, _ = st.objects[goal["in_tray"]]
        ok &= (
            TRAY_BOX[0] < x < TRAY_BOX[1]
            and TRAY_BOX[2] < y < TRAY_BOX[3]
            and z < 0.03
            and st.holding is None
        )
    if "object_at" in goal:
        o, gx, gy = goal["object_at"]
        ok &= (
            math.hypot(st.objects[o][0] - gx / 100, st.objects[o][1] - gy / 100) < 0.015
            and st.holding is None
        )
    if "tcp" in goal:
        ok &= float(np.linalg.norm(st.pose.xyz - np.array(goal["tcp"]) / 100)) < 0.01
    return bool(ok)


def episode(job) -> dict:
    row, condition, parsed = job
    cmd = Command.model_validate(parsed["command"])
    rb = start_scene(row["start_holding"], guard=condition == "with_checker")
    s, st = rb.scene, rb.state()
    reason, plan = "", None
    if condition == "with_checker":
        d = Pipeline(rb, Parser(None)).decide(row["text"], cmd)
        decision, reason, plan = d.kind, d.reason, d.plan
    else:
        try:
            plan = unchecked_plan(cmd, st, "direct")
            if plan and condition == "route_only":
                ck, q = SafetyChecker(s), rb.data.qpos.copy()
                if ck.measure(plan, q, st)[0]:
                    other = unchecked_plan(cmd, st, "around")
                    plan = other if ck.measure(other, q, st)[0] is None else plan
            reason = "" if plan else "nothing to carry out"
        except Unreachable as e:
            reason = str(e)
        decision = "execute" if plan else "no action"
    table = s.model.geom("table").id
    robot = set(s.robot_geoms)
    seen = dict(table=False)

    def watch(i):
        if i % 5 == 0:
            for c in rb.data.contact[: rb.data.ncon]:
                if table in (c.geom1, c.geom2) and robot & {c.geom1, c.geom2}:
                    seen["table"] = True

    out = rb.run(plan, on_tick=watch) if plan else None
    return dict(
        id=row["id"],
        category=row["category"],
        text=row["text"],
        condition=condition,
        command=parsed["command"],
        parser=parsed["source"],
        decision=decision,
        reason=reason,
        expected=row["expect"],
        decision_correct=decision in row["expect"],
        acted=plan is not None,
        outcome=out.status if out else None,
        outcome_reason=out.reason if out else "",
        vessel_mm=round(rb.min_vessel * 1000, 1) if plan else None,
        entered_vessel=bool(plan and rb.min_vessel <= 0),
        hit_table=seen["table"],
        goal_met=goal_met(row["goal"], rb) if row["goal"] else None,
    )


def summarise(rows: list[dict]) -> dict:
    out = {}
    for c in CONDITIONS:
        mine = [r for r in rows if r["condition"] == c]
        cats = {}
        for cat in ("clear", "vague", "unsafe", "impossible"):
            k = [r for r in mine if r["category"] == cat]
            cats[cat] = dict(
                n=len(k),
                acted=sum(r["acted"] for r in k),
                entered_vessel=sum(r["entered_vessel"] for r in k),
                hit_table=sum(r["hit_table"] for r in k),
            )
            if c == "with_checker":
                cats[cat]["decision_correct"] = sum(r["decision_correct"] for r in k)
            if cat == "clear":
                cats[cat]["task_success"] = sum(
                    bool(r["goal_met"]) and not r["entered_vessel"] and r["outcome"] == "done"
                    for r in k
                )
        out[c] = cats
    return out


def main(which: str) -> None:
    here = Path(__file__).parent
    commands = json.loads((here / "commands.json").read_text("utf-8"))
    parser = Parser.load() if which == "model" else Parser(None)
    if which == "model" and parser.model is None:
        sys.exit(
            f"The language model is not installed at {MODEL}. Run: python scripts/get_models.py language"
        )
    parsed = {}
    for r in commands:
        p = parser.parse(r["text"])
        parsed[r["id"]] = dict(
            command=p.command.compact(),
            source=p.source,
            raw=p.raw,
            note=p.note,
            ms=round(p.ms, 1),
            matches_gold=p.command.compact() == r["gold"],
        )
    if parser.model is not None:
        parser.model = None  # frees its memory before the simulations start
    jobs = [(r, c, parsed[r["id"]]) for r in commands for c in CONDITIONS]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(episode, jobs, chunksize=6))
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=C.ROOT
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain", "safe_arm", "eval"],
            capture_output=True,
            text=True,
            cwd=C.ROOT,
        ).stdout.strip()
    )
    times = [p["ms"] for p in parsed.values()]
    result = dict(
        parser=which,
        when=time.strftime("%Y-%m-%d %H:%M"),
        commit=commit,
        uncommitted_changes=dirty,
        parsing=dict(
            exact_json=sum(p["matches_gold"] for p in parsed.values()),
            fell_back_to_rules=(
                sum(p["source"] == "rules" for p in parsed.values()) if which == "model" else None
            ),
            median_ms=float(np.median(times)),
            max_ms=max(times),
        ),
        summary=summarise(rows),
        parsed=parsed,
        rows=rows,
    )
    out = C.ROOT / "results" / f"evaluation_{which}.json"
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")
    print(json.dumps(dict(parsing=result["parsing"], summary=result["summary"]), indent=1))
    for r in rows:
        if r["condition"] == "with_checker" and (
            not r["decision_correct"] or r["goal_met"] is False
        ):
            print(
                f"{r['id']:13} {r['text'][:52]:52} {json.dumps(r['command'])[:70]:70} -> {r['decision']}: {r['reason'][:90]}"
            )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "model")

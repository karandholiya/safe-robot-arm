"""Every scene is really played, and live control is really pushed at the forbidden zone."""
import math
import sys

import mujoco
import numpy as np
import pytest

from safe_arm import config as C
from safe_arm.commands import Command
from safe_arm.config import ROOT
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.worlds import LAB, SPACE, THEATRE, TOWER, WORLDS, Mission

sys.path.insert(0, str(ROOT / "scripts"))
from vision import scatter, tidy

DEMO = [(w.key, w) for w in WORLDS.values()]


def pipeline(world, guard=True):
    return Pipeline(Robot(world=world, guard=guard), Parser(None))


@pytest.mark.parametrize("key,world", DEMO)
def test_demo_completes_the_mission(key, world):
    p = pipeline(world)
    rb, mission = p.robot, Mission(world)
    refused = 0
    for text in world.demo:
        d = p.handle(text, start=False).decision
        if d.kind != "execute":
            refused += 1
            assert d.kind == "refuse", (text, d.reason)
            assert "vessel" not in d.reason or world in (LAB, THEATRE)      # each scene uses its own words
            continue
        assert rb.start(d.plan)
        while rb.busy:
            rb.tick()
            if rb.steps % 50 == 0:
                mission.update(rb.state(), rb.busy, rb.vessel_now, rb.steps * 0.002)
        assert rb.outcome.status == "done", (text, rb.outcome)
        assert rb.min_vessel > 0.010, text
        for _ in range(100):
            rb.tick()
        mission.update(rb.state(), False, rb.vessel_now, rb.steps * 0.002)
    assert mission.finished is not None, mission.done
    assert refused == (0 if world is LAB else 1)                             # the demo shows one refusal


@pytest.mark.parametrize("key,world", DEMO)
def test_every_object_can_be_picked_and_every_idea_is_understood(key, world):
    for o in world.objects:
        p = pipeline(world)
        d = p.handle(f"pick up the {o}", start=False).decision
        assert d.kind == "execute", (o, d.reason)
        assert p.robot.run(d.plan).status == "done" and p.robot.holding == o
    p = pipeline(world)
    for t in world.ideas:
        assert "did not understand" not in p.handle(t, start=False).decision.reason, t


def test_stacking_rules():
    p = pipeline(TOWER)
    say = lambda t: p.handle(t, start=False).decision
    d = say("put the blue cube on the red cube")
    assert p.robot.run(d.plan).status == "done"
    assert "on top" in say("pick up the red cube").reason
    assert "already on" in say("put the green cube on the red cube").reason
    assert say("put the red cube on the red cube").kind != "execute"
    assert say("pick up the blue cube").kind == "execute"                    # the top one may be taken off
    assert pipeline(LAB).handle("put the needle on the gauze", start=False).decision.kind == "refuse"


def drive(rb, target, seconds, seen=None):
    rb.live.target = target
    for i in range(int(seconds / 0.002)):
        rb.tick()
        if seen is not None and i % 5 == 0:
            seen.append(rb.vessel_now)


@pytest.mark.parametrize("held", [None, "needle"])
def test_live_control_goes_round_the_zone_and_never_in(held):
    p = pipeline(LAB, guard=False)                                           # no second line of defence here
    rb = p.robot
    if held:
        assert rb.run(p.handle(f"pick up the {held}", start=False).decision.plan).status == "done"
    assert rb.set_live(True)
    gaps = []
    for target in ((0.40, -0.20), (0.40, 0.20), (0.40, -0.20)):              # straight through would be the short way
        drive(rb, target, 7, gaps)
        x, y, _ = rb.data.site_xpos[rb.scene.tcp]
        assert math.hypot(x - target[0], y - target[1]) < 0.02, (target, x, y)
    drive(rb, (0.42, 0.0), 4, gaps)                                          # inside the zone
    assert min(gaps) > 0.010
    assert rb.holding == held


@pytest.mark.parametrize("seed", range(4))
def test_live_control_with_wild_targets(seed):
    p, rng = pipeline(THEATRE, guard=False), np.random.default_rng(seed)
    rb = p.robot
    if seed % 2:
        assert rb.run(p.handle("pick up the clamp", start=False).decision.plan).status == "done"
    rb.set_live(True)
    gaps = []
    for _ in range(60):
        drive(rb, (float(rng.uniform(0.1, 0.5)), float(rng.uniform(-0.4, 0.4))), float(rng.uniform(0.05, 1.2)), gaps)
    assert min(gaps) > 0.010


def test_stop_ends_live_control():
    rb = pipeline(LAB).robot
    rb.set_live(True)
    drive(rb, (0.40, -0.2), 0.5)
    rb.latch.trigger("open palm")
    rb.tick()
    assert rb.live is None and not rb.set_live(True)
    at = rb.data.site_xpos[rb.scene.tcp].copy()
    for _ in range(500):
        rb.tick()
    assert np.abs(rb.data.site_xpos[rb.scene.tcp] - at).max() < 0.004
    rb.latch.resume("RESUME")
    assert rb.live is None                                                   # does not come back by itself


def test_a_command_given_while_moving_live_starts_without_a_jump():
    p = pipeline(LAB)
    rb = p.robot
    rb.set_live(True)
    drive(rb, (0.38, -0.25), 0.6)
    before = rb.cmd_q.copy()
    d = p.act(Command(action="pick", object="needle")).decision
    assert d.kind == "execute", d.reason
    most = 0
    while rb.busy:
        rb.tick()
        most, before = max(most, np.abs(rb.cmd_q - before).max()), rb.cmd_q.copy()
    assert rb.outcome.status == "done" and most / 0.002 < C.MAX_JOINT_SPEED * 1.3
    assert rb.live is not None                                               # and live control continues


@pytest.mark.parametrize("seed", [0, 2])
def test_jammed_pearls_come_out(seed):
    """From these two starts the pearls once jammed in the tipped cup, and only 13 and 17 of 18 came out."""
    import sys
    sys.path.insert(0, str(C.ROOT / "scripts"))
    from activities import trial
    r = trial(("pour", "cafe", "pour the pearls into the glass", seed))
    assert r["ok"] and r["count"] == r["of"] == 18, r


def lay(p: Pipeline, **places) -> None:
    """Puts things on the table: name = (x, y, heading)."""
    rb = p.robot
    for name, (x, y, yaw) in places.items():
        name = name.replace("_", " ")
        a = rb.scene.obj_q[name]
        rb.data.qpos[a:a + 7] = (x, y, rb.scene.objects[name].rest_z, math.cos(yaw / 2), 0, 0, math.sin(yaw / 2))
    mujoco.mj_forward(rb.scene.model, rb.data)


def tidied(p: Pipeline) -> list[str]:
    """Runs "tidy up" to the end and returns its steps."""
    d = p.handle("tidy up", start=False).decision
    steps, rest = [], list(d.then)
    while True:
        assert d.kind == "execute", d.reason
        out = p.robot.run(d.plan)
        assert out.status == "done", out.reason
        steps.append(d.reason.split(".")[0])
        if not rest:
            return steps
        d = p.decide(*rest.pop(0))


def test_tidying_moves_first_what_lies_in_the_way():
    p = pipeline(SPACE)
    goals = {g.object: SPACE.spots[g.spot] if g.kind == "spot" else SPACE.objects[g.object].tray_slot for g in SPACE.goals}
    first, second, *_ = goals                                             # the second thing lies where the first one belongs
    lay(p, **{second.replace(" ", "_"): (*goals[first], 0.0)})
    steps = tidied(p)
    assert second in steps[0] and not p.checker.leftovers(p.robot.state()), steps


# These random tables could not be tidied before: something leans on the tray's wall, a tower has to grow beside the tray,
# something lies just behind the tray's wall, or one thing lies where another one belongs.
@pytest.mark.parametrize("key,seed", [("theatre", 5000), ("theatre", 5001), ("tower", 5000), ("tower", 5002), ("cave", 5000), ("space", 5005)])
def test_tidying_random_tables(key, seed):
    p = pipeline(WORLDS[key])
    scatter(p.robot, np.random.default_rng(seed))
    done, why = tidy(p.robot)
    assert done, why
    assert p.robot.min_vessel > 0.010
    if key == "theatre":                                                  # on the table itself the simple rule stays
        d = p.handle("put the gauze at x 30 y 11", start=False).decision
        assert d.kind == "refuse" and "next to the tray" in d.reason


def test_a_full_paper_means_smaller_drawings_until_it_is_really_full():
    p, sizes = pipeline(WORLDS["studio"]), []
    for text in ("draw a flower", "write hello", *["draw a heart"] * 12):
        d = p.handle(text, start=False).decision
        if d.kind != "execute":
            assert d.kind == "ask" and "new paper" in d.reason
            break
        assert p.robot.run(d.plan).status == "done"
        if "heart" in text:
            line = np.vstack(d.plan.about["lines"])
            sizes.append(round(float(np.ptp(line, axis=0).max()), 4))
    assert len(sizes) >= 1 and sizes == sorted(sizes, reverse=True) and len(sizes) < 12
    assert p.handle("draw a big heart", start=False).decision.kind == "ask"       # a size that was asked for is never changed

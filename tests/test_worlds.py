"""Every scene is really played, and live control is really pushed at the forbidden zone."""
import math

import numpy as np
import pytest

from safe_arm import config as C
from safe_arm.commands import Command
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.worlds import LAB, SPACE, THEATRE, TOWER, WORLDS, Mission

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

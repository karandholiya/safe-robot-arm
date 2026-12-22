import math
import time

import numpy as np
import pytest

from safe_arm.planner import leg, plan_home, plan_move, plan_pick, plan_pick_place, plan_place, Pose
from safe_arm.robot import Robot
from safe_arm.scene import OBJECTS
from safe_arm.stop import StopLatch


@pytest.fixture()
def robot():
    return Robot()


@pytest.mark.parametrize("name", list(OBJECTS))
def test_pick_then_place_then_home(robot, name):
    assert robot.run(plan_pick(robot.state(), name, "around")).status == "done"
    assert robot.holding == name
    plan = plan_place(robot.state(), name, *OBJECTS[name].tray_slot, True, "around")
    assert robot.run(plan).status == "done"
    assert robot.holding is None
    x, y, *_ = robot.state().objects[name]
    assert math.hypot(x - plan.put_down[1], y - plan.put_down[2]) < 0.01
    assert robot.run(plan_home(robot.state(), "around")).status == "done"
    np.testing.assert_allclose(robot.data.site_xpos[robot.scene.tcp], [0.20, 0, 0.28], atol=0.002)


def test_move_reaches_target(robot):
    assert robot.run(plan_move(robot.state(), 0.30, -0.25, 0.20, "direct")).status == "done"
    np.testing.assert_allclose(robot.data.site_xpos[robot.scene.tcp], [0.30, -0.25, 0.20], atol=0.002)


def test_missed_grasp_is_reported_not_hidden(robot):
    plan = plan_pick(robot.state(), "needle", "around")
    robot.data.qpos[robot.scene.obj_q["needle"]] += 0.06       # someone moves the needle after planning
    out = robot.run(plan)
    assert out.status == "failed" and "did not catch" in out.reason


def test_wrist_never_jumps():
    for ya in np.linspace(-3, 3, 13):
        for yb in np.linspace(-3, 3, 13):
            q = leg(Pose(0.3, -0.8, 0.16, ya), Pose(0.3, 0.8, 0.16, yb))
            assert np.abs(np.diff(q, axis=0)).max() < 0.12


@pytest.mark.parametrize("when", [0.3, 1.5, 3.0, 4.5])
def test_stop_halts_quickly_and_stays_stopped(robot, when):
    rb = robot
    assert rb.start(plan_pick_place(rb.state(), "needle", *OBJECTS["needle"].tray_slot, True, "around"))
    for _ in range(int(when / 0.002)):
        rb.tick()
    held = rb.holding
    at_stop = rb.data.site_xpos[rb.scene.tcp].copy()
    rb.latch.trigger("test")
    rb.tick()
    assert not rb.busy and rb.outcome.status == "stopped"     # cancelled within one physics step
    for _ in range(150):                                      # 0.3 s later
        rb.tick()
    rest = rb.data.site_xpos[rb.scene.tcp].copy()
    assert np.linalg.norm(rest - at_stop) < 0.05
    for _ in range(1000):
        rb.tick()
    assert np.linalg.norm(rb.data.site_xpos[rb.scene.tcp] - rest) < 0.001
    assert rb.holding == held                                 # nothing is dropped
    assert not rb.start(plan_home(rb.state(), "around"))      # refuses to move while stopped


def test_resume_is_deliberate():
    latch = StopLatch()
    latch.set_active("palm", True, "an open palm is still visible")
    assert latch.is_set()
    assert not latch.resume("RESUME")[0]            # palm still up
    latch.set_active("palm", False)
    assert latch.is_set()                           # lowering the hand is not enough
    for wrong in ("", "resume", "yes", "go"):
        assert not latch.resume(wrong)[0]
    assert latch.resume("RESUME")[0] and not latch.is_set()


def test_runtime_guard_stops_an_unchecked_plan(robot):
    """Second line of defence: even an unsafe plan is stopped before it enters the zone."""
    out = robot.run(plan_move(robot.state(), 0.40, 0.0, 0.10, "direct"))
    assert out.status == "stopped" and "guard" in out.reason
    assert robot.min_vessel > 0

"""Everything by hand, without a button: an open palm stops the robot, a thumbs up held for a second lets it go on."""

import sys
import time
from pathlib import Path

import numpy as np
import pytest

from safe_arm.app import System
from safe_arm.config import ROOT
from safe_arm.hand import BOTTOM, LEFT, RIGHT, TOP, X_FAR, X_NEAR, Y_HALF, HandPilot
from safe_arm.llm import Parser
from safe_arm.palm import THUMB, ThumbSign, is_open_palm, is_thumbs_up, steering_point
from safe_arm.worlds import WORLDS

sys.path.insert(0, str(ROOT / "scripts"))
from hand_signs import joints, measure, turn
from hand_wander import walk


def drawn(kind, x=0.30, y=0.0, size=100.0, apart=0.0):
    """A right hand, palm to the camera, that points at x, y on the table. apart: how far the thumb is away from the finger."""
    p = joints("pinch" if kind == "open" else kind, np.random.default_rng(4))
    if kind == "open":
        p[4] += (0.75, -0.1, 0)
        p[3] += (0.35, -0.05, 0)
    p[:, 0] *= -1
    if kind == "thumbs up":
        p = p @ turn("z", -90).T
    p = p * size * (1, -1, -0.8)
    p[:, 0] += (1 - (LEFT + (y / Y_HALF + 1) / 2 * (RIGHT - LEFT))) * 640 - steering_point(p)[0]
    p[:, 1] += (TOP + (x - X_NEAR) / (X_FAR - X_NEAR) * (BOTTOM - TOP)) * 480 - steering_point(p)[1]
    return p.tolist()


def test_the_signs_are_not_mixed_up():
    rows = measure(400, 7)
    assert (
        rows["thumbs up"]["thumbs_up_percent"] > 97 and rows["thumbs up"]["goes on"]["times"] == 40
    )
    assert (
        rows["open palm"]["stops"]["times"]
        == rows["open palm"]["stops while steering"]["times"]
        == 40
    )
    for kind in set(rows) - {"thumbs up", "hand around a mug"}:
        assert rows[kind]["goes on"]["times"] == 0, kind
    for kind in set(rows) - {"open palm"}:
        assert (
            rows[kind]["stops"]["times"] == rows[kind]["stops while steering"]["times"] == 0
        ), kind


def test_a_thumb_must_point_up():
    thumb = np.array(joints("thumbs up", np.random.default_rng(1)))
    up = thumb @ turn("z", 90).T * (100, -100, -80)
    assert is_thumbs_up(up.tolist())
    assert not is_thumbs_up((up * (1, -1, 1)).tolist())  # thumbs down
    assert not is_thumbs_up((thumb * (100, -100, -80)).tolist())  # a thumb to the side


def test_the_sign_must_be_held_and_must_begin_after_the_stop():
    up, none, dt = [drawn("thumbs up")], [], 0.05
    held = int(THUMB / dt)

    def show(sign, frames, at=0.0):
        return [sign.update(h, palm, at + i * dt) for i, (h, palm) in enumerate(frames)]

    s = ThumbSign()
    assert not any(show(s, [(up, False)] * held))  # not quite a second
    assert show(s, [(up, False)] * 3, THUMB).count(True) == 1  # then exactly once
    # Holding on does nothing more
    assert not any(show(s, [(up, False)] * 60, 2.0))
    show(s, [(none, False)] * 3, 6.0)
    # Down and up again: a new sign
    assert any(show(s, [(up, False)] * (held + 2), 7.0))
    s = ThumbSign()
    shaky = [(none if i in (4, 9, 10) else up, False) for i in range(held + 2)]
    # One or two bad pictures do not break it
    assert any(show(s, shaky))
    s = ThumbSign()
    # Waving a thumb is no sign
    assert not any(show(s, [(up if i % 8 < 4 else none, False) for i in range(80)]))
    # Not while a stop palm is in sight
    assert not any(show(s, [(up, True)] * 60, 5.0))
    s = ThumbSign()
    show(s, [(up, False)] * 5)
    # The robot was stopped in this moment
    s.restart()
    assert not any(show(s, [(up, False)] * 60, 0.25))


def test_the_ring_follows_the_fingers():
    pilot, seen = HandPilot(), {}
    for kind in ("open", "pinch", "open"):
        for _ in range(12):
            pilot.update([drawn(kind)], 640, 480, False)
        seen.setdefault(kind, []).append(pilot.grip)
    assert seen["pinch"][0] > 0.95 and max(seen["open"]) < 0.45


class Camera:
    def isOpened(self):
        return True

    def read(self):
        time.sleep(0.02)
        return True, np.zeros((480, 640, 3), np.uint8)

    def release(self):
        pass


@pytest.fixture
def person(monkeypatch):
    """The whole app with a drawn hand in front of a drawn camera."""
    monkeypatch.setattr("safe_arm.steering.HAND_MODEL", Path(__file__))  # it needs no model
    s, show = System(Parser(None), WORLDS["theatre"]), dict(hands=[])
    look = lambda rgb: (any(is_open_palm(p, (640, 480)) for p in show["hands"]), show["hands"])
    s.palm._make_detector, s.palm._open_camera = lambda: look, lambda i: Camera()

    def hand(kind, x=0.30, y=0.0):
        show["hands"] = [drawn(kind, x, y)] if kind else []

    def wait(cond, t=20.0):
        end = time.time() + t
        while time.time() < end and not cond():
            time.sleep(0.01)
        return cond()

    s.start()
    yield s, hand, wait
    s.close()


@pytest.mark.live
def test_stop_and_go_on_with_the_hand_alone(person):
    s, hand, wait = person
    tip = lambda: s.robot.data.site_xpos[s.robot.scene.tcp].copy()
    hand("open", 0.30, -0.22)
    assert s.live("hand")[0] and wait(lambda: abs(tip()[1] + 0.22) < 0.03)
    hand("open palm")
    assert wait(lambda: s.latch.is_set() and s.robot.live is None, 2)
    at = tip()
    hand("thumbs up")  # straight from the palm into the sign
    time.sleep(0.4)
    assert s.latch.is_set()  # it has to be held
    hand(None)
    time.sleep(0.8)
    assert s.latch.is_set() and s.palm.sign.progress == 0
    hand("thumbs up", 0.30, 0.10)
    assert wait(lambda: not s.latch.is_set() and s.robot.live is not None, 3)
    assert s.mode == "hand"  # hand control is back
    time.sleep(0.5)
    assert np.abs(tip() - at).max() < 0.006  # and the thumb itself moves nothing
    assert s.recorder.document()["stops"][0]["resumed_by"] == "thumbs up"
    hand("open", 0.22, -0.16)
    assert wait(lambda: abs(tip()[0] - 0.22) + abs(tip()[1] + 0.16) < 0.03)


@pytest.mark.live
def test_a_thumbs_up_lets_nothing_fall(person):
    s, hand, wait = person
    x, y, *_ = s.robot.state().objects["gauze"]
    hand("open", x, y)
    assert s.live("hand")[0] and wait(
        lambda: np.hypot(*(s.robot.data.site_xpos[s.robot.scene.tcp][:2] - (x, y))) < 0.02
    )
    hand("pinch", x, y)
    assert wait(lambda: s.robot.holding == "gauze" and not s.robot.busy)
    before = s.cheers
    # The tray is there, but this is no opened hand
    hand("thumbs up", 0.30, 0.26)
    assert wait(lambda: s.cheers == before + 1, 3)
    time.sleep(0.5)
    assert s.robot.holding == "gauze" and not s.robot.busy and not s.latch.is_set()


@pytest.mark.live
def test_hand_control_stays_chosen(person):
    s, hand, wait = person
    hand("open", 0.30, -0.22)
    assert s.live("hand")[0]
    s.reset()
    assert s.mode == s.live_mode == "hand" and s.robot.live is not None and s.palm.steering
    s.load("cave")
    assert s.world.key == "cave" and s.robot.live is not None and s.palm.steering
    s.latch.trigger("stop button")
    assert wait(lambda: s.robot.live is None, 2)
    s.load("space")  # a new scene does not undo a stop
    assert s.latch.is_set() and s.robot.live is None and s.mode == "hand"
    hand(None)
    time.sleep(0.3)
    hand("thumbs up")
    assert wait(lambda: s.robot.live is not None, 3) and not s.latch.is_set()
    assert s.live("off")[0] and s.mode == "off" and s.robot.live is None
    s.latch.trigger("stop button")
    hand(None)
    time.sleep(0.3)
    hand("thumbs up")
    # It brings back what you had, not more
    assert wait(lambda: not s.latch.is_set(), 3) and s.robot.live is None


def test_every_drawn_stop_palm_counts_quickly():
    """The older rule wanted fingers straighter than people hold them: it was slow, and missed one palm in 400."""
    palm = measure(3000, 41)["open palm"]
    assert (
        palm["held_for_3_s"]
        == palm["stops"]["times"]
        == palm["stops"]["within_half_a_second"]
        == 300
    )
    assert palm["open_palm_percent"] > 93


# The last three got stuck before: right in front of the zone, with a corner of the hand or the
# camera over its edge.
@pytest.mark.parametrize(
    "scene,seed",
    [
        ("theatre", 9100),
        ("lab", 1),
        ("cave", 2),
        ("space", 3),
        ("sushi", 5),
        ("music", 40000),
        ("music", 60000),
        ("music", 70037),
    ],
)
def test_a_wandering_hand_never_gets_stuck_and_never_too_close(scene, seed):
    r = walk((scene, seed))
    assert (
        not r["missed"] and not r["stuck"] and not r["stopped"] and r["asked"] and not r["refused"]
    ), r
    assert r["closest_mm"] > 10


@pytest.mark.live
def test_letting_go_a_moment_too_early_still_works():
    """The way from here was refused, the fingers are open: the robot tries once more when it has arrived."""
    s = System(Parser(None), WORLDS["theatre"])
    rb = s.robot
    rb.run(s.pipeline.handle("pick up the needle", start=False).decision.plan)
    s.live_mode, tries = "hand", []
    assert rb.set_live(True)
    s.aim(0.30, 0.26)
    s.grab = lambda event: tries.append((event, abs(rb.state().pose.xyz[1] - 0.26) < 0.02))
    s.start()
    try:
        s._let_go_later(s.latch.count)
        # Once, and only from the place itself
        assert tries == [("release", True)]
        # Pinched again: keep it
        s.pilot.closed = True
        s._let_go_later(s.latch.count)
        s.pilot.closed = False
        s.latch.trigger("stop button")
        s._let_go_later(s.latch.count - 1)  # stopped in between
        assert len(tries) == 1
    finally:
        s.close()


@pytest.mark.parametrize(
    "key,held,seeds",
    [("theatre", "clamp", (6, 1)), ("cave", None, (3, 4)), ("space", "battery", (6, 2))],
)
def test_every_command_works_from_the_edge_of_the_zone(key, held, seeds):
    """The hand can leave the arm right at the zone's edge, with a long tool across. From there it must find a way out."""
    for seed in seeds:
        s, rng = System(Parser(None), WORLDS[key]), np.random.default_rng(seed)
        rb, order = s.robot, lambda text: s.pipeline.handle(text, start=False).decision
        if held:
            assert rb.run(order(f"pick up the {held}").plan).status == "done"
        rb.set_live(True)
        side = rng.choice([-1, 1])
        for x, y, steps in (
            (rng.uniform(0.2, 0.45), side * rng.uniform(0.1, 0.3), 1500),
            (rng.uniform(0.3, 0.48), side * rng.uniform(0.0, 0.05), 2500),
        ):
            rb.live.aim(x, y)
            for _ in range(steps):
                rb.tick()
        rb.set_live(False)
        assert rb.vessel_now < 0.03
        texts = ("put it in the tray",) if held else ("scan the table", "wave", "dance")
        for text in ("go home", "tidy up", *texts):
            d = order(text)
            assert d.kind == "execute", (text, seed, d.reason)
        out = rb.run(order("go home").plan)
        assert out.status == "done" and rb.min_vessel > 0.010


def test_things_in_the_hand():
    s = System(Parser(None), WORLDS["theatre"])
    s.robot.run(s.pipeline.handle("pick up the needle", start=False).decision.plan)
    assert "in my hand" in s.pipeline.handle("look at the needle", start=False).decision.reason
    # Where it was in the beginning
    d = s.command("put it back")
    assert d["decision"] == "execute" and d["command"]["position_cm"] == dict(x=38.0, y=-20.0), d
    s = System(Parser(None), WORLDS["studio"])
    s.robot.run(s.pipeline.handle("pick up the red pen", start=False).decision.plan)
    assert s.command("put it back")["decision"] == "execute"

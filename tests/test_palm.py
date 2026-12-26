import ast
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from safe_arm import config as C
from safe_arm.palm import (
    HAND_MODEL,
    PalmDetector,
    PalmWatcher,
    SteeringStop,
    is_clear_stop,
    is_open_palm,
    is_spread_palm,
)
from safe_arm.stop import StopLatch


def hand(curl=(0, 0, 0, 0), thumb_out=True, turn=0.0, scale=200.0):
    """A drawn hand: 21 points. curl 0 is a straight finger, 1 a folded one."""
    p = np.zeros((21, 3))
    p[1:5] = (
        [(-0.25, 0.2, 0), (-0.45, 0.4, 0), (-0.6, 0.55, 0), (-0.75, 0.7, 0)]
        if thumb_out
        else [(-0.2, 0.25, 0), (-0.25, 0.5, 0), (-0.1, 0.7, 0), (0.05, 0.8, 0)]
    )
    for i, (x, c) in enumerate(zip((-0.3, -0.1, 0.1, 0.3), curl)):
        base, k = np.array([x, 1 - 0.1 * abs(x) * 3, 0]), 5 + 4 * i
        p[k] = base
        p[k + 1] = base + [x * 0.2, 0.45 - 0.1 * c, 0]
        p[k + 2] = p[k + 1] + [x * 0.1, 0.25 - 0.5 * c, -0.2 * c]
        p[k + 3] = p[k + 2] + [x * 0.1, 0.2 - 0.5 * c, 0]
    c, s = np.cos(turn), np.sin(turn)
    return (p @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) * scale + 300).tolist()


@pytest.mark.parametrize("turn", [0, 0.6, -0.6, 1.5, 3.1])
@pytest.mark.parametrize("scale", [40, 200])
def test_open_palm_at_any_angle_and_size(turn, scale):
    assert is_open_palm(hand(turn=turn, scale=scale))
    assert is_spread_palm(hand(turn=turn, scale=scale))  # also while steering


@pytest.mark.parametrize(
    "curl,thumb",
    [
        ((1, 1, 1, 1), False),
        ((1, 1, 1, 1), True),
        ((0, 1, 1, 1), False),
        ((0, 0, 1, 1), False),
        ((0, 0, 0, 0), False),
    ],
)
def test_other_hands_are_not_an_open_palm(curl, thumb):
    assert not is_open_palm(hand(curl, thumb))


class Camera:
    def __init__(self, frames=10**9, opened=True):
        self.left, self.opened = frames, opened

    def isOpened(self):
        return self.opened

    def read(self):
        time.sleep(0.01)
        self.left -= 1
        return (self.left >= 0), np.zeros((48, 64, 3), np.uint8)

    def release(self):
        pass


def wait(cond, t=4.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.005)
    return False


def watcher(script, camera=None):
    latch, state = StopLatch(), {"palm": script}
    w = PalmWatcher(
        latch,
        detector=lambda: (lambda rgb: (state["palm"], [])),
        open_camera=lambda i: camera or Camera(),
    )
    w.start()
    return latch, state, w


@pytest.mark.live
def test_palm_stops_and_resume_is_blocked_until_it_is_gone():
    latch, state, w = watcher(False)
    assert wait(lambda: w.status == "watching") and not latch.is_set()
    state["palm"] = True
    assert wait(latch.is_set) and latch.info.source == "open palm"
    assert not latch.resume("RESUME")[0]
    state["palm"] = False
    assert wait(lambda: not w.palm)
    assert latch.is_set()  # hand down does not resume
    assert latch.resume("RESUME")[0]
    w.stop()


@pytest.mark.live
def test_losing_the_camera_stops_the_robot():
    latch, _, w = watcher(False, Camera(frames=20))
    assert wait(latch.is_set) and "stopped sending" in latch.info.detail
    w.stop()


@pytest.mark.live
def test_camera_that_cannot_open_stops_the_robot():
    latch, _, w = watcher(False, Camera(opened=False))
    assert wait(latch.is_set)


def test_a_camera_switched_off_before_it_opened_does_not_stop_the_robot():
    asked, go, broken = threading.Event(), threading.Event(), Camera(opened=False)

    def slow(_):
        asked.set()
        go.wait(8)
        return broken

    latch = StopLatch()
    w = PalmWatcher(latch, detector=lambda: lambda rgb: (False, []), open_camera=slow)
    w.start()
    assert asked.wait(4)
    w.stop()
    go.set()
    w._thread.join(8)
    assert not latch.is_set() and w.status == "off"


def test_palm_code_is_independent_of_the_language_model():
    tree = ast.parse((Path(C.ROOT) / "safe_arm" / "palm.py").read_text("utf-8"))
    used = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not used & {"llm", "rules", "safety", "pipeline", "commands", "words"}


@pytest.mark.model
@pytest.mark.skipif(not HAND_MODEL.exists(), reason="hand model not downloaded")
def test_real_hand_model_runs_and_sees_no_hand_in_noise():
    det = PalmDetector()
    img = np.random.default_rng(0).integers(0, 255, (480, 640, 3), np.uint8)
    assert det(img) == (False, [])
    det.close()


def tilted(p, by):
    """The same hand leaning towards the camera: shorter in the picture, and depth is not seen."""
    y0 = p[0][1]
    return [(x, y0 + (y - y0) * by, 0.0) for x, y, _ in p]


def run(frames, dt=0.05):
    rule = SteeringStop()
    return [rule.update([h], i * dt) for i, h in enumerate(frames)]


def test_a_clear_stop_sign_counts_at_once_while_steering():
    assert is_clear_stop(hand())
    assert run([hand()] * 3) == [True] * 3


def test_a_tilted_hand_is_not_an_instant_stop():
    old = lambda p: is_open_palm(p) and np.linalg.norm(
        np.subtract(p[4], p[8])
    ) > 0.95 * np.linalg.norm(np.subtract(p[0], p[9]))
    leaning = [tilted(hand(), by) for by in (0.3, 0.4, 0.5)]
    assert any(old(p) for p in leaning)  # the old rule stopped the robot here
    assert not any(is_clear_stop(p) for p in leaning)


def test_letting_go_with_the_whole_hand_is_not_a_stop_but_keeping_it_open_is():
    pinch = hand()
    pinch[4] = pinch[8]
    out = run([pinch] * 5 + [hand()] * 20)
    assert not any(out[:14]) and all(out[16:])  # 0.5 s of open hand


def test_an_unclear_open_hand_still_stops_after_half_a_second():
    p = hand()
    for tip in (8, 12, 16, 20):  # fingers held together
        p[tip][0] = p[tip - 3][0]
    assert is_spread_palm(p) and not is_clear_stop(p)
    out = run([p] * 14)
    assert not any(out[:9]) and all(out[11:])

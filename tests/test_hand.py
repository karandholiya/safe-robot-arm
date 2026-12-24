import math
import time

import numpy as np

from safe_arm.hand import CONFIRM, LEFT, RIGHT, Y_HALF, HandPilot


def hand(u=0.5, v=0.5, gap=0.8, size=100, w=640, h=480):
    """u and v are where the user sees the hand (mirrored). gap is thumb to index in hand sizes."""
    p = np.zeros((21, 3))
    x, y = (1 - u) * w, v * h
    p[5], p[9], p[0] = (x, y, 0), (x + 10, y, 0), (x + 10, y + size, 0)
    p[17] = x + 60, y, 0
    p[8], p[4] = (x, y - 40, 0), (x + gap * size, y - 40, 0)
    return p.tolist()


def play(pilot, n=30, palm=False, **kw):
    out = [pilot.update([hand(**kw)], 640, 480, palm) for _ in range(n)]
    return out[-1][0], [e for _, e in out if e]


def test_hand_position_covers_the_table():
    p = HandPilot()
    assert np.allclose(play(p)[0], (0.30, 0.0), atol=0.03)
    assert play(p, u=0.9)[0][1] > 0.39                                    # right is right
    assert play(p, u=0.1)[0][1] < -0.39
    assert play(p, v=0.95)[0][0] > 0.49 and play(p, v=0.05)[0][0] < 0.11  # down is towards you


def test_pinch_grabs_once_and_opening_releases_once():
    p = HandPilot()
    assert play(p)[1] == []
    assert play(p, gap=0.1)[1] == ["grab"]
    assert play(p, gap=0.4)[1] == []                                      # in between changes nothing
    assert play(p, gap=0.8)[1] == ["release"]
    assert play(p, n=CONFIRM - 1, gap=0.1)[1] == []                       # too short to count


def test_nothing_happens_without_a_clear_hand():
    p = HandPilot()
    assert p.update([], 640, 480, False) == (None, None)
    assert play(p, gap=0.1)[1] == []                                      # appearing with a pinch does not grab
    assert play(p, palm=True, gap=0.8) == (None, [])                      # an open palm never steers


def test_a_hand_in_front_of_the_camera_moves_the_robot_and_a_palm_stops_it():
    """The whole chain, with a drawn hand in place of the webcam picture."""
    import time

    from safe_arm.app import System
    from safe_arm.hand import BOTTOM, LEFT, RIGHT, TOP, X_FAR, X_NEAR, Y_HALF
    from safe_arm.llm import Parser

    class Camera:
        def isOpened(self): return True
        def read(self):
            time.sleep(0.03)
            return True, np.zeros((480, 640, 3), np.uint8)
        def release(self): pass

    def wait(cond, t=20):
        end = time.time() + t
        while time.time() < end and not cond():
            time.sleep(0.01)
        return cond()

    seen = dict(hands=[], palm=False)
    s = System(Parser(None))
    s.palm._make_detector, s.palm._open_camera = (lambda: lambda rgb: (seen["palm"], seen["hands"])), lambda i: Camera()
    show = lambda x, y, gap: seen.update(hands=[hand(LEFT + (y / Y_HALF + 1) / 2 * (RIGHT - LEFT),
                                                     TOP + (x - X_NEAR) / (X_FAR - X_NEAR) * (BOTTOM - TOP), gap)])
    tip = lambda: s.robot.data.site_xpos[s.robot.scene.tcp]
    s.start()
    try:
        assert s.live("hand")[0]
        x, y, *_ = s.robot.state().objects["gauze"]
        show(x, y, 0.8)
        assert wait(lambda: abs(tip()[0] - x) + abs(tip()[1] - y) < 0.03)
        show(x, y, 0.1)
        assert wait(lambda: s.robot.holding == "gauze" and not s.robot.busy)
        show(0.30, 0.26, 0.1)
        assert wait(lambda: abs(tip()[1] - 0.26) < 0.03)
        show(0.30, 0.26, 0.8)
        assert wait(lambda: s.mission.done[1])
        show(0.38, -0.2, 0.8)
        time.sleep(0.4)
        seen["palm"] = True                       # every finger up, but the thumb is near the index finger
        seen["hands"] = [fingers_up(0.6)]
        time.sleep(0.5)
        assert not s.latch.is_set()
        seen["hands"] = [fingers_up(1.3)]
        assert wait(lambda: s.latch.is_set() and s.robot.live is None, 1)
        assert s.latch.info.source == "open palm"
    finally:
        s.close()


def fingers_up(gap, size=100):
    """Three fingers straight up, thumb and index finger apart by gap hand sizes."""
    p = np.zeros((21, 3))
    p[0] = 300, 400, 0
    for k, x in ((5, 270), (9, 300), (13, 325), (17, 350)):
        for j in range(4):
            p[k + j] = x, 300 - 30 * j, 0
    way = np.array([-0.75, 0.66, 0.0])
    p[4] = p[8] + way / np.linalg.norm(way) * gap * size
    return p.tolist()


def test_opening_a_pinch_is_not_a_stop_but_a_spread_hand_is():
    from safe_arm.palm import is_open_palm, is_spread_palm
    clash = [g for g in np.arange(0.1, 0.94, 0.05) if is_open_palm(fingers_up(g))]
    assert clash                                                  # the old rule stopped the robot here
    assert not any(is_spread_palm(fingers_up(g)) for g in np.arange(0.1, 0.94, 0.05))
    assert all(is_spread_palm(fingers_up(g)) for g in (1.0, 1.2, 1.4))


def test_a_still_hand_is_steady_and_a_fast_hand_is_followed_quickly():
    rng, p = np.random.default_rng(1), HandPilot()
    raw, out = [], []
    for _ in range(200):                                                  # a still hand with camera noise
        du, dv = rng.normal(0, 0.004, 2)
        out.append(p.update([hand(u=0.5 + du, v=0.5 + dv)], 640, 480, False)[0])
        raw.append(du / (RIGHT - LEFT) * 2 * Y_HALF)
    assert np.std([y for _, y in out[20:]]) < 0.6 * np.std(raw)
    for _ in range(4):
        far = p.update([hand(u=0.5 + 0.31 / (2 * Y_HALF) * (RIGHT - LEFT))], 640, 480, False)[0]
    assert far[1] > 0.28                                                  # 0.31 is the goal, after four pictures


def test_the_aim_does_not_move_during_a_pinch():
    p = HandPilot()
    play(p)
    before = p.point
    p.update([hand(gap=0.1)], 640, 480, False)
    assert math.dist(p.update([hand(u=0.53, gap=0.1)], 640, 480, False)[0], before) < 0.004


def test_a_finger_outside_the_picture_does_not_hide_a_stop_palm():
    """At the edge of the picture the detector guesses the little finger too short."""
    from safe_arm.palm import is_open_palm, is_spread_palm
    p = fingers_up(1.3)
    p[18], p[19], p[20] = [360, 285, 0], [365, 278, 0], [368, 275, 0]          # bent, as it is reported out there
    assert not is_open_palm(p) and not is_open_palm(p, (640, 480))             # seen and bent: not a stop
    assert is_open_palm(p, (366, 480)) and is_spread_palm(p, (366, 480))       # its tip is outside: it cannot be judged
    pinching = fingers_up(0.6)
    pinching[18], pinching[19], pinching[20] = p[18], p[19], p[20]
    assert not is_spread_palm(pinching, (366, 480))                            # steering at the edge is still no stop


def test_the_camera_can_be_switched_off_and_on_at_any_moment():
    """A picture that is still being looked at must not switch the camera state, or the stop, on again."""
    from safe_arm.palm import PalmWatcher
    from safe_arm.stop import StopLatch
    opened = []

    class Camera:
        def __init__(self): opened.append(self); self.free = False
        def isOpened(self): return True
        def read(self): time.sleep(0.01); return True, np.zeros((48, 64, 3), np.uint8)
        def release(self): self.free = True

    def slow(rgb):
        time.sleep(0.05)
        return True, []                                    # always an open palm

    latch = StopLatch()
    w = PalmWatcher(latch, detector=lambda: slow, open_camera=lambda i: Camera())
    w.start()
    for _ in range(100):                                   # the first picture also loads the drawing library
        if w.palm:
            break
        time.sleep(0.05)
    assert w.status == "watching" and w.palm and latch.is_set()
    w.stop(); time.sleep(0.2)
    assert w.status == "off" and not w.palm and w.jpeg is None and opened[0].free
    for _ in range(3):
        w.start(); time.sleep(0.03); w.stop(); w.start()
    time.sleep(0.6)
    assert w.status == "watching" and sum(not c.free for c in opened) == 1      # never two at once
    w.stop(); time.sleep(0.2)
    assert w.status == "off" and all(c.free for c in opened)

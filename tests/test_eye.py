"""The arm's camera: it finds the things, it does not claim what it did not see, and the robot can work from it alone."""
import math
import time

import numpy as np
import pytest

from safe_arm import config as C
from safe_arm.app import System, create_app
from safe_arm.eye import MATCH, Eye, Lookout, Seen, agree
from safe_arm.llm import Parser
from safe_arm.pipeline import Pipeline
from safe_arm.robot import Robot
from safe_arm.worlds import LAB, WORLDS

SEEING = [k for k, w in WORLDS.items() if "scan" in w.able]


def pipeline(key):
    return Pipeline(Robot(world=WORLDS[key]), Parser(None))


def decide(p, text):
    return p.handle(text, start=False).decision


def error(rb, s):
    x, y, _, _ = rb.state(truth=True).objects[s.name]
    return math.dist((s.x, s.y), (x, y))


@pytest.fixture(params=SEEING)
def scanned(request):
    """A scene after one real scan, and what the camera saw in every picture."""
    p = pipeline(request.param)
    d = decide(p, "scan the table")
    assert d.kind == "execute", d.reason
    assert p.robot.run(d.plan).status == "done"
    eye = Eye(p.robot.scene, 7)
    try:
        yield p, [eye.find(v) for v in p.robot.views]
    finally:
        eye.close()


def test_one_scan_finds_everything_and_claims_nothing_wrong(scanned):
    p, pictures = scanned
    rb = p.robot
    assert rb.min_vessel >= C.VESSEL_MARGIN and len(rb.views) > 25
    found = agree([s for seen in pictures for s in seen])
    assert set(found) == set(rb.scene.objects)
    assert max(error(rb, s) for s in found.values()) < 0.003
    for s in (s for seen in pictures for s in seen):                 # and no single picture is far off either
        assert s.match > MATCH and error(rb, s) < 0.01, s
    before = rb.state(truth=True).objects
    rb.by_camera(True)
    rb.sight = {o: (s.x, s.y, s.z, s.yaw) for o, s in found.items()}
    for o, (x, y, z, _) in rb.state().objects.items():               # now the robot thinks with these places, not with the true ones
        assert (x, y, z) == pytest.approx(rb.sight[o][:3]) and (x, y) != before[o][:2]


def test_the_lab_scene_is_untouched():
    assert LAB.able == () and "scan" not in LAB.able


def test_a_hidden_thing_is_not_reported():
    """The same view once with and once without the ruby: only the first time may it be claimed."""
    rb = Robot(world=WORLDS["cave"])
    d = decide(Pipeline(rb, Parser(None)), "scan the table")
    rb.run(d.plan)
    eye = Eye(rb.scene, 1)
    try:
        view = max(rb.views[::3], key=lambda v: len(eye.find(v)))
        assert "ruby" in [s.name for s in eye.find(view)]
        gone = view.copy()
        gone[rb.scene.obj_q["ruby"] + 2] = -3
        assert "ruby" not in [s.name for s in eye.find(gone)]
    finally:
        eye.close()


def test_the_place_most_pictures_agree_on_wins():
    at = lambda x, match: Seen("ruby", x, 0.2, 0.01, 0.0, 300, match)
    out = agree([at(0.300, 0.93), at(0.301, 0.97), at(0.302, 0.94), at(0.380, 0.99)])
    assert out["ruby"].x == 0.301                                    # one good looking picture alone does not win against three
    assert agree([]) == {}


def test_without_a_scan_the_robot_asks_instead_of_guessing():
    p = pipeline("cave")
    assert p.robot.by_camera(True)
    for text in ("put the ruby in the chest", "look at the idol", "tidy up"):
        d = decide(p, text)
        assert d.kind == "ask" and "scan the table" in d.reason and d.plan is None, (text, d.reason)
    assert p.robot.by_camera(False)
    assert decide(p, "put the ruby in the chest").kind == "execute"


def test_a_wrong_belief_ends_in_a_missed_grip_not_in_a_lie():
    """The camera's place is 4 cm wrong: the fingers close on nothing, the robot says so, and forgets the wrong place."""
    p = pipeline("cave")
    rb = p.robot
    true = rb.state(truth=True).objects["ruby"]
    rb.by_camera(True)
    rb.sight = {"ruby": (true[0] + 0.04, true[1] + 0.02, true[2], true[3])}
    d = decide(p, "pick up the ruby")
    assert d.kind == "execute", d.reason
    out = rb.run(d.plan)
    assert out.status == "failed" and rb.holding is None
    assert "ruby" not in rb.sight
    assert decide(p, "pick up the ruby").kind == "ask"


def test_switching_and_resetting():
    p = pipeline("cave")
    rb = p.robot
    assert rb.run(decide(p, "pick up the ruby").plan).status == "done" and rb.holding == "ruby"
    assert not rb.by_camera(True) and rb.sight is None               # not while something is in the hand
    assert decide(p, "scan the table").kind != "execute"
    rb.reset()
    assert rb.by_camera(True) and rb.sight == {}
    rb.sight = {"ruby": (0.3, 0.2, 0.01, 0.0)}
    rb.reset()
    assert rb.sight == {}                                            # a new table: everything known before is worth nothing
    rb.load(LAB)
    assert rb.sight is None                                          # nothing to find there, so exact positions again


def test_the_lookout_works_in_its_own_thread_and_admits_errors():
    rb = Robot(world=WORLDS["cave"])
    rb.run(decide(Pipeline(rb, Parser(None)), "scan the table").plan)
    look = Lookout()
    end = time.time() + 60
    look.begin(rb.scene)
    for v in rb.views[-15:]:
        look.look(v)
    assert look.busy
    while look.busy and time.time() < end:
        time.sleep(0.02)
    assert look.pictures == 15 and look.sightings and look.jpeg[:2] == b"\xff\xd8" and not look.error
    look.begin("not a scene")
    look.look(rb.views[0])
    while look.busy and time.time() < end:
        time.sleep(0.02)
    assert look.error and not look.sightings
    look.close()


def test_the_whole_app_works_from_the_camera_alone():
    H = {"base_url": "http://127.0.0.1:8765"}
    s = System(Parser(None), WORLDS["cave"])
    s.start()
    try:
        c = create_app(s).test_client()
        def until(cond, t=60):
            end = time.time() + t
            while not cond() and time.time() < end:
                time.sleep(0.02)
            assert cond()
        assert c.get("/api/state", **H).json["sight"]["able"]
        assert c.post("/api/sight", json={"on": True}, **H).json["ok"]
        until(lambda: s.looking)
        assert c.get("/api/pose", **H).json["busy"]
        until(lambda: not s.looking and not s.robot.busy)
        sight = c.get("/api/state", **H).json["sight"]
        assert sight["on"] and not sight["missing"] and {f["name"] for f in sight["found"]} == set(s.world.objects)
        assert c.get("/api/eye.jpg", **H).data[:2] == b"\xff\xd8"
        until(lambda: any("things in" in p for line in list(s.chat) for p in line["parts"]))
        assert c.post("/api/command", json={"text": "put the ruby in the chest"}, **H).json["decision"] == "execute"
        until(lambda: not s.robot.busy)
        x, y, _, _ = s.robot.state(truth=True).objects["ruby"]       # judged by where it really is
        a, b, lo, hi = s.world.tray_box
        assert a < x < b and lo < y < hi
        c.post("/api/reset", json={}, **H)
        until(lambda: s.looking)                                     # a new table: it looks again before anything else
        c.post("/api/stop", json={}, **H)
        until(lambda: not s.robot.busy and not s.looking)
        assert not c.post("/api/sight", json={"on": True}, **H).json["ok"]        # not while it is stopped
    finally:
        s.close()
